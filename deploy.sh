#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
export APP2_HOST="${APP2_HOST:-${1:-}}"
if [[ ! "$APP2_HOST" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]]; then
    echo "Set APP2_HOST to the server's IP address or hostname (without scheme or port)." >&2
    exit 1
fi

if (( EUID != 0 )); then
    exec sudo --preserve-env=APP2_HOST,APP2_DB_PASSWORD,APP2_SEED_DEMO bash "$PROJECT_DIR/deploy.sh"
fi

if [[ "$PROJECT_DIR" =~ [[:space:]] ]]; then
    echo "The project path must not contain whitespace; clone it under /opt/app2." >&2; exit 1
fi
ENV_FILE="$PROJECT_DIR/.env"
SERVICE=/etc/systemd/system/app2.service
SITE=/etc/nginx/sites-available/app2
ENABLED=/etc/nginx/sites-enabled/app2
WEB_ROOT=/var/www/app2
VENV="$PROJECT_DIR/backend/.venv"
MARKER='# Managed by OmniNotary app2 deploy.sh'

[[ -f "$PROJECT_DIR/frontend/dist/index.html" ]] || { echo "Build frontend/dist locally first." >&2; exit 1; }
[[ ! -e "$PROJECT_DIR/frontend/dist/static" && ! -e "$PROJECT_DIR/frontend/dist/media" ]] || {
    echo "The frontend build must not contain reserved static or media directories." >&2; exit 1;
}
for file in "$ENV_FILE" "$SERVICE" "$SITE" "$WEB_ROOT" "$WEB_ROOT/static" "$WEB_ROOT/media"; do
    if [[ -L "$file" ]]; then
        echo "Refusing to use a symlink at $file." >&2; exit 1
    fi
done
for file in "$SERVICE" "$SITE"; do
    if [[ -e "$file" ]] && ! grep -Fxq "$MARKER" "$file"; then
        echo "Refusing to overwrite an unmanaged file: $file" >&2; exit 1
    fi
done
if [[ -L "$ENABLED" ]]; then
    [[ "$(readlink -f "$ENABLED")" == "$SITE" ]] || { echo "Unmanaged app2 Nginx link." >&2; exit 1; }
elif [[ -e "$ENABLED" ]]; then
    echo "Unmanaged app2 Nginx site." >&2; exit 1
fi
if [[ -e "$ENV_FILE" ]] && ! grep -Fxq "$MARKER" "$ENV_FILE"; then
    echo "Refusing to overwrite unmanaged $ENV_FILE." >&2; exit 1
fi
if [[ -d "$WEB_ROOT" && ! -e "$ENV_FILE" ]] && [[ -n "$(ls -A "$WEB_ROOT")" ]]; then
    echo "Refusing to use a nonempty unmanaged $WEB_ROOT." >&2; exit 1
fi
if ss -H -ltn 'sport = :9002' | grep -q .; then
    service_pid="$(systemctl show app2.service -p MainPID --value 2>/dev/null || true)"
    if [[ ! -e "$SERVICE" || ! "$service_pid" =~ ^[1-9][0-9]*$ ]] ||
        ! ss -H -ltnp 'sport = :9002' | grep -Fq "pid=$service_pid,"; then
        echo "Port 9002 is already in use by another process." >&2; exit 1
    fi
fi
if ss -H -ltn 'sport = :8002' | grep -q .; then
    if [[ ! -L "$ENABLED" ]] || ! ss -H -ltnp 'sport = :8002' | grep -q 'nginx'; then
        echo "Port 8002 is already in use by another service." >&2; exit 1
    fi
fi
if ! sudo -u www-data test -r "$PROJECT_DIR/backend/manage.py"; then
    echo "www-data must be able to traverse and read $PROJECT_DIR; clone it under /opt/app2." >&2
    exit 1
fi

packages=(python3-pip python3-venv postgresql nginx git)
missing=()
for package in "${packages[@]}"; do
    if ! dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null | grep -qx installed; then
        missing+=("$package")
    fi
done
if (( ${#missing[@]} )); then
    apt-get update
    DEBIAN_FRONTEND=noninteractive apt-get install -y "${missing[@]}"
fi
apt-get clean

if [[ ! -e /swapfile ]]; then
    available_kb="$(df -Pk / | awk 'NR == 2 {print $4}')"
    (( available_kb >= 1572864 )) || { echo "Need at least 1.5 GiB free to create swap." >&2; exit 1; }
    dd if=/dev/zero of=/swapfile bs=1M count=1024 status=none
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    if ! awk '$1 == "/swapfile" && $3 == "swap" {found=1} END {exit !found}' /etc/fstab; then
        printf '%s\n' '/swapfile none swap sw 0 0' >> /etc/fstab
    fi
fi

systemctl is-active --quiet postgresql || systemctl start postgresql
role_exists="$(sudo -u postgres psql -XAt -d postgres -c "SELECT 1 FROM pg_roles WHERE rolname = 'appuser'")"
db_owner="$(sudo -u postgres psql -XAt -d postgres -c "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = 'db2'")"
if [[ -n "$db_owner" && ! -f "$ENV_FILE" ]]; then
    echo "db2 already exists without an app2 environment; refusing to modify it." >&2; exit 1
fi
if [[ -n "$db_owner" && "$db_owner" != appuser ]]; then
    echo "db2 is not owned by appuser; refusing to modify it." >&2; exit 1
fi

if [[ -f "$ENV_FILE" ]]; then
    export APP2_DB_PASSWORD
    APP2_DB_PASSWORD="$(python3 -c 'import json,sys; print(json.loads(next(line.split("=", 1)[1] for line in open(sys.argv[1]) if line.startswith("DB_PASSWORD="))))' "$ENV_FILE")"
    secret="$(python3 -c 'import json,sys; print(json.loads(next(line.split("=", 1)[1] for line in open(sys.argv[1]) if line.startswith("DJANGO_SECRET_KEY="))))' "$ENV_FILE")"
else
    secret="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    if [[ -z "$role_exists" ]]; then
        export APP2_DB_PASSWORD
        APP2_DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    elif [[ -z "${APP2_DB_PASSWORD:-}" ]]; then
        [[ -t 0 ]] || { echo "Set APP2_DB_PASSWORD for the existing appuser." >&2; exit 1; }
        read -r -s -p "Password for existing PostgreSQL appuser: " APP2_DB_PASSWORD
        echo
        export APP2_DB_PASSWORD
    fi
fi
[[ -n "${APP2_DB_PASSWORD:-}" && "$APP2_DB_PASSWORD" != *$'\n'* && "$APP2_DB_PASSWORD" != *$'\r'* ]] || {
    echo "appuser password must be nonempty and contain no newlines." >&2; exit 1;
}
python3 -c 'import os,sys; sys.exit(any(ord(c) < 32 or ord(c) == 127 for c in os.environ["APP2_DB_PASSWORD"]))' || {
    echo "appuser password must not contain control characters." >&2; exit 1;
}
if [[ -z "$role_exists" ]]; then
    sudo --preserve-env=APP2_DB_PASSWORD -u postgres psql -X -v ON_ERROR_STOP=1 -d postgres <<'SQL'
\getenv app2_password APP2_DB_PASSWORD
SELECT format('CREATE ROLE appuser LOGIN PASSWORD %L', :'app2_password') \gexec
SQL
else
    PGPASSWORD="$APP2_DB_PASSWORD" psql -X -h 127.0.0.1 -U appuser -d postgres -v ON_ERROR_STOP=1 -c 'SELECT 1' >/dev/null || {
        echo "Cannot authenticate as the existing appuser; its password was not changed." >&2; exit 1;
    }
fi

export APP2_SECRET="$secret" APP2_ENV_FILE="$ENV_FILE" APP2_WEB_ROOT="$WEB_ROOT"
python3 <<'PY'
import json
import os

values = {
    "DJANGO_SECRET_KEY": os.environ["APP2_SECRET"],
    "DJANGO_DEBUG": "false",
    "DJANGO_SECURE_COOKIES": "false",
    "DJANGO_ALLOWED_HOSTS": os.environ["APP2_HOST"] + ",localhost,127.0.0.1",
    "CSRF_TRUSTED_ORIGINS": "http://" + os.environ["APP2_HOST"] + ":8002",
    "CORS_ALLOWED_ORIGINS": "",
    "USE_SQLITE": "false",
    "DB_NAME": "db2",
    "DB_USER": "appuser",
    "DB_PASSWORD": os.environ["APP2_DB_PASSWORD"],
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "5432",
    "STATIC_ROOT": os.environ["APP2_WEB_ROOT"] + "/static",
    "MEDIA_ROOT": os.environ["APP2_WEB_ROOT"] + "/media",
}
fd = os.open(os.environ["APP2_ENV_FILE"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.fchmod(fd, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as file:
    file.write("# Managed by OmniNotary app2 deploy.sh\n")
    for key, value in values.items():
        file.write(f"{key}={json.dumps(value, ensure_ascii=False)}\n")
PY
unset APP2_SECRET
if [[ -z "$db_owner" ]]; then
    sudo -u postgres createdb -O appuser db2
fi
PGPASSWORD="$APP2_DB_PASSWORD" psql -X -h 127.0.0.1 -U appuser -d db2 -v ON_ERROR_STOP=1 -c 'SELECT 1' >/dev/null
unset APP2_DB_PASSWORD

install -d -m 755 "$WEB_ROOT" "$WEB_ROOT/static" "$WEB_ROOT/media"
chown www-data:www-data "$WEB_ROOT/static" "$WEB_ROOT/media"
chmod 750 "$WEB_ROOT/media"
cp -a "$PROJECT_DIR/frontend/dist/." "$WEB_ROOT/"
python3 -m venv "$VENV"
"$VENV/bin/pip" install --no-cache-dir -r "$PROJECT_DIR/backend/requirements.txt"
cd "$PROJECT_DIR/backend"
env -i HOME=/root PATH=/usr/bin:/bin "$VENV/bin/python" manage.py migrate --noinput
env -i HOME=/root PATH=/usr/bin:/bin "$VENV/bin/python" manage.py collectstatic --noinput
if [[ "${APP2_SEED_DEMO:-0}" == 1 ]]; then
    echo "WARNING: Demo seed creates accounts with a publicly known password." >&2
    env -i HOME=/root PATH=/usr/bin:/bin "$VENV/bin/python" manage.py seed_data
fi
chown -R www-data:www-data "$WEB_ROOT/static" "$WEB_ROOT/media"

cat > "$SERVICE" <<EOF
$MARKER
[Unit]
Description=OmniNotary app2 Gunicorn
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=$PROJECT_DIR/backend
EnvironmentFile=$ENV_FILE
ExecStart=$VENV/bin/gunicorn --workers 1 --bind 127.0.0.1:9002 config.wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable app2.service
systemctl restart app2.service
systemctl is-active --quiet app2.service
python3 <<'PY'
import time
import urllib.request

for attempt in range(20):
    try:
        with urllib.request.urlopen("http://127.0.0.1:9002/api/v1/meta/", timeout=2) as response:
            if response.status == 200:
                break
    except OSError:
        if attempt == 19:
            raise
        time.sleep(1)
else:
    raise SystemExit("app2 did not become ready")
PY

site_backup=""
if [[ -f "$SITE" ]]; then
    site_backup="$(mktemp /etc/nginx/sites-available/.app2-backup.XXXXXX)"
    cp -p "$SITE" "$site_backup"
fi
cat > "$SITE" <<'EOF'
# Managed by OmniNotary app2 deploy.sh
server {
    listen 8002;
    server_name _;
    root /var/www/app2;
    index index.html;
    client_max_body_size 20M;

    location ~ ^/(api|admin|static|media)/ {
        proxy_pass http://127.0.0.1:9002;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location / {
        try_files $uri $uri/ /index.html;
    }
}
EOF
new_link=0
if [[ ! -L "$ENABLED" ]]; then
    ln -s "$SITE" "$ENABLED"
    new_link=1
fi
if ! nginx -t; then
    if (( new_link )); then rm "$ENABLED"; fi
    if [[ -n "$site_backup" ]]; then
        mv "$site_backup" "$SITE"
    else
        rm "$SITE"
    fi
    echo "Nginx configuration failed validation; Nginx was not reloaded." >&2
    exit 1
fi
if [[ -n "$site_backup" ]]; then rm "$site_backup"; fi
if systemctl is-active --quiet nginx; then
    systemctl reload nginx
else
    systemctl start nginx
fi
python3 <<'PY'
import os
import urllib.request

for path in ("/", "/api/v1/meta/", "/static/admin/css/base.css"):
    request = urllib.request.Request(
        "http://127.0.0.1:8002" + path,
        headers={"Host": os.environ["APP2_HOST"] + ":8002"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        if response.status != 200:
            raise SystemExit(f"app2 health check failed for {path}")
PY
echo "app2 is available at http://$APP2_HOST:8002/ (HTTP, assessment use only)."
