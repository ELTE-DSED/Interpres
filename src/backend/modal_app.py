import sys

import modal

# Define a persistent volume for model data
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
    .uv_pip_install(
        "paddlepaddle-gpu==3.2.0", 
        index_url="https://www.paddlepaddle.org.cn/packages/stable/cu118/"
    )
    .uv_pip_install("paddleocr")
    # Install remaining Python packages
    .uv_pip_install(
        "transformers>=4.35.0",
        "accelerate",
        "huggingface-hub",
        "qwen-vl-utils",
        "sentence-transformers",
        "kraken",
        "google-genai",
    )
    # Add local code files (mounted at runtime, fast rebuilds)
    .add_local_dir(
        "src/backend",
        remote_path="/root/src/backend",
        ignore=["**/.venv", "**__pycache__", "**/.egg-info", "**/uv.lock"],
    )
)

app = modal.App("interpres-backend", image=image)


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=60,  # Keep container warm for 60 seconds
)
class PaddleOCRService:
    @modal.enter()
    def setup(self):
        """Pre-load PaddleOCR model."""
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")

        print("🚀 Pre-loading PaddleOCR...")
        from paddleocr import PaddleOCR

        self.paddle_ocr = PaddleOCR(
            ocr_version="PP-OCRv5",
            lang="la",
            device="gpu",
            # Disable extra preprocessing for single-line manuscript images
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        print("PaddleOCR loaded and ready!")

    @modal.method()
    def ocr(self, image_data: bytes) -> list[str]:
        """
        Run PaddleOCR on an image.
        Returns list of detected text lines.
        """
        import io

        import numpy as np
        from PIL import Image

        # Assume input is bytes
        try:
            image = Image.open(io.BytesIO(image_data)).convert("RGB")
            img_array = np.array(image)
        except Exception:
            return ["[PaddleOCR] Invalid image input"]

        try:
            # Run OCR with numpy array
            result = self.paddle_ocr.predict(img_array)
            all_text = []

            for res in result:
                all_text.extend(res.get("rec_texts", []))

            return [t for t in all_text if t.strip()]

        except Exception as e:
            print(f"[PaddleOCR] Error: {e}")
            return []


@app.cls(
    volumes={"/data": volume},
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=60,  # Keep container warm for 60 seconds
)
class EmbeddingProcessor:

    MODEL_NAME = "all-MiniLM-L6-v2"

    @modal.enter()
    def setup(self):
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(self.MODEL_NAME)
        print(f"✅ {self.MODEL_NAME} loaded")

    @modal.method()
    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self.model.encode(texts).tolist()


@app.cls(
    volumes={"/data": volume},
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    timeout=300,
    scaledown_window=60,
)
class CrossEncoderReranker:
    """Cross-encoder for re-ranking retrieved candidates. Runs on CPU."""

    MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    @modal.enter()
    def setup(self):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(self.MODEL_NAME)

    @modal.method()
    def rerank(self, query: str, documents: list[str]) -> list[float]:
        """Score query-document pairs. Returns relevance scores (higher = better)."""
        if not documents:
            return []
        pairs = [[query, doc] for doc in documents]
        scores = self.model.predict(pairs)
        return scores.tolist()

def segment_image_with_kraken(image):
    """
    Segment image using Kraken 6.x (Python API).
    Helper for TrOCR services.
    Returns list of cropped line images or [image] on failure.
    """
    try:
        from kraken import binarization, pageseg

        # 1. Grayscale
        gray = image.convert("L")
        # 2. Binarize
        binary = binarization.nlbin(gray)
        # 3. Segment
        seg = pageseg.segment(binary)

        if not seg.lines:
            return [image]

        line_images = []
        for line in seg.lines:
            # Case 1: BBoxLine (most common in Kraken 6.x)
            if hasattr(line, "bbox") and line.bbox:
                x0, y0, x1, y1 = line.bbox
            # Case 2: Polygon Line
            elif hasattr(line, "boundary") and line.boundary:
                x_coords = [p[0] for p in line.boundary]
                y_coords = [p[1] for p in line.boundary]
                x0, y0, x1, y1 = min(x_coords), min(y_coords), max(x_coords), max(y_coords)
            else:
                continue

            cropped = image.crop((int(x0), int(y0), int(x1), int(y1)))
            line_images.append(cropped)

        return line_images if line_images else [image]

    except Exception as e:
        print(f"[Kraken] Error: {e}")
        return [image]


@app.cls(
    gpu="T4",
    timeout=600,
    scaledown_window=60,
)
class TrOCRTridisService:
    """TrOCR Tridis Service."""

    @modal.enter()
    def setup(self):
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")

        import torch
        import torch.nn as nn
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.processor = TrOCRProcessor.from_pretrained("magistermilitum/tridis_v2_HTR_historical_manuscripts")
        self.model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-large-handwritten")

        try:
            safetensors_path = hf_hub_download(
                repo_id="magistermilitum/tridis_v2_HTR_historical_manuscripts", filename="model.safetensors"
            )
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
            print("Tridis model loaded!")
        except Exception as e:
            print(f"Failed to load Tridis weights: {e}")

    @modal.method()
    def ocr(self, image_data: bytes) -> list[str]:
        import io

        import torch
        from PIL import Image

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

        return results


@app.cls(
    gpu="T4",
    timeout=600,
    scaledown_window=60,
)
class TrOCRMedievalService:
    """TrOCR Medieval Service."""

    @modal.enter()
    def setup(self):
        if "/root/src/backend" not in sys.path:
            sys.path.insert(0, "/root/src/backend")

        import torch

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Setting up TrOCRMedievalService on {self.device}...")

        # Initial load (default to base)
        self.loaded_model_id = "trocr-medieval-base"
        self._load_model(self.loaded_model_id)

    def _load_model(self, model_id: str):
        """Helper to load/swap text model."""
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel

        print(f"Loading model: {model_id}...")
        repo_id = f"medieval-data/{model_id}"
        try:
            self.processor = TrOCRProcessor.from_pretrained(repo_id)
            self.model = VisionEncoderDecoderModel.from_pretrained(repo_id)
            self.model.to(self.device).eval()
            self.loaded_model_id = model_id
            print(f"Loaded {model_id}")
        except Exception as e:
            print(f"Failed to load {model_id}: {e}")
            # Fallback to base if failed and not already base
            if model_id != "trocr-medieval-base":
                print("Falling back to base model...")
                self._load_model("trocr-medieval-base")

    @modal.method()
    def ocr(self, image_data: bytes, model_id: str = "trocr-medieval-base") -> list[str]:
        import io

        import torch
        from PIL import Image

        # Check if we need to swap models
        if model_id != self.loaded_model_id:
            print(f"Swapping model from {self.loaded_model_id} to {model_id}")
            self._load_model(model_id)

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

        return results


@app.cls(
    gpu="T4",
    timeout=600,
    scaledown_window=60,
)
class Qwen2VLService:
    """Qwen2-VL Service."""

    @modal.enter()
    def setup(self):
        import torch
        from transformers import AutoProcessor, Qwen2VLForConditionalGeneration

        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            "medieval-data/qwen2-vl-2b-catmus", torch_dtype=torch.float16, device_map="auto"
        )
        self.processor = AutoProcessor.from_pretrained("Qwen/Qwen2-VL-2B-Instruct")
        print("Qwen2-VL loaded!")

    @modal.method()
    def ocr(self, image_data: bytes) -> list[str]:
        import base64
        import io

        import torch
        from PIL import Image
        from qwen_vl_utils import process_vision_info

        image = Image.open(io.BytesIO(image_data)).convert("RGB")
        lines = segment_image_with_kraken(image)

        if not lines:
            return []

        # Prepare all line messages in one batch
        all_messages = []
        for line_img in lines:
            buffered = io.BytesIO()
            line_img.save(buffered, format="JPEG")
            img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
            image_url = f"data:image/jpeg;base64,{img_str}"

            all_messages.append(
                [
                    {
                        "role": "user",
                        "content": [
                            {"type": "image", "image": image_url},
                            {"type": "text", "text": "Convert this image to text."},
                        ],
                    }
                ]
            )

        # Batch tokenize
        texts = [
            self.processor.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
            for msgs in all_messages
        ]
        all_image_inputs = []
        for msgs in all_messages:
            img_inputs, _ = process_vision_info(msgs)
            all_image_inputs.extend(img_inputs)

        inputs = self.processor(text=texts, images=all_image_inputs, padding=True, return_tensors="pt")
        inputs = inputs.to(self.model.device)

        # Single batch generation
        with torch.no_grad():
            generated_ids = self.model.generate(**inputs, max_new_tokens=512, do_sample=False)

        generated_ids_trimmed = [
            out_ids[len(in_ids) :] for in_ids, out_ids in zip(inputs.input_ids, generated_ids, strict=False)
        ]
        outputs = self.processor.batch_decode(
            generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )

        return [text.strip() for text in outputs if text.strip()]


@app.cls(
    secrets=[modal.Secret.from_dotenv(path="src/backend/.env")],
    gpu="T4",
    timeout=600,
    scaledown_window=60,
)
class ByT5CorrectionService:
    """ByT5 OCR Correction Service — fixes OCR errors at character/byte level."""

    DEFAULT_MODEL = "wnkh/byt5-ocr-correction-3-Feb"
    MAX_LENGTH = 512
    NUM_BEAMS = 4

    @modal.enter()
    def setup(self):
        self.device = "cuda"
        self.loaded_model_id = None
        self.tokenizer = None
        self.model = None

    def _load_model(self, repo_id: str):
        import os

        from transformers import AutoTokenizer, T5ForConditionalGeneration

        token = os.environ.get("HF_TOKEN")
        print(f"Loading ByT5 model: {repo_id}...")
        self.tokenizer = AutoTokenizer.from_pretrained(repo_id, token=token)
        self.model = T5ForConditionalGeneration.from_pretrained(repo_id, token=token)
        self.model.to(self.device).eval()
        self.loaded_model_id = repo_id
        print(f"ByT5 model loaded: {repo_id}")

    @modal.method()
    def correct(self, texts: list[str], model_id: str = "") -> list[str]:
        """Batch-correct OCR errors in the given texts."""
        import torch

        if not texts:
            return []

        # Swap model if needed
        target = model_id or self.DEFAULT_MODEL
        if target != self.loaded_model_id:
            self._load_model(target)

        input_texts = [f"correct: {t}" for t in texts]
        inputs = self.tokenizer(
            input_texts,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=self.MAX_LENGTH,
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        with torch.no_grad():
            generated_ids = self.model.generate(
                inputs["input_ids"],
                attention_mask=inputs["attention_mask"],
                max_length=self.MAX_LENGTH,
                num_beams=self.NUM_BEAMS,
                early_stopping=True,
                do_sample=False,
            )

        return [self.tokenizer.decode(ids, skip_special_tokens=True).strip() for ids in generated_ids]
