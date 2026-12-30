#!/usr/bin/env bash
set -euo pipefail
umask 077

# Managed Run Command supplies ICONEVOLVER_PINECONE_KEY as a protected parameter.
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
host=${ICONEVOLVER_PINECONE_HOST:?Missing fixed index host}
[[ $host =~ ^[a-z0-9-]+\.[a-z0-9.-]+\.pinecone\.io$ ]]
runtime=/opt/iconevolver-trademark
config=/etc/iconevolver-trademark
site=/etc/nginx/sites-enabled/iconpress-community.conf
account=iconevolver-trademark
test -x /opt/iconpress-community/.venv/bin/gunicorn
test -f "$site"
if ! getent passwd "$account" >/dev/null; then
    useradd --system --user-group --home-dir /var/lib/iconevolver-trademark --shell /usr/sbin/nologin "$account"
fi
install -d -m 0755 "$runtime" "$runtime/src"
install -d -m 0700 "$config"
if [[ -n ${ICONEVOLVER_PINECONE_KEY:-} ]]; then
    key_file=$(mktemp "$config/key.XXXXXX")
    printf '%s' "$ICONEVOLVER_PINECONE_KEY" > "$key_file"
    chmod 0600 "$key_file"
    mv -fT "$key_file" "$config/pinecone-key"
fi
unset ICONEVOLVER_PINECONE_KEY
test -s "$config/pinecone-key"
printf 'ICONEVOLVER_PINECONE_HOST=%s\n' "$host" > "$config/retrieval.env"
chmod 0600 "$config/retrieval.env"
cp -a "$bundle/src/iconevolver" "$runtime/src/"
chmod -R a+rX "$runtime/src"
install -m 0444 "$bundle/guidance.json" "$runtime/guidance.json"
install -m 0644 "$bundle/deploy/community/iconevolver-guidance-audit."{service,timer} /etc/systemd/system/
install -m 0644 "$bundle/deploy/community/iconevolver-trademark.service" /etc/systemd/system/iconevolver-trademark.service
systemctl daemon-reload
systemctl enable --now iconevolver-trademark.service iconevolver-guidance-audit.timer
systemctl restart iconevolver-trademark.service
for attempt in {1..20}; do
    if curl --fail --silent --max-time 2 -H "X-IconEvolver-Client-IP: 127.0.0.1" http://127.0.0.1:8082/api/trademark/v1/health >/dev/null; then break; fi
    sleep 1
done
curl --fail --silent --max-time 2 -H "X-IconEvolver-Client-IP: 127.0.0.1" http://127.0.0.1:8082/api/trademark/v1/health >/dev/null

backup=$(mktemp "$config/community-nginx.XXXXXX")
cp -L "$site" "$backup"
install -m 0644 "$bundle/deploy/community/trademark.nginx.conf" /etc/nginx/snippets/iconevolver-trademark.conf
printf 'limit_req_zone $binary_remote_addr zone=iconevolver_trademark:1m rate=6r/m;\n' > /etc/nginx/conf.d/iconevolver-trademark-limits.conf
if ! grep -q 'include /etc/nginx/snippets/iconevolver-trademark' "$site"; then
    sed -i '/^    location = \/login {/i\    include /etc/nginx/snippets/iconevolver-trademark.conf;' "$site"
fi
if ! nginx -t; then
    cp "$backup" "$site"
    exit 1
fi
systemctl reload nginx
systemctl is-active iconevolver-trademark.service iconpress-community.service nginx
printf 'Trademark gateway installation complete.\n'
