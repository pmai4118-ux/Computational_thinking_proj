"""User-entered candidate details used to personalize interview practice."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CandidateProfile:
    account_id: str
    phone: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    university: str = ""
    major: str = ""
    graduation_year: int | None = None
    semester: int | None = None
    career_stage: str = ""
    target_position: str = ""


__all__ = ["CandidateProfile"]
