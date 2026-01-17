import chromadb
import os

def check_chroma():
    print("--- Inspecting ChromaDB ---")
    path = "./data/chroma_db"
    if not os.path.exists(path):
        print(f"Path {path} does not exist.")
        return

    client = chromadb.PersistentClient(path=path)
    try:
        cols = client.list_collections()
        print(f"Found {len(cols)} collections.")
        for col in cols:
            print(f"\nCollection: {col.name}")
            print(f"Count: {col.count()}")
            if col.count() > 0:
                peek = col.peek(limit=1)
                if len(peek['embeddings']) > 0:
                    dim = len(peek['embeddings'][0])
                    print(f"** Dimension: {dim} **")
                    if dim == 1024:
                        print("-> Matches BGE-M3 (1024)")
                    elif dim == 768:
                        print("-> Matches Gemini Text-004 (768)")
                    elif dim == 3072:
                         print("-> Matches Gemini Embedding-001 (3072)")
                    else:
                        print(f"-> Unknown dimension: {dim}")
                else:
                    print("No embeddings found in peek.")
            else:
                print("Empty collection.")
                
    except Exception as e:
        print(f"Error inspecting Chroma: {e}")

if __name__ == "__main__":
    check_chroma()
