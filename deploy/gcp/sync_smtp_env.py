#!/usr/bin/env python3
"""Safely upsert allowed SMTP/OTP settings into /etc/interviewus.env from stdin JSON.

Never logs secret values and updates the target file in-place so existing
ownership and 0600 permissions are preserved even when /etc/ is not writable
by the application user.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys

ALLOWED_KEYS = frozenset(
    {
        "AUTH_REQUIRE_EMAIL_OTP",
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USERNAME",
        "SMTP_PASSWORD",
        "SMTP_FROM_EMAIL",
        "SMTP_USE_TLS",
        "EMAIL_OTP_TTL_MINUTES",
        "EMAIL_OTP_RESEND_COOLDOWN_SECONDS",
    }
)


def sync_env_file(env_path: Path, updates: dict[str, str]) -> list[str]:
    clean_updates: dict[str, str] = {}
    for key, value in updates.items():
        if key not in ALLOWED_KEYS:
            raise ValueError(f"Unsupported key for SMTP sync: {key}")
        text = str(value).replace("\r", "").replace("\n", "").strip()
        if text:
            clean_updates[key] = text

    if not clean_updates:
        return []

    existing_lines: list[str] = []
    if env_path.exists():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    managed = set(clean_updates.keys())
    kept_lines: list[str] = []
    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            existing_key = stripped.split("=", 1)[0].strip()
            if existing_key in managed:
                continue
        kept_lines.append(line)

    for key in sorted(clean_updates.keys()):
        kept_lines.append(f"{key}={clean_updates[key]}")

    payload = "\n".join(kept_lines) + "\n"
    if env_path.exists():
        with env_path.open("r+", encoding="utf-8", newline="\n") as handle:
            handle.seek(0)
            handle.write(payload)
            handle.truncate()
    else:
        env_path.parent.mkdir(parents=True, exist_ok=True)
        with env_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        try:
            os.chmod(env_path, 0o600)
        except OSError:
            pass

    return sorted(clean_updates.keys())


def main() -> int:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/etc/interviewus.env")
    raw = json.load(sys.stdin)
    if not isinstance(raw, dict):
        raise ValueError("Expected JSON object on stdin.")
    updated_keys = sync_env_file(target, raw)
    print("Synced SMTP config keys:", ", ".join(updated_keys) if updated_keys else "(none)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
