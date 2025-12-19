"""
Data preparation script for olmOCR finetuning.

Converts a HuggingFace dataset (with 'image' and 'text' columns) into olmOCR
training format (PDF files + Markdown files with YAML frontmatter).

olmOCR format requires:
- Single-page PDF files
- Corresponding markdown files with YAML frontmatter:
  ---
  primary_language: la
  is_rotation_valid: True
  rotation_correction: 0
  is_table: False
  is_diagram: False
  ---
  Document text goes here...

Usage:
    python prepare_data.py --output_dir /path/to/output
    python prepare_data.py --output_dir /path/to/output --split train
    python prepare_data.py --dataset_name wnkh/latin-mix --output_dir olmocr_data
    python prepare_data.py --output_dir /path/to/output --num_workers 8
"""

import argparse
import os
from functools import partial
from multiprocessing import Pool, cpu_count
from pathlib import Path
from typing import Optional, Tuple

from tqdm import tqdm

from datasets import load_dataset
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader


def image_to_pdf(img: Image.Image, pdf_path: str, dpi: int = 150, min_size: int = 28) -> None:
    """
    Convert a PIL Image to a single-page PDF.
    
    The PDF is sized to match the image dimensions. Images smaller than
    min_size in either dimension are padded with white background.
    
    Args:
        img: PIL Image object
        pdf_path: Path to save the output PDF
        dpi: DPI assumption for size conversion (default: 150)
        min_size: Minimum dimension in pixels (default: 28)
    """
    width, height = img.size
    
    # Pad image if either dimension is smaller than min_size
    if width < min_size or height < min_size:
        new_width = max(width, min_size)
        new_height = max(height, min_size)
        
        # Create new image with white background
        padded_img = Image.new('RGB', (new_width, new_height), (255, 255, 255))
        
        # Center the original image
        paste_x = (new_width - width) // 2
        paste_y = (new_height - height) // 2
        
        # Convert to RGB before pasting if needed
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        padded_img.paste(img, (paste_x, paste_y))
        img = padded_img
        width, height = new_width, new_height
    
    # Convert pixels to points (72 points per inch)
    width_pt = width * 72 / dpi
    height_pt = height * 72 / dpi
    
    # Ensure image is in RGB mode for PDF
    if img.mode != 'RGB':
        img = img.convert('RGB')
    
    c = canvas.Canvas(pdf_path, pagesize=(width_pt, height_pt))
    c.drawImage(ImageReader(img), 0, 0, width=width_pt, height=height_pt)
    c.save()


def create_markdown_file(text: str, md_path: str, language: str = "la") -> None:
    """
    Create a markdown file with YAML frontmatter for olmOCR training.
    
    Args:
        text: The ground truth text content
        md_path: Path to save the markdown file
        language: ISO language code (default: "la" for Latin)
    """
    frontmatter = f"""---
primary_language: {language}
is_rotation_valid: True
rotation_correction: 0
is_table: False
is_diagram: False
---
"""
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(frontmatter)
        f.write(text)


def process_sample(args: Tuple[int, dict, str, str]) -> Tuple[int, bool, Optional[str]]:
    """
    Process a single sample from the dataset.
    
    This function is designed to be called by multiprocessing workers.
    
    Args:
        args: Tuple containing (index, sample_data, output_dir, language)
              - sample_data contains 'image' (as bytes or PIL Image) and 'text'
    
    Returns:
        Tuple of (index, success, error_message)
    """
    idx, sample_data, output_dir, language = args
    
    try:
        # Reconstruct image from serialized data
        img = sample_data.get('image')
        if img is None:
            return (idx, False, "No image")
        
        # Get ground truth text
        gt_text = sample_data.get('text', '')
        if not gt_text:
            return (idx, False, "No text")
        
        # Define output paths
        base_name = f"{idx:06d}"
        pdf_path = os.path.join(output_dir, f"{base_name}.pdf")
        md_path = os.path.join(output_dir, f"{base_name}.md")
        
        # Convert image to PDF
        image_to_pdf(img, pdf_path)
        
        # Create markdown file
        create_markdown_file(gt_text, md_path, language=language)
        
        return (idx, True, None)
        
    except Exception as e:
        return (idx, False, str(e))


def prepare_olmocr_data(
    output_dir: str = "olmocr_training_data",
    dataset_name: str = "wnkh/latin-mix",
    dataset_config: Optional[str] = None,
    split: Optional[str] = None,
    language: str = "la",
    max_samples: Optional[int] = None,
    num_workers: int = 1,
) -> dict:
    """
    Prepare a HuggingFace dataset for olmOCR finetuning.
    
    Extracts images directly from the dataset (expects 'image' and 'text' columns).
    
    Args:
        output_dir: Directory to save the olmOCR format data
        dataset_name: HuggingFace dataset name
        dataset_config: Dataset configuration (optional)
        split: Specific split to process (train/test/validation), or None for all
        language: Language code for the YAML frontmatter
        max_samples: Maximum samples per split (for testing, optional)
        num_workers: Number of parallel workers (default: 1 for single-threaded)
    
    Returns:
        Dictionary with counts of processed files per split
    """
    os.makedirs(output_dir, exist_ok=True)
    
    splits = [split] if split else ["train", "test", "validation"]
    results = {}
    
    # Determine actual number of workers
    if num_workers <= 0:
        num_workers = cpu_count()
    
    for current_split in splits:
        print(f"\n{'='*60}")
        print(f"Processing {current_split} split")
        print(f"{'='*60}")
        
        # Create output directory for this split
        split_output_dir = os.path.join(output_dir, current_split)
        os.makedirs(split_output_dir, exist_ok=True)
        
        # Load dataset split
        config_str = f"/{dataset_config}" if dataset_config else ""
        print(f"Loading dataset {dataset_name}{config_str} ({current_split})...")
        try:
            if dataset_config:
                dataset = load_dataset(dataset_name, dataset_config, split=current_split)
            else:
                dataset = load_dataset(dataset_name, split=current_split)
            print(f"Found {len(dataset)} samples")
        except Exception as e:
            print(f"Warning: Could not load {current_split} split: {e}")
            continue
        
        # Limit samples if specified
        if max_samples and len(dataset) > max_samples:
            dataset = dataset.select(range(max_samples))
            print(f"Limited to {max_samples} samples")
        
        # Prepare arguments for parallel processing
        # Each sample is a tuple of (index, sample_data, output_dir, language)
        process_args = [
            (idx, {'image': sample['image'], 'text': sample.get('text', '')}, split_output_dir, language)
            for idx, sample in enumerate(dataset)
        ]
        
        processed = 0
        skipped = 0
        errors = []
        
        if num_workers == 1:
            # Single-threaded processing with progress bar
            for args in tqdm(process_args, desc=f"Converting {current_split}"):
                idx, success, error_msg = process_sample(args)
                if success:
                    processed += 1
                else:
                    skipped += 1
                    if error_msg and error_msg not in ("No image", "No text"):
                        errors.append(f"Sample {idx}: {error_msg}")
                        if len(errors) <= 5:
                            tqdm.write(f"Error at sample {idx}: {error_msg}")
        else:
            # Multi-process parallel processing
            print(f"Using {num_workers} parallel workers")
            with Pool(processes=num_workers) as pool:
                # Use imap_unordered for better performance with progress bar
                results_iter = pool.imap_unordered(process_sample, process_args, chunksize=100)
                
                for idx, success, error_msg in tqdm(results_iter, total=len(process_args), desc=f"Converting {current_split}"):
                    if success:
                        processed += 1
                    else:
                        skipped += 1
                        if error_msg and error_msg not in ("No image", "No text"):
                            errors.append(f"Sample {idx}: {error_msg}")
                            if len(errors) <= 5:
                                tqdm.write(f"Error at sample {idx}: {error_msg}")
        
        results[current_split] = {
            'processed': processed,
            'skipped': skipped,
            'total': len(dataset),
            'errors': len(errors)
        }
        
        print(f"\n{current_split.upper()} Results:")
        print(f"  Processed: {processed}")
        print(f"  Skipped:   {skipped}")
        print(f"  Errors:    {len(errors)}")
        print(f"  Total:     {len(dataset)}")
        
        if errors and len(errors) > 5:
            print(f"  (First 5 errors shown, {len(errors) - 5} more suppressed)")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Prepare HuggingFace dataset for olmOCR finetuning"
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="olmocr_training_data",
        help="Output directory for olmOCR format data"
    )
    parser.add_argument(
        "--dataset_name",
        type=str,
        default="wnkh/latin-mix",
        help="HuggingFace dataset name"
    )
    parser.add_argument(
        "--dataset_config",
        type=str,
        default=None,
        help="Dataset configuration (optional)"
    )
    parser.add_argument(
        "--split",
        type=str,
        default=None,
        choices=["train", "test", "validation"],
        help="Specific split to process (default: all splits)"
    )
    parser.add_argument(
        "--language",
        type=str,
        default="la",
        help="ISO language code for frontmatter (default: la for Latin)"
    )
    parser.add_argument(
        "--max_samples",
        type=int,
        default=None,
        help="Maximum samples per split (for testing)"
    )
    parser.add_argument(
        "--num_workers",
        type=int,
        default=1,
        help="Number of parallel workers (default: 1, use 0 or -1 for all CPU cores)"
    )
    
    args = parser.parse_args()
    
    # Resolve num_workers
    actual_workers = args.num_workers if args.num_workers > 0 else cpu_count()
    
    print("=" * 60)
    print("olmOCR Data Preparation Script")
    print("=" * 60)
    print(f"Output directory:  {args.output_dir}")
    print(f"Dataset:           {args.dataset_name}")
    if args.dataset_config:
        print(f"Config:            {args.dataset_config}")
    print(f"Split:             {args.split or 'all'}")
    print(f"Language:          {args.language}")
    if args.max_samples:
        print(f"Max samples:       {args.max_samples}")
    print(f"Workers:           {actual_workers}")
    
    results = prepare_olmocr_data(
        output_dir=args.output_dir,
        dataset_name=args.dataset_name,
        dataset_config=args.dataset_config,
        split=args.split,
        language=args.language,
        max_samples=args.max_samples,
        num_workers=args.num_workers,
    )
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    total_processed = sum(r['processed'] for r in results.values())
    total_skipped = sum(r['skipped'] for r in results.values())
    
    for split_name, counts in results.items():
        print(f"{split_name}: {counts['processed']} processed, {counts['skipped']} skipped")
    
    print(f"\nTotal: {total_processed} files created")
    print(f"Output location: {os.path.abspath(args.output_dir)}")
    
    print("\n" + "=" * 60)
    print("Next Steps")
    print("=" * 60)
    print("1. Set up olmOCR training config (see olmocr/train/configs/v0.4.0/)")
    print("2. Update dataset paths in your config YAML to point to:")
    print(f"   {os.path.abspath(args.output_dir)}")
    print("3. Run training:")
    print("   python -m olmocr.train.train --config your_config.yaml")


if __name__ == "__main__":
    main()
