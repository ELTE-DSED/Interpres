"""
Evaluation script for Mistral OCR-3 results on CATMuS Latin dataset.

Reads predictions from Mistral batch JSONL output and compares against ground truth.
Uses the shared eval_metrics module for metric computation.

Usage:
    python eval.py
    python eval.py --output_dir evaluation_results
"""

import argparse
import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from datasets import load_dataset
from tqdm import tqdm

# Import eval_metrics - expects it to be in the parent directory
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    # Try adding parent directory to path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )


def load_mistral_predictions(jsonl_path: str) -> Dict[int, str]:
    """
    Load predictions from Mistral batch JSONL output file.
    
    Args:
        jsonl_path: Path to the JSONL file
    
    Returns:
        Dictionary mapping sample index to predicted text
    """
    predictions = {}
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    doc = json.loads(line)
                    # Extract index from custom_id
                    idx = int(doc["custom_id"])
                    
                    # Extract text from response
                    if doc.get("error"):
                        predictions[idx] = ""
                        continue
                    
                    response_body = doc.get("response", {}).get("body", {})
                    pages = response_body.get("pages", [])
                    
                    if pages:
                        # Get markdown from first page
                        text = pages[0].get("markdown", "")
                        predictions[idx] = text
                    else:
                        predictions[idx] = ""
                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    print(f"Warning: Failed to parse line: {e}")
                    continue
                    
    return predictions


def evaluate_mistral_ocr(
    jsonl_path: str,
    dataset_name: str = "CATMuS/medieval",
    dataset_config: str = "latin",
    dataset_split: str = "test",
    output_dir: str = "evaluation_results",
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate Mistral OCR results against ground truth.
    
    Args:
        jsonl_path: Path to Mistral JSONL output
        dataset_name: HuggingFace dataset name
        dataset_config: Dataset configuration
        dataset_split: Dataset split to evaluate
        output_dir: Directory to save results
    
    Returns:
        Tuple of (metrics summary, detailed results)
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Load predictions from JSONL
    print(f"Loading predictions from {jsonl_path}...")
    predictions = load_mistral_predictions(jsonl_path)
    print(f"Found {len(predictions)} predictions")
    
    # Load ground truth
    print(f"Loading dataset {dataset_name}/{dataset_config}...")
    dataset = load_dataset(dataset_name, dataset_config, split=dataset_split)
    print(f"Found {len(dataset)} ground truth samples")
    
    # Build aligned lists
    all_predictions = []
    all_ground_truths = []
    all_results = []
    missing_count = 0
    
    print("Aligning predictions with ground truth...")
    for idx, sample in enumerate(tqdm(dataset, desc="Processing samples")):
        gt_text = sample['text']
        
        if idx in predictions:
            pred_text = predictions[idx]
        else:
            # Missing prediction = empty string (counts as full error)
            pred_text = ""
            missing_count += 1
        
        # Compute per-sample metrics
        sample_metrics = compute_sample_metrics(pred_text, gt_text)
        
        result = {
            'index': idx,
            'ground_truth': gt_text,
            'prediction': pred_text,
            'metrics': sample_metrics,
            'missing': idx not in predictions,
        }
        all_results.append(result)
        all_predictions.append(pred_text)
        all_ground_truths.append(gt_text)
    
    total_samples = len(dataset)
    
    # Compute aggregate metrics (raw, normalized, cleaned)
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Build metrics summary
    metrics_summary = {
        'model': 'Mistral-OCR-3-Latest',
        'jsonl_path': jsonl_path,
        'dataset': f"{dataset_name}/{dataset_config}",
        'split': dataset_split,
        'total_samples': total_samples,
        'predictions_found': len(predictions),
        'missing_predictions': missing_count,
        'missing_rate': missing_count / total_samples if total_samples > 0 else 0,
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
    parser = argparse.ArgumentParser(description="Evaluate Mistral OCR-3 results on CATMuS Latin dataset")
    parser.add_argument("--jsonl_path", type=str, 
                        default="mistral-ocr-3-latest-on-catmus-latin.jsonl",
                        help="Path to Mistral JSONL output file")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final",
                        help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results",
                        help="Output directory")
    
    args = parser.parse_args()
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("MISTRAL OCR-3 EVALUATION")
    print("=" * 60)
    
    metrics, results = evaluate_mistral_ocr(
        jsonl_path=args.jsonl_path,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
    )
    
    # Print results using formatted summary
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model']}")
    print(f"Dataset: {metrics['dataset']} ({metrics['split']})")
    print(f"Total Samples: {metrics['total_samples']}")
    print(f"Predictions Found: {metrics['predictions_found']}")
    print(f"Missing Predictions: {metrics['missing_predictions']} ({metrics['missing_rate']:.2%})")
    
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
        print(f"  Missing:      {result['missing']}")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)
    
    # Show some high-error predictions to illustrate the hallucination problem
    print("\n" + "=" * 60)
    print("WORST PREDICTIONS (Highest CER)")
    print("=" * 60)
    
    sorted_by_cer = sorted(results, key=lambda x: x['metrics']['raw']['cer'], reverse=True)
    for result in sorted_by_cer[:5]:
        print(f"\nSample {result['index']}:")
        print(f"  Ground Truth: {result['ground_truth'][:80]}...")
        print(f"  Prediction:   {result['prediction'][:80]}...")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print("-" * 60)


if __name__ == "__main__":
    main()
