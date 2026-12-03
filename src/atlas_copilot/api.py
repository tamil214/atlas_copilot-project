"""Async FastAPI service exposing the Atlas Copilot ingestion pipeline.

Endpoints:
- ``GET  /health``      — liveness probe, always cheap.
- ``POST /ingest``      — run the pipeline over the requested sources.
- ``GET  /documents``   — list documents from the most recent corpus.
- ``POST /summarize``   — schema-validated LLM ticket summary.
- ``GET  /telemetry``   — recorded LLM token/cost telemetry.

Concurrency is bounded by ``_ingest_semaphore`` so a burst of requests
cannot overwhelm the rate-limited upstream REST source.
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from atlas_copilot.errors import LLMCostCapExceededError, LLMError, LLMTimeoutError
from atlas_copilot.ingest import Settings, run_pipeline
from atlas_copilot.llm import (
    LLMCallRecord,
    LLMClient,
    OpenAICompatibleProvider,
    TelemetryStore,
    TicketSummary,
    ticket_summary_prompt,
)
from atlas_copilot.models import Corpus


class _State:
    """Mutable service state: settings, clients, corpus, LLM, telemetry."""

    def __init__(self) -> None:
        self.settings = Settings()
        self.rest_client = httpx.Client(base_url=self.settings.rest_base_url)
        self.corpus = Corpus()
        self.telemetry = TelemetryStore(self.settings.llm_telemetry_path)
        self.llm_http_client: httpx.AsyncClient | None = None
        self.llm_client: LLMClient | None = None
        self._configure_llm()

    def _configure_llm(self) -> None:
        if self.settings.llm_provider == "disabled":
            return
        if self.settings.llm_api_key is None and self.settings.llm_base_url is None:
            return
        base_url = self.settings.llm_base_url or "https://api.openai.com/v1"
        self.llm_http_client = httpx.AsyncClient(
            base_url=base_url,
            timeout=self.settings.llm_timeout_seconds,
        )
        provider = OpenAICompatibleProvider(
            self.llm_http_client,
            api_key=self.settings.llm_api_key,
            model=self.settings.llm_model,
        )
        self.llm_client = LLMClient(provider, self.settings, self.telemetry)

    async def aclose(self) -> None:
        self.rest_client.close()
        if self.llm_http_client is not None:
            await self.llm_http_client.aclose()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.atlas = _State()
    yield
    await app.state.atlas.aclose()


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


class SummarizeRequest(BaseModel):
    ticket_id: str = Field(min_length=1, max_length=64)


class SummarizeResponse(BaseModel):
    ticket_id: str
    summary: TicketSummary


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


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(req: SummarizeRequest) -> SummarizeResponse:
    """Summarize a ticket with schema-validated, cost-bounded LLM output."""
    state: _State = app.state.atlas
    ticket = next((t for t in state.corpus.tickets if t.id == req.ticket_id), None)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"ticket {req.ticket_id!r} not found")
    if state.llm_client is None:
        raise HTTPException(status_code=503, detail="LLM provider is not configured")

    try:
        summary = await state.llm_client.complete_structured(
            ticket_summary_prompt(ticket),
            TicketSummary,
            ticket_id=ticket.id,
        )
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMCostCapExceededError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return SummarizeResponse(ticket_id=ticket.id, summary=summary)


@app.get("/telemetry", response_model=list[LLMCallRecord])
def list_telemetry() -> list[LLMCallRecord]:
    """Return recorded LLM token/cost telemetry."""
    state: _State = app.state.atlas
    return state.telemetry.records
