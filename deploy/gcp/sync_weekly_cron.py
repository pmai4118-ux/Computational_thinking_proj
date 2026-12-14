#!/usr/bin/env python3
"""Safely install/update the GCP VM weekly question-bank user crontab from stdin JSON.

Runs without sudo: writes the GitHub PAT into ~/.config/interviewus/weekly-cron.env (0600)
and upserts a managed block in the current user's crontab via `crontab -`.
Never logs or prints the token.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+\.ya?ml$")
_REF_PATTERN = re.compile(r"^[A-Za-z0-9_./-]+$")
_CRON_FIELD_PATTERN = re.compile(r"^[0-9*/,-]+$")

_BLOCK_BEGIN = "# BEGIN interviewus-weekly-questions"
_BLOCK_END = "# END interviewus-weekly-questions"


def validate_cron_schedule(schedule: str) -> str:
    cleaned = " ".join(schedule.strip().split())
    parts = cleaned.split(" ")
    if len(parts) != 5 or not all(_CRON_FIELD_PATTERN.fullmatch(part) for part in parts):
        raise ValueError(f"Invalid 5-field POSIX cron schedule: {schedule!r}")
    return cleaned


def upsert_crontab_text(existing_text: str, *, cron_schedule: str, trigger_script: Path) -> str:
    lines = existing_text.splitlines()
    kept: list[str] = []
    inside_block = False
    for line in lines:
        stripped = line.strip()
        if stripped == _BLOCK_BEGIN:
            inside_block = True
            continue
        if stripped == _BLOCK_END:
            inside_block = False
            continue
        if inside_block:
            continue
        if "trigger_weekly_questions.sh" in line:
            continue
        kept.append(line)

    while kept and not kept[-1].strip():
        kept.pop()

    managed_block = [
        _BLOCK_BEGIN,
        f"{cron_schedule} /bin/bash {trigger_script.as_posix()}",
        _BLOCK_END,
    ]
    if kept:
        kept.append("")
    kept.extend(managed_block)
    return "\n".join(kept) + "\n"


def sync_weekly_cron_files(
    *,
    token: str,
    repo: str,
    workflow: str = "weekly-question-bank-update.yml",
    ref: str = "dev",
    cron_schedule: str = "55 4 * * 1",
    env_file: Path | None = None,
    trigger_script: Path = Path("/opt/interviewus/deploy/gcp/trigger_weekly_questions.sh"),
    install_crontab: bool = True,
    crontab_preview_file: Path | None = None,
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

    resolved_env = env_file or (Path.home() / ".config" / "interviewus" / "weekly-cron.env")
    resolved_env.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(resolved_env.parent, 0o700)
    except OSError:
        pass

    env_payload = (
        f"WEEKLY_CRON_TOKEN='{clean_token.replace(chr(39), '')}'\n"
        f"GITHUB_REPO='{clean_repo}'\n"
        f"WORKFLOW_FILE='{clean_workflow}'\n"
        f"WORKFLOW_REF='{clean_ref}'\n"
    )
    with resolved_env.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(env_payload)
    try:
        os.chmod(resolved_env, 0o600)
    except OSError:
        pass

    if install_crontab:
        read_proc = subprocess.run(
            ["crontab", "-l"],
            capture_output=True,
            text=True,
            check=False,
        )
        existing_crontab = read_proc.stdout if read_proc.returncode == 0 else ""
        updated_crontab = upsert_crontab_text(
            existing_crontab,
            cron_schedule=clean_schedule,
            trigger_script=trigger_script,
        )
        subprocess.run(
            ["crontab", "-"],
            input=updated_crontab,
            text=True,
            check=True,
        )
    elif crontab_preview_file is not None:
        existing_crontab = (
            crontab_preview_file.read_text(encoding="utf-8")
            if crontab_preview_file.exists()
            else ""
        )
        updated_crontab = upsert_crontab_text(
            existing_crontab,
            cron_schedule=clean_schedule,
            trigger_script=trigger_script,
        )
        crontab_preview_file.parent.mkdir(parents=True, exist_ok=True)
        with crontab_preview_file.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(updated_crontab)

    return {
        "repo": clean_repo,
        "workflow": clean_workflow,
        "ref": clean_ref,
        "cron_schedule": clean_schedule,
        "env_file": str(resolved_env),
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
        install_crontab=True,
    )
    print(
        "Synced GCP user crontab:",
        f"schedule={summary['cron_schedule']} UTC",
        f"target={summary['repo']}@{summary['ref']}:{summary['workflow']}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
