"""
OCR Service implementations.
Includes Local and API-based providers.
TrOCR services include integrated Kraken line segmentation.
"""
import os
import io
import base64
import tempfile
import subprocess
import json
import logging
from typing import Any, Optional, List, Dict, Tuple
from PIL import Image
from interfaces import OCRInterface
from device import get_device, get_device_for_paddle

logger = logging.getLogger(__name__)


def segment_image_with_kraken(image: Image.Image) -> List[Image.Image]:
    """
    Segment an image into individual text lines using Kraken.
    
    Args:
        image: PIL Image to segment
        
    Returns:
        List of cropped line images. Returns [image] if segmentation fails.
    """
    try:
        # Create temp directory for segmentation
        with tempfile.TemporaryDirectory() as temp_dir:
            # Save image to temp file
            temp_image_path = os.path.join(temp_dir, "input.png")
            image.save(temp_image_path)
            
            # Run Kraken segmentation
            segmentation_path = os.path.join(temp_dir, "segmentation.json")
            result = subprocess.run(
                ["kraken", "-i", temp_image_path, segmentation_path, "segment", "-bl"],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode != 0:
                print(f"[Kraken] Segmentation warning: {result.stderr}")
                return [image]  # Fall back to full image
            
            # Load segmentation results
            with open(segmentation_path, "r", encoding="utf-8") as f:
                segmentation_data = json.load(f)
            
            # Extract line images
            lines = segmentation_data.get("lines", [])
            if not lines:
                return [image]
            
            line_images = []
            for line in lines:
                coords = line.get("boundary", [])
                if not coords:
                    continue
                    
                x_coords = [pt[0] for pt in coords]
                y_coords = [pt[1] for pt in coords]
                
                left = int(min(x_coords))
                right = int(max(x_coords))
                top = int(min(y_coords))
                bottom = int(max(y_coords))
                
                # Crop line from image
                cropped = image.crop((left, top, right, bottom))
                line_images.append(cropped)
            
            return line_images if line_images else [image]
            
    except FileNotFoundError:
        print("[Kraken] Not installed. Processing full image. Install with: pip install kraken")
        return [image]
    except subprocess.TimeoutExpired:
        print("[Kraken] Segmentation timeout. Processing full image.")
        return [image]
    except Exception as e:
        print(f"[Kraken] Segmentation error: {e}. Processing full image.")
        return [image]


class TrOCRTridisService(OCRInterface):
    """TrOCR Tridis v2 - Historical manuscripts OCR with automatic line segmentation."""
    def __init__(self):
        self.model_id = "magistermilitum/tridis_v2_HTR_historical_manuscripts"
        self.base_model = "microsoft/trocr-large-handwritten"
        self._model = None
        self._processor = None
    
    def _load_model(self):
        """Lazy load model with custom weights."""
        if self._model is None:
            import torch
            import torch.nn as nn
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel
            from safetensors.torch import load_file
            from huggingface_hub import hf_hub_download
            
            logger.info(f"Loading TrOCR Tridis model (this may take a while on first run)...")
            print("[TrOCR Tridis] Loading model... (downloading from HuggingFace if not cached)")
            
            # Load processor from custom repo
            self._processor = TrOCRProcessor.from_pretrained(self.model_id)
            
            # Load base model
            self._model = VisionEncoderDecoderModel.from_pretrained(self.base_model)
            
            # Download custom weights
            safetensors_path = hf_hub_download(repo_id=self.model_id, filename="model.safetensors")
            state_dict = load_file(safetensors_path)
            
            # Configure for custom vocabulary
            vocab_size = self._processor.tokenizer.vocab_size
            self._model.config.decoder.vocab_size = vocab_size
            self._model.config.vocab_size = vocab_size
            self._model.decoder.output_projection = nn.Linear(1024, vocab_size)
            self._model.decoder.embed_tokens = nn.Embedding(vocab_size, 1024, padding_idx=1)
            
            # Set special tokens
            self._model.config.decoder_start_token_id = self._processor.tokenizer.cls_token_id
            self._model.config.pad_token_id = self._processor.tokenizer.pad_token_id
            self._model.config.eos_token_id = self._processor.tokenizer.sep_token_id
            
            self._model.load_state_dict(state_dict)
            
            device = get_device()
            self._model.to(device)
            self._model.eval()
            logger.info(f"TrOCR Tridis model loaded successfully on {device}")
            print(f"[TrOCR Tridis] Model loaded successfully on {device}!")
    
    def _process_single_line(self, line_image: Image.Image) -> str:
        """Process a single line image."""
        import torch
        device = next(self._model.parameters()).device
        pixel_values = self._processor(images=line_image, return_tensors="pt").pixel_values.to(device)
        
        with torch.no_grad():
            generated_ids = self._model.generate(pixel_values)
        
        return self._processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
    
    async def process_image(self, image_input: Any) -> str:
        import torch
        from PIL import Image
        self._load_model()
        
        # Convert bytes to PIL Image
        if isinstance(image_input, bytes):
            image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, Image.Image):
            image = image_input.convert("RGB")
        else:
            return "[TrOCR Tridis] Invalid image input"
        
        # Segment image into lines
        line_images = segment_image_with_kraken(image)
        
        # Process each line
        results = []
        for line_img in line_images:
            text = self._process_single_line(line_img)
            if text.strip():
                results.append(text.strip())
        
        return "\n".join(results)


class TrOCRMedievalService(OCRInterface):
    """TrOCR finetuned for medieval Latin manuscripts with automatic line segmentation."""
    
    DEFAULT_VARIANT = "trocr-medieval-base"
    
    def __init__(self, variant: Optional[str] = None):
        self.variant = variant or self.DEFAULT_VARIANT
        self.model_id = f"medieval-data/{self.variant}"
        self._model = None
        self._processor = None
    
    def _load_model(self):
        """Lazy load model."""
        if self._model is None:
            import torch
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel
            
            logger.info(f"Loading TrOCR Medieval ({self.variant}) model...")
            print(f"[TrOCR Medieval] Loading {self.variant}... (downloading from HuggingFace if not cached)")
            
            self._processor = TrOCRProcessor.from_pretrained(self.model_id)
            self._model = VisionEncoderDecoderModel.from_pretrained(self.model_id)
            
            device = get_device()
            self._model.to(device)
            self._model.eval()
            
            logger.info(f"TrOCR Medieval ({self.variant}) loaded successfully on {device}")
            print(f"[TrOCR Medieval] Model loaded successfully on {device}!")
    
    def _process_single_line(self, line_image: Image.Image) -> str:
        """Process a single line image."""
        import torch
        device = next(self._model.parameters()).device
        pixel_values = self._processor(images=line_image, return_tensors="pt").pixel_values.to(device)
        
        with torch.no_grad():
            generated_ids = self._model.generate(pixel_values)
        
        return self._processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
    
    async def process_image(self, image_input: Any) -> str:
        import torch
        from PIL import Image
        self._load_model()
        
        # Convert bytes to PIL Image
        if isinstance(image_input, bytes):
            image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, Image.Image):
            image = image_input.convert("RGB")
        else:
            return "[TrOCR Medieval] Invalid image input"
        
        # Segment image into lines
        line_images = segment_image_with_kraken(image)
        
        # Process each line
        results = []
        for line_img in line_images:
            text = self._process_single_line(line_img)
            if text.strip():
                results.append(text.strip())
        
        return "\n".join(results)


class Qwen2VLCATMuSService(OCRInterface):
    """Qwen2-VL CATMuS - Vision-language model for OCR (handles full pages)."""
    def __init__(self):
        self.model_id = "medieval-data/qwen2-vl-2b-catmus"
        self.processor_id = "Qwen/Qwen2-VL-2B-Instruct"
        self._model = None
        self._processor = None
    
    def _load_model(self):
        """Lazy load model."""
        if self._model is None:
            import torch
            from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
            
            self._model = Qwen2VLForConditionalGeneration.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16 if get_device().type == 'cuda' else torch.float32,
                device_map="auto"
            )
            self._processor = AutoProcessor.from_pretrained(self.processor_id)
    
    async def process_image(self, image_input: Any) -> str:
        import torch
        from PIL import Image
        self._load_model()
        
        try:
            from qwen_vl_utils import process_vision_info
        except ImportError:
            return "[Qwen2-VL] qwen-vl-utils not installed. Run: pip install qwen-vl-utils"
        
        # Convert bytes to PIL Image
        if isinstance(image_input, bytes):
            image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, Image.Image):
            image = image_input.convert("RGB")
        else:
            return "[Qwen2-VL] Invalid image input"
        
        messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": "Convert this image to text."}]}]
        
        text = self._processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = process_vision_info(messages)
        
        inputs = self._processor(text=[text], images=image_inputs, videos=video_inputs, padding=True, return_tensors="pt")
        inputs = inputs.to(self._model.device)
        
        with torch.no_grad():
            generated_ids = self._model.generate(**inputs, max_new_tokens=512, do_sample=False)
        
        generated_ids_trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)]
        output = self._processor.batch_decode(generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        
        return output[0] if output else ""


class PaddleOCRService(OCRInterface):
    """PaddleOCR - Fast traditional OCR (handles full pages)."""
    def __init__(self):
        self._ocr = None
    
    def _load_model(self):
        if self._ocr is None:
            from paddleocr import PaddleOCR
            
            logger.info("Loading PaddleOCR (PP-OCRv5)...")
            print("[PaddleOCR] Loading model... (downloading if not cached)")
            
            self._ocr = PaddleOCR(
                ocr_version="PP-OCRv5", 
                lang='la',
                use_gpu=(get_device_for_paddle() == 'gpu'),
                # Disable extra preprocessing for single-line manuscript images
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
            
            logger.info("PaddleOCR loaded successfully")
            print("[PaddleOCR] Model loaded successfully!")
    
    async def process_image(self, image_input: Any) -> str:
        import numpy as np
        from PIL import Image
        self._load_model()
        
        # Convert to numpy array (PaddleOCR accepts numpy arrays directly)
        if isinstance(image_input, bytes):
            image = Image.open(io.BytesIO(image_input)).convert("RGB")
        elif isinstance(image_input, Image.Image):
            image = image_input.convert("RGB")
        else:
            return "[PaddleOCR] Invalid image input"
        
        # Convert PIL Image to numpy array (avoids saving to temp file)
        img_array = np.array(image)
        
        try:
            # Run OCR with numpy array
            result = self._ocr.predict(img_array)
            
            # Extract text from result
            # PaddleOCR v3.x returns: list of OCRResult objects
            # Each result has .json property with structure: {'res': {'rec_texts': [...]}}
            all_text = []
            
            for res in result:
                # Try res.json['res']['rec_texts'] (PaddleOCR v3.x structure)
                if hasattr(res, 'json') and isinstance(res.json, dict):
                    if 'res' in res.json and 'rec_texts' in res.json['res']:
                        texts = res.json['res']['rec_texts']
                        if texts:
                            all_text.extend(texts)
                    elif 'rec_texts' in res.json:
                        texts = res.json['rec_texts']
                        if texts:
                            all_text.extend(texts)
                # Fallback: try direct attribute access
                elif hasattr(res, 'rec_texts') and res.rec_texts:
                    all_text.extend(res.rec_texts)
            
            # Join all detected text lines
            return " ".join(all_text)
            
        except Exception as e:
            print(f"[PaddleOCR] Error: {e}")
            return ""


from .gemini_base import BaseGeminiService

class GeminiService(BaseGeminiService, OCRInterface):
    """Google Gemini API for OCR (handles full pages)."""
    
    DEFAULT_MODEL = "gemini-2.0-flash"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        super().__init__(api_key)
        self.model = model if model else self.DEFAULT_MODEL
    
    async def process_image(self, image_input: Any) -> str:
        if not self.api_key:
            return "[Gemini] GEMINI_API_KEY/GOOGLE_API_KEY not set. Please add your API key in settings."
        
        try:
            # Base class configures genai
            import google.generativeai as genai
            from PIL import Image
            
            # Using GenerativeModel directly as configured in base
            model = genai.GenerativeModel(self.model)
            
            # Convert bytes to PIL Image
            if isinstance(image_input, bytes):
                image = Image.open(io.BytesIO(image_input))
            elif isinstance(image_input, Image.Image):
                image = image_input
            else:
                return "[Gemini] Invalid image input"
            
            prompt = "Please transcribe all the text visible in this image. Output only the transcription, nothing else."
            response = await model.generate_content_async([prompt, image])
            return response.text
        except Exception as e:
            return f"[Gemini Error] {str(e)}"


class GPTService(OCRInterface):
    """OpenAI GPT API for OCR (handles full pages)."""
    
    DEFAULT_MODEL = "gpt-4o-mini"
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model = model if model else self.DEFAULT_MODEL
    
    async def process_image(self, image_input: Any) -> str:
        if not self.api_key:
            return "[GPT] OPENAI_API_KEY not set. Please add your API key in settings."
        
        try:
            from openai import OpenAI
            from PIL import Image
            client = OpenAI(api_key=self.api_key)
            
            # Convert to base64
            if isinstance(image_input, bytes):
                image_data = base64.b64encode(image_input).decode('utf-8')
            elif isinstance(image_input, Image.Image):
                buffer = io.BytesIO()
                image_input.save(buffer, format="PNG")
                image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
            else:
                return "[GPT] Invalid image input"
            
            response = client.chat.completions.create(
                model=self.model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Please transcribe all the text visible in this image. Output only the transcription, nothing else."},
                        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}}
                    ]
                }],
                max_tokens=1000
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[GPT Error] {str(e)}"


def get_ocr_service(model_id: str, api_keys: Optional[dict] = None, model_variant: Optional[str] = None) -> OCRInterface:
    """Factory to get OCR service by model ID with optional API keys and model variant."""
    api_keys = api_keys or {}
    
    if model_id == "trocr-tridis":
        return TrOCRTridisService()
    elif model_id == "trocr-medieval":
        return TrOCRMedievalService(variant=model_variant)
    elif model_id == "qwen2vl-catmus":
        return Qwen2VLCATMuSService()
    elif model_id == "paddleocr":
        return PaddleOCRService()
    elif model_id == "gemini":
        return GeminiService(api_key=api_keys.get("gemini"), model=model_variant)
    elif model_id == "gpt":
        return GPTService(api_key=api_keys.get("openai"), model=model_variant)
    else:
        # Default to PaddleOCR as a safe fallback
        return PaddleOCRService()
