"""Ingestion pipeline: load heterogeneous sources into one clean corpus."""

from atlas_copilot.ingest.pipeline import IngestReport, run_pipeline
from atlas_copilot.ingest.quality import QualityIssue, check_corpus
from atlas_copilot.ingest.settings import Settings
from atlas_copilot.models import Corpus

__all__ = [
    "Corpus",
    "IngestReport",
    "QualityIssue",
    "Settings",
    "check_corpus",
    "run_pipeline",
]
