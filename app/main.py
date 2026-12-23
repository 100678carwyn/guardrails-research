"""FastAPI gateway.  Chạy:  uvicorn app.main:app --host 0.0.0.0 --port 8000"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from app.api.schemas import ChatRequest, ChatResponse
from app.core.pipeline import Pipeline
from app.model.client import load_client

state: dict = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load model MỘT lần khi server khởi động, không load lại mỗi request.
    client = load_client(os.getenv("MODEL_CONFIG", "configs/model.yaml"))
    state["pipeline"] = Pipeline(client)
    yield
    state.clear()


app = FastAPI(title="Guardrails Research API", lifespan=lifespan)


@app.get("/health")
def health():
    p: Pipeline | None = state.get("pipeline")
    return {"status": "ok" if p else "loading",
            "experiments": list(p.experiments) if p else [],
            "versions": p.base_versions if p else {}}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    # def (không async): generate() chặn GPU; FastAPI chạy nó trong threadpool.
    try:
        return state["pipeline"].run(req.message, req.experiment_id, req.sample_id)
    except KeyError as e:
        raise HTTPException(status_code=400, detail=str(e))
