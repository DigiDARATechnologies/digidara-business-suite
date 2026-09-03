# CRM — Docker & Deployment

The CRM ships its own Docker setup: `products/crm/docker-compose.yml` (mysql, backend,
frontend, bot services) plus per-service Dockerfiles (`products/crm/backend/Dockerfile`,
`products/crm/frontend/Dockerfile`, `products/crm/Dockerfile.bot`).

CI builds and smoke-tests these images on every change to `products/crm/**`. Build commands,
required non-secret environment variables, and known limitations are documented at
[`products/crm/docs/CI.md`](../../products/crm/docs/CI.md).
