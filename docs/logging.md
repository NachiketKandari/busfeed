# Logging and telemetry

## Short answer

Before this change the API had no logging setup at all. Only the worker called
`logging.basicConfig`, and a handful of modules used `logging.getLogger`, so
lines went to stdout in a default format and nothing was written to a file or
rotated. There was no telemetry and no Sentry hook.

Now the API and worker share one configuration module,
[`apps/api/app/logging.py`](../apps/api/app/logging.py), which provides:

- **stdout** logs in a consistent, UTC-stamped format (Docker captures these);
- **size-rotated UTF-8 files** in `LOG_DIR` (`api.log`, `worker.log`);
- **request correlation ids** on every API request, also returned as
  `X-Request-ID`;
- **JSON-lines output** with `LOG_JSON=true` for a future log shipper;
- an **optional Sentry hook** that stays dormant until `SENTRY_DSN` is set.

There is still no product analytics, tracing backend or log-shipping service.
Those are deliberately out of scope for the prototype.

## Where the logs go

| Destination | Location | Rotation |
| --- | --- | --- |
| stdout / stderr | `docker compose logs api`, `docker compose logs worker` | Docker `json-file` driver, 10 MB × 5 files per container |
| API file | `$LOG_DIR/api.log` (Docker: `/data/logs/api.log`, local: `apps/api/logs/api.log`) | 10 MB × 5 backups, `api.log.1` … `api.log.5` |
| Worker file | `$LOG_DIR/worker.log` (Docker: `/data/logs/worker.log`) | 10 MB × 5 backups |
| Seed CLI | `$LOG_DIR/seed.log` when run locally | Same rotation settings |

`/data` is the named `busfeed-data` Docker volume, so logs survive a container
recreate but not `docker compose down -v`. The API and worker use separate files
on purpose: two processes must not rotate the same file at the same time.

Read them on a VPS:

```bash
docker compose logs -f --tail=200 api worker
docker compose exec api tail -n 200 /data/logs/api.log
docker compose exec worker tail -n 200 /data/logs/worker.log
ls -lh /var/lib/docker/volumes/busfeed_busfeed-data/_data/logs
```

A local non-Docker run writes to `apps/api/logs/`; that directory is already in
`.gitignore`.

## Configuration

Every value is read by `app/config.py` and can be set in `.env`:

| Variable | Default | Meaning |
| --- | --- | --- |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `LOG_DIR` | `logs` locally, `/data/logs` in Docker | Directory for the rotating files; blank means `apps/api/logs` |
| `LOG_FILE_NAME` | blank | Force one file name; blank means `<service>.log` |
| `LOG_TO_FILE` | `true` | Set `false` for stdout only |
| `LOG_MAX_BYTES` | `10000000` | Rotate after 10 MB (per service) |
| `LOG_BACKUP_COUNT` | `5` | Keep five rotated files per service |
| `LOG_JSON` | `false` | One JSON object per line |
| `LOG_HTTP_HEALTH` | `false` | Log `/api/health` at `INFO`; otherwise `DEBUG` |
| `SENTRY_DSN` | blank | Enables Sentry when set |
| `SENTRY_ENVIRONMENT` | `APP_ENV` | Sentry environment tag |
| `SENTRY_RELEASE` | blank | Optional release identifier |
| `SENTRY_TRACES_SAMPLE_RATE` | `0` | Performance trace sampling, `0`–`1` |

Request access logs record only method, path, status, duration and request id.
Health checks are hidden at `INFO` because Docker probes them every few seconds.
The webhook bodies, query strings, headers, phone numbers and transcript text are
never written to the log.

## Request correlation

`RequestLoggingMiddleware` accepts an inbound `X-Request-ID`, sanitises it to
printable ASCII and reuses it; otherwise it generates a short id. The id is
attached to every log record for that request and returned in the response
header, so an ops report can be matched to server lines:

```bash
curl -i http://localhost:8000/api/health -H 'X-Request-ID: demo-1'
tail -f apps/api/logs/api.log | grep demo-1
```

The same middleware logs unhandled exceptions with a traceback at `ERROR`.

## Sentry (optional)

Sentry is **not connected** in this repository. The hook exists and is wired
into both the API and worker startup:

1. Create a Sentry project and copy its DSN.
2. Add `SENTRY_DSN=https://…` to `.env`.
3. Restart the stack. `sentry-sdk` is already in `requirements.txt`, so the
   Docker image includes it.
4. Optionally set `SENTRY_TRACES_SAMPLE_RATE=0.05` for light performance
   sampling.

If the DSN is blank, no SDK client is created and no network calls are made. If
the DSN is set but the package is missing, the process logs one warning and
continues. Sentry is locked down for both SDK generations: `send_default_pii=False`
on 2.x and a `data_collection` policy on 3.x that disables user identity,
cookies, headers, query params, bodies, stack variables and GenAI payloads.
`max_request_body_size` is also `never`.

## Operational notes

- **Disk use:** about 50 MB per service for app files plus 50 MB per Docker
  container. Increase `LOG_BACKUP_COUNT`/`LOG_MAX_BYTES` only with a log shipper.
- **Backups:** logs are not part of the database backup. Copy `/data/logs` if a
  production incident needs to be preserved.
- **Host-level logs:** if you run `uvicorn` or the worker directly on the VPS
  instead of Docker, the rotating handler still works. Do not also point
  `logrotate` at the same files; two rotators will fight.
- **systemd / journald:** the Compose service is the recommended VPS path.
  `docker compose logs` reads the rotated `json-file` logs. `journalctl -u docker`
  only shows daemon messages, not application lines.
