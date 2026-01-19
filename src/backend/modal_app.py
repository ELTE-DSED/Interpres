import modal
import sys

# Define a persistent volume for ChromaDB data
# This ensures data persists across redeploys and executions
volume = modal.Volume.from_name("interpres-data", create_if_missing=True)

# Define the image with all ML dependencies
# We use a slim Debian image with Python 3.11 (required for PyTorch cu118 compatibility)
image = (
    modal.Image.debian_slim(python_version="3.11")
    # Install system dependencies for OpenCV and Paddle
    .apt_install("libgl1", "libglib2.0-0", "git", "poppler-utils")
    # Install PyTorch with CUDA 11.8 (must match PaddlePaddle's CUDA version)
    .uv_pip_install(
        "torch==2.0.1+cu118",
        "torchvision==0.15.2+cu118",
        index_url="https://download.pytorch.org/whl/cu118"
    )
    # Install PaddlePaddle GPU with CUDA 11.8
    .uv_pip_install("paddlepaddle-gpu==3.2.0", index_url="https://www.paddlepaddle.org.cn/packages/stable/cu118/")
    .uv_pip_install("paddleocr")
    # Install remaining Python packages
    .uv_pip_install(
        "transformers>=4.35.0",
        "safetensors>=0.4.0",
        "huggingface-hub>=0.19.0",
        "qwen-vl-utils>=0.0.2",
        "kraken>=5.0.0",
        "chromadb>=1.4.0",
        "sentence-transformers>=5.2.0",
        "google-genai",
    )
    # Add local code files (mounted at runtime, fast rebuilds)
    .add_local_dir(
        "src/backend", 
        remote_path="/root/src/backend",
        ignore=["**/.venv", "**__pycache__", "**/.egg-info", "**/uv.lock"]
    )
    # No need to mount local data dir anymore, we use Volume
)

app = modal.App("interpres-backend", image=image)


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=300,  # Keep container warm for 5 minutes
)
class OCRService:
    """
    OCR service with model pre-loading.
    Exposes individual OCR methods for remote execution.
    Pipeline orchestration stays local.
    """

    from typing import Any
    
    @modal.enter()
    def setup(self):
        """Pre-load PaddleOCR model."""
        import sys
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
        
        print("🚀 Pre-loading PaddleOCR...")
        from paddleocr import PaddleOCR
        self.paddle_ocr = PaddleOCR(
            ocr_version="PP-OCRv5", 
            lang='la',
            device='gpu',
            # Disable extra preprocessing for single-line manuscript images
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        print("✅ PaddleOCR loaded and ready!")
    
    @modal.method()
    def ocr(self, image_data: bytes) -> str:
        """
        Run PaddleOCR on an image.
        Returns extracted text only.
        """
        from PIL import Image
        import io
        import numpy as np
        
        
        # Assume input is bytes
        try:
            image = Image.open(io.BytesIO(image_data)).convert("RGB")
            img_array = np.array(image)
        except Exception:
             return "[PaddleOCR] Invalid image input"
        
        try:
            # Run OCR with numpy array
            result = self.paddle_ocr.predict(img_array)
            all_text = []
            
            for res in result:
                all_text.extend(res.get('rec_texts', ''))
                    
            # Join all detected text lines
            return " ".join(all_text)
            
        except Exception as e:
            print(f"[PaddleOCR] Error: {e}")
            return ""


@app.cls(
    volumes={"/data": volume},
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=300,  # Keep container warm for 5 minutes
)
class EmbeddingProcessor:
    """
    Class-based Modal function with SentenceTransformer pre-loading.
    Model is loaded once when container starts via @modal.enter().
    """
    
    MODEL_NAME = "all-MiniLM-L6-v2"
    
    @modal.enter()
    def setup(self):
        """Pre-load SentenceTransformer model."""
        import sys
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
        
        print("🚀 Pre-loading SentenceTransformer...")
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(self.MODEL_NAME)
        print("✅ SentenceTransformer loaded!")
    
    @modal.method()
    def embed_document(
        self,
        document_text: str,
        document_id: str,
        chunk_size: int = 500,
        metadata: dict = None
    ):
        """Embed a document and save to ChromaDB volume."""
        import sys
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
            
        from utils.text_processing import chunk_text
        import chromadb
        
        print(f"Embedding document {document_id}...")
        
        chunks = chunk_text(document_text, chunk_size=chunk_size)
        if not chunks:
            return {"status": "complete", "chunk_count": 0}
        
        chunk_texts = [c["text"] for c in chunks]
        embeddings = self.model.encode(chunk_texts).tolist()
        
        persistence_path = "/data/chroma_db"
        client = chromadb.PersistentClient(path=persistence_path)
        
        if not metadata or "chroma_collection_name" not in metadata:
            raise ValueError("Missing chroma_collection_name in metadata")
            
        collection_name = metadata["chroma_collection_name"]
        collection = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        
        ids = [f"{document_id}_{i}" for i in range(len(chunks))]
        metadatas = []
        for i in range(len(chunks)):
            meta = {
                "document_id": document_id,
                "chunk_index": i,
                "start_char": chunks[i]["start_char"],
                "embedding_model": self.MODEL_NAME
            }
            if metadata:
                meta.update({k: v for k, v in metadata.items() if k != "chroma_collection_name"})
            metadatas.append(meta)
            
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=chunk_texts,
            metadatas=metadatas
        )
        
        volume.commit()
        print("✅ Document embedded and saved!")
        
        return {
            "status": "complete",
            "chunk_count": len(chunks),
            "model": self.MODEL_NAME
        }
    
    @modal.method()
    def embed_text(self, text: str) -> list:
        """
        Simple text embedding without storage.
        Returns embedding vector for use by local pipeline.
        """
        return self.model.encode([text]).tolist()[0]
    
    @modal.method()
    def retrieve_context(
        self,
        query: str,
        collection_names: list,
        limit: int = 5
    ):
        """Retrieve context from ChromaDB using pre-loaded model."""
        import chromadb
        
        query_embedding = self.model.encode([query]).tolist()[0]
        client = chromadb.PersistentClient(path="/data/chroma_db")
        
        all_results = []
        for col_name in collection_names:
            try:
                collection = client.get_collection(col_name)
                results = collection.query(
                    query_embeddings=[query_embedding],
                    n_results=limit,
                    include=["documents", "metadatas", "distances"]
                )
                
                if results and results['documents']:
                    docs = results['documents'][0]
                    metadatas = results['metadatas'][0]
                    for i, doc in enumerate(docs):
                        source = metadatas[i].get("source", "Unknown") if metadatas[i] else "Unknown"
                        if col_name == "latin_dictionary": 
                            formatted = f"**[Dictionary]** {doc}" 
                        else: 
                            formatted = f"**[Source: {source}]** {doc}"
                        all_results.append(formatted)
            except Exception:
                continue
                
        return all_results



def segment_image_with_kraken(image):
    """Segment image using Kraken (subprocess). Helper for TrOCR services."""
    import tempfile
    import subprocess
    import json
    import os
    
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_image_path = os.path.join(temp_dir, "input.png")
            image.save(temp_image_path)
            
            segmentation_path = os.path.join(temp_dir, "segmentation.json")
            # Ensure kraken is in path
            result = subprocess.run(
                ["kraken", "-i", temp_image_path, segmentation_path, "segment", "-bl"],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode != 0:
                print(f"[Kraken] Segmentation warning: {result.stderr}")
                return [image]
            
            with open(segmentation_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            lines = data.get("lines", [])
            if not lines: return [image]
            
            line_images = []
            for line in lines:
                coords = line.get("boundary", [])
                if not coords: continue
                x_c = [p[0] for p in coords]
                y_c = [p[1] for p in coords]
                line_images.append(image.crop((min(x_c), min(y_c), max(x_c), max(y_c))))
            
            return line_images if line_images else [image]
    except Exception as e:
        print(f"[Kraken] Error: {e}")
        return [image]


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=300,
)
class TrOCRTridisService:
    """TrOCR Tridis Service."""
    
    @modal.enter()
    def setup(self):
        import sys
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
            
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        from safetensors.torch import load_file
        from huggingface_hub import hf_hub_download
        import torch.nn as nn
        
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"🚀 Setting up TrOCRTridisService on {self.device}...")
        
        self.processor = TrOCRProcessor.from_pretrained("magistermilitum/tridis_v2_HTR_historical_manuscripts")
        self.model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-large-handwritten")
        
        try:
            safetensors_path = hf_hub_download(repo_id="magistermilitum/tridis_v2_HTR_historical_manuscripts", filename="model.safetensors")
            state_dict = load_file(safetensors_path)
            
            # Configure vocab
            vocab_size = self.processor.tokenizer.vocab_size
            self.model.config.decoder.vocab_size = vocab_size
            self.model.config.vocab_size = vocab_size
            self.model.decoder.output_projection = nn.Linear(1024, vocab_size)
            self.model.decoder.embed_tokens = nn.Embedding(vocab_size, 1024, padding_idx=1)
            
            self.model.config.decoder_start_token_id = self.processor.tokenizer.cls_token_id
            self.model.config.pad_token_id = self.processor.tokenizer.pad_token_id
            self.model.config.eos_token_id = self.processor.tokenizer.sep_token_id
            
            self.model.load_state_dict(state_dict)
            self.model.to(self.device).eval()
            print("✅ Tridis model loaded!")
        except Exception as e:
            print(f"❌ Failed to load Tridis weights: {e}")

    @modal.method()
    def ocr(self, image_data: bytes) -> str:
        from PIL import Image
        import io
        import torch
        
        image = Image.open(io.BytesIO(image_data)).convert("RGB")
        lines = segment_image_with_kraken(image)
        
        results = []
        for line in lines:
            pixel_values = self.processor(images=line, return_tensors="pt").pixel_values.to(self.device)
            with torch.no_grad():
                generated_ids = self.model.generate(pixel_values)
            text = self.processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
            if text.strip():
                results.append(text.strip())
                
        return "\\n".join(results)


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=300,
)
class TrOCRMedievalService:
    """TrOCR Medieval Service."""
    
    @modal.enter()
    def setup(self):
        import sys
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
            
        import torch
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"🚀 Setting up TrOCRMedievalService on {self.device}...")
        
        self.processor = TrOCRProcessor.from_pretrained("medieval-data/trocr-medieval-base")
        self.model = VisionEncoderDecoderModel.from_pretrained("medieval-data/trocr-medieval-base")
        self.model.to(self.device).eval()
        print("✅ Medieval model loaded!")

    @modal.method()
    def ocr(self, image_data: bytes) -> str:
        from PIL import Image
        import io
        import torch
        
        image = Image.open(io.BytesIO(image_data)).convert("RGB")
        lines = segment_image_with_kraken(image)
        
        results = []
        for line in lines:
            pixel_values = self.processor(images=line, return_tensors="pt").pixel_values.to(self.device)
            with torch.no_grad():
                generated_ids = self.model.generate(pixel_values)
            text = self.processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
            if text.strip():
                results.append(text.strip())
                
        return "\\n".join(results)


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4", # Qwen2-VL 2B runs on T4
    timeout=600,
)
class Qwen2VLService:
    """Qwen2-VL Service."""
    
    @modal.enter()
    def setup(self):
        import torch
        from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
        
        self.device = "cuda"
        print(f"🚀 Setting up Qwen2VLService on {self.device}...")
        
        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            "medieval-data/qwen2-vl-2b-catmus",
            torch_dtype=torch.float16,
            device_map="auto"
        )
        self.processor = AutoProcessor.from_pretrained("Qwen/Qwen2-VL-2B-Instruct")
        print("✅ Qwen2-VL loaded!")

    @modal.method()
    def ocr(self, image_data: bytes) -> str:
        from PIL import Image
        import io
        from qwen_vl_utils import process_vision_info
        import torch
        
        image = Image.open(io.BytesIO(image_data)).convert("RGB")
        
        messages = [{
            "role": "user", 
            "content": [{"type": "image", "image": image}, {"type": "text", "text": "Convert this image to text."}]
        }]
        
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        
        inputs = self.processor(text=[text], images=image_inputs, videos=video_inputs, padding=True, return_tensors="pt")
        inputs = inputs.to(self.model.device)
        
        with torch.no_grad():
            generated_ids = self.model.generate(**inputs, max_new_tokens=512, do_sample=False)
            
        generated_ids_trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)]
        output = self.processor.batch_decode(generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        
        return output[0] if output else ""
