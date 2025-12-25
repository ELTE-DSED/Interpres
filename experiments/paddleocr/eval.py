#!/usr/bin/env python3
"""
Evaluation script for PaddleOCR on Latin medieval manuscripts.

Uses PaddleOCR v3/v4/v5 to evaluate OCR performance on the latin-mix dataset.

Note: PaddleOCR is designed for modern printed text, not medieval manuscripts.
This script serves as a baseline comparison.

Usage:
    python eval.py
    python eval.py --dataset wnkh/latin-mix --split test
    python eval.py --max_samples 100 --use_gpu
    python eval.py --ocr_version PP-OCRv5
"""

import argparse
import os
import sys
import json
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from PIL import Image
from datasets import load_dataset
from tqdm import tqdm

# PaddleOCR import
try:
    from paddleocr import PaddleOCR
except ImportError:
    print("PaddleOCR not installed. Install with: pip install paddleocr")
    sys.exit(1)

# Import eval_metrics
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )


@dataclass
class EvaluationConfig:
    """Configuration for PaddleOCR evaluation."""
    # Model settings
    ocr_version: str = "PP-OCRv5"  # PP-OCRv3, PP-OCRv4, PP-OCRv5
    lang: str = "la"  # la (latin), en, ch, etc.
    device: str = "cpu"  # 'cpu', 'gpu:0', 'gpu:1', etc.
    
    # Dataset settings
    dataset_name: str = "wnkh/medieval-latin"
    subset: str = "final"
    dataset_split: str = "test"
    
    # Output settings
    output_dir: str = "evaluation_results"
    
    # Limit samples (for testing)
    max_samples: Optional[int] = None


def init_paddleocr(config: EvaluationConfig) -> PaddleOCR:
    """
    Initialize PaddleOCR with the specified configuration.
    
    Args:
        config: Evaluation configuration
        
    Returns:
        PaddleOCR instance
    """
    print(f"Initializing PaddleOCR...")
    print(f"  Version: {config.ocr_version}")
    print(f"  Language: {config.lang}")
    print(f"  Device: {config.device}")
    
    ocr = PaddleOCR(
        ocr_version=config.ocr_version,
        lang=config.lang,
        device=config.device,  # 'cpu', 'gpu:0', etc.
        # Disable extra preprocessing for single-line manuscript images
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    
    return ocr


def run_ocr(ocr: PaddleOCR, image: Image.Image) -> str:
    """
    Run PaddleOCR on an image and return the concatenated text.
    
    PaddleOCR returns text boxes with coordinates. For single-line images,
    we concatenate all detected text.
    
    Args:
        ocr: PaddleOCR instance
        image: PIL Image
        
    Returns:
        Extracted text (all lines concatenated)
    """
    # PaddleOCR needs a file path or numpy array
    # Save image temporarily
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
        image.save(tmp_path)
    
    try:
        # Run OCR
        result = ocr.predict(tmp_path)
        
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
        text = " ".join(all_text)
        
    except Exception as e:
        print(f"OCR error: {e}")
        text = ""
    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    
    return text


def evaluate_paddleocr(
    ocr: PaddleOCR,
    dataset,
    config: EvaluationConfig,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate PaddleOCR on the dataset.
    
    Args:
        ocr: PaddleOCR instance
        dataset: HuggingFace dataset
        config: Evaluation configuration
    
    Returns:
        Tuple of (metrics dict, detailed results list)
    """
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Limit samples if specified
    if config.max_samples:
        dataset = dataset.select(range(min(config.max_samples, len(dataset))))
    
    total_samples = len(dataset)
    all_predictions = []
    all_ground_truths = []
    all_results = []
    
    print(f"\nEvaluating on {total_samples} samples...")
    
    for idx in tqdm(range(total_samples), desc="Evaluating"):
        sample = dataset[idx]
        
        # Get image
        image = sample['image']
        if not isinstance(image, Image.Image):
            image = Image.open(image)
        image = image.convert("RGB")
        
        # Get ground truth
        ground_truth = sample.get('text', '')
        
        # Run OCR
        try:
            prediction = run_ocr(ocr, image)
        except Exception as e:
            print(f"\nError processing sample {idx}: {e}")
            prediction = ""
        
        # Compute per-sample metrics
        sample_metrics = compute_sample_metrics(prediction, ground_truth)
        
        result = {
            'index': idx,
            'ground_truth': ground_truth,
            'prediction': prediction,
            'metrics': sample_metrics,
        }
        all_results.append(result)
        all_predictions.append(prediction)
        all_ground_truths.append(ground_truth)
    
    # Compute aggregate metrics
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Add metadata
    metrics_summary = {
        'model': f"PaddleOCR ({config.ocr_version})",
        'language': config.lang,
        'dataset': config.dataset_name,
        'split': config.dataset_split,
        'total_samples': total_samples,
        'timestamp': datetime.now().isoformat(),
        'metrics': all_metrics,
    }
    
    # Save detailed results
    results_file = os.path.join(config.output_dir, 'detailed_results.json')
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    # Save metrics summary
    metrics_file = os.path.join(config.output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    return metrics_summary, all_results


def main():
    """Main evaluation function."""
    parser = argparse.ArgumentParser(description="Evaluate PaddleOCR on Latin medieval manuscripts")
    parser.add_argument("--ocr_version", type=str, default="PP-OCRv5",
                        choices=["PP-OCRv3", "PP-OCRv4", "PP-OCRv5"],
                        help="PaddleOCR version")
    parser.add_argument("--lang", type=str, default="la",
                        help="Language for OCR (latin, en, ch, etc.)")
    parser.add_argument("--dataset", type=str, default="wnkh/medieval-latin",
                        help="HuggingFace dataset name")
    parser.add_argument("--subset", type=str, default="final")
    parser.add_argument("--split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results",
                        help="Output directory for results")
    parser.add_argument("--max_samples", type=int, default=None,
                        help="Maximum samples to evaluate (for testing)")
    parser.add_argument("--device", type=str, default="cpu",
                        help="Device for inference: 'cpu', 'gpu:0', 'gpu:1', etc.")
    
    args = parser.parse_args()
    
    # Configuration
    config = EvaluationConfig(
        ocr_version=args.ocr_version,
        lang=args.lang,
        dataset_name=args.dataset,
        subset=args.subset,
        dataset_split=args.split,
        output_dir=args.output_dir,
        max_samples=args.max_samples,
        device=args.device,
    )
    
    print("=" * 60)
    print("PaddleOCR Evaluation for Latin Medieval Manuscripts")
    print("=" * 60)
    print(f"OCR Version:  {config.ocr_version}")
    print(f"Language:     {config.lang}")
    print(f"Dataset:      {config.dataset_name}")
    print(f"Split:        {config.dataset_split}")
    print(f"Output:       {config.output_dir}")
    print()
    
    # Initialize PaddleOCR
    ocr = init_paddleocr(config)
    
    # Load dataset
    print(f"\nLoading dataset {config.dataset_name}...")
    dataset = load_dataset(config.dataset_name, config.subset, split=config.dataset_split)
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("RUNNING EVALUATION")
    print("=" * 60)
    metrics, results = evaluate_paddleocr(ocr, dataset, config)
    
    # Print results
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model']}")
    print(f"Dataset: {metrics['dataset']} ({metrics['split']})")
    print(f"Total Samples: {metrics['total_samples']}")
    
    print(f"\nDetailed results saved to: {config.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {config.output_dir}/metrics_summary.json")
    
    # Show sample predictions
    print("\n" + "=" * 60)
    print("SAMPLE PREDICTIONS (First 5)")
    print("=" * 60)
    for result in results[:5]:
        print(f"\nSample {result['index']}:")
        print(f"  Ground Truth: {result['ground_truth']}")
        print(f"  Prediction:   {result['prediction']}")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)


if __name__ == "__main__":
    main()
