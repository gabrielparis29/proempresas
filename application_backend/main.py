from fastapi import FastAPI

from modules.identity_access.application.authentication_access_control.routes import router as auth_router

app = FastAPI(title="ProEmpresas API", description="API for ProEmpresas application", version="0.1.0")
app.include_router(auth_router, prefix="/api/v1", tags=["identity-and-access"])

@app.get("/health/live")
def health_live():
    return {"status": "ok"}
