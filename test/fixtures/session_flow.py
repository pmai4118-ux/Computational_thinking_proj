"""Helpers for the ordered, all-answers-first interview flow."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Model.account import Account


def ensure_authenticated_client(
    client: Any,
    *,
    email: str | None = None,
    display_name: str = "Synthetic Test Learner",
) -> str:
    """Bind a synthetic signed-in account cookie to `client` when not already authenticated."""
    auth_controller = client.app.state.container.auth_controller
    existing_tokens = [
        cookie.value
        for cookie in client.cookies.jar
        if cookie.name == OWNER_COOKIE_NAME and cookie.value
    ]
    for existing_token in existing_tokens:
        if auth_controller.account_for_owner_token(existing_token) is not None:
            return str(existing_token)

    uid = uuid4().hex[:12]
    resolved_email = (email or f"learner.{uid}@example.test").strip().casefold()
    auth_service = auth_controller._service
    existing = auth_service._repository.find_by_email(resolved_email)
    if existing is None:
        account = auth_service._repository.create(
            Account(
                account_id=uid,
                email=resolved_email,
                password_hash=None,
                created_at=datetime.now(UTC),
                display_name=display_name,
            )
        )
    else:
        account = existing
    token = auth_service.owner_token(account)
    host = getattr(getattr(client, "base_url", None), "host", "") or "testserver"
    cookie_domain = host if "." in host else f"{host}.local"
    client.cookies.delete(OWNER_COOKIE_NAME)
    client.cookies.set(OWNER_COOKIE_NAME, token, domain=cookie_domain, path="/")
    return token


def complete_session(
    client: Any,
    *,
    first_answer_text: str = "Synthetic answer for question 0.",
    submission_prefix: str = "complete-session",
) -> tuple[str, list[dict[str, Any]]]:
    """Create a four-question session, answer each question in order, and finish it."""
    ensure_authenticated_client(client)
    created = client.post("/api/sessions", json={})
    assert created.status_code == 201
    session = created.json()
    session_id = session["session_id"]
    answers: list[dict[str, Any]] = []

    for index in range(session["progress"]["total_questions"]):
        question = session["current_question"]
        assert question is not None
        text = (
            first_answer_text
            if index == 0
            else f"Synthetic answer for question {index}."
        )
        submitted = client.post(
            f"/api/sessions/{session_id}/answers",
            json={
                "question_id": question["id"],
                "question_version": question["version"],
                "client_submission_id": f"{submission_prefix}-{index}",
                "text": text,
            },
        )
        assert submitted.status_code == 201
        answers.append(submitted.json()["answer"])

        advanced = client.post(
            f"/api/sessions/{session_id}/next",
            json={"from_question_index": index},
        )
        assert advanced.status_code == 200
        session = advanced.json()

    assert session["progress"]["answered_count"] == session["progress"]["total_questions"]
    return session_id, answers


def wait_for_evaluation_queue(app: Any, *, timeout: float = 5.0) -> None:
    """Wait until all already-enqueued local fixture jobs have left the worker."""
    app.state.container.evaluation_queue._executor.submit(lambda: None).result(timeout=timeout)
