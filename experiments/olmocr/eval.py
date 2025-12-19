"""
Evaluation script for OLMOCR results on medieval-latin dataset.

Reads predictions from OLMOCR JSONL output files and compares against ground truth.
Uses the shared eval_metrics module for metric computation.

Usage:
    python eval.py --jsonl_path /path/to/output.jsonl
    python eval.py --jsonl_path /path/to/output.jsonl --output_dir evaluation_results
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


def load_olmocr_predictions(jsonl_path: str) -> Dict[int, str]:
    """
    Load predictions from OLMOCR JSONL output file.
    
    Args:
        jsonl_path: Path to the JSONL file
    
    Returns:
        Dictionary mapping image index to predicted text
    """
    predictions = {}
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                doc = json.loads(line)
                # Extract index from "test/001001.png" -> 1001
                source_file = doc["metadata"]["Source-File"]
                idx = int(Path(source_file).stem)  # "001001" -> 1001
                predictions[idx] = doc["text"]
    return predictions


def evaluate_olmocr(
    jsonl_path: str,
    dataset_name: str = "wnkh/medieval-latin",
    dataset_config: str = "final",
    dataset_split: str = "test",
    output_dir: str = "evaluation_results_olmocr",
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate OLMOCR results against ground truth.
    
    Args:
        jsonl_path: Path to OLMOCR JSONL output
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
    predictions = load_olmocr_predictions(jsonl_path)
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
        'model': 'OLMOCR',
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
    parser = argparse.ArgumentParser(description="Evaluate OLMOCR results on medieval Latin dataset")
    parser.add_argument("--jsonl_path", type=str, required=True,
                        help="Path to OLMOCR JSONL output file")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin",
                        help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final",
                        help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test",
                        help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results_olmocr",
                        help="Output directory")
    
    args = parser.parse_args()
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("OLMOCR EVALUATION")
    print("=" * 60)
    
    metrics, results = evaluate_olmocr(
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
        print(f"  Ground Truth: {result['ground_truth']}")
        print(f"  Prediction:   {result['prediction']}")
        print(f"  Missing:      {result['missing']}")
        print(f"  Raw CER:      {result['metrics']['raw']['cer']:.2%}")
        print(f"  Norm CER:     {result['metrics']['normalized']['cer']:.2%}")
        print("-" * 60)
    
    # Show error statistics
    missing_results = [r for r in results if r['missing']]
    if missing_results:
        print(f"\nTotal missing predictions: {len(missing_results)}")


if __name__ == "__main__":
    main()
