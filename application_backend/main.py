import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from errors import APIError, api_error, internal_error, validation_error, not_found
from modules.client_process_data.application.process_data_management.routes import router as process_data_router
from modules.identity_access.application.activation.routes import router as activation_router
from modules.identity_access.application.authentication_access_control.routes import router as auth_router
from modules.identity_access.application.user_management.routes import router as users_router
from modules.process_management.application.method_definition.routes import router as methods_router
from modules.process_management.application.process_definition.routes import router as processes_router
from modules.process_management.application.subprocess_definition.routes import router as subprocesses_router
from modules.process_execution.application.process_instance_manager.routes import router as process_instances_router
from modules.history.application.process_history.routes import router as history_router
from modules.document_management.application.document_generation.routes import router as document_generation_router
from modules.document_management.application.document_access.routes import router as document_access_router
from modules.document_management.application.document_review_approval.routes import router as document_review_approval_router
from modules.operations.application.admin_dashboard.routes import router as admin_dashboard_router

app = FastAPI(title="ProEmpresas API", description="API for ProEmpresas application", version="0.1.0")
# The frontend and API are on different origins once the frontend is on GitHub Pages, so the
# browser needs explicit CORS headers -- and the refresh-token cookie needs allow_credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ["ALLOWED_ORIGINS"].split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Client-Viewport"],
)
app.include_router(auth_router, prefix="/api/v1", tags=["identity-and-access"])
app.include_router(activation_router, prefix="/api/v1", tags=["identity-and-access"])
app.include_router(users_router, prefix="/api/v1", tags=["identity-and-access"])
app.include_router(process_data_router, prefix="/api/v1", tags=["client-and-process-data"])
app.include_router(processes_router, prefix="/api/v1", tags=["process-management"])
app.include_router(subprocesses_router, prefix="/api/v1", tags=["process-management"])
app.include_router(methods_router, prefix="/api/v1", tags=["process-management"])
app.include_router(process_instances_router, prefix="/api/v1", tags=["process-execution"])
app.include_router(history_router, prefix="/api/v1", tags=["history"])
app.include_router(document_generation_router, prefix="/api/v1", tags=["document-management"])
app.include_router(document_access_router, prefix="/api/v1", tags=["document-management"])
app.include_router(document_review_approval_router, prefix="/api/v1", tags=["document-management"])
app.include_router(admin_dashboard_router, prefix="/api/v1", tags=["operations"])
app.add_exception_handler(APIError, api_error)
app.add_exception_handler(RequestValidationError, validation_error)
app.add_exception_handler(404, not_found)
app.add_exception_handler(Exception, internal_error)


@app.get("/health/live")
def health_live():
    return {"status": "ok"}
