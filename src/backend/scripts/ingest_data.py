import os
import asyncio
from tqdm import tqdm
import modal
from datasets import load_dataset
import requests
import json

# Keep BACKEND_DIR just in case
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BACKEND_DIR, "..", "data")

async def ingest_hf_dataset(dataset_name: str, split: str = "train", limit: int = None):
    """Ingest a Hugging Face dataset via Modal."""
    print(f"Loading dataset {dataset_name}...")
    try:
        dataset = load_dataset(dataset_name, split=split)
        if limit:
            dataset = dataset.select(range(limit))
    except Exception as e:
        print(f"Error loading dataset {dataset_name}: {e}")
        return

    print("Connecting to Modal EmbeddingProcessor...")
    try:
        EmbeddingProcessor = modal.Cls.from_name("interpres-backend", "EmbeddingProcessor")
        processor = EmbeddingProcessor()
    except Exception as e:
        print(f"Failed to connect to Modal app: {e}")
        return

    print(f"Processing {len(dataset)} items from {dataset_name}...")
    
    tasks = []
    
    for i, item in tqdm(enumerate(dataset)):
        latin_text = ""
        english_text = ""
        
        if "la" in item and "en" in item:
             latin_text = item["la"]
             english_text = item["en"]
        elif "latin" in item and "english" in item:
             latin_text = item["latin"]
             english_text = item["english"]
        elif "translation" in item:
             if "la" in item["translation"]:
                 latin_text = item["translation"]["la"]
             if "en" in item["translation"]:
                english_text = item["translation"]["en"]
        
        if not latin_text:
            continue

        content = f"Latin: {latin_text}\nEnglish: {english_text}"
        
        metadata = {
            "source": dataset_name, 
            "original_index": i,
            "chroma_collection_name": "latin_texts"
        }
        
        tasks.append(
            processor.embed_document.remote.aio(
                document_text=content,
                document_id=f"{dataset_name.split('/')[-1]}_{i}",
                metadata=metadata
            )
        )
        
        if len(tasks) >= 20: # Batch size for concurrency
            await asyncio.gather(*tasks)
            tasks = []

    if tasks:
        await asyncio.gather(*tasks)
        
    print(f"Finished ingesting {dataset_name}")

async def main():
    print("Starting data ingestion via Modal...")
    
    # 1. Grosenthal Dataset
    await ingest_hf_dataset("grosenthal/latin_english_parallel", limit=100)
    
    # 2. Tridis Dataset
    await ingest_hf_dataset("magistermilitum/tridis_translate_la_en", limit=100)
    
    print("Ingestion complete!")

if __name__ == "__main__":
    asyncio.run(main())
