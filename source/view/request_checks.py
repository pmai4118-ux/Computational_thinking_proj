"""Common same-origin check for authenticated form and JSON writes."""

from urllib.parse import urlsplit

from fastapi import Request


def same_origin(request: Request) -> bool:
    source = request.headers.get("origin") or request.headers.get("referer")
    if not source:
        return False
    try:
        parsed = urlsplit(source)
    except ValueError:
        return False
    base = urlsplit(str(request.base_url))
    if (parsed.scheme, parsed.netloc) == (base.scheme, base.netloc):
        return True
    fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",", 1)[0].strip().casefold()
    fwd_host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",", 1)[0].strip().casefold()
    return bool(fwd_proto and fwd_host and (parsed.scheme.casefold(), parsed.netloc.casefold()) == (fwd_proto, fwd_host))
