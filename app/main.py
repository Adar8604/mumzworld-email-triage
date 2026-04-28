from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .pipeline import TriagePipeline
from .schemas import TriageInput, TriageOutput

app = FastAPI(title="Mumzworld Email Triage", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline = TriagePipeline()


@app.get("/")
def root():
    return {"status": "ok", "message": "Mumzworld Email Triage API is running"}


@app.post("/triage", response_model=TriageOutput)
def triage(payload: TriageInput):
    try:
        return pipeline.triage(payload.email_text)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/health")
def health():
    return {"status": "healthy"}
