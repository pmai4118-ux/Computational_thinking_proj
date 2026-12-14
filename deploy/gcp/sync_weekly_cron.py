#!/usr/bin/env python3
"""Safely install/update the GCP VM weekly question-bank cron job from stdin JSON.

Writes the GitHub PAT into /etc/interviewus-cron.env (0600, owned by app user)
and writes /etc/cron.d/interviewus-weekly-questions (0644, owned by root).
Never logs or prints the token.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys

try:
    import pwd
except ImportError:  # pragma: no cover - Windows unit test environment
    pwd = None  # type: ignore[assignment]

_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+\.ya?ml$")
_REF_PATTERN = re.compile(r"^[A-Za-z0-9_./-]+$")
_USER_PATTERN = re.compile(r"^[a-z_][a-z0-9_-]*$")
_CRON_FIELD_PATTERN = re.compile(r"^[0-9*/,-]+$")


def validate_cron_schedule(schedule: str) -> str:
    cleaned = " ".join(schedule.strip().split())
    parts = cleaned.split(" ")
    if len(parts) != 5 or not all(_CRON_FIELD_PATTERN.fullmatch(part) for part in parts):
        raise ValueError(f"Invalid 5-field POSIX cron schedule: {schedule!r}")
    return cleaned


def _detect_app_user(app_dir: Path) -> str:
    if pwd is not None and app_dir.exists():
        try:
            owner = pwd.getpwuid(app_dir.stat().st_uid).pw_name
            if _USER_PATTERN.fullmatch(owner):
                return owner
        except KeyError:
            pass
    return "root"


def sync_weekly_cron_files(
    *,
    token: str,
    repo: str,
    workflow: str = "weekly-question-bank-update.yml",
    ref: str = "dev",
    cron_schedule: str = "55 4 * * 1",
    app_user: str | None = None,
    env_file: Path = Path("/etc/interviewus-cron.env"),
    cron_file: Path = Path("/etc/cron.d/interviewus-weekly-questions"),
    trigger_script: Path = Path("/opt/interviewus/deploy/gcp/trigger_weekly_questions.sh"),
    app_dir: Path = Path("/opt/interviewus"),
) -> dict[str, str]:
    clean_token = token.replace("\r", "").replace("\n", "").strip()
    if not clean_token:
        raise ValueError("WEEKLY_CRON_TOKEN must be non-empty.")
    clean_repo = repo.strip()
    if not _REPO_PATTERN.fullmatch(clean_repo):
        raise ValueError(f"Invalid GitHub repository slug: {repo!r}")
    clean_workflow = workflow.strip()
    if not _WORKFLOW_PATTERN.fullmatch(clean_workflow):
        raise ValueError(f"Invalid workflow filename: {workflow!r}")
    clean_ref = ref.strip()
    if not _REF_PATTERN.fullmatch(clean_ref):
        raise ValueError(f"Invalid Git ref: {ref!r}")
    clean_schedule = validate_cron_schedule(cron_schedule)

    resolved_user = (app_user or "").strip() or _detect_app_user(app_dir)
    if not _USER_PATTERN.fullmatch(resolved_user):
        raise ValueError(f"Invalid Linux cron user: {resolved_user!r}")

    env_payload = (
        f"WEEKLY_CRON_TOKEN='{clean_token.replace(chr(39), '')}'\n"
        f"GITHUB_REPO='{clean_repo}'\n"
        f"WORKFLOW_FILE='{clean_workflow}'\n"
        f"WORKFLOW_REF='{clean_ref}'\n"
    )
    env_file.parent.mkdir(parents=True, exist_ok=True)
    with env_file.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(env_payload)
    try:
        os.chmod(env_file, 0o600)
    except OSError:
        pass
    if pwd is not None and resolved_user != "root":
        try:
            pw = pwd.getpwnam(resolved_user)
            os.chown(env_file, pw.pw_uid, pw.pw_gid)
        except (KeyError, PermissionError, OSError):
            pass

    cron_payload = (
        "# Weekly Question Bank Auto-Update trigger (UTC schedule on GCP VM -> GitHub workflow_dispatch)\n"
        "SHELL=/bin/bash\n"
        "PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin\n"
        f"{clean_schedule} {resolved_user} /bin/bash {trigger_script.as_posix()}\n"
    )
    cron_file.parent.mkdir(parents=True, exist_ok=True)
    with cron_file.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(cron_payload)
    try:
        os.chmod(cron_file, 0o644)
    except OSError:
        pass
    if hasattr(os, "chown"):
        try:
            os.chown(cron_file, 0, 0)
        except (PermissionError, OSError):
            pass

    return {
        "repo": clean_repo,
        "workflow": clean_workflow,
        "ref": clean_ref,
        "cron_schedule": clean_schedule,
        "app_user": resolved_user,
    }


def main() -> int:
    raw = json.load(sys.stdin)
    if not isinstance(raw, dict):
        raise ValueError("Expected JSON object on stdin.")
    summary = sync_weekly_cron_files(
        token=str(raw.get("token") or ""),
        repo=str(raw.get("repo") or ""),
        workflow=str(raw.get("workflow") or "weekly-question-bank-update.yml"),
        ref=str(raw.get("ref") or "dev"),
        cron_schedule=str(raw.get("cron_schedule") or "55 4 * * 1"),
        app_user=str(raw.get("app_user") or "") or None,
    )
    print(
        "Synced GCP weekly cron:",
        f"schedule={summary['cron_schedule']} UTC",
        f"user={summary['app_user']}",
        f"target={summary['repo']}@{summary['ref']}:{summary['workflow']}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
