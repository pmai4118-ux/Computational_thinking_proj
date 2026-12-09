#!/usr/bin/env bash
# Update interviewUS on GCP VM: pull origin/dev, sync locked dependencies,
# restart systemd service, and verify http://127.0.0.1:8000/health.

set -euo pipefail

APP_DIR="${APP_DIR:-/opt/interviewus}"
BRANCH="${BRANCH:-dev}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/health}"
MAX_WAIT_SECONDS="${MAX_WAIT_SECONDS:-30}"

if [[ ! -d "${APP_DIR}/.git" ]]; then
    echo "Error: Git checkout not found at ${APP_DIR}. Run setup_vm.sh first." >&2
    exit 1
fi

APP_USER="${APP_USER:-$(stat -c '%U' "${APP_DIR}")}"
APP_HOME="$(getent passwd "${APP_USER}" | cut -d: -f6)"
UV_BIN="${APP_HOME}/.local/bin/uv"

if [[ ! -x "${UV_BIN}" ]]; then
    echo "Error: uv not found at ${UV_BIN}." >&2
    exit 1
fi

run_as_app() {
    if [[ "$(id -un)" == "${APP_USER}" ]]; then
        env "PATH=${APP_HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin" "$@"
    else
        sudo -u "${APP_USER}" -H env "PATH=${APP_HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin" "$@"
    fi
}

run_root() {
    if [[ "${EUID}" -eq 0 ]]; then
        "$@"
    else
        sudo "$@"
    fi
}

echo "==> Pulling latest origin/${BRANCH} in ${APP_DIR}..."
run_as_app git -C "${APP_DIR}" fetch origin "${BRANCH}"
run_as_app git -C "${APP_DIR}" checkout "${BRANCH}"
run_as_app git -C "${APP_DIR}" pull --ff-only origin "${BRANCH}"

echo "==> Syncing locked dependencies (uv sync --locked)..."
run_as_app bash -c "cd '${APP_DIR}' && '${UV_BIN}' sync --locked"

echo "==> Restarting interviewus.service..."
run_root systemctl restart interviewus

echo "==> Checking ${HEALTH_URL}..."
elapsed=0
while (( elapsed < MAX_WAIT_SECONDS )); do
    if response="$(curl -fsS "${HEALTH_URL}" 2>/dev/null)"; then
        echo "Health check OK: ${response}"
        exit 0
    fi
    sleep 2
    elapsed=$(( elapsed + 2 ))
done

echo "Error: Health check failed after ${MAX_WAIT_SECONDS}s (${HEALTH_URL})." >&2
run_root journalctl -u interviewus -n 30 --no-pager >&2 || true
exit 1
