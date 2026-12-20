"""Keep uploads, the document registry and Chroma on one durable volume."""
import os
from pathlib import Path


def storage_root():
    value = os.getenv("STUDIO_RAG_ROOT")
    if value is None:
        return Path(__file__).resolve().parent
    root = Path(value)
    if not root.is_absolute():
        raise RuntimeError("STUDIO_RAG_ROOT must be an absolute path.")
    if not ((root / "uploads").is_dir()
            and (root / "data/documents.sqlite3").is_file()
            and (root / "data/chroma/chroma.sqlite3").is_file()):
        raise RuntimeError("Incomplete RAG volume. Restore uploads, registry and Chroma before startup.")
    return root.resolve()


def check_local_removals(deleted):
    if deleted and "STUDIO_RAG_ROOT" in os.environ:
        raise RuntimeError("Registered uploads are missing on the RAG volume. Reconciliation stopped.")
