from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

# The screen label for every leaf field a validation error can point at (patch_models.py,
# CreateUserRequest, ClientFields) -- so a validation error can name the field the way the user
# sees it, not its snake_case wire name. Keyed by the last path segment, since a nested path like
# "loan.loan_term" or "family_references.<id>.reference_name" always ends in the one field name
# that matters; a name reused by more than one screen (e.g. "name", "market_value") happens to
# mean the same thing in every one of its contexts, so one entry covers all of them.
FIELD_LABELS = {
    "client_type_id": "Tipo de cliente",
    "client_name": "Nombre",
    "user_document_type": "Tipo de documento",
    "client_document_number": "Número de documento",
    "document_number": "Número de identificación",
    "birth_date": "Fecha de nacimiento",
    "birth_city_id": "Ciudad de residencia",
    "client_ciiu_code": "Código CIIU",
    "intended_ciiu_code": "Código CIIU",
    "client_email": "Correo electrónico",
    "email": "Correo electrónico",
    "client_contact_number": "Número de celular",
    "contact_number": "Número de celular",
    "client_main_address": "Dirección principal",
    "main_address_city_id": "Ciudad de residencia",
    "client_height": "Estatura",
    "client_weight": "Peso",
    "owns_real_estate": "¿Posee propiedad raíz?",
    "main_activity": "Actividad Principal",
    "products_services": "Productos o Servicios",
    "business_organization": "Organización del Negocio",
    "willingness_to_pay": "Voluntad de Pago",
    "investment_plan": "Plan de Inversión",
    "cash_flow_basis": "Bases para el cálculo del flujo de caja",
    "risks": "Riesgos",
    "weaknesses": "Debilidades",
    "strengths": "Fortalezas",
    "final_impressions": "Impresiones finales",
    "reference_name": "Nombre",
    "reference_contact_number": "Teléfono de contacto",
    "reference_occupation": "Ocupación",
    "kinship_id": "Parentesco",
    "observations": "Observaciones",
    "name": "Nombre",
    "reference_address": "Dirección de referencia",
    "reference_business_relation": "Relación comercial",
    "reference_birth_date": "Fecha de fundación",
    "payment_method_id": "Forma de pago",
    "reference_amount": "Monto de referencia",
    "loan_destination_id": "Destino",
    "loan_payment_frequency_id": "Frecuencia de Pago",
    "portfolio_id": "Portafolio",
    "loan_amount": "Monto",
    "loan_term": "Plazo (meses)",
    "loan_rate": "Tasa",
    "payday": "Día de pago",
    "personal_guarantee_kinship_id": "Vínculo",
    "personal_guarantee_type_id": "Tipo de codeudor",
    "guarantee_document_number": "No. Identificación",
    "property_type_id": "Tipo Inmueble",
    "property_registration_number": "No. Matrícula",
    "property_commercial_value": "Valor comercial",
    "property_cadastral_value": "Valor catastral",
    "fire_insurance_value": "Seguro contra incendios por cuota",
    "description": "Descripción",
    "vehicle_type_id": "Tipo Vehículo",
    "license_plate": "No. Placa",
    "market_value": "Valor de mercado",
    "real_value": "Valor real",
    "identification_number": "Identificación",
    "finnet_finance_code": "Código Finnet/Finance",
    "promociones_code": "Código Promociones",
    "oscorp_code": "Código Oscorp",
}

# Pydantic's own `msg` is always English and never names the field itself (that's `loc`, handled
# separately in validation_error below) -- translated here by `type` (stable across locales/pydantic
# versions) rather than by pattern-matching `msg` (free text, not meant to be parsed). `ctx` carries
# the constraint's own number/pattern, which every one of these messages still needs to say.
def _fmt_num(n):
    return str(int(n)) if isinstance(n, float) and n.is_integer() else str(n)

def _describe_error(err):
    kind = err["type"]
    ctx = err.get("ctx") or {}
    if kind == "greater_than_equal":
        return f"Debe ser mayor o igual a {_fmt_num(ctx['ge'])}."
    if kind == "greater_than":
        return f"Debe ser mayor que {_fmt_num(ctx['gt'])}."
    if kind == "less_than_equal":
        return f"Debe ser menor o igual a {_fmt_num(ctx['le'])}."
    if kind == "less_than":
        return f"Debe ser menor que {_fmt_num(ctx['lt'])}."
    if kind == "string_too_short":
        return f"Debe tener al menos {ctx['min_length']} caracteres."
    if kind == "string_too_long":
        return f"Debe tener máximo {ctx['max_length']} caracteres."
    if kind == "string_pattern_mismatch":
        return "El formato no es válido."
    if kind == "missing":
        return "Este campo es obligatorio."
    if kind in ("string_type", "int_parsing", "int_type", "float_parsing", "float_type", "bool_parsing", "bool_type"):
        return "El tipo de dato no es válido."
    if kind == "value_error":
        # A field_validator/model_validator's own raise ValueError(...) text, already Spanish and
        # already naming its own field (see check_document_number et al.) -- passed through as-is
        # rather than wrapped, since a model-level validator's loc has no specific field to prefix
        # it with anyway.
        return ctx.get("error") or "El valor no es válido."
    return "El valor no es válido."

class APIError(Exception):
    def __init__(self, status, title, code, detail, **extra):
        self.status = status
        self.title = title
        self.code = code
        self.detail = detail
        self.extra = extra

def problem(request, status, title, code , detail, **extra):
    request_id = request.headers.get("X-Request-Id", str(uuid4()))
    body = {
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": request_id,
    }
    body.update(extra)
    return JSONResponse(
        body,
        status_code=status,
        media_type="application/problem+json",
        headers={"X-Request-Id": request_id}
    )
    
async def api_error(request: Request, exc: APIError):
    return problem(
        request,
        status=exc.status,
        title=exc.title,
        code=exc.code,
        detail=exc.detail,
        **exc.extra
    )

async def validation_error(request: Request, exc: RequestValidationError):
    if any(err["type"] == "json_invalid"
           for err in exc.errors()):
            return problem(
                request,
                status=400,
                title="Bad Request",
                code="malformed_request",
                detail="El cuerpo de la solicitud no es JSON válido."
            )
           
    errors = []
    for err in exc.errors():
        loc_parts = [str(part) for part in err["loc"][1:]]
        message = _describe_error(err)
        # loc_parts is empty for a model-level validator (it checks the whole model, not one
        # field), whose own message already names its field -- nothing to prefix there.
        if loc_parts:
            label = FIELD_LABELS.get(loc_parts[-1], loc_parts[-1].replace("_", " "))
            message = f"{label}: {message}"
        errors.append({"path": ".".join(loc_parts) or "body", "message": message})
    return problem(
        request,
        status=422,
        title="Unprocessable Content",
        code="validation_error",
        detail="Error de validación",
        errors=errors,
    )


async def not_found(request: Request, exc: Exception):
    return problem(
        request,
        status=404,
        title="Not Found",
        code="not_found",
        detail="No se encontró el recurso solicitado."
    )


async def internal_error(request: Request, exc: Exception):
    return problem(
        request,
        status=500,
        title="Internal Server Error",
        code="internal_error",
        detail="Ocurrió un error interno del servidor."
    )
