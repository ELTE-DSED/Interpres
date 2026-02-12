
import json
import os

from datasets import Dataset
from huggingface_hub import login

# Configuration
DATA_FILE = "data_unified.jsonl"
REPO_ID = "wnkh/interpres-medieval-latin"

def load_data():
    """Load data from JSONL and group by source."""
    filepath = os.path.join(os.path.dirname(__file__), "..", "..", "..", DATA_FILE)
    if not os.path.exists(filepath):
        print(f"Error: {filepath} not found. Run standardize_data.py first.")
        return None

    data_by_source = {}
    
    print(f"Loading {filepath}...")
    with open(filepath, encoding="utf-8") as f:
        for line in f:
            item = json.loads(line)
            source = item.get("metadata", {}).get("source", "unknown")
            
            # Normalize source names for subsets
            if "cappelli" in source:
                subset = "cappelli"
                # Fix for Arrow type inference (mixed numbers/strings in period/category)
                if "metadata" in item:
                    meta = item["metadata"]
                    # Force period to string
                    if "period" in meta:
                        meta["period"] = str(meta["period"])
                    # Force category to string if it exists (saw NaN in head)
                    if "category" in meta:
                        # Handle NaN which might be parsed as float nan
                        val = meta["category"]
                        if isinstance(val, float) and (val != val or val is None): # NaN check
                             meta["category"] = None
                        else:
                             meta["category"] = str(val) if val is not None else None
            elif "kriston" in source and "words" in source:
                subset = "words"
            elif "kriston" in source:
                subset = "kriston"
            elif "medieval" in source and "clean" in source:
                subset = "clean"
            else:
                subset = "other"
                
            if subset not in data_by_source:
                data_by_source[subset] = []
            
            data_by_source[subset].append(item)
            
    return data_by_source

def main():
    # 1. Login to HF (expecting token in env or already logged in)
    if "HF_TOKEN" in os.environ:
        print("Logging in with HF_TOKEN...")
        login(token=os.environ["HF_TOKEN"])
    
    # 2. Load and Group Data
    data_groups = load_data()
    if not data_groups:
        return

    # 3. Create DatasetDict with Subsets
    # Note: HF Datasets usually use 'train', 'test' splits within a subset (config).
    # Since we want different *subsets* (configs), we might need to push them separately 
    # or use the 'default' config with splits if they are compatible.
    # However, user asked for "each subset from a file".
    # Best approach for disparate data: Push as separate configs or just separate splits in one config?
    # Given they have same schema (id, text, metadata), we can use splits or a single dataset with a 'source' column.
    # User said "push the dataset... with each subset".
    # Let's create a single DatasetDict where keys are the subset names (mapping to splits).
    
    datasets = {}
    for subset, items in data_groups.items():
        print(f"Creating dataset for '{subset}' ({len(items)} items)...")
        datasets[subset] = Dataset.from_list(items)
    
    # 4. Push to Hub
    # Standard DatasetDict push requires identical schemas across splits.
    # Since our subsets have different metadata schemas (e.g. 'grammar' field),
    # we must push them as separate configurations.
    
    print(f"Pushing to {REPO_ID}...")
    
    for subset, dataset in datasets.items():
        print(f"Pushing config '{subset}'...")
        try:
            # Push as "train" split of a specific config
            dataset.push_to_hub(REPO_ID, config_name=subset, split="train", private=True)
            print(f"Successfully pushed '{subset}' config.")
        except Exception as e:
            print(f"Error pushing '{subset}': {e}")
            
    print("All uploads attempted.")

if __name__ == "__main__":
    main()
