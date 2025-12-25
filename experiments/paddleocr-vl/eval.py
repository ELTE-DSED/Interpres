"""
Evaluation script for PaddleOCR-VL model.
Uses the shared eval_metrics module for consistent metric calculations.
"""

import argparse
import os
import sys
import json
import tempfile
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from PIL import Image
from datasets import load_dataset
from tqdm import tqdm
from paddleocr import PaddleOCRVL

# Import eval_metrics from parent directory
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
    """Configuration for OCR evaluation."""
    # Model settings
    use_doc_orientation_classify: bool = False
    use_doc_unwarping: bool = False
    use_layout_detection: bool = True
    
    # Dataset settings
    dataset_name: str = "wnkh/medieval-latin"
    dataset_config: str = "final"
    dataset_split: str = "test"
    
    # Output settings
    output_dir: str = "evaluation_results"
    
    # Limit samples (for testing)
    max_samples: Optional[int] = None


def extract_text_from_result(result) -> str:
    """
    Extract text content from PaddleOCR-VL result object.
    
    The result object has a to_json() method that returns structured output.
    We need to extract just the text content from it.
    
    Args:
        result: PaddleOCR-VL result object
    
    Returns:
        Extracted text as a string
    """
    try:
        # Try to get the markdown representation which typically contains plain text
        # Use a temporary directory to save and read the result
        with tempfile.TemporaryDirectory() as tmpdir:
            result.save_to_markdown(save_path=tmpdir)
            # Find the generated markdown file
            md_files = [f for f in os.listdir(tmpdir) if f.endswith('.md')]
            if md_files:
                with open(os.path.join(tmpdir, md_files[0]), 'r', encoding='utf-8') as f:
                    text = f.read().strip()
                    return text
    except Exception:
        pass
    
    # Fallback: try to extract from JSON
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            result.save_to_json(save_path=tmpdir)
            json_files = [f for f in os.listdir(tmpdir) if f.endswith('.json')]
            if json_files:
                with open(os.path.join(tmpdir, json_files[0]), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Extract text from the JSON structure
                    # The structure may vary, so we try different approaches
                    if isinstance(data, dict):
                        if 'text' in data:
                            return data['text']
                        if 'content' in data:
                            return data['content']
                    # Join all text content if it's a list
                    if isinstance(data, list):
                        texts = []
                        for item in data:
                            if isinstance(item, dict) and 'text' in item:
                                texts.append(item['text'])
                            elif isinstance(item, str):
                                texts.append(item)
                        return '\n'.join(texts)
    except Exception:
        pass
    
    # Last resort: use string representation
    return str(result)


def inference_with_paddleocr_vl(
    pipeline: PaddleOCRVL,
    image: Image.Image,
) -> Optional[str]:
    """
    Run inference on a single image using PaddleOCR-VL.
    
    Args:
        pipeline: PaddleOCR-VL pipeline instance
        image: PIL Image to process
    
    Returns:
        Predicted text or None if error
    """
    try:
        # Save image to temporary file (PaddleOCR-VL expects file path)
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            image.save(tmp, format='PNG')
            tmp_path = tmp.name
        
        try:
            output = pipeline.predict(tmp_path)
            
            # Extract text from all results
            all_texts = []
            for res in output:
                text = extract_text_from_result(res)
                if text:
                    all_texts.append(text)
            
            return '\n'.join(all_texts) if all_texts else ''
        finally:
            # Clean up temporary file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
                
    except Exception as e:
        print(f"Inference error: {e}")
        return None


def evaluate_model(
    pipeline: PaddleOCRVL,
    dataset,
    config: EvaluationConfig,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate the OCR model on the test dataset.
    
    Args:
        pipeline: PaddleOCR-VL pipeline instance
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
    all_predictions = []
    all_ground_truths = []
    all_results = []
    
    print(f"Evaluating on {total_samples} samples...")
    print(f"Model: PaddleOCR-VL")
    print(f"use_doc_orientation_classify: {config.use_doc_orientation_classify}")
    print(f"use_doc_unwarping: {config.use_doc_unwarping}")
    print(f"use_layout_detection: {config.use_layout_detection}")
    
    # Process samples one by one
    for idx, sample in enumerate(tqdm(dataset, desc="Evaluating")):
        # Get image
        image = sample['image']
        if not isinstance(image, Image.Image):
            image = Image.open(image).convert("RGB")
        else:
            image = image.convert("RGB")
        
        ground_truth = sample['text']
        
        # Run inference
        predicted_text = inference_with_paddleocr_vl(pipeline, image)
        
        if predicted_text is None:
            predicted_text = ""
        
        # Compute per-sample metrics using eval_metrics
        sample_metrics = compute_sample_metrics(predicted_text, ground_truth)
        
        result = {
            'index': idx,
            'ground_truth': ground_truth,
            'prediction': predicted_text,
            'metrics': sample_metrics,
        }
        all_results.append(result)
        all_predictions.append(predicted_text)
        all_ground_truths.append(ground_truth)
    
    # Compute aggregate metrics using eval_metrics
    print("\nComputing aggregate metrics...")
    all_metrics = compute_all_metrics(all_predictions, all_ground_truths)
    
    # Add metadata
    metrics_summary = {
        'model': 'PaddleOCR-VL',
        'use_doc_orientation_classify': config.use_doc_orientation_classify,
        'use_doc_unwarping': config.use_doc_unwarping,
        'use_layout_detection': config.use_layout_detection,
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


def main():
    """Main evaluation function for PaddleOCR-VL."""
    
    parser = argparse.ArgumentParser(description="Evaluate PaddleOCR-VL model on a dataset")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin", help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final", help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test", help="Dataset split to evaluate")
    parser.add_argument("--output_dir", type=str, default="evaluation_results", help="Output directory")
    parser.add_argument("--max_samples", type=int, default=None, help="Maximum samples to evaluate")
    parser.add_argument("--use_doc_orientation_classify", action="store_true", help="Enable document orientation classification")
    parser.add_argument("--use_doc_unwarping", action="store_true", help="Enable document unwarping")
    parser.add_argument("--no_layout_detection", action="store_true", help="Disable layout detection")
    
    args = parser.parse_args()
    
    # Configuration
    config = EvaluationConfig(
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        output_dir=args.output_dir,
        max_samples=args.max_samples,
        use_doc_orientation_classify=args.use_doc_orientation_classify,
        use_doc_unwarping=args.use_doc_unwarping,
        use_layout_detection=not args.no_layout_detection,
    )
    
    # Create PaddleOCR-VL pipeline
    print("=" * 60)
    print("PaddleOCR-VL Evaluation")
    print("=" * 60)
    print("Initializing PaddleOCR-VL pipeline...")
    pipeline = PaddleOCRVL(
        use_doc_orientation_classify=config.use_doc_orientation_classify,
        use_doc_unwarping=config.use_doc_unwarping,
        use_layout_detection=config.use_layout_detection,
    )
    print("Pipeline initialized successfully.")
    
    print(f"\nLoading dataset {config.dataset_name}/{config.dataset_config}...")
    dataset = load_dataset(
        config.dataset_name,
        config.dataset_config,
        split=config.dataset_split
    )
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    print("\n" + "=" * 60)
    print("RUNNING EVALUATION")
    print("=" * 60)
    metrics, results = evaluate_model(pipeline, dataset, config)
    
    # Print results using format_metrics_summary
    print("\n" + format_metrics_summary(metrics['metrics']))
    
    print(f"\nModel: {metrics['model']}")
    print(f"Dataset: {metrics['dataset']} ({metrics['split']})")
    print(f"Total Samples: {metrics['total_samples']}")
    
    print(f"\nDetailed results saved to: {config.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {config.output_dir}/metrics_summary.json")
    
    # Show some examples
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

