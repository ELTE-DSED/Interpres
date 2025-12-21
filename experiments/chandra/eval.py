"""
Evaluation script for Chandra OCR model on medieval-latin dataset.

Uses vLLM for inference. Requires the chandra-ocr package and a vLLM server
running with the datalab-to/chandra model.

Usage:
    # First, start the vLLM server in a separate terminal:
    chandra_vllm
    
    # Then run evaluation:
    python eval.py
    
    # Or with custom options:
    python eval.py --output_dir evaluation_results --batch_size 4

Installation:
    pip install chandra-ocr

References:
    https://huggingface.co/datalab-to/chandra
    https://github.com/datalab-to/chandra
"""

import argparse
import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

from datasets import load_dataset
from tqdm import tqdm
from PIL import Image

# Import eval_metrics - expects it to be in the parent directory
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

# Import chandra
try:
    from chandra.model import InferenceManager
    from chandra.model.schema import BatchInputItem
except ImportError:
    print("ERROR: chandra-ocr package not installed.")
    print("Please install with: pip install chandra-ocr")
    sys.exit(1)


def run_chandra_inference(
    images: List[Image.Image],
    method: str = "vllm",
    batch_size: int = 1,
    prompt_type: str = "ocr",
) -> List[str]:
    """
    Run Chandra OCR inference on a list of images.
    
    Args:
        images: List of PIL Images to process
        method: Inference method - "vllm" (requires server) or "hf" (local)
        batch_size: Number of images to process at once
        prompt_type: Type of prompt - "ocr" for plain text, "ocr_layout" for markdown
    
    Returns:
        List of extracted text strings
    """
    manager = InferenceManager(method=method)
    
    all_results = []
    
    # Process in batches
    for i in tqdm(range(0, len(images), batch_size), desc="Running Chandra inference"):
        batch_images = images[i:i + batch_size]
        batch = [
            BatchInputItem(image=img, prompt_type=prompt_type)
            for img in batch_images
        ]
        
        results = manager.generate(batch)
        
        for result in results:
            # For plain OCR, we want the raw text, not markdown formatting
            # result.markdown includes layout, result.raw is the raw output
            text = result.text if hasattr(result, 'text') else result.markdown
            all_results.append(text)
    
    return all_results


def evaluate_chandra(
    dataset_name: str = "wnkh/medieval-latin",
    dataset_config: str = "final",
    dataset_split: str = "test",
    output_dir: str = "evaluation_results_chandra",
    method: str = "vllm",
    batch_size: int = 1,
    prompt_type: str = "ocr",
    max_samples: Optional[int] = None,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate Chandra OCR on a dataset.
    
    Args:
        dataset_name: HuggingFace dataset name
        dataset_config: Dataset configuration
        dataset_split: Dataset split to evaluate
        output_dir: Directory to save results
        method: Inference method - "vllm" or "hf"
        batch_size: Batch size for inference
        prompt_type: Prompt type - "ocr" or "ocr_layout"
        max_samples: Maximum number of samples to evaluate (None for all)
    
    Returns:
        Tuple of (metrics summary, detailed results)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Load dataset
    print(f"Loading dataset {dataset_name}/{dataset_config}...")
    dataset = load_dataset(dataset_name, dataset_config, split=dataset_split)
    
    if max_samples is not None:
        dataset = dataset.select(range(min(max_samples, len(dataset))))
    
    print(f"Evaluating on {len(dataset)} samples")
    
    # Extract images and ground truths
    images = [sample['image'] for sample in dataset]
    ground_truths = [sample['text'] for sample in dataset]
    
    # Run inference
    print(f"\nRunning Chandra inference (method={method}, batch_size={batch_size})...")
    predictions = run_chandra_inference(
        images=images,
        method=method,
        batch_size=batch_size,
        prompt_type=prompt_type,
    )
    
    # Compute per-sample metrics
    print("\nComputing per-sample metrics...")
    all_results = []
    for idx, (pred, gt) in enumerate(tqdm(zip(predictions, ground_truths), 
                                           total=len(predictions),
                                           desc="Computing metrics")):
        sample_metrics = compute_sample_metrics(pred, gt)
        result = {
            'index': idx,
            'ground_truth': gt,
            'prediction': pred,
            'metrics': sample_metrics,
        }
        all_results.append(result)
    
    # Compute aggregate metrics
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(predictions, ground_truths)
    
    # Build metrics summary
    metrics_summary = {
        'model': 'Chandra (datalab-to/chandra)',
        'inference_method': method,
        'prompt_type': prompt_type,
        'batch_size': batch_size,
        'dataset': f"{dataset_name}/{dataset_config}",
        'split': dataset_split,
        'total_samples': len(dataset),
        'timestamp': datetime.now().isoformat(),
        'metrics': all_metrics,
    }
    
    # Save detailed results
    results_file = os.path.join(output_dir, 'detailed_results.json')
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    
    # Save metrics summary
    metrics_file = os.path.join(output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_summary, f, indent=2, ensure_ascii=False)
    
    return metrics_summary, all_results


def main():
    """Main evaluation function."""
    parser = argparse.ArgumentParser(
        description="Evaluate Chandra OCR on medieval Latin dataset"
    )
    parser.add_argument(
        "--dataset_name", type=str, default="wnkh/medieval-latin",
        help="HuggingFace dataset name"
    )
    parser.add_argument(
        "--dataset_config", type=str, default="final",
        help="Dataset configuration"
    )
    parser.add_argument(
        "--dataset_split", type=str, default="test",
        help="Dataset split to evaluate"
    )
    parser.add_argument(
        "--output_dir", type=str, default="evaluation_results_chandra",
        help="Output directory for results"
    )
    parser.add_argument(
        "--method", type=str, default="vllm", choices=["vllm", "hf"],
        help="Inference method: 'vllm' (requires server) or 'hf' (local HuggingFace)"
    )
    parser.add_argument(
        "--batch_size", type=int, default=1,
        help="Batch size for inference"
    )
    parser.add_argument(
        "--prompt_type", type=str, default="ocr", choices=["ocr", "ocr_layout"],
        help="Prompt type: 'ocr' for plain text or 'ocr_layout' for markdown with layout"
    )
    parser.add_argument(
        "--max_samples", type=int, default=None,
        help="Maximum number of samples to evaluate (for testing)"
    )
    
    args = parser.parse_args()
    
    # Print header
    print("\n" + "=" * 60)
    print("CHANDRA OCR EVALUATION")
    print("=" * 60)
    print(f"Model: datalab-to/chandra")
    print(f"Method: {args.method}")
    print(f"Prompt Type: {args.prompt_type}")
    print(f"Batch Size: {args.batch_size}")
    print("=" * 60)
    
    # Run evaluation
    metrics, results = evaluate_chandra(
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
        method=args.method,
        batch_size=args.batch_size,
        prompt_type=args.prompt_type,
        max_samples=args.max_samples,
    )
    
    # Print results
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model']}")
    print(f"Inference Method: {metrics['inference_method']}")
    print(f"Dataset: {metrics['dataset']} ({metrics['split']})")
    print(f"Total Samples: {metrics['total_samples']}")
    
    print(f"\nDetailed results saved to: {args.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {args.output_dir}/metrics_summary.json")
    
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


if __name__ == "__main__":
    main()
