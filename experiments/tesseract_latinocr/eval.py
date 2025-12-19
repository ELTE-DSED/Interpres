"""
Evaluation script for Tesseract LatinOCR.
Evaluates OCR performance with CER, WER, BLEU, exact match, and edit distance metrics.
Computes both raw and normalized text metrics.

Requires:
    pip install pytesseract pillow datasets tqdm

Tesseract Installation:
    macOS: brew install tesseract
    Linux: sudo apt-get install tesseract-ocr
    
Latin Model Installation:
    Download lat.traineddata from: https://github.com/ryanfb/latinocr-lat/releases/tag/v0.3.0
    Place in your tessdata directory (e.g., /opt/homebrew/share/tessdata/)
"""

import argparse
import os
import sys
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

import pytesseract
from PIL import Image
from datasets import load_dataset
from tqdm import tqdm

# Import eval_metrics from parent directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from eval_metrics import (
    compute_all_metrics,
    compute_sample_metrics,
    format_metrics_summary,
)


@dataclass
class EvaluationConfig:
    """Configuration for Tesseract LatinOCR evaluation."""
    model_name: str = "tesseract-latinocr"
    tesseract_lang: str = "lat"  # Use "lat" for Latin OCR
    dataset_name: str = "wnkh/medieval-latin"
    dataset_config: str = "final"
    dataset_split: str = "test"
    output_dir: str = "evaluation_results"
    max_samples: Optional[int] = None
    # Tesseract configuration options
    tesseract_config: str = ""  # e.g., "--psm 6" for single block of text


def run_tesseract_ocr(
    image: Image.Image,
    lang: str = "lat",
    config: str = ""
) -> str:
    """
    Run Tesseract OCR on an image.
    
    Args:
        image: PIL Image to process
        lang: Tesseract language code (default: "lat" for Latin)
        config: Additional Tesseract configuration options
    
    Returns:
        Extracted text from the image
    """
    try:
        # Ensure image is in RGB mode
        if image.mode != "RGB":
            image = image.convert("RGB")
        
        # Run Tesseract OCR
        text = pytesseract.image_to_string(image, lang=lang, config=config)
        return text.strip()
    except Exception as e:
        print(f"Error running Tesseract: {e}")
        return ""


def evaluate_sample(
    sample: Dict[str, Any],
    config: EvaluationConfig,
    idx: int
) -> Dict[str, Any]:
    """
    Evaluate a single sample.
    
    Args:
        sample: Dataset sample containing 'image' and 'text'
        config: Evaluation configuration
        idx: Sample index
    
    Returns:
        Result dictionary with ground truth, prediction, and metrics
    """
    image = sample['image']
    ground_truth = sample['text']
    
    # Ensure we have a PIL Image
    if not isinstance(image, Image.Image):
        image = Image.open(image).convert("RGB")
    
    # Run OCR
    predicted_text = run_tesseract_ocr(
        image,
        lang=config.tesseract_lang,
        config=config.tesseract_config
    )
    
    # Compute per-sample metrics
    sample_metrics = compute_sample_metrics(predicted_text, ground_truth)
    
    return {
        'index': idx,
        'ground_truth': ground_truth,
        'prediction': predicted_text,
        'metrics': sample_metrics,
    }


def evaluate_model(
    dataset,
    config: EvaluationConfig
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate Tesseract LatinOCR on the test dataset.
    
    Args:
        dataset: The test dataset
        config: Evaluation configuration
    
    Returns:
        Tuple of (metrics dict, results list)
    """
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Limit samples if specified
    if config.max_samples:
        dataset = dataset.select(range(min(config.max_samples, len(dataset))))
    
    total_samples = len(dataset)
    all_results = []
    all_predictions = []
    all_ground_truths = []
    
    print(f"Evaluating on {total_samples} samples...")
    print(f"Using Tesseract language: {config.tesseract_lang}")
    
    # Process samples
    for idx, sample in enumerate(tqdm(dataset, desc="Evaluating")):
        result = evaluate_sample(sample, config, idx)
        all_results.append(result)
        all_predictions.append(result['prediction'])
        all_ground_truths.append(result['ground_truth'])
    
    # Compute aggregate metrics (raw, normalized, cleaned)
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Build metrics summary
    metrics_summary = {
        'model_name': config.model_name,
        'tesseract_lang': config.tesseract_lang,
        'dataset': f"{config.dataset_name}/{config.dataset_config}",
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


def check_tesseract_installation(lang: str = "lat"):
    """Check if Tesseract and the specified language are installed."""
    try:
        version = pytesseract.get_tesseract_version()
        print(f"Tesseract version: {version}")
    except pytesseract.TesseractNotFoundError:
        print("ERROR: Tesseract is not installed or not in PATH.")
        print("Install with: brew install tesseract (macOS) or apt-get install tesseract-ocr (Linux)")
        return False
    
    try:
        langs = pytesseract.get_languages()
        if lang not in langs:
            print(f"ERROR: Language '{lang}' not found in Tesseract.")
            print(f"Available languages: {langs}")
            print(f"\nTo install Latin OCR data:")
            print("  1. Download lat.traineddata from: https://github.com/ryanfb/latinocr-lat/releases/tag/v0.3.0")
            print("  2. Place it in your tessdata directory")
            print("     Find tessdata with: tesseract --list-langs")
            return False
        print(f"Language '{lang}' is available.")
        return True
    except Exception as e:
        print(f"Error checking languages: {e}")
        return False


def main():
    """Main evaluation function."""
    parser = argparse.ArgumentParser(description="Evaluate Tesseract LatinOCR")
    parser.add_argument("--lang", type=str, default="lat",
                        help="Tesseract language code (default: lat)")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final",
                        help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results",
                        help="Output directory")
    parser.add_argument("--max_samples", type=int, default=None,
                        help="Maximum number of samples to evaluate")
    parser.add_argument("--tesseract_config", type=str, default="",
                        help="Additional Tesseract configuration (e.g., '--psm 6')")
    
    args = parser.parse_args()
    
    # Check Tesseract installation
    print("Checking Tesseract installation...")
    if not check_tesseract_installation(args.lang):
        sys.exit(1)
    
    # Configuration
    config = EvaluationConfig(
        tesseract_lang=args.lang,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
        max_samples=args.max_samples,
        tesseract_config=args.tesseract_config,
    )
    
    print("\nLoading test dataset...")
    dataset = load_dataset(
        config.dataset_name,
        config.dataset_config,
        split=config.dataset_split
    )
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    metrics, results = evaluate_model(dataset, config)
    
    # Print results using formatted summary
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model_name']}")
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
        print(f"  Ground Truth: {result['ground_truth'][:100]}...")
        print(f"  Prediction:   {result['prediction'][:100]}...")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)
    
    return metrics


if __name__ == "__main__":
    main()
