#!/usr/bin/env python3
"""
Debug script to inspect PaddleOCR raw output on a few samples.
"""

import os
import tempfile
from datasets import load_dataset
from PIL import Image
from paddleocr import PaddleOCR

def main():
    print("Loading PaddleOCR...")
    ocr = PaddleOCR(
        ocr_version="PP-OCRv5",
        lang="la",  # Latin
        device="cpu",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )
    
    print("\nLoading dataset...")
    dataset = load_dataset("wnkh/medieval-latin", "final", split="test")
    print(f"Dataset size: {len(dataset)}")
    
    # Test on first 3 samples
    for i in range(3):
        sample = dataset[i]
        image = sample['image'].convert("RGB")
        ground_truth = sample['text']
        
        print(f"\n{'='*60}")
        print(f"SAMPLE {i}")
        print(f"{'='*60}")
        print(f"Ground Truth: {ground_truth}")
        print(f"Image size: {image.size}")
        
        # Save image temporarily
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
            image.save(tmp_path)
        
        try:
            # Run OCR
            result = ocr.predict(tmp_path)
            
            print(f"\nRaw result type: {type(result)}")
            print(f"Result length: {len(result)}")
            
            for j, res in enumerate(result):
                print(f"\n--- Result item {j} ---")
                print(f"Type: {type(res)}")
                
                # Print all attributes
                if hasattr(res, '__dict__'):
                    print(f"Attributes: {list(res.__dict__.keys())}")
                
                # Try different ways to get text
                if hasattr(res, 'rec_texts'):
                    print(f"res.rec_texts: {res.rec_texts}")
                    
                if hasattr(res, 'rec_scores'):
                    print(f"res.rec_scores: {res.rec_scores}")
                
                if hasattr(res, 'json'):
                    print(f"res.json type: {type(res.json)}")
                    if callable(res.json):
                        print(f"res.json(): {res.json}")
                    else:
                        print(f"res.json: {res.json}")
                
                # Try to_json method
                if hasattr(res, 'to_json'):
                    try:
                        json_out = res.to_json()
                        print(f"res.to_json(): {json_out}")
                    except Exception as e:
                        print(f"to_json error: {e}")
                
                # Print string representation
                print(f"str(res): {str(res)[:500]}...")
                
                # Try print method
                if hasattr(res, 'print'):
                    print("Calling res.print():")
                    res.print()
                    
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

if __name__ == "__main__":
    main()
