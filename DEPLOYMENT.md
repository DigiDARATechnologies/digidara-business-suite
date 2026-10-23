# Automatic business landing deployment

Pushes to `product/business-landing` run `.github/workflows/business-landing.yml`.
Pull requests build and test only; manual dispatch deploys only on that branch.

The existing self-hosted runner builds branch pushes; hosted runners handle pull requests. It builds all six sites with Node 22 and pinned lockfiles, prepares
company routes and uploads the verified artifact. The digidara-test runner downloads
that artifact and invokes the root-owned `/usr/local/bin/deploy-business-landing.py`.
No API keys, SSH secrets, backend restarts or Nginx reloads are needed.

The helper validates the commit, fixed artifact directory, files and assets; serializes
activations with flock; preserves the previous release and deployment metadata;
copies into a new timestamped release (including old hashed assets for open browsers);
and atomically switches `/www/wwwroot/digidaraaibusiness.com/current`.
Both HTTPS domains, VERSION, HTML and referenced assets are checked against the artifact.
The existing /automation redirect to automation.digidaraaibusiness.com is preserved.
Failed health checks restore the previous symlink and fail the workflow.
Releases/backups are retained; this workflow does not delete them.

One-time server setup (root): install scripts/deploy-business-landing.py as
/usr/local/bin/deploy-business-landing.py (root:root, mode 0755), and grant gh-runner
NOPASSWD access only to that helper via /etc/sudoers.d/gh-runner-business-landing.
Validate sudoers with visudo. Future helper changes require a separate installation;
the workflow cannot replace its privileged helper.

Validation 23 October 2026: all six production builds passed on the preceding manual
release; prepare-release validated that artifact. All five Linux unit tests passed,
including injected health failure/rollback and successful activation in temporary
directories. Read-only smoke checks passed on both live domains for existing pages,
assets and the Automation redirect. Workflow itself awaits its first pushed run.

Rollback as root: inspect deployment.json or backups/*json for previous_release;
create a temporary symlink to that retained release and atomically rename it over
current. Check VERSION and public pages afterward. No service restart is required.

Server preparation completed: root-owned helper installed and its limited gh-runner sudo rule passed visudo validation. No deployment or service restart was triggered during setup.

First workflow run was rejected before any build steps started on the hosted runner. Push/manual builds now use the existing digidara-test runner (Node 22); pull requests remain on hosted runners.
