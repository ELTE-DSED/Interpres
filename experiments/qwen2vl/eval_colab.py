# -*- coding: utf-8 -*-
"""
Qwen2-VL-2B-CATMuS Evaluation for Medieval Latin OCR

This notebook evaluates the medieval-data/qwen2-vl-2b-catmus model
on the wnkh/medieval-latin dataset.

Model: https://huggingface.co/medieval-data/qwen2-vl-2b-catmus
"""

# =============================================================================
# CELL 1: Install Dependencies
# =============================================================================
# !pip install -q transformers torch datasets accelerate qwen-vl-utils pillow editdistance sacrebleu

# =============================================================================
# CELL 2: Imports
# =============================================================================
import os
import json
import torch
import numpy as np
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from PIL import Image
from datasets import load_dataset
from tqdm.notebook import tqdm
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor

try:
    from qwen_vl_utils import process_vision_info
except ImportError:
    print("Installing qwen-vl-utils...")
    os.system("pip install qwen-vl-utils")
    from qwen_vl_utils import process_vision_info

import editdistance

print("All imports successful!")
print(f"CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"GPU: {torch.cuda.get_device_name(0)}")

# =============================================================================
# CELL 3: Metrics Functions (matching eval_metrics.py)
# =============================================================================
import unicodedata

def calculate_cer(prediction: str, ground_truth: str) -> float:
    """
    Calculate Character Error Rate using standard formula.
    CER = edit_distance(pred, gt) / len(gt)
    """
    if len(ground_truth) == 0:
        return 0.0 if len(prediction) == 0 else 1.0
    distance = editdistance.eval(prediction, ground_truth)
    return distance / len(ground_truth)

def calculate_wer(prediction: str, ground_truth: str) -> float:
    """
    Calculate Standard Word Error Rate.
    WER = edit_distance(pred_words, gt_words) / len(gt_words)
    (Same as calculate_standard_wer in eval_metrics.py)
    """
    pred_words = prediction.split()
    gt_words = ground_truth.split()
    
    # Edge case: Empty Ground Truth
    if len(gt_words) == 0:
        return 1.0 if len(pred_words) > 0 else 0.0
    
    distance = editdistance.eval(pred_words, gt_words)
    return distance / len(gt_words)

def normalize_text(text: str, lowercase: bool = True, remove_accents: bool = True) -> str:
    """
    Normalize text by lowercasing and removing accents.
    Uses NFKD normalization + ASCII encoding (same as eval_metrics.py).
    """
    result = text
    
    if lowercase:
        result = result.lower()
    
    if remove_accents:
        # Unicode NFKD normalization: decomposes characters into base + accent
        # Then encode to ASCII, ignoring characters that can't be represented
        result = unicodedata.normalize("NFKD", result).encode("ASCII", "ignore").decode("ASCII")
    
    return result

def normalize_and_clean(text: str) -> str:
    """Normalize text and clean up punctuation/whitespace."""
    import re
    result = normalize_text(text, lowercase=True, remove_accents=True)
    # Remove punctuation
    result = re.sub(r'[^\w\s]', '', result)
    # Normalize whitespace
    result = ' '.join(result.split())
    return result

# Hallucination detection (same as eval_metrics.py)
DEFAULT_MAX_LENGTH_RATIO = 3.0

def is_hallucination(
    prediction: str,
    ground_truth: str,
    max_length_ratio: float = DEFAULT_MAX_LENGTH_RATIO,
) -> bool:
    """
    Detect if a prediction is a hallucination.
    
    Criteria:
    1. Prediction is much longer than ground truth (length ratio > max_length_ratio)
    2. Prediction contains long sequences of repeated characters (>50% same char)
    """
    if not prediction:
        return False
    
    gt_len = len(ground_truth) if ground_truth else 1
    pred_len = len(prediction)
    
    # Check length ratio
    if pred_len > gt_len * max_length_ratio:
        return True
    
    # Check for repeated character sequences (e.g., "000000...", "aaaaa...")
    # If more than 50% of the prediction is a single repeated character
    if pred_len > 20:
        char_counts = {}
        for c in prediction:
            char_counts[c] = char_counts.get(c, 0) + 1
        max_char_count = max(char_counts.values())
        if max_char_count > pred_len * 0.5:
            return True
    
    return False

def compute_sample_metrics(
    prediction: str,
    ground_truth: str,
    filter_hallucinations_flag: bool = True,
) -> dict:
    """Compute metrics for a single sample (same as eval_metrics.py)."""
    # Check for hallucination
    hallucination = False
    if filter_hallucinations_flag and is_hallucination(prediction, ground_truth):
        hallucination = True
        prediction = ""  # Replace with empty string
    
    raw_cer = calculate_cer(prediction, ground_truth)
    raw_wer = calculate_wer(prediction, ground_truth)
    
    norm_pred = normalize_text(prediction)
    norm_gt = normalize_text(ground_truth)
    norm_cer = calculate_cer(norm_pred, norm_gt)
    norm_wer = calculate_wer(norm_pred, norm_gt)
    
    clean_pred = normalize_and_clean(prediction)
    clean_gt = normalize_and_clean(ground_truth)
    clean_cer = calculate_cer(clean_pred, clean_gt)
    clean_wer = calculate_wer(clean_pred, clean_gt)
    
    return {
        'raw': {
            'cer': raw_cer,
            'wer': raw_wer,
            'edit_distance': editdistance.eval(prediction, ground_truth),
            'exact_match': prediction.strip() == ground_truth.strip()
        },
        'normalized': {
            'cer': norm_cer,
            'wer': norm_wer,
            'edit_distance': editdistance.eval(norm_pred, norm_gt),
            'exact_match': norm_pred == norm_gt
        },
        'cleaned': {
            'cer': clean_cer,
            'wer': clean_wer,
            'edit_distance': editdistance.eval(clean_pred, clean_gt),
            'exact_match': clean_pred == clean_gt
        },
        'hallucination': hallucination,
    }

def compute_aggregate_metrics(all_results: List[dict]) -> dict:
    """Compute aggregate metrics from all results."""
    total = len(all_results)
    metrics = {}
    
    for variant in ['raw', 'normalized', 'cleaned']:
        cer_values = [r['metrics'][variant]['cer'] for r in all_results]
        wer_values = [r['metrics'][variant]['wer'] for r in all_results]
        ed_values = [r['metrics'][variant]['edit_distance'] for r in all_results]
        exact_count = sum(1 for r in all_results if r['metrics'][variant]['exact_match'])
        
        metrics[variant] = {
            'avg_cer': float(np.mean(cer_values)),
            'avg_wer': float(np.mean(wer_values)),
            'exact_match_count': exact_count,
            'exact_match_rate': (exact_count / total) * 100,
            'avg_edit_distance': float(np.mean(ed_values)),
            'median_edit_distance': float(np.median(ed_values)),
            'total_samples': total,
            'hallucinations': sum(1 for r in all_results if r['metrics'].get('hallucination', False))
        }
    
    return metrics

# =============================================================================
# CELL 4: Load Model and Processor
# =============================================================================
print("Loading Qwen2-VL-2B-CATMuS model...")

model_id = "medieval-data/qwen2-vl-2b-catmus"
processor_id = "Qwen/Qwen2-VL-2B-Instruct"

# Load model
model = Qwen2VLForConditionalGeneration.from_pretrained(
    model_id,
    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    device_map="auto"
)

# Load processor from base model
processor = AutoProcessor.from_pretrained(processor_id)

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Model loaded on: {device}")

# =============================================================================
# CELL 5: Load Dataset
# =============================================================================
print("Loading dataset...")

dataset = load_dataset("wnkh/medieval-latin", "final", split="test")
print(f"Dataset loaded: {len(dataset)} samples")

# Show sample
print("\nSample data:")
print(f"  Image size: {dataset[0]['image'].size}")
print(f"  Text: {dataset[0]['text'][:100]}...")

# =============================================================================
# CELL 6: Inference Function
# =============================================================================
def run_inference(image: Image.Image, prompt: str = "Convert this image to text.") -> str:
    """
    Run inference on a single image using Qwen2-VL-2B-CATMuS.
    
    Args:
        image: PIL Image
        prompt: OCR prompt
        
    Returns:
        Predicted text
    """
    # Ensure RGB
    if image.mode != 'RGB':
        image = image.convert('RGB')
    
    # Create message format
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": prompt},
            ],
        }
    ]
    
    # Process inputs
    text = processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    image_inputs, video_inputs = process_vision_info(messages)
    
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt",
    )
    inputs = inputs.to(model.device)
    
    # Generate
    with torch.no_grad():
        generated_ids = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,
        )
    
    # Decode output (remove input tokens)
    generated_ids_trimmed = [
        out_ids[len(in_ids):] 
        for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
    ]
    
    output_text = processor.batch_decode(
        generated_ids_trimmed,
        skip_special_tokens=True,
        clean_up_tokenization_spaces=False
    )
    
    return output_text[0] if output_text else ""

# Test inference
print("\nTesting inference...")
test_pred = run_inference(dataset[0]['image'])
print(f"Ground Truth: {dataset[0]['text']}")
print(f"Prediction:   {test_pred}")

# =============================================================================
# CELL 7: Run Full Evaluation
# =============================================================================
# Configuration
MAX_SAMPLES = None  # Set to None to evaluate all, or a number for quick testing

print("\n" + "="*60)
print("STARTING EVALUATION")
print("="*60)

# Limit samples if specified
eval_dataset = dataset
if MAX_SAMPLES:
    eval_dataset = dataset.select(range(min(MAX_SAMPLES, len(dataset))))

all_results = []

for idx in tqdm(range(len(eval_dataset)), desc="Evaluating"):
    sample = eval_dataset[idx]
    image = sample['image']
    ground_truth = sample['text']
    
    try:
        prediction = run_inference(image)
    except Exception as e:
        print(f"\nError at sample {idx}: {e}")
        prediction = ""
    
    # Compute metrics
    metrics = compute_sample_metrics(prediction, ground_truth)
    
    result = {
        'index': idx,
        'ground_truth': ground_truth,
        'prediction': prediction,
        'metrics': metrics,
    }
    all_results.append(result)

print(f"\nEvaluation complete! {len(all_results)} samples processed.")

# =============================================================================
# CELL 8: Compute and Display Results
# =============================================================================
aggregate_metrics = compute_aggregate_metrics(all_results)

print("\n" + "="*60)
print("EVALUATION RESULTS")
print("="*60)
print(f"\nModel: medieval-data/qwen2-vl-2b-catmus")
print(f"Dataset: wnkh/medieval-latin/final")
print(f"Split: test")
print(f"Total Samples: {len(all_results)}")

print("\n--- RAW TEXT METRICS ---")
print(f"  CER:           {aggregate_metrics['raw']['avg_cer']:.2%}")
print(f"  WER:           {aggregate_metrics['raw']['avg_wer']:.2%}")
print(f"  Exact Match:   {aggregate_metrics['raw']['exact_match_rate']:.2f}% ({aggregate_metrics['raw']['exact_match_count']}/{aggregate_metrics['raw']['total_samples']})")
print(f"  Avg Edit Dist: {aggregate_metrics['raw']['avg_edit_distance']:.2f}")

print("\n--- NORMALIZED TEXT METRICS ---")
print(f"  CER:           {aggregate_metrics['normalized']['avg_cer']:.2%}")
print(f"  WER:           {aggregate_metrics['normalized']['avg_wer']:.2%}")
print(f"  Exact Match:   {aggregate_metrics['normalized']['exact_match_rate']:.2f}% ({aggregate_metrics['normalized']['exact_match_count']}/{aggregate_metrics['normalized']['total_samples']})")
print(f"  Avg Edit Dist: {aggregate_metrics['normalized']['avg_edit_distance']:.2f}")

print("\n--- CLEANED TEXT METRICS ---")
print(f"  CER:           {aggregate_metrics['cleaned']['avg_cer']:.2%}")
print(f"  WER:           {aggregate_metrics['cleaned']['avg_wer']:.2%}")
print(f"  Exact Match:   {aggregate_metrics['cleaned']['exact_match_rate']:.2f}% ({aggregate_metrics['cleaned']['exact_match_count']}/{aggregate_metrics['cleaned']['total_samples']})")
print(f"  Avg Edit Dist: {aggregate_metrics['cleaned']['avg_edit_distance']:.2f}")

# =============================================================================
# CELL 9: Show Sample Predictions
# =============================================================================
print("\n" + "="*60)
print("SAMPLE PREDICTIONS (First 5)")
print("="*60)

for result in all_results[:5]:
    print(f"\nSample {result['index']}:")
    print(f"  Ground Truth: {result['ground_truth']}")
    print(f"  Prediction:   {result['prediction']}")
    print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
    print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
    print(f"  Clean CER:    {result['metrics']['cleaned']['cer']:.2%}")
    print("-" * 60)

# =============================================================================
# CELL 10: Save Results
# =============================================================================
# Create metrics summary
metrics_summary = {
    'model': 'medieval-data/qwen2-vl-2b-catmus',
    'dataset': 'wnkh/medieval-latin/final',
    'split': 'test',
    'total_samples': len(all_results),
    'timestamp': datetime.now().isoformat(),
    'metrics': aggregate_metrics,
}

# Save to JSON
with open('metrics_summary.json', 'w', encoding='utf-8') as f:
    json.dump(metrics_summary, f, indent=2, ensure_ascii=False)

with open('detailed_results.json', 'w', encoding='utf-8') as f:
    json.dump(all_results, f, indent=2, ensure_ascii=False)

print("\nResults saved to:")
print("  - metrics_summary.json")
print("  - detailed_results.json")

# Download files (if running in Colab)
try:
    from google.colab import files
    files.download('metrics_summary.json')
    files.download('detailed_results.json')
except:
    pass

print("\n" + "="*60)
print("EVALUATION COMPLETE!")
print("="*60)
