# DigiDARA Infrastructure

Infrastructure configuration for:

- Docker
- CI/CD
- Deployment
- Environments
- Monitoring
- Logging
- Scaling

Products should remain independently deployable.

Infrastructure should support development, staging and production
environments.

This is a per-product expectation, not centrally implemented
infrastructure today. Adoption varies by product — check each product's
own documentation for its current CI/CD and Docker status rather than
assuming it from this file.

## Shared MySQL credentials

`docker-compose.yml` requires a non-empty `DB_PASSWORD` for the existing
MySQL root account. Supply it through a private environment or an untracked
Compose `.env` file before running Compose. Do not put it in this repository,
shell history, or a deployment command line. The container healthcheck only
tests whether MySQL is running; it does not authenticate an application user.

MySQL port 3307 is bound to `127.0.0.1` on the Docker host, not all network
interfaces. Containers on `digidara-shared-net` continue to use
`shared-mysql:3306`. Fresh volumes set `MYSQL_ROOT_HOST=localhost` so the
official image does not create `root@'%'`. Neither setting removes an existing
remote root account from the persistent volume. After migrating every app
off root and taking a verified backup, a DBA must inspect root hosts with
`SELECT User, Host FROM mysql.user WHERE User = 'root';` and remove any
unneeded non-local root accounts. Use an interactive MySQL `-p` prompt for
administration, never `-pPASSWORD` or `--password=PASSWORD` in a command.

For an existing `shared_mysql_data` volume, changing `DB_PASSWORD` in Compose
does **not** rotate the stored MySQL root password. Treat any password that
was previously committed to source control as exposed. Coordinate a database
backup and a maintenance window before rotating it inside MySQL, updating
every dependent service, and verifying each connection. Do not revoke the old
credential or restart the shared database until that inventory is complete.

The CRM example now names separate accounts: `crm_app` for its own schema,
`crm_bot_reader` for the bot database, and `crm_website_reader` for the
website database. These are examples, not users created by Compose. A DBA
must create them with unique passwords and grants restricted to the exact
schema and service host. Give the CRM account only the DML/DDL privileges its
runtime and migration process actually require; give the bot and website
accounts `SELECT` on their source schemas. Do not grant global privileges or
reuse the MySQL root password.

Before changing production environment variables, back up MySQL and inventory
all consumers of root. Change one connection at a time (`DB_USER`,
`BOT_DB_USER`, `WEBSITE_DB_USER` with their matching passwords), verify CRM
login/settings and both external-source reads, then rotate the old shared
root credential and remove root access from app containers. Existing explicit
`root` settings are not changed automatically by the application; this is a
separate, coordinated server operation.
