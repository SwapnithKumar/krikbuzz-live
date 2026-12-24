#!/bin/bash
set -euo pipefail
user=krikdeploy
home=/home/$user
if ! id "$user" >/dev/null 2>&1; then
  useradd -m -s /bin/bash "$user"
fi
install -d -m 700 -o "$user" -g "$user" "$home/.ssh"
install -m 600 -o "$user" -g "$user" /dev/null "$home/.ssh/authorized_keys"
echo 'restrict ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIH59IR/QOl8ExU7pFVyrERCEvA0zbY4+AQbwBTdjcaMl krikbuzz-actions' > "$home/.ssh/authorized_keys"
# Compose can control Docker and is effectively root access. Only trust main.
cat > /usr/local/sbin/krikbuzz-compose <<'WRAPPER'
#!/bin/bash
set -eu
cd /home/krikdeploy/release/infrastructure
exec /usr/bin/docker compose -p krikbuzz --env-file /etc/krikbuzz/prod.env -f compose.yaml -f compose.gcp.yaml "$@"
WRAPPER
chmod 755 /usr/local/sbin/krikbuzz-compose
tmp=$(mktemp)
echo 'krikdeploy ALL=(root) NOPASSWD: /usr/local/sbin/krikbuzz-compose' > "$tmp"
visudo -cf "$tmp"
install -m 440 "$tmp" /etc/sudoers.d/krikdeploy
unlink "$tmp"
echo 'Deployment account ready'

# Match the lock used by GitHub Actions. The deploy user must own the file.
if [[ ! -e "$home/deploy.lock" ]]; then
  runuser -u "$user" -- touch "$home/deploy.lock"
fi
if ! command -v cron >/dev/null; then
  apt-get update
  apt-get install -y cron
fi
install -o root -g root -m 644 "$(dirname "$0")/krikbuzz-cache" /etc/cron.d/krikbuzz-cache
systemctl enable --now cron
