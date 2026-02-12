"""
Hybrid Ingestion Script
- Loads data from Hugging Face
- Generates embeddings via Modal (EmbeddingProcessor)
- Stores vectors locally in LanceDB
"""
import asyncio

import lancedb
import modal
import pandas as pd

APP_NAME = "interpres-backend"
DATASET_NAME = "wnkh/interpres-medieval-latin"
LANCEDB_PATH = "./lancedb_data"
TABLE_NAME = "vectors"
BATCH_SIZE = 256


def load_data(limit=None):
    """Load data from Hugging Face Dataset."""
    from datasets import get_dataset_config_names, load_dataset

    configs = get_dataset_config_names(DATASET_NAME)
    print(f"Found configs: {configs}")

    all_data = []
    for config in configs:
        print(f"Loading config: {config}")
        ds = load_dataset(DATASET_NAME, config, split="train")

        if limit:
            ds = ds.select(range(min(limit, len(ds))))

        for item in ds:
            if "metadata" not in item or item["metadata"] is None:
                item["metadata"] = {"source": config}
            elif isinstance(item.get("metadata"), dict) and "source" not in item["metadata"]:
                item["metadata"]["source"] = config
            all_data.append(item)

    print(f"Loaded {len(all_data)} records.")
    return all_data


async def main():
    # 1. Load data
    print("Loading data from Hugging Face...")
    all_data = load_data()
    if not all_data:
        print("No data found.")
        return

    print(f"Total items: {len(all_data)}")

    # 2. Connect to local LanceDB
    db = lancedb.connect(LANCEDB_PATH)
    print(f"Connected to LanceDB at {LANCEDB_PATH}")

    # Drop existing table for clean ingest
    if TABLE_NAME in db.table_names():
        db.drop_table(TABLE_NAME)
        print(f"Dropped existing table '{TABLE_NAME}'")

    # 3. Batch texts for Modal embedding
    batches = [all_data[i : i + BATCH_SIZE] for i in range(0, len(all_data), BATCH_SIZE)]
    batch_texts = [[item["text"] for item in batch] for batch in batches]
    print(f"Prepared {len(batches)} batches of ≤{BATCH_SIZE}")

    # 4. Get Modal handle
    EmbeddingProcessor = modal.Cls.from_name(APP_NAME, "EmbeddingProcessor")
    service = EmbeddingProcessor()

    # 5. Generate embeddings in parallel via Modal, write locally
    total = 0
    print("Starting parallel embedding generation via Modal...")

    batch_idx = 0
    async for embeddings in service.generate_embeddings.map.aio(batch_texts, return_exceptions=True):
        if isinstance(embeddings, Exception):
            print(f"Batch {batch_idx} failed: {embeddings}")
            batch_idx += 1
            continue

        items = batches[batch_idx]
        records = []
        for j, item in enumerate(items):
            meta = item.get("metadata", {})
            source = meta.get("source", "unknown") if isinstance(meta, dict) else "unknown"
            records.append({
                "id": item["id"],
                "vector": embeddings[j],
                "text": item["text"],
                "source": source,
                "metadata": str(meta),
            })

        df = pd.DataFrame(records)

        if TABLE_NAME in db.table_names():
            db.open_table(TABLE_NAME).add(records)
        else:
            db.create_table(TABLE_NAME, data=df)

        total += len(records)
        batch_idx += 1
        if batch_idx % 5 == 0:
            print(f"  ✓ {total}/{len(all_data)} ingested ({batch_idx}/{len(batches)} batches)")

    print(f"\n✅ Ingestion complete! {total} records stored in {LANCEDB_PATH}")

    # 6. Verify
    tbl = db.open_table(TABLE_NAME)
    print(f"Table rows: {tbl.count_rows()}")

    query = "medieval law"
    print(f"\nTest query: '{query}'")
    query_vec = await service.generate_embeddings.remote.aio([query])
    results = tbl.search(query_vec[0]).limit(3).to_pandas()

    print("Top 3 Results:")
    for _, row in results.iterrows():
        print(f"  [{row['source']}] {row['text'][:100]}... (dist: {row['_distance']:.4f})")


if __name__ == "__main__":
    asyncio.run(main())
