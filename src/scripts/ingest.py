"""
Unified Ingestion Script — builds the two default LanceDB collections:

  1. latin_dictionary  ← wnkh/interpres-medieval-latin (all configs)
  2. latin_texts       ← grosenthal + tridis parallel corpora

Embeddings are generated via Modal (EmbeddingProcessor).
Vectors are stored locally in LanceDB.
"""

import asyncio

import lancedb
import modal
import pandas as pd

APP_NAME = "interpres-backend"
LANCEDB_PATH = "../../../lancedb_data"
BATCH_SIZE = 256
MAX_CONCURRENT = 10  # Modal GPU limit

# ---------------------------------------------------------------------------
# 1. Latin Dictionary — wnkh/interpres-medieval-latin (prebuilt dataset)
# ---------------------------------------------------------------------------

DICTIONARY_DATASET = "wnkh/interpres-medieval-latin"
DICTIONARY_TABLE = "latin_dictionary"


def load_dictionary_data(limit=None):
    """Load all configs from the prebuilt HF dataset."""
    from datasets import get_dataset_config_names, load_dataset

    configs = get_dataset_config_names(DICTIONARY_DATASET)
    print(f"  Configs: {configs}")

    items = []
    for config in configs:
        ds = load_dataset(DICTIONARY_DATASET, config, split="train")
        if limit:
            ds = ds.select(range(min(limit, len(ds))))

        for item in ds:
            if "metadata" not in item or item["metadata"] is None:
                item["metadata"] = {"source": config}
            elif isinstance(item.get("metadata"), dict) and "source" not in item["metadata"]:
                item["metadata"]["source"] = config
            items.append(item)

    return items


# ---------------------------------------------------------------------------
# 2. Latin Texts — external parallel corpora
# ---------------------------------------------------------------------------

TEXTS_TABLE = "latin_texts"

PARALLEL_CORPORA = [
    "grosenthal/latin_english_parallel",
    "magistermilitum/tridis_translate_la_en",
]


def load_text_data(limit=None):
    """Load Latin-English parallel corpora from HF."""
    from datasets import load_dataset

    items = []
    for dataset_name in PARALLEL_CORPORA:
        print(f"  Loading {dataset_name}...")
        try:
            ds = load_dataset(dataset_name, split="train")
        except Exception as e:
            print(f"  ⚠ Failed to load {dataset_name}: {e}")
            continue

        if limit:
            ds = ds.select(range(min(limit, len(ds))))

        for i, row in enumerate(ds):
            latin, english = _extract_parallel(row)
            if not latin:
                continue
            items.append(
                {
                    "id": f"{dataset_name.split('/')[-1]}_{i}",
                    "text": f"Latin: {latin}\nEnglish: {english}",
                    "metadata": {"source": dataset_name, "index": i},
                }
            )

    return items


def _extract_parallel(row: dict) -> tuple[str, str]:
    """Extract Latin and English text from various HF schema formats."""
    if "la" in row and "en" in row:
        return row["la"], row["en"]
    if "latin" in row and "english" in row:
        return row["latin"], row["english"]
    if "translation" in row:
        return row["translation"].get("la", ""), row["translation"].get("en", "")
    return "", ""


# ---------------------------------------------------------------------------
# Shared embedding + storage logic
# ---------------------------------------------------------------------------


async def _embed_window(service, db, table_name: str, batches: list, batch_texts: list, offset: int) -> int:
    """Embed a window of batches (≤ MAX_CONCURRENT) and store results."""
    stored = 0
    idx = 0

    async for embeddings in service.generate_embeddings.map.aio(batch_texts, return_exceptions=True):
        if isinstance(embeddings, Exception):
            print(f"  Batch {offset + idx} failed: {embeddings}")
            idx += 1
            continue

        records = []
        for j, item in enumerate(batches[idx]):
            meta = item.get("metadata", {})
            source = meta.get("source", "unknown") if isinstance(meta, dict) else "unknown"
            records.append(
                {
                    "id": item["id"],
                    "vector": embeddings[j],
                    "text": item["text"],
                    "source": source,
                    "metadata": str(meta),
                }
            )

        df = pd.DataFrame(records)
        if table_name in db.table_names():
            db.open_table(table_name).add(records)
        else:
            db.create_table(table_name, data=df)

        stored += len(records)
        idx += 1

    return stored


async def embed_and_store(db, service, table_name: str, items: list[dict]):
    """Embed items via Modal (≤10 GPUs at a time) and store in a LanceDB table."""
    if not items:
        print(f"  No items for '{table_name}', skipping.")
        return

    # Batch texts
    batches = [items[i : i + BATCH_SIZE] for i in range(0, len(items), BATCH_SIZE)]
    batch_texts = [[item["text"] for item in batch] for batch in batches]
    print(f"  {len(items)} items → {len(batches)} batches of ≤{BATCH_SIZE} (max {MAX_CONCURRENT} parallel)")

    total = 0

    # Process in windows of MAX_CONCURRENT to respect GPU limit
    for win_start in range(0, len(batches), MAX_CONCURRENT):
        win_batches = batches[win_start : win_start + MAX_CONCURRENT]
        win_texts = batch_texts[win_start : win_start + MAX_CONCURRENT]

        stored = await _embed_window(service, db, table_name, win_batches, win_texts, win_start)
        total += stored
        print(f"    ✓ {total}/{len(items)} ({min(win_start + MAX_CONCURRENT, len(batches))}/{len(batches)} batches)")

    print(f"  ✅ {table_name}: {total} records stored")
    return total


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


async def main():
    print("=" * 60)
    print("Interpres — Default Collections Ingestion")
    print("=" * 60)

    # Connect to local LanceDB
    db = lancedb.connect(LANCEDB_PATH)
    print(f"LanceDB: {LANCEDB_PATH}")

    # Drop existing tables for clean ingest
    for name in [DICTIONARY_TABLE, TEXTS_TABLE]:
        if name in db.table_names():
            db.drop_table(name)
            print(f"Dropped existing table '{name}'")

    # Get Modal embedding service
    EmbeddingProcessor = modal.Cls.from_name(APP_NAME, "EmbeddingProcessor")
    service = EmbeddingProcessor()

    # --- 1. Latin Dictionary ---
    print(f"\n{'─' * 40}")
    print(f"[1/2] {DICTIONARY_TABLE}")
    print(f"{'─' * 40}")
    dict_items = load_dictionary_data()
    await embed_and_store(db, service, DICTIONARY_TABLE, dict_items)

    # --- 2. Latin Texts ---
    print(f"\n{'─' * 40}")
    print(f"[2/2] {TEXTS_TABLE}")
    print(f"{'─' * 40}")
    text_items = load_text_data()
    await embed_and_store(db, service, TEXTS_TABLE, text_items)

    # --- Verify ---
    print(f"\n{'=' * 60}")
    print("Verification")
    print(f"{'=' * 60}")
    for name in [DICTIONARY_TABLE, TEXTS_TABLE]:
        if name in db.table_names():
            tbl = db.open_table(name)
            print(f"  {name}: {tbl.count_rows()} rows")

    query = "medieval law"
    print(f"\nTest query: '{query}'")
    query_vec = await service.generate_embeddings.remote.aio([query])
    for name in [DICTIONARY_TABLE, TEXTS_TABLE]:
        if name not in db.table_names():
            continue
        tbl = db.open_table(name)
        results = tbl.search(query_vec[0]).limit(3).to_pandas()
        print(f"\n  Top 3 from '{name}':")
        for _, row in results.iterrows():
            print(f"    [{row['source']}] {row['text'][:100]}... (dist: {row['_distance']:.4f})")

    print("\n✅ Done!")


if __name__ == "__main__":
    asyncio.run(main())
