"""
seed_knowledge.py
Seeds and indexes official University of Kamalia (UKM) knowledge base documents into ChromaDB.
"""

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

backend_dir = Path(__file__).resolve().parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.rag_engine import rag_engine

_SUPPORTED_EXTS = frozenset({".txt", ".pdf", ".md"})


def seed():
    sample_dir = backend_dir / "sample_data"
    if not sample_dir.exists():
        sample_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 65)
    print("  SEEDING OFFICIAL UNIVERSITY OF KAMALIA (UKM) KNOWLEDGE BASE")
    print("=" * 65)

    # Single directory pass to collect valid documents and purge any legacy sample files
    ukm_files = []
    for file_path in sorted(sample_dir.iterdir(), key=lambda p: p.name):
        if not file_path.is_file() or file_path.suffix.lower() not in _SUPPORTED_EXTS:
            continue
        try:
            content_sample = file_path.read_text(encoding="utf-8", errors="ignore")[:300].lower()
            if "veritas" in file_path.name.lower() or "veritas" in content_sample:
                print(f"[REMOVED] Deleting legacy sample file: {file_path.name}")
                file_path.unlink(missing_ok=True)
                continue
        except Exception as e:
            print(f"Warning checking {file_path.name}: {e}")
        ukm_files.append(file_path)

    if not ukm_files:
        print("[WARNING] No official UKM knowledge documents found in sample_data/. Preserving existing ChromaDB collection.")
        return

    rag_engine.reset_collection()
    print("[RESET] Cleanly purged all existing chunks and reset ChromaDB collection.")
    print(f"\n[INGESTION] Processing {len(ukm_files)} official UKM document(s)...")

    for file_path in ukm_files:
        content = file_path.read_bytes()
        chunks = rag_engine.ingest_document(file_path.name, content)
        print(f"  [OK] Ingested '{file_path.name}': {chunks} granular chunks")

    stats = rag_engine.get_stats()
    print("\n" + "-" * 65)
    print("  OFFICIAL UKM KNOWLEDGE BASE READY")
    print("-" * 65)
    print(f"  Total Granular Chunks: {stats['total_chunks']}")
    print(f"  Unique Documents:     {stats['unique_documents']}")
    print(f"  Collection Name:      {stats['collection_name']}")
    print(f"  Embedding Provider:   {stats['embedding_provider']}")
    print("=" * 65 + "\n")


if __name__ == "__main__":
    seed()
