import os
import sys
import json
import requests
import asyncio
from typing import List, Dict, Any
from tqdm import tqdm

# Set HF_HOME to a local directory to avoid permission issues
# Must be set before importing datasets or transformers
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BACKEND_DIR, "..", "data") # src/data
# HF_CACHE_DIR = os.path.join(DATA_DIR, "hf_cache")
# os.makedirs(HF_CACHE_DIR, exist_ok=True)
# HF_HOME handled by environment variable or default
# os.environ["HF_HOME"] = "~/.cache/huggingface"

# Add parent directory to path to import backend modules
sys.path.append(BACKEND_DIR)

from services.rag_services import get_rag_service, ChromaDBRAGService
from datasets import load_dataset
from services.embeddings import get_embedding_service

# Configuration
CHROMA_BATCH_SIZE = 100 # Batch size for adding to ChromaDB
CHUNK_SIZE = 512       # Token chunk size approx
CHUNK_OVERLAP = 50     # Overlap tokens

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Simple word-based chunking."""
    words = text.split()
    chunks = []
    if len(words) <= chunk_size:
        return [text]
    
    for i in range(0, len(words), chunk_size - overlap):
        chunk = " ".join(words[i : i + chunk_size])
        chunks.append(chunk)
    return chunks

async def ingest_hf_dataset(dataset_name: str, split: str = "train", limit: int = None):
    """Ingest a Hugging Face dataset."""
    print(f"Loading dataset {dataset_name}...")
    try:
        dataset = load_dataset(dataset_name, split=split)
        if limit:
            dataset = dataset.select(range(limit))
    except Exception as e:
        print(f"Error loading dataset {dataset_name}: {e}")
        return

    rag_service = get_rag_service("chromadb")
    if not isinstance(rag_service, ChromaDBRAGService):
        print("RAG Service is not ChromaDBRAGService")
        return

    collection = rag_service.client.get_or_create_collection("latin_texts")
    
    print(f"Processing {len(dataset)} items from {dataset_name}...")
    
    batch_docs = []
    batch_metadatas = []
    batch_ids = []
    
    for i, item in tqdm(enumerate(dataset)):
        # Handle different dataset structures
        latin_text = ""
        english_text = ""
        
        # Structure for grosenthal/latin_english_parallel
        if "la" in item and "en" in item:
             latin_text = item["la"]
             english_text = item["en"]
        # Structure for magistermilitum/tridis_translate_la_en
        elif "latin" in item and "english" in item:
             latin_text = item["latin"]
             english_text = item["english"]
        # Generic parallel structure often used
        elif "translation" in item:
             if "la" in item["translation"]:
                 latin_text = item["translation"]["la"]
             if "en" in item["translation"]:
                english_text = item["translation"]["en"]
        
        if not latin_text:
            continue

        # Create chunk (small texts might just be one chunk)
        # For translation pairs, we might format them together for context
        # "Latin: [text] English: [text]" to help the model understand meaning
        content = f"Latin: {latin_text}\nEnglish: {english_text}"
        
        batch_docs.append(content)
        batch_metadatas.append({"source": dataset_name, "original_index": i})
        batch_ids.append(f"{dataset_name}_{i}")
        
        if len(batch_docs) >= CHROMA_BATCH_SIZE:
             # Embed and add
             # We rely on ChromaDB's built-in embedding calling our custom embedding function via the service if configured, 
             # OR we manually embed. 
             # Our ChromaDBRAGService uses get_embedding_service() but doesn't set it as the ef for the collection logic in the script.
             # Better: Manually embed here for batch control.
             
             embeddings = get_embedding_service().embed_documents(batch_docs)
             
             collection.add(
                 documents=batch_docs,
                 embeddings=embeddings,
                 metadatas=batch_metadatas,
                 ids=batch_ids
             )
             
             batch_docs = []
             batch_metadatas = []
             batch_ids = []

    # Final batch
    if batch_docs:
        embeddings = get_embedding_service().embed_documents(batch_docs)
        collection.add(
             documents=batch_docs,
             embeddings=embeddings,
             metadatas=batch_metadatas,
             ids=batch_ids
        )
    print(f"Finished ingesting {dataset_name}")

async def ingest_lewis_short():
    """Ingest Lewis & Short dictionary from GitHub JSON."""
    urls = [
        "https://raw.githubusercontent.com/IohannesArnold/lewis-short-json/master/lewis_short.json",
        "https://raw.githubusercontent.com/IohannesArnold/lewis-short-json/main/lewis_short.json"
    ]
    
    local_path = os.path.join(DATA_DIR, "lewis_short.json")
    data = {}
    
    try:
        # Check if file exists locally to avoid re-downloading large file
        if os.path.exists(local_path):
             print(f"Loading dictionary from local file {local_path}...")
             with open(local_path, "r") as f:
                 data = json.load(f)
        else:
             print("Downloading Lewis & Short dictionary...")
             response = None
             for url in urls:
                 print(f"Trying {url}...")
                 response = requests.get(url)
                 if response.status_code == 200:
                     print(f"Success downloading from {url}")
                     break
                 print(f"Failed with {response.status_code}")
             
             if not response or response.status_code != 200:
                 print("Failed to download dictionary from all URLs.")
                 return
                 
             data = response.json()
             # Cache it
             with open(local_path, "w") as f:
                 json.dump(data, f)
    except Exception as e:
        print(f"Error loading dictionary: {e}")
        return

    rag_service = get_rag_service("chromadb")
    if not isinstance(rag_service, ChromaDBRAGService):
        return

    collection = rag_service.client.get_or_create_collection("latin_dictionary")
    
    print(f"Processing dictionary entries...")
    
    batch_docs = []
    batch_metadatas = []
    batch_ids = []
    
    # Structure of json is likely { "key": entry } or list of entries. 
    # Based on repo, it seems to be a dictionary where keys are headwords.
    
    count = 0
    for headword, entry in tqdm(data.items()):
        # Extract definition. Structure varies but typically has 'defs' or 'senses'.
        # Assuming simple extraction for now - will need refinement based on exact JSON structure
        # If entry is just a string or list of strings
        definition = str(entry)
        
        content = f"Word: {headword}\nDefinition: {definition}"
        
        batch_docs.append(content)
        batch_metadatas.append({"source": "Lewis & Short", "headword": headword})
        batch_ids.append(f"ls_{headword}_{count}")
        count += 1
        
        if len(batch_docs) >= CHROMA_BATCH_SIZE:
             embeddings = get_embedding_service().embed_documents(batch_docs)
             collection.add(
                 documents=batch_docs,
                 embeddings=embeddings,
                 metadatas=batch_metadatas,
                 ids=batch_ids
             )
             batch_docs = []
             batch_metadatas = []
             batch_ids = []
             
    if batch_docs:
        embeddings = get_embedding_service().embed_documents(batch_docs)
        collection.add(
             documents=batch_docs,
             embeddings=embeddings,
             metadatas=batch_metadatas,
             ids=batch_ids
        )
    print("Finished ingesting Dictionary")

async def main():
    if not os.getenv("GOOGLE_API_KEY"):
        print("ERROR: GOOGLE_API_KEY environment variable not set.")
        print("Please run with: GOOGLE_API_KEY=your_key uv run python src/backend/scripts/ingest_data.py")
        return

    print("Starting data ingestion...")
    
    # 1. Grosenthal Dataset
    await ingest_hf_dataset("grosenthal/latin_english_parallel", limit=100)
    
    # 2. Tridis Dataset
    await ingest_hf_dataset("magistermilitum/tridis_translate_la_en", limit=100)
    
    # 3. Lewis & Short
    # await ingest_lewis_short()
    
    print("Ingestion complete!")

if __name__ == "__main__":
    asyncio.run(main())
