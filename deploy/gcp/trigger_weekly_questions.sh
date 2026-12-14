#!/usr/bin/env bash
# Trigger the GitHub Actions Weekly Question Bank Auto-Update workflow via
# workflow_dispatch using the token stored in /etc/interviewus-cron.env (chmod 600).
# Never logs the token value.

set -euo pipefail

ENV_FILE="${CRON_ENV_FILE:-/etc/interviewus-cron.env}"

if [[ ! -r "${ENV_FILE}" ]]; then
    logger -t interviewus-weekly-cron "Missing or unreadable ${ENV_FILE}; skipping trigger."
    exit 1
fi

# shellcheck disable=SC1090
source "${ENV_FILE}"

if [[ -z "${WEEKLY_CRON_TOKEN:-}" || -z "${GITHUB_REPO:-}" || -z "${WORKFLOW_FILE:-}" || -z "${WORKFLOW_REF:-}" ]]; then
    logger -t interviewus-weekly-cron "Incomplete configuration in ${ENV_FILE}; skipping trigger."
    exit 1
fi

API_URL="https://api.github.com/repos/${GITHUB_REPO}/actions/workflows/${WORKFLOW_FILE}/dispatches"
BODY_FILE="$(mktemp)"
trap 'rm -f "${BODY_FILE}"' EXIT

HTTP_CODE="$(
    curl -sS -o "${BODY_FILE}" -w "%{http_code}" \
        -X POST \
        -H "Accept: application/vnd.github+json" \
        -H "Authorization: Bearer ${WEEKLY_CRON_TOKEN}" \
        -H "X-GitHub-Api-Version: 2022-11-28" \
        -H "Content-Type: application/json" \
        --max-time 30 \
        "${API_URL}" \
        -d "{\"ref\":\"${WORKFLOW_REF}\"}"
)"

if [[ "${HTTP_CODE}" == "204" ]]; then
    logger -t interviewus-weekly-cron "Triggered ${WORKFLOW_FILE} on ${GITHUB_REPO}@${WORKFLOW_REF} (HTTP 204)."
    exit 0
fi

ERR_SNIPPET="$(head -c 240 "${BODY_FILE}" | tr '\r\n' ' ')"
logger -t interviewus-weekly-cron "Failed to trigger ${WORKFLOW_FILE} on ${GITHUB_REPO}@${WORKFLOW_REF} (HTTP ${HTTP_CODE}): ${ERR_SNIPPET}"
exit 1
