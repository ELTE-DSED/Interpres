import io
import os
import time
import logging
from google import genai
from google.genai import types
from datasets import load_dataset
from huggingface_hub.hf_api import HfFolder
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def send_request(client, model, prompt: str, config = {}) -> str:
    response = client.models.generate_content(
        model=model,
        contents=[prompt],
        config=config
    )

    return response.text

def get_balanced_client(curr_key_id, all_keys):
    api_key = all_keys[curr_key_id]
    return genai.Client(api_key=api_key), (curr_key_id + 1) % len(all_keys)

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
    split = 'train'
    start_idx = 0
    end_idx = 100
    # DATASET_NAME = 'CATMuS/medieval'
    DATASET_NAME = 'CATMuS/medieval-samples'
    GEMINI_MODEL = 'gemini-2.0-flash'

    logger.info("Setting up and loading dataset...")

    HfFolder.save_token(os.getenv("HF_TOKEN"))
    dataset = load_dataset(DATASET_NAME, split=f'{split}[{start_idx}:{end_idx}]')
    api_keys = os.getenv("GOOGLE_API_KEYS").split(",")

    client, curr_key_id = get_balanced_client(curr_key_id=0, all_keys=api_keys)
    print(api_keys)

    logger.info("Setup complete!")

    synthetics = [None] * len(dataset)

    for idx, row in enumerate(dataset):
        prompt = BASE_PROMPT\
                .replace('<language>', row['language'])\
                .replace('<script_type>', row['script_type'])\
                .replace('<century>', str(row['century']))\
                .replace('<region>', row['region'])\
                .replace('<text>', row['text'])

        ok = False
        while not ok:
            try:
                response = send_request(client, GEMINI_MODEL, prompt, config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT))
                ok = True
                logger.info(f"Generated synthetic for {split} {idx} row")
            except Exception as e:
                logger.error(f"Error generating synthetic for {split} {idx} row: {e}")
                client, curr_key_id = get_balanced_client(curr_key_id=curr_key_id, all_keys=api_keys)
            finally:
                time.sleep(5)

        synthetics[idx] = response

    dataset.add_column('synthetic', synthetics)
    dataset.save_to_disk(f'{DATASET_NAME}-synthetic-{split}-{start_idx}-{end_idx}')