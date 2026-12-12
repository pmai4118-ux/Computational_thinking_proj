"""Verified open-source GitHub provenance fetcher for automated question ingestion.

Fetches exact file content, pinned 40-character commit SHA, and SPDX license metadata
from vetted repositories declared in ``data/seed/source_whitelist.json`` (or an
explicitly passed GitHub blob URL whose repository license is in the allowed list).
AI models never fabricate URLs, revisions, or license statuses.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
import json
import logging
import os
from pathlib import Path
import re
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from source.Model.question_pack import FetchedSourceMaterial, WhitelistCandidate
from source.service.question_bank_service import DEFAULT_SEED_DIR, QUESTION_FILES

logger = logging.getLogger(__name__)

DEFAULT_WHITELIST_FILE = DEFAULT_SEED_DIR / "source_whitelist.json"
DEFAULT_ALLOWED_SPDX = frozenset(
    {
        "MIT",
        "Apache-2.0",
        "PSF-2.0",
        "PostgreSQL",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "CC-BY-4.0",
        "CC-BY-SA-4.0",
        "ISC",
    }
)
_SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
_GITHUB_BLOB_RE = re.compile(
    r"^https://github\.com/(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)/blob/"
    r"(?P<ref>[^/]+)/(?P<path>.+)$"
)
_MAX_EXCERPT_CHARS = 2600
_MAX_CODE_CHARS = 1800


class SourceFetchError(RuntimeError):
    """Raised when a candidate source cannot be fetched or fails license/provenance checks."""


def load_whitelist(
    whitelist_path: Path = DEFAULT_WHITELIST_FILE,
) -> tuple[frozenset[str], tuple[WhitelistCandidate, ...]]:
    """Load allowed SPDX identifiers and vetted repository candidates."""
    payload = json.loads(whitelist_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SourceFetchError("source_whitelist.json must be a JSON object.")
    raw_licenses = payload.get("allowed_spdx_licenses", list(DEFAULT_ALLOWED_SPDX))
    allowed_spdx = frozenset(str(x).strip() for x in raw_licenses if str(x).strip())
    raw_candidates = payload.get("candidates", [])
    if not isinstance(raw_candidates, list):
        raise SourceFetchError("source_whitelist.json 'candidates' must be a list.")

    candidates: list[WhitelistCandidate] = []
    for item in raw_candidates:
        if not isinstance(item, dict):
            continue
        spdx = str(item["spdx_id"]).strip()
        if spdx not in allowed_spdx:
            raise SourceFetchError(
                f"Whitelist candidate '{item.get('candidate_id')}' uses disallowed SPDX '{spdx}'."
            )
        candidates.append(
            WhitelistCandidate(
                candidate_id=str(item["candidate_id"]).strip(),
                owner=str(item["owner"]).strip(),
                repo=str(item["repo"]).strip(),
                branch=str(item.get("branch", "main")).strip(),
                file_path=str(item["file_path"]).strip().lstrip("/"),
                category=str(item["category"]).strip(),
                difficulty=str(item.get("difficulty", "applied")).strip(),
                topic_focus=str(item["topic_focus"]).strip(),
                spdx_id=spdx,
                license_file=str(item.get("license_file", "LICENSE")).strip().lstrip("/"),
                authors=tuple(str(a).strip() for a in item.get("authors", []) if str(a).strip()),
                required_notice_template=str(item["required_notice_template"]).strip(),
                jd_topic_ids=tuple(
                    str(t).strip() for t in item.get("jd_topic_ids", []) if str(t).strip()
                ),
                python_runtime_specific=bool(item.get("python_runtime_specific", False)),
                section_hint=(
                    str(item["section_hint"]).strip()
                    if isinstance(item.get("section_hint"), str) and item["section_hint"].strip()
                    else None
                ),
            )
        )
    return allowed_spdx, tuple(candidates)


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return cleaned[:48] or "topic"


def _extract_focused_excerpt(
    full_text: str,
    *,
    section_hint: str | None,
    file_path: str,
) -> tuple[str, str | None]:
    """Extract a concise, grounded excerpt (plus optional code snippet) from a source file."""
    text = full_text.replace("\r\n", "\n").strip()
    if not text:
        raise SourceFetchError(f"Fetched source file '{file_path}' is empty.")

    is_code_file = file_path.lower().endswith((".py", ".java", ".sql", ".go", ".ts", ".js"))
    if is_code_file:
        code_snippet = text[:_MAX_CODE_CHARS].strip()
        # Derive readable summary from leading module/function docstrings or comments.
        doc_lines: list[str] = []
        for line in text.splitlines()[:45]:
            stripped = line.strip()
            if stripped:
                doc_lines.append(stripped)
            if sum(len(x) for x in doc_lines) > 650:
                break
        summary_text = "\n".join(doc_lines)[:_MAX_EXCERPT_CHARS].strip() or code_snippet[:600]
        return summary_text, code_snippet

    start_idx = 0
    if section_hint:
        pos = text.lower().find(section_hint.lower())
        if pos >= 0:
            start_idx = max(0, pos - 200)

    excerpt = text[start_idx : start_idx + _MAX_EXCERPT_CHARS].strip()
    if not excerpt:
        excerpt = text[:_MAX_EXCERPT_CHARS].strip()

    # Try extracting a fenced code block if present inside the excerpt.
    code_match = re.search(r"```[a-zA-Z0-9_+-]*\n(.*?)```", excerpt, flags=re.DOTALL)
    code_snippet = code_match.group(1).strip()[:_MAX_CODE_CHARS] if code_match else None
    return excerpt, code_snippet


def _default_http_get_json(url: str, headers: dict[str, str], timeout: float) -> Any:
    req = Request(url, headers=headers, method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        raise SourceFetchError(f"GitHub API HTTP {exc.code} for {url}: {body}") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise SourceFetchError(f"Failed fetching {url}: {exc}") from exc


def _default_http_get_text(url: str, headers: dict[str, str], timeout: float) -> str:
    req = Request(url, headers=headers, method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise SourceFetchError(f"HTTP {exc.code} fetching raw content {url}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise SourceFetchError(f"Failed fetching raw content {url}: {exc}") from exc


class GitHubSourceFetcher:
    """Fetches and verifies open-source files with pinned 40-char GitHub commit SHAs."""

    def __init__(
        self,
        *,
        whitelist_path: Path = DEFAULT_WHITELIST_FILE,
        seed_dir: Path = DEFAULT_SEED_DIR,
        staging_dir: Path | None = None,
        github_token: str | None = None,
        timeout_seconds: float = 20.0,
        http_get_json: Callable[[str, dict[str, str], float], Any] | None = None,
        http_get_text: Callable[[str, dict[str, str], float], str] | None = None,
    ) -> None:
        self._whitelist_path = whitelist_path
        self._seed_dir = seed_dir
        self._staging_dir = staging_dir
        self._github_token = (
            github_token
            if github_token is not None
            else (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip() or None
        )
        self._timeout = timeout_seconds
        self._get_json = http_get_json or _default_http_get_json
        self._get_text = http_get_text or _default_http_get_text

    def _headers(self, *, accept: str = "application/vnd.github+json") -> dict[str, str]:
        headers = {
            "Accept": accept,
            "User-Agent": "interviewUS-question-ingestion/1.0",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._github_token:
            headers["Authorization"] = f"Bearer {self._github_token}"
        return headers

    def collect_used_identifiers(self) -> tuple[set[str], set[str]]:
        """Collect already-used `source_id`s and `candidate_id`s across seed & staging."""
        used_source_ids: set[str] = set()
        used_candidate_ids: set[str] = set()

        registry_file = self._seed_dir / "source_registry.json"
        if registry_file.is_file():
            try:
                for rec in json.loads(registry_file.read_text(encoding="utf-8")):
                    if isinstance(rec, dict) and isinstance(rec.get("id"), str):
                        used_source_ids.add(rec["id"].strip())
            except (OSError, ValueError):
                pass

        for filename in QUESTION_FILES.values():
            q_file = self._seed_dir / "questions" / filename
            if not q_file.is_file():
                continue
            try:
                for rec in json.loads(q_file.read_text(encoding="utf-8")):
                    if isinstance(rec, dict) and isinstance(rec.get("source_id"), str):
                        used_source_ids.add(rec["source_id"].strip())
            except (OSError, ValueError):
                pass

        if self._staging_dir and self._staging_dir.is_dir():
            for subdir in (self._staging_dir, self._staging_dir / "approved"):
                if not subdir.is_dir():
                    continue
                for pack_file in subdir.glob("*.json"):
                    try:
                        payload = json.loads(pack_file.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    if isinstance(payload, dict):
                        cid = payload.get("candidate_id")
                        if isinstance(cid, str) and cid.strip():
                            used_candidate_ids.add(cid.strip())
                        src = payload.get("source_record")
                        if isinstance(src, dict) and isinstance(src.get("id"), str):
                            used_source_ids.add(src["id"].strip())

        return used_source_ids, used_candidate_ids

    def select_candidates(
        self,
        *,
        count: int = 3,
        category: str = "all",
    ) -> list[WhitelistCandidate]:
        """Select unused whitelist candidates balanced across the 4 interview categories."""
        _allowed, all_candidates = load_whitelist(self._whitelist_path)
        used_sources, used_candidates = self.collect_used_identifiers()

        pool = [
            cand
            for cand in all_candidates
            if cand.candidate_id not in used_candidates
            and f"source.auto.{_slugify(cand.candidate_id)}" not in used_sources
            and (category == "all" or cand.category == category)
        ]
        if not pool:
            return []

        if category != "all":
            return pool[:count]

        # Round-robin across the 4 categories so every weekly batch stays balanced.
        category_order = list(QUESTION_FILES.keys())
        buckets: dict[str, list[WhitelistCandidate]] = {cat: [] for cat in category_order}
        for cand in pool:
            buckets.setdefault(cand.category, []).append(cand)

        selected: list[WhitelistCandidate] = []
        while len(selected) < count:
            added_in_round = False
            for cat in category_order:
                if buckets.get(cat) and len(selected) < count:
                    selected.append(buckets[cat].pop(0))
                    added_in_round = True
            if not added_in_round:
                break
        return selected

    def _resolve_latest_commit_sha(self, owner: str, repo: str, file_path: str, branch: str) -> str:
        encoded_path = quote(file_path, safe="/")
        api_url = (
            f"https://api.github.com/repos/{owner}/{repo}/commits"
            f"?path={encoded_path}&sha={quote(branch, safe='')}&per_page=1"
        )
        data = self._get_json(api_url, self._headers(), self._timeout)
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            raise SourceFetchError(
                f"No commits found on GitHub for {owner}/{repo}:{file_path} (branch {branch})."
            )
        sha = str(data[0].get("sha", "")).strip()
        if not _SHA40_RE.fullmatch(sha):
            raise SourceFetchError(f"Invalid commit SHA '{sha}' for {owner}/{repo}:{file_path}.")
        return sha

    def _fetch_file_at_revision(self, owner: str, repo: str, file_path: str, revision: str) -> str:
        raw_url = (
            f"https://raw.githubusercontent.com/{owner}/{repo}/{revision}/"
            f"{quote(file_path, safe='/')}"
        )
        try:
            return self._get_text(raw_url, {"User-Agent": "interviewUS-question-ingestion/1.0"}, self._timeout)
        except SourceFetchError:
            # Fallback to GitHub Contents API (base64 decoded) if raw host fails.
            api_url = (
                f"https://api.github.com/repos/{owner}/{repo}/contents/"
                f"{quote(file_path, safe='/')}?ref={revision}"
            )
            payload = self._get_json(api_url, self._headers(), self._timeout)
            if not isinstance(payload, dict) or "content" not in payload:
                raise SourceFetchError(f"Unable to download {owner}/{repo}:{file_path}@{revision}")
            raw_b64 = str(payload["content"]).replace("\n", "")
            return base64.b64decode(raw_b64).decode("utf-8", errors="replace")

    def fetch_candidate(self, candidate: WhitelistCandidate) -> FetchedSourceMaterial:
        """Pin a whitelist candidate to its latest real GitHub commit SHA and fetch its text."""
        allowed_spdx, _ = load_whitelist(self._whitelist_path)
        if candidate.spdx_id not in allowed_spdx:
            raise SourceFetchError(
                f"Candidate '{candidate.candidate_id}' license '{candidate.spdx_id}' is not allowed."
            )

        revision = self._resolve_latest_commit_sha(
            candidate.owner, candidate.repo, candidate.file_path, candidate.branch
        )
        full_text = self._fetch_file_at_revision(
            candidate.owner, candidate.repo, candidate.file_path, revision
        )
        raw_excerpt, code_excerpt = _extract_focused_excerpt(
            full_text, section_hint=candidate.section_hint, file_path=candidate.file_path
        )

        blob_url = (
            f"https://github.com/{candidate.owner}/{candidate.repo}/blob/"
            f"{revision}/{candidate.file_path}"
        )
        license_url = (
            f"https://github.com/{candidate.owner}/{candidate.repo}/blob/"
            f"{revision}/{candidate.license_file}"
        )
        source_id = f"source.auto.{_slugify(candidate.candidate_id)}"
        collected_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        title = f"{candidate.owner}/{candidate.repo} — {candidate.topic_focus}"

        return FetchedSourceMaterial(
            candidate_id=candidate.candidate_id,
            source_id=source_id,
            owner=candidate.owner,
            repo=candidate.repo,
            file_path=candidate.file_path,
            revision=revision,
            url=blob_url,
            license_spdx_id=candidate.spdx_id,
            license_url=license_url,
            authors=candidate.authors or (f"{candidate.owner}/{candidate.repo} Contributors",),
            required_notice=candidate.required_notice_template,
            collected_at=collected_at,
            title=title,
            raw_excerpt=raw_excerpt,
            code_excerpt=code_excerpt,
            category=candidate.category,
            difficulty=candidate.difficulty,
            topic_focus=candidate.topic_focus,
            jd_topic_ids=candidate.jd_topic_ids,
            python_runtime_specific=candidate.python_runtime_specific,
        )

    def fetch_from_github_url(
        self,
        github_blob_url: str,
        *,
        category: str,
        difficulty: str = "applied",
        topic_focus: str | None = None,
    ) -> FetchedSourceMaterial:
        """Fetch and license-verify an explicit GitHub blob URL (``https://github.com/.../blob/...``)."""
        if category not in QUESTION_FILES:
            raise SourceFetchError(
                f"Category must be one of {tuple(QUESTION_FILES.keys())}, got '{category}'."
            )
        parsed = urlparse(github_blob_url.strip())
        if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
            raise SourceFetchError("Only https://github.com/<owner>/<repo>/blob/<ref>/<path> URLs are supported.")

        match = _GITHUB_BLOB_RE.fullmatch(github_blob_url.strip())
        if not match:
            raise SourceFetchError("Invalid GitHub blob URL format.")
        owner = match.group("owner")
        repo = match.group("repo")
        ref = match.group("ref")
        file_path = match.group("path").lstrip("/")

        allowed_spdx, _ = load_whitelist(self._whitelist_path)
        lic_payload = self._get_json(
            f"https://api.github.com/repos/{owner}/{repo}/license",
            self._headers(),
            self._timeout,
        )
        if not isinstance(lic_payload, dict):
            raise SourceFetchError(f"Could not verify repository license for {owner}/{repo}.")
        lic_obj = lic_payload.get("license") or {}
        spdx_id = str(lic_obj.get("spdx_id", "")).strip()
        if spdx_id not in allowed_spdx:
            raise SourceFetchError(
                f"Repository {owner}/{repo} license '{spdx_id}' is not in allowed SPDX list: {sorted(allowed_spdx)}."
            )
        lic_path = str(lic_payload.get("path") or "LICENSE").lstrip("/")

        if _SHA40_RE.fullmatch(ref):
            revision = ref
        else:
            revision = self._resolve_latest_commit_sha(owner, repo, file_path, ref)

        full_text = self._fetch_file_at_revision(owner, repo, file_path, revision)
        raw_excerpt, code_excerpt = _extract_focused_excerpt(
            full_text, section_hint=None, file_path=file_path
        )
        slug_part = _slugify(f"{owner}_{repo}_{Path(file_path).stem}")
        candidate_id = f"custom.{slug_part}"
        source_id = f"source.auto.{slug_part}"
        collected_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        focus = (topic_focus or f"Backend interview concept from {file_path}").strip()

        return FetchedSourceMaterial(
            candidate_id=candidate_id,
            source_id=source_id,
            owner=owner,
            repo=repo,
            file_path=file_path,
            revision=revision,
            url=f"https://github.com/{owner}/{repo}/blob/{revision}/{file_path}",
            license_spdx_id=spdx_id,
            license_url=f"https://github.com/{owner}/{repo}/blob/{revision}/{lic_path}",
            authors=(f"{owner}/{repo} Contributors",),
            required_notice=(
                f"Source material from {owner}/{repo} ({file_path} @ {revision[:12]}), "
                f"licensed under {spdx_id}."
            ),
            collected_at=collected_at,
            title=f"{owner}/{repo} — {focus}",
            raw_excerpt=raw_excerpt,
            code_excerpt=code_excerpt,
            category=category,
            difficulty=difficulty,
            topic_focus=focus,
        )


__all__ = [
    "DEFAULT_ALLOWED_SPDX",
    "DEFAULT_WHITELIST_FILE",
    "GitHubSourceFetcher",
    "SourceFetchError",
    "load_whitelist",
]
