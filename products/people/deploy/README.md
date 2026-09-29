# People CI/CD

The People pipeline runs only on the repository self-hosted `digidara-test`
runner. Blocking gates are build, empty-database migration rehearsal,
restored-real-data migration rehearsal, and deploy. Tests and security checks
run after deploy as report-only jobs.

The runner invokes the root-owned scripts only through scoped sudo rules:

```bash
sudo /usr/local/bin/deploy-people.sh <commit-sha> <checkout/products/people>
sudo /usr/local/bin/people-real-data-migrate-check.sh <run-id> <checkout/products/people>
```

Each release records a source manifest before its build; a detected server-side
source drift is preserved in that release backup and then replaced by the
repository version.

To disable automatic release, disable the **People CI/CD** workflow in GitHub
Actions or remove its `push` trigger. Manual code rollback uses the latest
People backup's `code.tar.gz` and `PREVIOUS_VERSION`; database backups are for
operator-led recovery only and are never restored automatically.

`SMOKE_FORCE_FAIL=1` is accepted only by a manual root invocation of the
deploy script. It is not forwarded by a normal push workflow.
