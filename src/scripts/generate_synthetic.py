import os
import logging
from datasets import load_dataset, Dataset, concatenate_datasets
from huggingface_hub.hf_api import HfFolder
from dotenv import load_dotenv
from openai import OpenAI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
You are a text corruption assistant specializing in historical manuscripts.  
Your role is to introduce realistic transcription noise into historical texts while preserving their meaning and structure.  

Guidelines:  
- Only introduce noise in the form of plausible typos, misspellings, or orthographic inconsistencies.  
- Never change the semantic content or structure of the transcript.  
- Ensure that the style of errors is consistent with the linguistic and historical context.
- Output only the modified transcript. Do not include explanations, reasoning, or extra commentary.  
"""

BASE_PROMPT = """
This is a transcript in <language> language, written in <script_type> style during the <century> century in the <region> region.  
Your task is to introduce realistic noise into this transcript. This noise should simulate natural errors such as typos, inconsistent spelling, or minor orthographic variations.  

Important constraints:  
- Do not alter the overall structure of the text.  
- Do not change the meaning of the text.  
- The errors should look authentic for the historical and linguistic context.
- Return only the noisy transcript, without any explanations or additional text. 

Input: <text>
"""

if __name__ == "__main__":
    load_dotenv()
    HfFolder.save_token(os.getenv("HF_TOKEN"))

    hf_repo_name = 'wnkh/medieval-synthetic-wrong-text-10k'
    try:
        existing_dataset = load_dataset(hf_repo_name, split='train')
        logger.info(f"Loaded existing dataset from hub, {len(existing_dataset)} rows found.")
    except Exception:
        existing_dataset = Dataset.from_list([])
        logger.info("No existing dataset found. Starting fresh.")

    split = 'train'
    start_idx = 10
    end_idx = 1_000

    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
    )

    logger.info("Setting up and loading dataset...")
    dataset = load_dataset('CATMuS/medieval', split=f'{split}[{start_idx}:{end_idx}]')
    logger.info("Dataset loaded!")

    synthetics = []

    for idx, row in enumerate(dataset):
        prompt = BASE_PROMPT\
                .replace('<language>', row['language'])\
                .replace('<script_type>', row['script_type'])\
                .replace('<century>', str(row['century']))\
                .replace('<region>', row['region'])\
                .replace('<text>', row['text'])

        completion = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL"),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
        )

        new_row = row.copy()
        new_row["synthetic_wrong_text"] = completion.choices[0].message.content
        synthetics.append(new_row)

    dataset = Dataset.from_list(synthetics)
    dataset = dataset.remove_columns(
        [col for col in dataset.column_names if col not in ["text", "synthetic_wrong_text"]]
    )
    dataset = concatenate_datasets([existing_dataset, dataset])
    dataset.push_to_hub(hf_repo_name, split='train', private=False)

    logger.info("All samples processed and uploaded!")
