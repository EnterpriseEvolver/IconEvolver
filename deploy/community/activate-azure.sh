#!/usr/bin/env bash
set -euo pipefail
umask 077

# Pass the GitHub private key through Azure Run Command's protected parameters.
host=${ICONPRESS_HOST:?Set ICONPRESS_HOST.}
repo=${ICONPRESS_REPO:?Set ICONPRESS_REPO to the dedicated GitHub catalog.}
owner=${ICONPRESS_OWNER_ID:-}
client=${ICONPRESS_ITCH_CLIENT_ID:?Set ICONPRESS_ITCH_CLIENT_ID.}
app_id=${ICONPRESS_GITHUB_APP_ID:?Set ICONPRESS_GITHUB_APP_ID.}
installation=${ICONPRESS_GITHUB_INSTALLATION_ID:?Set ICONPRESS_GITHUB_INSTALLATION_ID.}
key_b64=${ICONPRESS_GITHUB_KEY_B64:-}

[[ $host =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]]
[[ $repo =~ ^[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+$ ]]
[[ $client =~ ^[a-zA-Z0-9_-]+$ ]]
[[ $app_id =~ ^[0-9]+$ && $installation =~ ^[0-9]+$ ]]
[[ -s /etc/letsencrypt/live/$host/fullchain.pem ]]
identity_only=1
if [[ -n $owner ]]; then
    [[ $owner =~ ^[0-9]+$ ]]
    identity_only=0
fi

config_dir=/etc/iconpress-community
key_file=$(mktemp "$config_dir/key.XXXXXX")
env_file=$(mktemp "$config_dir/env.XXXXXX")
trap 'rm -f -- "$key_file" "$env_file"' EXIT
if [[ -n $key_b64 ]]; then
    printf '%s' "$key_b64" | base64 --decode > "$key_file"
    openssl pkey -in "$key_file" -noout
    mv -fT -- "$key_file" "$config_dir/github-app.pem"
fi
[[ -s $config_dir/github-app.pem ]]
unset ICONPRESS_GITHUB_KEY_B64 key_b64
cat > "$env_file" <<EOF
ICONPRESS_COMMUNITY_SERVER_ENABLED=1
ICONPRESS_COMMUNITY_IDENTITY_ONLY=$identity_only
ICONPRESS_COMMUNITY_PORTAL=https://$host
ICONPRESS_COMMUNITY_REPO=$repo
ICONPRESS_COMMUNITY_BRANCH=main
ICONPRESS_COMMUNITY_OWNER_ID=$owner
ICONPRESS_COMMUNITY_ITCH_CLIENT_ID=$client
ICONPRESS_COMMUNITY_GITHUB_APP_ID=$app_id
ICONPRESS_COMMUNITY_GITHUB_INSTALLATION_ID=$installation
EOF
mv -fT -- "$env_file" "$config_dir/publisher.env"

systemctl start iconpress-community-sync.service
systemctl enable iconpress-community.service
systemctl restart iconpress-community.service
systemctl enable --now iconpress-community-sync.timer
