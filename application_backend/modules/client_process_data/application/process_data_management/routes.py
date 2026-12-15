import hashlib
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from errors import APIError
from ids import parse_id
from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.catalogs import CATALOGS, find_all_catalogs, find_catalog, search_ciiu_codes, search_cities
from modules.client_process_data.infrastructure.consolidated_records import (
    client_exists,
    find_client_loans,
    find_commercial_references,
    find_consolidated_client,
    find_consolidated_loan,
    find_extra_guarantee,
    find_family_references,
    find_personal_guarantees,
    find_property_guarantee,
    find_sector_references,
    find_vehicular_guarantee,
    search_clients,
)
from modules.client_process_data.infrastructure.process_data_entries import (
    compute_completion,
    compute_fire_insurance_fee,
    compute_insurance_value,
    compute_monthly_fee,
    compute_recommended_co_debtors,
    count_client_operations,
    external_loan_number,
    file_counts_of,
    find_entries,
    find_entry,
    find_files,
    find_instance_header,
    find_subprocess,
    requires_mortgage_for,
    save_entry,
    update_completion_percent
)
from modules.client_process_data.application.process_data_management.patch_models import LevantamientoPatch
from modules.client_process_data.infrastructure.uploads import (
    attach_file,
    create_upload,
    delete_file,
    delete_staged_upload,
    find_file_for_download,
    find_file_type,
    find_instance_for_files,
)
from modules.identity_access.application.authentication_access_control.current_user import current_user
from modules.process_execution.infrastructure.process_instances import ACTIVITY_PHOTO_FILE_TYPE, is_involved
from modules.process_management.infrastructure.process_definitions import find_process_steps

router = APIRouter()


class Tabs(BaseModel):
    client: bool
    loan: bool
    financial: bool


class Completion(BaseModel):
    percent: int
    tabs: Tabs
    sections: dict[str, bool]


class CoDebtorRecommendation(BaseModel):
    message: str
    guarantors: dict[str, int]
    include_partners: bool
    external_only: bool
    requires_mortgage: bool


class Derived(BaseModel):
    monthly_fee: float | None
    insurance_value: float | None
    fire_insurance_fee: float | None
    recommended_co_debtors: CoDebtorRecommendation | None
    external_loan_number: str | None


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
    payload: dict


CONTENT_TYPES = Literal[
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "image/jpeg",
    "image/png",
]


class CreateUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_type_id: int = Field(ge=1, le=11)
    content_type: CONTENT_TYPES
    size_bytes: int = Field(ge=1)
    original_name: str = Field(min_length=1)


class UploadResponse(BaseModel):
    upload_id: UUID
    file_type_id: int
    original_name: str
    size_bytes: int
    upload_url: str
    upload_headers: dict[str, str]
    expires_at: datetime


class AttachFileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    upload_id: str
    file_type_id: int = Field(ge=1, le=11)


class AttachFileResponse(BaseModel):
    file: SupportingFile
    completion: Completion


class FilesPage(BaseModel):
    items: list[SupportingFile]


class SignedUrlResponse(BaseModel):
    url: str
    expires_at: datetime


class DeleteFileResponse(BaseModel):
    completion: Completion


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
    if catalog_name == "ciiu-codes" and q:
        items = search_ciiu_codes(q)
    elif catalog_name == "cities" and q:
        items = search_cities(q)
    else:
        items = find_catalog(catalog_name)
    return cached_json({"items": items}, if_none_match)


def derived_of(payload, operation_number, responsible_user_id, consecutive_number):
    loan = payload.get("loan")
    property_guarantee = payload.get("property_guarantee")
    return {
        "monthly_fee": compute_monthly_fee(loan, property_guarantee),
        "insurance_value": compute_insurance_value(loan),
        "fire_insurance_fee": compute_fire_insurance_fee(property_guarantee, loan),
        "recommended_co_debtors": compute_recommended_co_debtors(payload.get("client"), loan, operation_number),
        "external_loan_number": external_loan_number((loan or {}).get("portfolio_id"), responsible_user_id, consecutive_number),
    }
    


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
    operation_number = count_client_operations(header["client_id"], header["loan_id"])
    mortgage_required = requires_mortgage_for(payload, operation_number)
    return {
        "process_instance_id": process_instance_id,
        "consolidation_status_id": header["consolidation_status_id"],
        "last_completed_step": header["last_completed_step"],
        "version": str(header["version"]),
        "consolidated_at": header["consolidated_at"],
        "entries": [entry_of(row) for row in entries],
        "files": find_files(parse_id(process_instance_id)),
        "completion": compute_completion(payload, file_counts, mortgage_required),
        "derived": derived_of(payload, operation_number, header["current_responsible_user_id"], header["consecutive_number"]),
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
    if header["process_instance_status_id"] == 1 or header["consolidation_status_id"] != 0:
        raise APIError(409, "Conflict", "data_locked", "The data cannot change because a document exists or the process is completed.")

    subprocess = find_subprocess(parse_id(subprocess_id))
    if subprocess is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if subprocess["tier_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")
    if subprocess["viewport_rules_code"] == 1 and x_client_viewport != "desktop":
        raise APIError(403, "Forbidden", "viewport_rule", "Info inputs is only available on desktop.",
                       allowed_viewports=["desktop"])

    operation_number = count_client_operations(header["client_id"], header["loan_id"])
    merged, version = save_entry(header["process_data_id"], subprocess["subprocess_id"],
                                  patch.model_dump(exclude_unset=True, mode="json"), header["client_id"], operation_number)
    file_counts = file_counts_of(instance_id)
    mortgage_required = requires_mortgage_for(merged, operation_number)
    completion = compute_completion(merged, file_counts, mortgage_required)
    update_completion_percent(header["process_data_id"], completion["percent"])
    response = JSONResponse({
        "version": str(version),
        "completion": completion,
        "payload": merged,
        "derived": derived_of(merged, operation_number, header["current_responsible_user_id"], header["consecutive_number"]),
    })
    response.headers["ETag"] = f'"{version}"'
    return response


@router.post("/uploads", status_code=201, response_model=UploadResponse)
def post_upload(request: CreateUploadRequest, user=Depends(current_user)):
    if user["tier_code"] != 1:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")

    outcome = create_upload(user["user_id"], request.file_type_id, request.content_type, request.size_bytes, request.original_name)
    if outcome["outcome"] == "upload_invalid":
        raise APIError(422, "Unprocessable Content", "upload_invalid", "The file type, format or size is not allowed for that slot.")
    return {
        "upload_id": outcome["upload_id"], "file_type_id": request.file_type_id,
        "original_name": request.original_name, "size_bytes": request.size_bytes,
        "upload_url": outcome["upload_url"], "upload_headers": outcome["upload_headers"],
        "expires_at": outcome["expires_at"],
    }


@router.delete("/uploads/{upload_id}", status_code=204)
def delete_upload_route(upload_id: str, user=Depends(current_user)):
    if not delete_staged_upload(parse_id(upload_id), user["user_id"]):
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")


def responsible_instance_for_files(process_instance_id, user):
    """The instance for attachFile/deleteFile: 404, then 403 not_responsible, then 409 data_locked."""
    instance = find_instance_for_files(process_instance_id)
    if instance is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if instance["current_responsible_user_id"] != user["user_id"]:
        raise APIError(403, "Forbidden", "not_responsible", "You are not the responsible user of this process instance.")
    if instance["process_instance_status_id"] == 1 or instance["consolidation_status_id"] != 0:
        raise APIError(409, "Conflict", "data_locked", "The data cannot change because a document exists or the process is completed.")
    return instance


def current_subprocess(process_id, current_step, user, x_client_viewport, file_type_id=None):
    """The instance's active subprocess, after the same tier/viewport gate as autosave. Fotos de
    la actividad (file_type_id ACTIVITY_PHOTO_FILE_TYPE) are Primer Contacto's own file, not the
    subprocess's info_inputs data -- phone keeps the same access to it that Primer Contacto
    itself has, instead of inheriting the subprocess's desktop-only rule."""
    subprocess = find_process_steps(process_id)[current_step]
    if subprocess["tier_code"] != user["tier_code"]:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")
    if file_type_id == ACTIVITY_PHOTO_FILE_TYPE:
        return subprocess
    if subprocess["viewport_rules_code"] == 1 and x_client_viewport != "desktop":
        raise APIError(403, "Forbidden", "viewport_rule", "Info inputs is only available on desktop.",
                       allowed_viewports=["desktop"])
    return subprocess


@router.post("/process-instances/{process_instance_id}/files", response_model=AttachFileResponse)
def post_attach_file(
    process_instance_id: str,
    request: AttachFileRequest,
    response: Response,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    instance_id = parse_id(process_instance_id)
    instance = responsible_instance_for_files(instance_id, user)
    subprocess = current_subprocess(
        instance["process_id"], instance["current_step"], user, x_client_viewport, request.file_type_id,
    )

    outcome = attach_file(instance_id, instance["loan_id"], parse_id(request.upload_id), request.file_type_id, user["user_id"])
    if outcome["outcome"] == "not_found":
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if outcome["outcome"] == "upload_missing":
        raise APIError(409, "Conflict", "upload_missing", "The staged file is not in storage yet.")
    if outcome["outcome"] == "upload_invalid":
        raise APIError(422, "Unprocessable Content", "upload_invalid", "The file does not fit that slot.")

    response.status_code = 200 if outcome["outcome"] == "already_attached" else 201
    entry = find_entry(instance["process_data_id"], subprocess["subprocess_id"])
    payload = entry["payload"] if entry else {}
    operation_number = count_client_operations(instance["client_id"], instance["loan_id"])
    mortgage_required = requires_mortgage_for(payload, operation_number)
    completion = compute_completion(payload, file_counts_of(instance_id), mortgage_required)
    update_completion_percent(instance["process_data_id"], completion["percent"])
    return {"file": outcome["file"], "completion": completion}


@router.get("/process-instances/{process_instance_id}/files", response_model=FilesPage)
def get_files(process_instance_id: str, file_type_id: int | None = Query(default=None, ge=0, le=11), user=Depends(current_user)):
    header = responsible_header(parse_id(process_instance_id), user)
    return {"items": find_files(parse_id(process_instance_id), file_type_id)}


@router.get("/files/{file_id}/download-url", response_model=SignedUrlResponse)
def get_file_download_url(file_id: str, user=Depends(current_user)):
    file = find_file_for_download(parse_id(file_id))
    if file is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    if user["tier_code"] != 0 and not is_involved(file["process_instance_id"], user["user_id"]):
        raise APIError(403, "Forbidden", "not_responsible", "You are not involved in this instance.")
    url = object_storage.presigned_get_url(file["storage_key"])
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=object_storage.GET_URL_EXPIRES_IN)
    return {"url": url, "expires_at": expires_at}


@router.delete("/process-instances/{process_instance_id}/files/{file_id}", response_model=DeleteFileResponse)
def delete_file_route(
    process_instance_id: str,
    file_id: str,
    x_client_viewport: Literal["phone", "desktop"] = Header(),
    user=Depends(current_user),
):
    instance_id = parse_id(process_instance_id)
    instance = responsible_instance_for_files(instance_id, user)
    file_type_id = find_file_type(instance_id, parse_id(file_id))
    if file_type_id is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    subprocess = current_subprocess(instance["process_id"], instance["current_step"], user, x_client_viewport, file_type_id)

    if not delete_file(instance_id, parse_id(file_id)):
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")

    entry = find_entry(instance["process_data_id"], subprocess["subprocess_id"])
    payload = entry["payload"] if entry else {}
    operation_number = count_client_operations(instance["client_id"], instance["loan_id"])
    mortgage_required = requires_mortgage_for(payload, operation_number)
    completion = compute_completion(payload, file_counts_of(instance_id), mortgage_required)
    update_completion_percent(instance["process_data_id"], completion["percent"])
    return {"completion": completion}


class ClientSummaryOut(BaseModel):
    client_id: UUID
    client_name: str
    user_document_type: int
    client_document_number: str


class ClientsPage(BaseModel):
    items: list[ClientSummaryOut]
    next_cursor: str | None


class FamilyReferenceOut(BaseModel):
    family_reference_id: UUID
    reference_name: str | None
    reference_contact_number: str | None
    reference_occupation: str | None
    kinship_id: int | None
    observations: str | None


class SectorReferenceOut(BaseModel):
    sector_reference_id: UUID
    name: str | None
    reference_address: str | None
    observations: str | None


class CommercialReferenceOut(BaseModel):
    commercial_reference_id: UUID
    name: str | None
    reference_address: str | None
    reference_contact_number: str | None
    reference_business_relation: str | None
    reference_birth_date: date | None
    payment_method_id: int | None
    reference_amount: float | None
    observations: str | None


class ClientConsolidated(BaseModel):
    client_id: UUID
    client_type_id: int
    client_name: str
    user_document_type: int
    client_document_number: str
    birth_date: date | None
    client_ciiu_code: str
    client_email: str | None
    client_contact_number: str | None
    client_main_address: str | None
    client_height: float | None
    client_weight: float | None
    owns_real_estate: bool | None
    qualitative_report: str | None
    family_references: list[FamilyReferenceOut]
    sector_references: list[SectorReferenceOut]
    commercial_references: list[CommercialReferenceOut]


class PersonalGuaranteeOut(BaseModel):
    personal_guarantee_id: UUID
    personal_guarantee_kinship_id: int | None
    name: str | None
    personal_guarantee_type_id: int | None
    user_document_type: int | None
    guarantee_document_number: str | None


class PropertyGuaranteeOut(BaseModel):
    property_guarantee_id: UUID
    property_type_id: int | None
    property_registration_number: str | None
    property_commercial_value: float | None
    property_cadastral_value: float | None
    fire_insurance_value: float | None
    description: str | None


class VehicularGuaranteeOut(BaseModel):
    vehicular_guarantee_id: UUID
    vehicle_type_id: int | None
    license_plate: str | None
    market_value: float | None
    real_value: float | None
    description: str | None


class ExtraGuaranteeOut(BaseModel):
    extra_guarantee_id: UUID
    identification_number: str | None
    market_value: float | None
    real_value: float | None
    description: str | None


class LoanConsolidated(BaseModel):
    loan_id: str
    client_id: UUID
    loan_status_id: int
    loan_destination_id: int | None
    intended_ciiu_code: str
    loan_payment_frequency_id: int | None
    portfolio_id: int | None
    loan_amount: float | None
    loan_term: int | None
    loan_rate: float | None
    payday: int | None
    insurance_value: float | None
    monthly_fee: float | None
    created_at: datetime
    personal_guarantees: list[PersonalGuaranteeOut]
    property_guarantee: PropertyGuaranteeOut | None
    vehicular_guarantee: VehicularGuaranteeOut | None
    extra_guarantee: ExtraGuaranteeOut | None


class LoansPage(BaseModel):
    items: list[LoanConsolidated]


def require_tier_1(user):
    if user["tier_code"] != 1:
        raise APIError(403, "Forbidden", "forbidden_tier", "Your tier cannot perform this action.")


def full_client_of(row):
    return {
        **dict(row),
        "family_references": [dict(r) for r in find_family_references(row["client_id"])],
        "sector_references": [dict(r) for r in find_sector_references(row["client_id"])],
        "commercial_references": [dict(r) for r in find_commercial_references(row["client_id"])],
    }


def full_loan_of(row):
    property_guarantee = find_property_guarantee(row["loan_id"])
    vehicular_guarantee = find_vehicular_guarantee(row["loan_id"])
    extra_guarantee = find_extra_guarantee(row["loan_id"])
    return {
        **dict(row),
        "personal_guarantees": [dict(r) for r in find_personal_guarantees(row["loan_id"])],
        "property_guarantee": dict(property_guarantee) if property_guarantee else None,
        "vehicular_guarantee": dict(vehicular_guarantee) if vehicular_guarantee else None,
        "extra_guarantee": dict(extra_guarantee) if extra_guarantee else None,
    }


@router.get("/clients", response_model=ClientsPage)
def get_clients(q: str | None = None, limit: int = Query(20, ge=1, le=100), cursor: str | None = None, user=Depends(current_user)):
    require_tier_1(user)
    rows, next_cursor = search_clients(q, limit, cursor)
    return {"items": [dict(row) for row in rows], "next_cursor": next_cursor}


@router.get("/clients/{client_id}", response_model=ClientConsolidated)
def get_client_route(client_id: str, user=Depends(current_user)):
    require_tier_1(user)
    row = find_consolidated_client(parse_id(client_id))
    if row is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    return full_client_of(row)


@router.get("/clients/{client_id}/loans", response_model=LoansPage)
def get_client_loans(client_id: str, user=Depends(current_user)):
    require_tier_1(user)
    cid = parse_id(client_id)
    if not client_exists(cid):
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    return {"items": [full_loan_of(loan) for loan in find_client_loans(cid)]}


@router.get("/loans/{loan_id}", response_model=LoanConsolidated)
def get_loan_route(loan_id: str, user=Depends(current_user)):
    require_tier_1(user)
    loan = find_consolidated_loan(loan_id)
    if loan is None:
        raise APIError(404, "Not Found", "not_found", "The resource was not found.")
    return full_loan_of(loan)