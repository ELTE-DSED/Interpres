import json
import os
import uuid

# Define paths
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.abspath(os.path.join(BACKEND_DIR, "..", ".."))

# Input files
FILES = {
    "cappelli": os.path.join(DATA_DIR, "cappelli_vector_ready.jsonl"),
    "kriston_medieval": os.path.join(DATA_DIR, "kriston_medieval_latin.txt"),
    "medieval_clean": os.path.join(DATA_DIR, "Medieval_Latin_clean.txt"),
    "kriston_words": os.path.join(DATA_DIR, "kriston_WORDS.txt"),
}

OUTPUT_FILE = os.path.join(DATA_DIR, "data_unified.jsonl")


def parse_kriston_medieval(filepath):
    """Parses 'Latina : English' format."""
    data = []
    try:
        with open(filepath, encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(" : ", 1)
                if len(parts) == 2:
                    latin, english = parts
                    data.append(
                        {
                            "id": f"kriston_medieval_{uuid.uuid4().hex[:8]}",
                            "text": f"Latin: {latin}\nEnglish: {english}",
                            "metadata": {
                                "source": "kriston_medieval_latin",
                                "latin_term": latin.strip(),
                                "english_def": english.strip(),
                            },
                        }
                    )
    except FileNotFoundError:
        print(f"Warning: {filepath} not found.")
    return data


def parse_medieval_clean(filepath):
    """Parses 'Latina: English' format."""
    data = []
    try:
        with open(filepath, encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    parts = line.strip().split(":", 1)
                    if len(parts) == 2:
                        latin, english = parts
                        data.append(
                            {
                                "id": f"medieval_clean_{uuid.uuid4().hex[:8]}",
                                "text": f"Latin: {latin}\nEnglish: {english}",
                                "metadata": {
                                    "source": "medieval_latin_clean",
                                    "latin_term": latin.strip(),
                                    "english_def": english.strip(),
                                },
                            }
                        )
    except FileNotFoundError:
        print(f"Warning: {filepath} not found.")
    return data


def parse_kriston_words(filepath):
    """Parses 'LATIN: GRAMMAR \ENGLISH' format."""
    data = []
    try:
        with open(filepath, encoding="utf-8", errors="replace") as f:
            for line in f:
                # Example: A: INTERJ \Ah!;
                if "\\" in line:
                    parts = line.strip().split("\\", 1)
                    if len(parts) == 2:
                        left_part, english = parts
                        # Split Latin and Grammar
                        if ":" in left_part:
                            latin, grammar = left_part.split(":", 1)
                            text = f"Latin: {latin.strip()}\nGrammar: {grammar.strip()}\nEnglish: {english.strip()}"
                            data.append(
                                {
                                    "id": f"kriston_words_{uuid.uuid4().hex[:8]}",
                                    "text": text,
                                    "metadata": {
                                        "source": "kriston_words",
                                        "latin_term": latin.strip(),
                                        "grammar": grammar.strip(),
                                        "english_def": english.strip(),
                                    },
                                }
                            )
    except FileNotFoundError:
        print(f"Warning: {filepath} not found.")
    return data


def process_cappelli(filepath):
    """Reads existing JSONL and normalizes it."""
    data = []
    try:
        with open(filepath, encoding="utf-8") as f:
            for line in f:
                item = json.loads(line)
                # Ensure structure matches
                if "id" not in item:
                    item["id"] = f"cappelli_{uuid.uuid4().hex[:8]}"
                if "metadata" not in item:
                    item["metadata"] = {"source": "cappelli"}
                else:
                    item["metadata"]["source"] = "cappelli"

                data.append(item)
    except FileNotFoundError:
        print(f"Warning: {filepath} not found.")
    return data


def main():
    all_data = []

    print("Processing Kriston Medieval Latin...")
    all_data.extend(parse_kriston_medieval(FILES["kriston_medieval"]))

    print("Processing Medieval Latin Clean...")
    all_data.extend(parse_medieval_clean(FILES["medieval_clean"]))

    print("Processing Kriston WORDS...")
    all_data.extend(parse_kriston_words(FILES["kriston_words"]))

    print("Processing Cappelli...")
    all_data.extend(process_cappelli(FILES["cappelli"]))

    print(f"Total records: {len(all_data)}")
    print(f"Writing to {OUTPUT_FILE}...")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for item in all_data:
            f.write(json.dumps(item) + "\n")

    print("Done!")


if __name__ == "__main__":
    main()
