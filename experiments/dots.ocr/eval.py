"""
Evaluation script for dots.ocr model using vLLM HTTP API.
Evaluates OCR performance with CER, exact match, BLEU, and edit distance metrics.
Uses eval_metrics.py for standardized metric calculations.
"""

import argparse
import os
import sys
import json
import base64
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from io import BytesIO

from PIL import Image
from datasets import load_dataset
from tqdm import tqdm
from openai import OpenAI

# Import eval_metrics - expects it to be in the same directory or in PYTHONPATH
# If running from a different location, copy eval_metrics.py to the same directory
try:
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )
except ImportError:
    # Try adding current script directory to path
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from eval_metrics import (
        compute_all_metrics,
        compute_sample_metrics,
        format_metrics_summary,
    )

def pil_image_to_base64(image: Image.Image, format: str = 'PNG') -> str:
    """Convert PIL Image to base64 encoded string."""
    buffered = BytesIO()
    image.save(buffered, format=format)
    base64_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
    return f"data:image/{format.lower()};base64,{base64_str}"


@dataclass
class EvaluationConfig:
    """Configuration for OCR evaluation."""
    # Server settings
    protocol: str = "http"
    ip: str = "localhost"
    port: int = 8000
    model_name: str = "rednote-hilab/dots.ocr"
    
    # Dataset settings
    dataset_name: str = "wnkh/medieval-latin"
    dataset_config: str = "final"
    dataset_split: str = "test"
    
    # Inference settings
    temperature: float = 0.1
    top_p: float = 0.9
    max_completion_tokens: int = 32768
    prompt: str = "Extract the text content from this image."
    
    # Output settings
    output_dir: str = "evaluation_results"
    
    @property
    def server_url(self) -> str:
        return f"{self.protocol}://{self.ip}:{self.port}/v1"





def inference_with_vllm(
    client: OpenAI,
    image: Image.Image,
    prompt: str,
    config: EvaluationConfig,
) -> Optional[str]:
    """
    Run inference on a single image using vLLM HTTP API.
    
    Args:
        client: OpenAI client configured for vLLM server
        image: PIL Image to process
        prompt: The OCR prompt
        config: Evaluation configuration
    
    Returns:
        Predicted text or None if error
    """
    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": pil_image_to_base64(image)},
                },
                {
                    "type": "text",
                    "text": f"<|img|><|imgpad|><|endofimg|>{prompt}"
                }
            ],
        }
    ]
    
    try:
        response = client.chat.completions.create(
            messages=messages,
            model=config.model_name,
            max_completion_tokens=config.max_completion_tokens,
            temperature=config.temperature,
            top_p=config.top_p,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"Request error: {e}")
        return None


def evaluate_sample(
    client: OpenAI,
    sample: Dict[str, Any],
    config: EvaluationConfig,
    index: int,
) -> Dict[str, Any]:
    """
    Evaluate a single sample using eval_metrics module.
    
    Args:
        client: OpenAI client
        sample: Dataset sample with 'image' and 'text' fields
        config: Evaluation configuration
        index: Sample index
    
    Returns:
        Result dictionary with metrics (raw, normalized, cleaned)
    """
    # Get image
    image = sample['image']
    if not isinstance(image, Image.Image):
        image = Image.open(image).convert("RGB")
    else:
        image = image.convert("RGB")
    
    ground_truth = sample['text']
    
    # Run inference
    predicted_text = inference_with_vllm(client, image, config.prompt, config)
    
    if predicted_text is None:
        predicted_text = ''
    
    # Calculate metrics using eval_metrics module
    metrics = compute_sample_metrics(predicted_text, ground_truth)
    
    return {
        'index': index,
        'ground_truth': ground_truth,
        'prediction': predicted_text,
        'metrics': metrics,
        'error': 'Inference failed' if predicted_text == '' else None
    }


def evaluate_model(
    client: OpenAI,
    dataset,
    config: EvaluationConfig,
) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Evaluate the OCR model on the test dataset.
    
    Args:
        client: OpenAI client configured for vLLM server
        dataset: The test dataset
        config: Evaluation configuration
    
    Returns:
        Tuple of (metrics dict, results list)
    """
    os.makedirs(config.output_dir, exist_ok=True)
    
    total_samples = len(dataset)
    all_results = []
    
    print(f"Evaluating on {total_samples} samples...")
    print(f"Server: {config.server_url}")
    print(f"Model: {config.model_name}")
    
    # Process samples one by one (HTTP API doesn't support batching like direct vLLM)
    for i, sample in enumerate(tqdm(dataset, desc="Evaluating")):
        result = evaluate_sample(client, sample, config, i)
        all_results.append(result)
    
    # Extract predictions and ground truths for aggregate metrics
    predictions = [r.get('prediction', '') for r in all_results]
    ground_truths = [r.get('ground_truth', '') for r in all_results]
    
    # Compute aggregate metrics using eval_metrics module (raw, normalized, cleaned)
    raw_metrics = compute_all_metrics(predictions, ground_truths)
    
    normalized_preds = [normalize_text(p) for p in predictions]
    normalized_gts = [normalize_text(gt) for gt in ground_truths]
    normalized_metrics = compute_all_metrics(normalized_preds, normalized_gts)
    
    cleaned_preds = [clean_text(p) for p in predictions]
    cleaned_gts = [clean_text(gt) for gt in ground_truths]
    cleaned_metrics = compute_all_metrics(cleaned_preds, cleaned_gts)
    
    metrics = {
        'model_name': config.model_name,
        'server_url': config.server_url,
        'dataset': f"{config.dataset_name}/{config.dataset_config}",
        'split': config.dataset_split,
        'total_samples': total_samples,
        'timestamp': datetime.now().isoformat(),
        'metrics': {
            'raw': raw_metrics,
            'normalized': normalized_metrics,
            'cleaned': cleaned_metrics
        }
    }
    
    # Save detailed results
    results_file = os.path.join(config.output_dir, 'detailed_results.json')
    with open(results_file, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, indent=4, ensure_ascii=False)
    
    # Save metrics summary
    metrics_file = os.path.join(config.output_dir, 'metrics_summary.json')
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics, f, indent=4)
    
    return metrics, all_results


def main():
    """Main evaluation function using vLLM HTTP API."""
    
    parser = argparse.ArgumentParser(description="Evaluate dots.ocr model on a dataset")
    parser.add_argument("--ip", type=str, default="localhost", help="vLLM server IP")
    parser.add_argument("--port", type=int, default=8000, help="vLLM server port")
    parser.add_argument("--model_name", type=str, default="model", help="Model name")
    parser.add_argument("--dataset_name", type=str, default="wnkh/medieval-latin", help="Dataset name")
    parser.add_argument("--dataset_config", type=str, default="final", help="Dataset config")
    parser.add_argument("--dataset_split", type=str, default="test", help="Dataset split to evaluate")
    parser.add_argument("--prompt", type=str, default="Extract the text content from this image.", help="OCR prompt")
    parser.add_argument("--output_dir", type=str, default="evaluation_results", help="Output directory")
    parser.add_argument("--temperature", type=float, default=0.1, help="Sampling temperature")
    parser.add_argument("--top_p", type=float, default=0.9, help="Top-p sampling")
    parser.add_argument("--max_tokens", type=int, default=32768, help="Max completion tokens")
    
    args = parser.parse_args()
    
    # Configuration
    config = EvaluationConfig(
        ip=args.ip,
        port=args.port,
        model_name=args.model_name,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        dataset_split=args.dataset_split,
        prompt=args.prompt,
        output_dir=args.output_dir,
        temperature=args.temperature,
        top_p=args.top_p,
        max_completion_tokens=args.max_tokens,
    )
    
    # Create OpenAI client for vLLM server
    print("Connecting to vLLM server...")
    client = OpenAI(
        api_key=os.environ.get("API_KEY", "0"),
        base_url=config.server_url
    )
    
    print("Loading test dataset...")
    dataset = load_dataset(
        config.dataset_name,
        config.dataset_config,
        split=config.dataset_split
    )
    print(f"Dataset loaded: {len(dataset)} samples")
    
    # Run evaluation
    metrics, results = evaluate_model(client, dataset, config)
    
    # Print results using format_metrics_summary
    print("\n" + "=" * 60)
    print("EVALUATION RESULTS")
    print("=" * 60)
    print(f"Model: {metrics['model_name']}")
    print(f"Server: {metrics['server_url']}")
    print(f"Dataset: {metrics['dataset']}")
    print(f"Split: {metrics['split']}")
    print(f"Total Samples: {metrics['total_samples']}")
    print("-" * 60)
    print(format_metrics_summary(metrics['metrics']))
    print("=" * 60)
    print(f"\nDetailed results saved to: {config.output_dir}/detailed_results.json")
    print(f"Metrics summary saved to: {config.output_dir}/metrics_summary.json")
    
    # Show some examples
    print("\n" + "=" * 60)
    print("SAMPLE PREDICTIONS (First 5)")
    print("=" * 60)
    for i, result in enumerate(results[:5]):
        print(f"\nSample {i + 1}:")
        print(f"Ground Truth: {result['ground_truth']}")
        print(f"Prediction:   {result['prediction']}")
        raw_metrics = result.get('metrics', {}).get('raw', {})
        print(f"Exact Match:  {raw_metrics.get('exact_match', False)}")
        print(f"CER:          {raw_metrics.get('cer', 0) * 100:.2f}%")
        print(f"Edit Dist:    {raw_metrics.get('edit_distance', 0)}")
        print("-" * 60)
    
    # Show error statistics if any
    errors = [r for r in results if r.get('error') is not None]
    if errors:
        print(f"\nTotal errors encountered: {len(errors)}")
        print("First error:", errors[0].get('error', 'Unknown'))


if __name__ == "__main__":
    main()
