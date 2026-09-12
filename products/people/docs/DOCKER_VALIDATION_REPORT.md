# Docker validation report

Date: 2026-09-03

## Static validation

- The frontend keeps relative `/api` URLs; Nginx proxies them to `backend:5000`.
- MySQL and backend have no host port mappings. Only Nginx is published.
- Backend runs as the unprivileged `app` user under Gunicorn.
- Private documents use a backend-only named volume; MySQL uses a separate named volume.
- `.env` files are excluded from Git and Docker contexts; `.env.example` has placeholders only.
- Migrations remain an explicit one-shot command, separate from startup.
- Migration files 001 and 002 were not modified and no migration was added.
- No API, authentication, authorization, tenant-filtering, or frontend business logic changed.

## Runtime validation blocker

Docker runtime validation could not start. The client version was `28.1.1`; `docker version` returned:

```text
WARNING: Error loading config file: open C:\Users\vishw\.docker\config.json: Access is denied.
error during connect: in the default daemon configuration on Windows, the docker client must be run with elevated privileges to connect: Get "http://%2F%2F.%2Fpipe%2Fdocker_engine/v1.49/version": open //./pipe/docker_engine: The system cannot find the file specified.
```

Per the safety rules, no permissions, Docker Desktop settings, ports, Windows paths, migrations, or application security/business logic were changed as a workaround. Therefore Compose parsing, builds, startup, MySQL migration execution, tenant validation, containerized tests, and HTTP checks remain unverified.

An additional local-tool check found that `npm` and `python` are not available on this PowerShell `PATH`; no environment workaround was attempted.
