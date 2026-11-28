# Named Cloudflare Tunnel

The pilot exposes exactly two FastAPI paths to Bolna:

- `POST /api/agent/tools/pilot/*`
- `POST /api/webhooks/bolna`

Everything else, including the ops portal and conductor pages, is not routed
through the tunnel and returns 404.

## One-time setup

1. Install `cloudflared` and log in:

   ```bash
   cloudflared tunnel login
   ```

2. Create the named tunnel:

   ```bash
   cloudflared tunnel create busfeed-pilot
   ```

   This writes a credentials file such as
   `~/.cloudflared/<TUNNEL_UUID>.json`.

3. Route the hostname to the tunnel:

   ```bash
   cloudflared tunnel route dns busfeed-pilot busfeed-pilot.example.com
   ```

4. Copy the example config and fill in the tunnel UUID, credentials path and
   hostname:

   ```bash
   cp infra/cloudflared/config.example.yml infra/cloudflared/config.yml
   cp ~/.cloudflared/<TUNNEL_UUID>.json infra/cloudflared/
   ```

   `config.yml` and `*.json` are gitignored. Never commit the credentials.

5. Set `API_PUBLIC_URL=https://busfeed-pilot.example.com` in `.env` and start
   the tunnel profile:

   ```bash
   docker compose --profile tunnel up
   ```

   If `cloudflared` runs on the host instead of Compose, change the ingress
   service to `http://localhost:8000`.

## Verify before a live call

From any machine:

```bash
curl -i https://busfeed-pilot.example.com/api/agent/tools/pilot/trip-context
# 401 or 422, never 200 without the agent token

curl -i https://busfeed-pilot.example.com/
# 404

curl -i https://busfeed-pilot.example.com/conductor
# 404
```

Then check `GET /api/integrations/status` on the private app and confirm
`live_call_ready` is true.
