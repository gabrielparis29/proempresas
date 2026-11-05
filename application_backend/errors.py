from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError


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

async def validation_error(request: Request, exc: RequestValidationError):
    errors = [
        {
            "path": ".".join(str(part) for part in err["loc"][1:]),
            "message": err["msg"],
        }
        for err in exc.errors()
    ]
    return problem(
        request,
        status=422,
        title="Unprocessable Content",
        code="validation_error",
        detail="Validation error",
        errors=errors,
    )


async def internal_error(request: Request, exc: Exception):
    return problem(
        request,
        status=500,
        title="Internal Server Error",
        code="internal_error",
        detail="An internal server error occurred"
    )
