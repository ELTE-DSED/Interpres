#!/usr/bin/env python3
"""
Push trained TrOCR model to HuggingFace Hub.

Usage:
    python push_to_hub.py
    python push_to_hub.py --model_path ./trocr_latin_finetuned --repo_name wnkh/my-model
"""

import argparse
import os

os.environ["HF_TOKEN"] = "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"

from transformers import TrOCRProcessor, VisionEncoderDecoderModel


def push_to_hub(
    model_path: str = "./trocr_latin_finetuned",
    repo_name: str = "wnkh/trocr-latin-finetuned",
    private: bool = False,
):
    """
    Push a trained TrOCR model to HuggingFace Hub.

    Args:
        model_path: Local path to the trained model
        repo_name: HuggingFace Hub repository name (e.g., 'username/model-name')
        private: Whether to make the repository private
    """
    print("=" * 60)
    print("Pushing TrOCR Model to HuggingFace Hub")
    print("=" * 60)
    print(f"Model path:  {model_path}")
    print(f"Repository:  {repo_name}")
    print(f"Private:     {private}")
    print()

    # Check if model path exists
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model path not found: {model_path}")

    # Load model and processor
    print("Loading model...")
    model = VisionEncoderDecoderModel.from_pretrained(model_path)

    print("Loading processor...")
    processor = TrOCRProcessor.from_pretrained(model_path)

    # Push to Hub
    print(f"\nPushing model to {repo_name}...")
    model.push_to_hub(repo_name, private=private)

    print(f"Pushing processor to {repo_name}...")
    processor.push_to_hub(repo_name, private=private)

    print("\n" + "=" * 60)
    print("Upload complete!")
    print("=" * 60)
    print(f"Model available at: https://huggingface.co/{repo_name}")


def main():
    parser = argparse.ArgumentParser(description="Push trained TrOCR model to HuggingFace Hub")
    parser.add_argument(
        "--model_path", type=str, default="./trocr_latin_finetuned", help="Path to the trained model directory"
    )
    parser.add_argument(
        "--repo_name",
        type=str,
        default="wnkh/trocr-latin-finetuned",
        help="HuggingFace Hub repository name (e.g., 'username/model-name')",
    )
    parser.add_argument("--private", action="store_true", help="Make the repository private")

    args = parser.parse_args()

    push_to_hub(
        model_path=args.model_path,
        repo_name=args.repo_name,
        private=args.private,
    )


if __name__ == "__main__":
    main()
