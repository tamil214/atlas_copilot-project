"""Async FastAPI service exposing the Atlas Copilot ingestion pipeline.

Endpoints:
- ``GET  /health``     — liveness probe, always cheap.
- ``POST /ingest``     — run the pipeline over the requested sources.
- ``GET  /documents``  — list documents from the most recent corpus.

Concurrency is bounded by ``_ingest_semaphore`` so a burst of requests
cannot overwhelm the rate-limited upstream REST source.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

from atlas_copilot.ingest import Settings, run_pipeline
from atlas_copilot.models import Corpus


class _State:
    """Mutable service state: settings, REST client, last corpus."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.rest_client = httpx.Client(base_url=self.settings.rest_base_url)
        self.corpus = Corpus()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.atlas = _State()
    yield
    app.state.atlas.rest_client.close()


app = FastAPI(title="Atlas Copilot API", version="0.1.0", lifespan=lifespan)

# Bound concurrent ingestions so we never overwhelm upstream sources.
_ingest_semaphore = asyncio.Semaphore(5)


# --- Contracts ---


class IngestRequest(BaseModel):
    """Which sources to ingest. ``None`` disables a source."""

    markdown_dir: str | None = None
    csv_path: str | None = None
    include_rest: bool = True


class QualityIssueOut(BaseModel):
    severity: str
    source: str
    message: str


class IngestResponse(BaseModel):
    loaded: int
    skipped: int
    errors: list[str]
    quality_issues: list[QualityIssueOut]
    documents: int
    tickets: int


class DocumentSummary(BaseModel):
    id: str
    title: str
    source_uri: str


class HealthResponse(BaseModel):
    status: str = "ok"


# --- Endpoints ---


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe — must stay cheap and dependency-free."""
    return HealthResponse()


@app.post("/ingest", response_model=IngestResponse)
async def ingest(req: IngestRequest) -> IngestResponse:
    """Run the ingestion pipeline over the requested sources."""
    state: _State = app.state.atlas

    async with _ingest_semaphore:
        # run_pipeline is synchronous — offload to a thread so the event
        # loop stays free for other requests.
        report = await asyncio.to_thread(
            run_pipeline,
            state.settings,
            markdown_dir=req.markdown_dir,
            csv_path=req.csv_path,
            rest_client=state.rest_client,
            include_rest=req.include_rest,
        )

    state.corpus = report.corpus
    return IngestResponse(
        loaded=report.loaded,
        skipped=report.skipped,
        errors=report.errors,
        quality_issues=[
            QualityIssueOut(severity=i.severity, source=i.source, message=i.message)
            for i in report.quality_issues
        ],
        documents=len(report.corpus.documents),
        tickets=len(report.corpus.tickets),
    )


@app.get("/documents", response_model=list[DocumentSummary])
def list_documents() -> list[DocumentSummary]:
    """List documents from the most recently ingested corpus."""
    state: _State = app.state.atlas
    return [
        DocumentSummary(id=d.id, title=d.title, source_uri=d.source_uri)
        for d in state.corpus.documents
    ]
