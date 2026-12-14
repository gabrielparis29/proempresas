"""The shape of one autosave merge-patch, per the LevantamientoPayload field sets.

Every leaf field defaults to None so a merge-patch can send only what changed; the route
converts a validated model back to a plain dict with model_dump(exclude_unset=True), which
keeps "key omitted" (unchanged) and "key explicitly null" (delete) apart, as RFC 7396 needs.
"""
from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

# A plain shape check, not full RFC 5322: good enough for "types and ranges", and avoids
# adding the email-validator dependency that pydantic.EmailStr would need for one field.
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class BasicDataPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_type_id: Literal[0, 1] | None = None
    client_name: str | None = None
    user_document_type: Literal[0, 1, 2] | None = None
    # Validated against user_document_type after the merge (process_data_entries.save_entry),
    # not here: a patch can send either field alone, with the other coming from storage.
    client_document_number: str | None = None
    birth_date: date | None = None
    birth_city_id: int | None = None
    client_ciiu_code: str | None = None
    client_email: str | None = Field(default=None, pattern=EMAIL_PATTERN)
    client_contact_number: str | None = None
    client_main_address: str | None = None
    main_address_city_id: int | None = None
    client_height: float | None = Field(default=None, gt=0)
    client_weight: float | None = Field(default=None, gt=0)
    owns_real_estate: bool | None = None


class QualitativeReportPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    main_activity: str | None = None
    products_services: str | None = None
    business_organization: str | None = None
    willingness_to_pay: str | None = None
    investment_plan: str | None = None
    cash_flow_basis: str | None = None
    risks: str | None = None
    weaknesses: str | None = None
    strengths: str | None = None
    final_impressions: str | None = None


class FamilyReferencePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reference_name: str | None = None
    reference_contact_number: str | None = None
    reference_occupation: str | None = None
    kinship_id: int | None = None
    observations: str | None = None


class SectorReferencePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = None
    reference_address: str | None = None
    observations: str | None = None


class CommercialReferencePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = None
    reference_address: str | None = None
    reference_contact_number: str | None = None
    reference_business_relation: str | None = None
    reference_birth_date: date | None = None
    payment_method_id: int | None = None
    reference_amount: float | None = Field(default=None, gt=0)
    observations: str | None = None


class LoanConditionsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    loan_destination_id: int | None = None
    intended_ciiu_code: str | None = None
    loan_payment_frequency_id: Literal[0, 1, 2] | None = None
    portfolio_id: int | None = None
    loan_amount: float | None = Field(default=None, gt=0)
    loan_term: int | None = Field(default=None, ge=1)
    loan_rate: float | None = Field(default=None, ge=0, le=100)
    payday: int | None = Field(default=None, ge=1, le=31)
    # No longer read anywhere (compute_insurance_value always derives it from loan_amount instead) --
    # kept only so a draft saved before that change, or a client still holding its old payload in
    # state, doesn't get its whole save rejected by extra="forbid" over one now-ignored field.
    insurance_value: float | None = None


class PersonalGuaranteePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    personal_guarantee_kinship_id: int | None = None
    name: str | None = None
    # 2 (Personal) is only valid paired with kinship 14 (El mismo cliente) -- checked post-merge
    # in check_document_numbers, the same way the type/kinship pairing can't be enforced here.
    personal_guarantee_type_id: Literal[0, 1, 2] | None = None
    user_document_type: Literal[0, 1, 2] | None = None
    # Same as BasicDataPatch.client_document_number: validated post-merge, not here.
    guarantee_document_number: str | None = None


class PropertyGuaranteePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    property_type_id: int | None = None
    property_registration_number: str | None = None
    property_commercial_value: float | None = Field(default=None, gt=0)
    property_cadastral_value: float | None = Field(default=None, gt=0)
    fire_insurance_value: float | None = Field(default=None, gt=0)
    description: str | None = None


class VehicularGuaranteePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_type_id: int | None = None
    license_plate: str | None = None
    market_value: float | None = Field(default=None, gt=0)
    real_value: float | None = Field(default=None, gt=0)
    description: str | None = None


class ExtraGuaranteePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    identification_number: str | None = None
    market_value: float | None = Field(default=None, gt=0)
    real_value: float | None = Field(default=None, gt=0)
    description: str | None = None


class LevantamientoPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client: BasicDataPatch | None = None
    qualitative_report: QualitativeReportPatch | None = None
    family_references: dict[str, FamilyReferencePatch | None] | None = None
    sector_references: dict[str, SectorReferencePatch | None] | None = None
    commercial_references: dict[str, CommercialReferencePatch | None] | None = None
    loan: LoanConditionsPatch | None = None
    personal_guarantees: dict[str, PersonalGuaranteePatch | None] | None = None
    property_guarantee: PropertyGuaranteePatch | None = None
    vehicular_guarantee: VehicularGuaranteePatch | None = None
    extra_guarantee: ExtraGuaranteePatch | None = None