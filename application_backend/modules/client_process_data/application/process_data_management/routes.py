import hashlib
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure.catalogs import CATALOGS, find_all_catalogs, find_catalog, search_ciiu_codes
from modules.client_process_data.infrastructure.process_data_entries import (
    compute_completion,
    compute_monthly_fee,
    file_counts_of,
    find_entries,
    find_entry,
    find_files,
    find_instance_header,
    find_subprocess,
    save_entry,
)
from modules.client_process_data.application.process_data_management.patch_models import LevantamientoPatch
from modules.identity_access.application.authentication_access_control.current_user import current_user

router = APIRouter()


class Tabs(BaseModel):
    client: bool
    loan: bool
    financial: bool


class Completion(BaseModel):
    percent: int
    tabs: Tabs
    sections: dict[str, bool]


class Derived(BaseModel):
    monthly_fee: float | None
    recommended_co_debtors: dict[str, int] | None


class ProcessDataEntryModel(BaseModel):
    subprocess_id: UUID
    payload: dict
    updated_at: datetime


class SupportingFile(BaseModel):
    file_id: UUID
    file_type_id: int
    file_format_id: int
    original_name: str
    size_bytes: int
    created_at: datetime


class ProcessData(BaseModel):
    process_instance_id: UUID
    consolidation_status_id: int
    last_completed_step: int
    version: str
    consolidated_at: datetime | None
    entries: list[ProcessDataEntryModel]
    files: list[SupportingFile]
    completion: Completion
    derived: Derived


class SaveEntryResponse(BaseModel):
    version: str
    completion: Completion
    derived: Derived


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


def derived_of(loan):
    """derived.recommended_co_debtors has no recommendation rule yet anywhere in Architecture: stays null."""
    return {"monthly_fee": compute_monthly_fee(loan), "recommended_co_debtors": None}


def entry_of(row):
    return {"subprocess_id": row["subprocess_id"], "payload": row["payload"], "updated_at": row["updated_at"]}


def responsible_header(process_instance_id, user):
    """The instance header for the two GET routes: 404, then 403 not_responsible."""
    header = find_instance_header(process_instance_id)
    if header is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if header["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    return header


@router.get("/process-instances/{process_instance_id}/data", response_model=ProcessData)
def get_process_data(process_instance_id: str, user=Depends(current_user)):
    header = responsible_header(parse_id(process_instance_id), user)
    entries = find_entries(header["process_data_id"])
    payload = entries[0]["payload"] if entries else {}
    file_counts = file_counts_of(parse_id(process_instance_id))
    return {
        "process_instance_id": process_instance_id,
        "consolidation_status_id": header["consolidation_status_id"],
        "last_completed_step": header["last_completed_step"],
        "version": str(header["version"]),
        "consolidated_at": header["consolidated_at"],
        "entries": [entry_of(row) for row in entries],
        "files": find_files(parse_id(process_instance_id)),
        "completion": compute_completion(payload, file_counts),
        "derived": derived_of(payload.get("loan")),
    }


@router.get("/process-instances/{process_instance_id}/data/entries/{subprocess_id}")
def get_process_data_entry(process_instance_id: str, subprocess_id: str, user=Depends(current_user)):
    header = responsible_header(parse_id(process_instance_id), user)
    entry = find_entry(header["process_data_id"], parse_id(subprocess_id))
    if entry is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    response = JSONResponse({
        "subprocess_id": subprocess_id,
        "payload": entry["payload"],
        "updated_at": entry["updated_at"].isoformat(),
    })
    response.headers["ETag"] = f'"{header["version"]}"'
    return response


@router.patch("/process-instances/{process_instance_id}/data/entries/{subprocess_id}")
def save_process_data_entry(
    process_instance_id: str,
    subprocess_id: str,
    patch: LevantamientoPatch,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    instance_id = parse_id(process_instance_id)
    header = find_instance_header(instance_id)
    if header is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if header["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    if header["process_instance_status_id"] == 1:
        raise APIError(409, "Conflict", "data_locked", "The data cannot change because the process is completed.")

    subprocess = find_subprocess(parse_id(subprocess_id))
    if subprocess is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if subprocess["tier_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")
    if subprocess["viewport_rules_code"] == 1 and x_client_viewport != "desktop":
        raise APIError(403, "Forbidden", "viewport_rule", "Info inputs is only available on desktop.",
                       allowed_viewports=["desktop"])

    merged, version = save_entry(header["process_data_id"], subprocess["subprocess_id"], patch.model_dump(exclude_unset=True, mode="json"))
    file_counts = file_counts_of(instance_id)
    response = JSONResponse({
        "version": str(version),
        "completion": compute_completion(merged, file_counts),
        "derived": derived_of(merged.get("loan")),
    })
    response.headers["ETag"] = f'"{version}"'
    return response