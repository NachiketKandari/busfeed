# Deploying BusFeed on a VPS (with Cloudflare Tunnel)

## Which host does this need?

BusFeed is a FastAPI service, a separate long-running call worker, a Next.js app
and a SQLite file on a persistent volume. Use your VPS. Cloudflare is the network
edge, not the application host.

| Option | Verdict |
| --- | --- |
| **VPS + Docker Compose** | Recommended. Runs all three processes, keeps the SQLite volume, supports the worker's long poll loop. |
| **Cloudflare Tunnel** | Recommended in front of the VPS. Outbound-only, TLS, no inbound ports or public IP needed. |
| **Cloudflare Access** | Recommended for the ops UI. It adds a login even though the app has no auth layer. |
| **Cloudflare Workers / Pages** | Not suitable. Workers do not run a Python FastAPI process, a long-running worker, or a local SQLite file. Pyodide cannot replace this stack. |
| **Cloudflare D1 / R2 / Queues** | Would require a rewrite of the data layer and job queue; not a deployment step. |

The existing tunnel only exposes the two Bolna paths and returns 404 for
the ops UI. That is the safest default. This guide adds an optional second
hostname for the dashboard.

## 1. Prepare the VPS

Recommended: Ubuntu 22.04/24.04, 2 vCPU, 2 GB RAM, 20 GB disk, a domain managed
in Cloudflare.

```bash
ssh deploy@YOUR_VPS_IP
sudo apt update && sudo apt install -y git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # log out and back in
docker --version && docker compose version
```

Do not open ports 3000 or 8000 in the firewall. With Cloudflare Tunnel the only
inbound port needed is SSH:

```bash
sudo ufw allow OpenSSH
sudo ufw enable
```

## 2. Start the stack

```bash
sudo mkdir -p /opt/busfeed && sudo chown "$USER" /opt/busfeed
git clone <YOUR_REPO_URL> /opt/busfeed
cd /opt/busfeed
cp .env.example .env
```

Edit `.env` for the deployment:

```dotenv
APP_ENV=production
DB_BACKEND=sqlite          # or turso for a hosted database
WEB_BIND=127.0.0.1         # only reachable through the tunnel
API_PUBLIC_URL=https://busfeed.example.com
AGENT_TOOL_TOKEN=<random>
BOLNA_WEBHOOK_TOKEN=<random>
CALL_MODE=mock             # live for real outbound calling
WORKER_PROVIDER=mock       # bolna for real outbound calling
LOG_LEVEL=INFO
# SENTRY_DSN=              # optional
```

Build and start:

```bash
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:3000/ >/dev/null && echo web-ok
docker compose exec api python -c "from app.migrations import current_revision; print(current_revision())"
```

The API and worker are not published on the host; only the web app is, and
`WEB_BIND=127.0.0.1` keeps that private too. All services have
`restart: unless-stopped`, so the stack comes back after a reboot as long as the
Docker service is enabled:

```bash
sudo systemctl enable --now docker
```

## 3. Put Cloudflare Tunnel in front

The Compose file already has a `tunnel` profile that runs `cloudflared` on the
same Docker network, so it can reach `web:3000` and `api:8000` without opening a
port.

One-time setup:

```bash
cloudflared tunnel login
cloudflared tunnel create busfeed
cloudflared tunnel route dns busfeed app.example.com
cloudflared tunnel route dns busfeed busfeed.example.com
```

Copy the credentials into `infra/cloudflared/` (it is gitignored) and create
`infra/cloudflared/config.yml`:

```yaml
tunnel: YOUR_TUNNEL_UUID
credentials-file: /etc/cloudflared/YOUR_TUNNEL_UUID.json

ingress:
  # Bolna webhook and agent tools only.
  - hostname: busfeed.example.com
    path: ^/api/(agent/tools/pilot|webhooks/bolna)(/.*)?$
    service: http://api:8000
  # Optional ops/conductor UI. Protect this hostname with Cloudflare Access.
  - hostname: app.example.com
    service: http://web:3000
  # The API hostname must not serve anything else.
  - hostname: busfeed.example.com
    service: http_status:404
  - service: http_status:404
```

Start it:

```bash
docker compose --profile tunnel up -d
docker compose logs -f tunnel
```

Then set `API_PUBLIC_URL=https://busfeed.example.com` in `.env` and recreate the
API so Bolna gets the right tool URLs:

```bash
docker compose up -d api worker
```

Verify from another machine:

```bash
curl -i https://busfeed.example.com/api/agent/tools/pilot/trip-context
# 401 or 422, never 200 without the agent token
curl -i https://busfeed.example.com/conductor
# 404
curl -I https://app.example.com/
# 200 (and a Cloudflare Access login, if enabled)
```

### Protect the dashboard

The prototype has no admin login. Before exposing `app.example.com`, add a
Cloudflare Access application for that hostname (Zero Trust → Access →
Applications), with an email one-time-PIN or your identity provider. Leave the
`busfeed.example.com` hostname out of Access: Bolna calls it machine-to-machine
with the shared token.

## 4. Logs and rotation

Application logs are written to the persistent `/data` volume and also captured
by Docker:

```bash
docker compose logs -f --tail=200 api worker
docker compose exec api tail -n 200 /data/logs/api.log
docker compose exec worker tail -n 200 /data/logs/worker.log
```

Rotation is configured in `apps/api/app/logging.py` (10 MB × 5 files per
service) and in `docker-compose.yml` (`json-file`, 10 MB × 5 per container). No
host `logrotate` rule is needed. See [logging.md](logging.md) for the full
configuration and the optional Sentry hook.

## 5. Update and back up

```bash
cd /opt/busfeed
git pull
docker compose up -d --build
docker compose ps
```

Back up the SQLite database from inside the container:

```bash
docker compose exec api python -c "
import sqlite3
src = sqlite3.connect('/data/busfeed.db')
dst = sqlite3.connect('/data/backup.db')
src.backup(dst)
dst.close(); src.close()
"
docker compose cp api:/data/backup.db ./busfeed-$(date +%F).db
```

If you use Turso, back up from the Turso dashboard instead. Copy
`/data/logs` if an incident needs to be preserved.

## 6. Useful checks

```bash
docker compose ps
docker compose logs --since=15m api worker | grep -iE 'error|exception|traceback'
curl -fsS http://127.0.0.1:3000/ >/dev/null && echo web-ok
docker compose exec api python -c "from app.migrations import current_revision; print(current_revision())"
```

The health endpoint reports the schema revision and worker heartbeat:
`GET /api/health`. Calls start live after a fresh seed. Pause or resume from the
ops UI, or through the web proxy:
`curl -X POST http://127.0.0.1:3000/backend/call-controls/pause`.

## 7. Security checklist

- [ ] `WEB_BIND=127.0.0.1` and ports 3000/8000 are not in `ufw status`.
- [ ] Cloudflare Access protects the dashboard hostname.
- [ ] `AGENT_TOOL_TOKEN` and `BOLNA_WEBHOOK_TOKEN` are long random values.
- [ ] `CALL_MODE=mock` until real outbound calling is intended.
- [ ] `.env` is not committed; tunnel credentials stay in `infra/cloudflared/`.
- [ ] `docker compose logs` shows no tracebacks after the first minute.
- [ ] The database and `/data/logs` fit on the VPS disk (`df -h`).
