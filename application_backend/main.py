from fastapi import FastAPI

app = FastAPI(title="ProEmpresas API", description="API for ProEmpresas application", version="1.0.0")

@app.get("/health/live")
def health_live():
    return {"status": "ok"}