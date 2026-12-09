#!/usr/bin/env bash
# Idempotent Ubuntu 22.04/24.04 bootstrap script for interviewUS (Option B: GCP VM).
# Installs system packages, uv, Python 3.11, Antigravity CLI (agy), clones/syncs `dev`,
# seeds SQLite, configures systemd + Nginx + daily SQLite .backup cron.

set -euo pipefail

APP_DIR="/opt/interviewus"
DATA_DIR="/var/lib/interviewus"
BACKUP_DIR="/var/backups/interviewus"
DB_PATH="${DATA_DIR}/interview.sqlite3"
ENV_FILE="/etc/interviewus.env"
SERVICE_FILE="/etc/systemd/system/interviewus.service"
NGINX_AVAILABLE="/etc/nginx/sites-available/interviewus"
NGINX_ENABLED="/etc/nginx/sites-enabled/interviewus"
CRON_FILE="/etc/cron.d/interviewus-backup"

REPO_URL="https://github.com/pmai4118-ux/Computational_thinking_proj.git"
BRANCH="dev"
DOMAIN="_"
APP_USER="${SUDO_USER:-}"
FORCE_NGINX=false

usage() {
    cat <<'EOF'
Usage: sudo bash setup_vm.sh [OPTIONS]

Options:
  --domain <domain>       Public domain name (e.g. interviewus.duckdns.org). Default: _ (any host/IP)
  --app-user <user>       Linux user to run the app and own agy login. Default: $SUDO_USER or interviewus
  --repo-url <url>        Git repository URL. Default: https://github.com/pmai4118-ux/Computational_thinking_proj.git
  --branch <branch>       Git branch to deploy. Default: dev
  --force-nginx           Overwrite /etc/nginx/sites-available/interviewus even if managed by Certbot
  -h, --help              Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --domain)
            [[ $# -ge 2 ]] || { echo "Error: --domain requires a value" >&2; exit 1; }
            DOMAIN="$2"
            shift 2
            ;;
        --app-user)
            [[ $# -ge 2 ]] || { echo "Error: --app-user requires a value" >&2; exit 1; }
            APP_USER="$2"
            shift 2
            ;;
        --repo-url)
            [[ $# -ge 2 ]] || { echo "Error: --repo-url requires a value" >&2; exit 1; }
            REPO_URL="$2"
            shift 2
            ;;
        --branch)
            [[ $# -ge 2 ]] || { echo "Error: --branch requires a value" >&2; exit 1; }
            BRANCH="$2"
            shift 2
            ;;
        --force-nginx)
            FORCE_NGINX=true
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if [[ "${EUID}" -ne 0 ]]; then
    echo "Error: Please run this script with sudo or as root." >&2
    exit 1
fi

if [[ -z "${APP_USER}" || "${APP_USER}" == "root" ]]; then
    APP_USER="interviewus"
fi

if ! [[ "${APP_USER}" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
    echo "Error: Invalid --app-user value: ${APP_USER}" >&2
    exit 1
fi

echo "==> [1/9] Installing system packages (Ubuntu 22.04/24.04)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq \
    ca-certificates \
    certbot \
    cron \
    curl \
    git \
    nginx \
    openssl \
    python3-certbot-nginx \
    sqlite3

echo "==> [2/9] Ensuring application user '${APP_USER}' exists..."
if ! id -u "${APP_USER}" >/dev/null 2>&1; then
    useradd --create-home --shell /bin/bash "${APP_USER}"
fi
APP_HOME="$(getent passwd "${APP_USER}" | cut -d: -f6)"
if [[ -z "${APP_HOME}" || ! -d "${APP_HOME}" ]]; then
    echo "Error: Home directory for user '${APP_USER}' not found." >&2
    exit 1
fi

run_as_app() {
    sudo -u "${APP_USER}" -H env "PATH=${APP_HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin" "$@"
}

echo "==> [3/9] Installing uv and Python 3.11 for '${APP_USER}'..."
if [[ ! -x "${APP_HOME}/.local/bin/uv" ]]; then
    run_as_app bash -c 'curl -LsSf https://astral.sh/uv/install.sh | sh'
fi
UV_BIN="${APP_HOME}/.local/bin/uv"
run_as_app "${UV_BIN}" python install 3.11

echo "==> [4/9] Installing Antigravity CLI (agy) for '${APP_USER}'..."
AGY_BIN="${APP_HOME}/.local/bin/agy"
if [[ ! -x "${AGY_BIN}" ]]; then
    if ! run_as_app bash -c 'curl -fsSL https://antigravity.google/cli/install.sh | bash'; then
        echo "Warning: Automatic agy installation failed. Install agy manually as '${APP_USER}' before live AI grading." >&2
    fi
fi

echo "==> [5/9] Cloning or updating repository in ${APP_DIR} (branch: ${BRANCH})..."
mkdir -p "${APP_DIR}"
chown "${APP_USER}:${APP_USER}" "${APP_DIR}"

if [[ ! -d "${APP_DIR}/.git" ]]; then
    run_as_app git clone --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
else
    run_as_app git -C "${APP_DIR}" fetch origin "${BRANCH}"
    run_as_app git -C "${APP_DIR}" checkout "${BRANCH}"
    run_as_app git -C "${APP_DIR}" pull --ff-only origin "${BRANCH}"
fi

echo "==> [6/9] Syncing Python dependencies (uv sync --locked)..."
run_as_app bash -c "cd '${APP_DIR}' && '${UV_BIN}' sync --locked"

echo "==> [7/9] Preparing SQLite storage, environment file, and seed data..."
install -d -o "${APP_USER}" -g "${APP_USER}" -m 750 "${DATA_DIR}" "${BACKUP_DIR}"

if [[ ! -f "${ENV_FILE}" ]]; then
    GENERATED_SECRET="$(openssl rand -hex 32)"
    sed \
        -e "s|__APP_USER__|${APP_USER}|g" \
        -e "s|replace-with-64-char-hex|${GENERATED_SECRET}|g" \
        "${APP_DIR}/deploy/gcp/interviewus.env.example" > "${ENV_FILE}"
    chown "${APP_USER}:${APP_USER}" "${ENV_FILE}"
    chmod 600 "${ENV_FILE}"
    echo "    Created ${ENV_FILE} with a freshly generated AUTH_SECRET_KEY."
else
    echo "    Preserving existing ${ENV_FILE}."
fi

run_as_app bash -c "cd '${APP_DIR}' && '${APP_DIR}/.venv/bin/python' -m source.service.question_bank_service --database '${DB_PATH}'"

echo "==> [8/9] Installing systemd service and Nginx reverse proxy..."
sed "s|__APP_USER__|${APP_USER}|g" \
    "${APP_DIR}/deploy/gcp/interviewus.service" > "${SERVICE_FILE}"
chmod 644 "${SERVICE_FILE}"
systemctl daemon-reload
systemctl enable interviewus
systemctl restart interviewus

if [[ "${FORCE_NGINX}" == "true" ]] || [[ ! -f "${NGINX_AVAILABLE}" ]] || ! grep -q "managed by Certbot" "${NGINX_AVAILABLE}"; then
    sed "s|__DOMAIN__|${DOMAIN}|g" \
        "${APP_DIR}/deploy/gcp/nginx-interviewus.conf" > "${NGINX_AVAILABLE}"
    chmod 644 "${NGINX_AVAILABLE}"
else
    echo "    Preserving Certbot-managed ${NGINX_AVAILABLE} (pass --force-nginx to overwrite)."
fi

ln -sfn "${NGINX_AVAILABLE}" "${NGINX_ENABLED}"
if [[ -L /etc/nginx/sites-enabled/default ]]; then
    rm -f /etc/nginx/sites-enabled/default
fi
nginx -t
systemctl enable nginx
systemctl reload nginx

echo "==> [9/9] Installing daily SQLite backup cron job..."
cat > "${CRON_FILE}" <<EOF
# Daily atomic SQLite backup for interviewUS (retains 14 days)
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
15 3 * * * ${APP_USER} /usr/bin/sqlite3 ${DB_PATH} ".backup '${BACKUP_DIR}/interview-\$(date +\%Y\%m\%d).sqlite3'" && /usr/bin/find ${BACKUP_DIR} -maxdepth 1 -name 'interview-*.sqlite3' -mtime +14 -delete
EOF
chmod 644 "${CRON_FILE}"
systemctl enable --now cron

echo ""
echo "======================================================================"
echo "interviewUS bootstrap complete!"
echo "======================================================================"
echo ""
echo "Next steps:"
echo "  1. Authenticate Antigravity CLI (agy) as '${APP_USER}':"
echo "       sudo -iu ${APP_USER}"
echo "       export PATH=\"\$HOME/.local/bin:\$PATH\""
echo "       agy"
echo "       # Follow the OAuth prompt, then verify:"
echo "       agy models"
echo "       exit"
echo "       sudo systemctl restart interviewus"
echo ""
if [[ "${DOMAIN}" != "_" ]]; then
    echo "  2. Enable HTTPS with Let's Encrypt:"
    echo "       sudo certbot --nginx -d ${DOMAIN}"
else
    echo "  2. When your domain (e.g. DuckDNS) points to this VM, re-run with --domain"
    echo "     or update server_name in ${NGINX_AVAILABLE}, then run:"
    echo "       sudo certbot --nginx -d <your-domain>"
fi
echo ""
echo "  3. Verify the running service:"
echo "       curl -fsS http://127.0.0.1:8000/health"
echo "       sudo systemctl status interviewus --no-pager"
echo "======================================================================"
