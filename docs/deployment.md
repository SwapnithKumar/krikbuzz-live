# Production deployment

Pushes to main run both CI suites before deploying to krikbuzz-prod. Pull requests only test. Use Actions → Krikbuzz Live CI → Run workflow on main to redeploy the current revision. A newer main commit supersedes older queued builds.

The production environment allows main only. Its KRIKBUZZ_SSH_KEY matches the public key in infrastructure/install-deployer.sh. Treat write access to main as root access to the VM because Docker controls the host. Keep /etc/krikbuzz/prod.env on the VM. The repository contains the pinned public host key in infrastructure/known_hosts.

The initial VM setup uses infrastructure/setup-gcp.sh on Ubuntu 24.04. Install the dedicated account once with sudo bash infrastructure/install-deployer.sh on a fresh host after verifying the public key. Replace the host key after verifying its fingerprint through the cloud console. Update the IP and domain in the workflow, deploy script and VM environment if the address changes.

Actions uploads a Git archive to /home/krikdeploy/release, keeping one previous source directory. The existing krikbuzz Compose project retains its database, model and certificates. Routine deployments update backend, frontend and Caddy. Database, Valkey and Ollama service changes require a separate maintenance rollout. Builds run sequentially and service replacement may briefly interrupt connections.

Check the deployment logs in Actions. On the VM run the following as a sudo administrator.

```bash
sudo /usr/local/sbin/krikbuzz-compose ps -a
sudo /usr/local/sbin/krikbuzz-compose logs --tail 50 backend frontend caddy
```

To roll back application code, revert the problematic change on main and let CI deploy the revert. Check migration compatibility first. Deployments run Alembic and do not automatically reverse database migrations. Back up PostgreSQL before schema changes.

## Docker build cache

The deployer installer schedules a Sunday 03:15 job in the VM time zone. It skips cleanup if a deployment is in progress and prunes dangling build cache older than seven days. It leaves images, containers, volumes and credentials intact. Inspect the schedule and results with the following commands.

```bash
systemctl is-active cron
cat /etc/cron.d/krikbuzz-cache
sudo journalctl -t krikbuzz-cache --since "8 days ago"
sudo docker system df
```

When applying only the schedule on an existing VM with the deployment account and lock already in place, install cron and copy infrastructure/krikbuzz-cache to /etc/cron.d/krikbuzz-cache with owner root and mode 0644. Enable cron with sudo systemctl enable --now cron.
