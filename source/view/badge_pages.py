"""Title selection and acknowledgements for owner-scoped badge celebrations."""

from __future__ import annotations

from base64 import b64encode
from functools import lru_cache
import json
from urllib.parse import parse_qs

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, RedirectResponse, Response

from source.Control.badge_controller import BadgeController
from source.Control.interview_controller import OWNER_COOKIE_NAME
from source.Model.badge import FeaturedBadge
from source.view.i18n import t
from source.view.pages import create_template_environment
from source.view.request_checks import same_origin


def badge_payload(badge: FeaturedBadge) -> dict[str, str | int]:
    return {
        "id": badge.badge_id,
        "level": badge.level,
        "name_vi": t(badge.name_key, lang="vi"),
        "name_en": t(badge.name_key, lang="en"),
        "tier_vi": t(badge.tier_key, lang="vi"),
        "tier_en": t(badge.tier_key, lang="en"),
    }


@lru_cache(maxsize=64)
def _medal_image(badge_id: str, level: int) -> str:
    """Reuse the collection artwork in an img without an extra request per page."""
    template = create_template_environment().get_template("partials/badge_v4.html")
    svg = template.module.medal(badge_id, level)
    return "data:image/svg+xml;base64," + b64encode(svg.encode("utf-8")).decode("ascii")


def pinned_badge_payload(badge: FeaturedBadge | None) -> dict[str, str | int] | None:
    if badge is None:
        return None
    return {**badge_payload(badge), "image_url": _medal_image(badge.badge_id, badge.level)}


async def _read_field(request: Request, field: str) -> object:
    if not same_origin(request):
        raise HTTPException(403, t("notif.invalid_request"))
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise HTTPException(413, t("notif.invalid_request"))
        body.extend(chunk)
    media_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    try:
        if media_type == "application/json":
            data = json.loads(body)
            if isinstance(data, dict) and field in data:
                return data[field]
        elif media_type == "application/x-www-form-urlencoded" and field == "badge_id":
            fields = parse_qs(body.decode(), keep_blank_values=True, max_num_fields=1)
            if field in fields:
                return fields[field][0]
    except (ValueError, RecursionError) as error:
        raise HTTPException(400, t("notif.invalid_request")) from error
    raise HTTPException(400, t("notif.invalid_request"))


def build_badge_pages_router(controller: BadgeController) -> APIRouter:
    router = APIRouter(tags=["badges"])

    @router.post("/badges/pin")
    async def pin(request: Request) -> Response:
        badge_id = await _read_field(request, "badge_id")
        try:
            pinned = await run_in_threadpool(
                controller.set_pinned_badge, request.cookies.get(OWNER_COOKIE_NAME), badge_id
            )
        except ValueError as error:
            raise HTTPException(400, t("badges.pin_invalid")) from error
        if "application/json" in request.headers.get("accept", "").lower():
            return JSONResponse({"pinned_badge": pinned_badge_payload(pinned)})
        return RedirectResponse("/badges", status_code=303)

    @router.post("/badges/celebrations/ack")
    async def acknowledge(request: Request) -> Response:
        keys = await _read_field(request, "award_keys")
        try:
            await run_in_threadpool(
                controller.acknowledge_celebrations, request.cookies.get(OWNER_COOKIE_NAME), keys
            )
        except ValueError as error:
            raise HTTPException(400, t("notif.invalid_request")) from error
        return Response(status_code=204)

    return router
