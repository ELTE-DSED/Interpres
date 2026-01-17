import os
import asyncio
from services.embeddings import get_embedding_service

async def test_key():
    print("Testing Gemini API Key...")
    service = get_embedding_service()
    try:
        embedding = service.embed_query("Test query")
        if embedding and len(embedding) > 0:
            print(f"SUCCESS: Generated embedding of length {len(embedding)}")
        else:
            print("FAILURE: Empty embedding returned")
    except Exception as e:
        print(f"FAILURE: {e}")

if __name__ == "__main__":
    asyncio.run(test_key())
