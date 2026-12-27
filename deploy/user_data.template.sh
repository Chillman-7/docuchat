#!/bin/bash
# DocuChat first-boot setup for Ubuntu 24.04. API keys are NOT in this file:
# after boot, connect to the instance and run: sudo docuchat-setup
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive

fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

apt-get update
apt-get install -y python3-venv caddy
useradd --system --create-home --home-dir /var/lib/docuchat --shell /usr/sbin/nologin docuchat
mkdir -p /opt/docuchat
base64 -d <<'PAYLOAD' | tar -xz --no-same-owner -C /opt/docuchat
@@PAYLOAD@@
PAYLOAD
python3 -m venv /opt/docuchat/venv
/opt/docuchat/venv/bin/pip install --no-cache-dir -r /opt/docuchat/requirements.txt

cat > /etc/systemd/system/docuchat.service <<'UNIT'
[Unit]
Description=DocuChat
After=network-online.target
Wants=network-online.target
ConditionPathExists=/etc/docuchat.env
[Service]
User=docuchat
WorkingDirectory=/opt/docuchat
EnvironmentFile=/etc/docuchat.env
ExecStart=/opt/docuchat/venv/bin/streamlit run app.py --server.address 127.0.0.1 --server.port 8501
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/docuchat
[Install]
WantedBy=multi-user.target
UNIT

# The HTTPS name comes from the public IP, so refresh it on every boot.
cat > /usr/local/sbin/docuchat-address <<'SCRIPT'
#!/bin/bash
set -euo pipefail
token=$(curl -sf --retry 5 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 60' http://169.254.169.254/latest/api/token)
ip=$(curl -sf --retry 5 -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/public-ipv4)
host="${ip//./-}.sslip.io"
printf '%s {\n\treverse_proxy 127.0.0.1:8501\n}\n' "$host" > /etc/caddy/Caddyfile
echo "https://$host"
SCRIPT
cat > /etc/systemd/system/docuchat-address.service <<'UNIT'
[Unit]
Description=Set DocuChat HTTPS address
After=network-online.target
Wants=network-online.target
Before=caddy.service
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/docuchat-address
[Install]
WantedBy=multi-user.target
UNIT

cat > /usr/local/sbin/docuchat-setup <<'SCRIPT'
#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run: sudo docuchat-setup"; exit 1; }
echo "Waiting for installation to finish..."
cloud-init status --wait > /dev/null || { echo "Install failed. See /var/log/cloud-init-output.log"; exit 1; }
ask() {
  local value
  while true; do
    read -rsp "$2 (typing stays hidden): " value; echo
    [[ ${#value} -ge $3 && "$value" =~ ^[A-Za-z0-9_.!@%+=:,-]+$ ]] && break
    echo "Use at least $3 characters: letters, digits or _.!@%+=:,-"
  done
  printf '%s=%s\n' "$1" "$value" >> "$tmp"
}
umask 077
tmp=$(mktemp); trap 'rm -f "$tmp"' EXIT
ask GEMINI_API_KEY "Gemini API key" 20
ask PINECONE_API_KEY "Pinecone API key" 20
ask APP_PASSCODE "Choose a passcode for visitors" 10
install -m 600 -o root "$tmp" /etc/docuchat.env
systemctl enable docuchat
systemctl restart docuchat
url=$(docuchat-address)
systemctl restart caddy
echo "DocuChat is starting at $url (allow a minute for HTTPS)"
SCRIPT
chmod 755 /usr/local/sbin/docuchat-*
systemctl daemon-reload
systemctl enable docuchat-address
