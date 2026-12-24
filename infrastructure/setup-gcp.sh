#!/bin/bash
# Run once on a fresh Ubuntu 24.04 VM as root.
set -euo pipefail
cd "$(dirname "$0")"
file=/etc/krikbuzz/prod.env
if [[ ! -f $file ]]; then
  read -rp 'Public DNS hostname without https:// or path: ' domain
  read -rp 'Admin email: ' email
  [[ $domain =~ ^[a-zA-Z0-9.-]+\.[a-zA-Z]+$ && $email =~ ^[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]+$ ]] || exit 1
  install -d -m 700 /etc/krikbuzz
  (umask 077
   cat > "$file" <<ENV
DOMAIN=$domain
ADMIN_EMAIL=$email
ADMIN_PASSWORD=Aa9!$(openssl rand -hex 20)
JWT_SECRET=$(openssl rand -hex 48)
POSTGRES_PASSWORD=$(openssl rand -hex 24)
ENV
  )
fi
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat >/etc/apt/sources.list.d/docker.sources <<REPO
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
REPO
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
if [[ ! -e /swapfile ]] && ! swapon --show --noheadings | grep -q .; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sh kb config -q
sh kb build frontend
sh kb build backend
sh kb up -d
