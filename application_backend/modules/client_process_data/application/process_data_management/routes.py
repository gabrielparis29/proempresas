import hashlib

from fastapi import APIRouter, Depends, Header, Response
from fastapi.responses import JSONResponse

from errors import APIError
from modules.client_process_data.infrastructure.catalogs import CATALOGS, find_all_catalogs, find_catalog, search_ciiu_codes
from modules.identity_access.application.authentication_access_control.current_user import current_user

router = APIRouter()


def cached_json(body, if_none_match):
    """200 with an ETag, or 304 with no body when the client already has this exact content."""
    response = JSONResponse(body)
    etag = '"' + hashlib.sha256(response.body).hexdigest()[:16] + '"'
    headers = {"ETag": etag, "Cache-Control": "private, max-age=3600"}
    if if_none_match and etag in if_none_match:
        return Response(status_code=304, headers=headers)
    response.headers.update(headers)
    return response


@router.get("/catalogs")
def list_catalogs(user=Depends(current_user), if_none_match: str | None = Header(default=None)):
    return cached_json({"catalogs": find_all_catalogs()}, if_none_match)


@router.get("/catalogs/{catalog_name}")
def get_catalog(catalog_name: str, q: str | None = None, user=Depends(current_user), if_none_match: str | None = Header(default=None)):
    if catalog_name not in CATALOGS:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    q = (q or "").strip()
    items = search_ciiu_codes(q) if catalog_name == "ciiu-codes" and q else find_catalog(catalog_name)
    return cached_json({"items": items}, if_none_match)