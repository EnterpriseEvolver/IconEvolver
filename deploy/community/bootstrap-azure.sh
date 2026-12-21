#!/usr/bin/env bash
set -euo pipefail

# Run as root from an unpacked publisher deployment bundle.
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
host=${ICONPRESS_HOST:?Set ICONPRESS_HOST to the Azure public DNS name.}
[[ $host =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]]
runtime=/opt/iconpress-community
account=iconpress-community
config_dir=/etc/iconpress-community
webroot=/var/www/iconpress-acme
nginx_site=/etc/nginx/sites-enabled/iconpress-community.conf

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -yq --no-install-recommends nginx certbot openssl python3-venv libsqlite3-0 unattended-upgrades
systemctl enable --now apt-daily.timer apt-daily-upgrade.timer

python_runtime=python3
if [[ -x /opt/iconpress-python/bin/python3 ]]; then
    python_runtime=/opt/iconpress-python/bin/python3
fi
if ! "$python_runtime" -c 'import sys; raise SystemExit(sys.version_info < (3, 12))'; then
    printf 'The locked publisher requires Python 3.12 or newer. Use Ubuntu 24.04 or provide a supported runtime.\n' >&2
    exit 1
fi

if ! getent passwd "$account" >/dev/null; then
    useradd --system --user-group --home-dir /var/lib/iconpress-community --shell /usr/sbin/nologin "$account"
fi
install -d -m 0755 "$runtime" "$runtime/src" "$runtime/policy" "$webroot"
install -d -m 0700 "$config_dir"
cp -a -- "$bundle/src/iconevolver" "$runtime/src/"
cp -a -- "$bundle/policy/." "$runtime/policy/"
"$python_runtime" -m venv "$runtime/.venv"
"$runtime/.venv/bin/pip" install --require-hashes --only-binary=:all: -r "$bundle/requirements.txt"

for unit in iconpress-community.service iconpress-community-sync.service iconpress-community-sync.timer; do
    install -m 0644 "$bundle/deploy/community/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload

if [[ ! -f $config_dir/publisher.env ]]; then
    printf 'ICONPRESS_COMMUNITY_SERVER_ENABLED=0\n' > "$config_dir/publisher.env"
    chmod 0600 "$config_dir/publisher.env"
fi

if [[ -L /etc/nginx/sites-enabled/default ]]; then
    mv -f /etc/nginx/sites-enabled/default /etc/nginx/sites-available/iconpress-original-default
fi

if [[ ! -s /etc/letsencrypt/live/$host/fullchain.pem ]]; then
    cat > "$nginx_site" <<EOF
server {
    listen 80;
    server_name $host;
    location ^~ /.well-known/acme-challenge/ { root $webroot; }
    location / { return 404; }
}
EOF
    nginx -t
    systemctl reload nginx
    certbot certonly --non-interactive --agree-tos --register-unsafely-without-email \
        --webroot -w "$webroot" --cert-name "$host" -d "$host"
fi

cat > /etc/nginx/conf.d/iconpress-community-limits.conf <<'EOF'
limit_req_zone $binary_remote_addr zone=iconpress_login:1m rate=6r/m;
limit_req_zone $binary_remote_addr zone=iconpress_write:1m rate=10r/m;
EOF

cat > "$nginx_site" <<EOF
server {
    listen 80;
    server_name $host;
    access_log off;
    location ^~ /.well-known/acme-challenge/ { root $webroot; }
    location / { return 301 https://$host\$request_uri; }
}

server {
    listen 443 ssl;
    server_name $host;
    ssl_certificate /etc/letsencrypt/live/$host/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$host/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    server_tokens off;
    access_log off;
    client_max_body_size 8k;
    client_body_timeout 10s;
    limit_req_status 429;
    add_header Strict-Transport-Security "max-age=86400" always;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_read_timeout 90s;
    include /etc/nginx/snippets/iconevolver-trademark*.conf;

    location = /login {
        limit_req zone=iconpress_login burst=4 nodelay;
        proxy_pass http://127.0.0.1:8081;
    }
    location = /oauth/callback {
        error_log /dev/null crit;
        limit_req zone=iconpress_login burst=4 nodelay;
        proxy_pass http://127.0.0.1:8081;
    }
    location ~ ^/(post|hide|restore|withdraw|grant|revoke)\$ {
        limit_req zone=iconpress_write burst=5 nodelay;
        proxy_pass http://127.0.0.1:8081;
    }
    location / {
        proxy_pass http://127.0.0.1:8081;
    }
}
EOF

install -d -m 0755 /etc/letsencrypt/renewal-hooks/deploy
cat > /etc/letsencrypt/renewal-hooks/deploy/iconpress-nginx <<'EOF'
#!/bin/sh
systemctl reload nginx
EOF
chmod 0755 /etc/letsencrypt/renewal-hooks/deploy/iconpress-nginx
nginx -t
systemctl reload nginx
systemctl enable --now certbot.timer
