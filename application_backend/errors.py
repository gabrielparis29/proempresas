from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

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
                detail="the request body is not a valid JSON document"
            )
           
    errors = [
        {
            "path": ".".join(str(part) for part in err["loc"][1:]) or "body",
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


async def not_found(request: Request, exc: Exception):
    return problem(
        request,
        status=404,
        title="Not Found",
        code="not_found",
        detail="The requested resource was not found"
    )


async def internal_error(request: Request, exc: Exception):
    return problem(
        request,
        status=500,
        title="Internal Server Error",
        code="internal_error",
        detail="An internal server error occurred"
    )
