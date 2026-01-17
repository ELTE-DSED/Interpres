"""
Prompt gallery management endpoints.
"""
from fastapi import APIRouter, HTTPException, Depends
from db import save_prompt, get_user_prompts, delete_prompt, get_prompt, update_prompt
from .schemas import PromptCreate, PromptResponse, PromptsListResponse
from .dependencies import verify_token, security

router = APIRouter()


@router.get("/prompts", response_model=PromptsListResponse)
async def list_prompts(credentials = Depends(security)):
    """Get all prompts for the authenticated user."""
    user_id = None
    if credentials:
        user_data = verify_token(credentials.credentials)
        if user_data:
            user_id = user_data.get("sub")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    prompts = get_user_prompts(user_id)
    return PromptsListResponse(
        prompts=[
            PromptResponse(
                id=p["id"],
                title=p["title"],
                content=p["content"],
                created_at=str(p["created_at"])
            )
            for p in prompts
        ]
    )


@router.get("/prompts/{prompt_id}", response_model=PromptResponse)
async def get_single_prompt(
    prompt_id: int,
    credentials = Depends(security)
):
    """Get a single prompt by ID."""
    user_id = None
    if credentials:
        user_data = verify_token(credentials.credentials)
        if user_data:
            user_id = user_data.get("sub")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    prompt = get_prompt(user_id, prompt_id)
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return PromptResponse(
        id=prompt["id"],
        title=prompt["title"],
        content=prompt["content"],
        created_at=str(prompt["created_at"])
    )


@router.post("/prompts", response_model=PromptResponse)
async def create_prompt(
    prompt: PromptCreate,
    credentials = Depends(security)
):
    """Create a new prompt in the user's gallery."""
    user_id = None
    if credentials:
        user_data = verify_token(credentials.credentials)
        if user_data:
            user_id = user_data.get("sub")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    prompt_id = save_prompt(user_id, prompt.title, prompt.content)
    saved = get_prompt(user_id, prompt_id)
    
    return PromptResponse(
        id=saved["id"],
        title=saved["title"],
        content=saved["content"],
        created_at=str(saved["created_at"])
    )


@router.delete("/prompts/{prompt_id}")
async def remove_prompt(
    prompt_id: int,
    credentials = Depends(security)
):
    """Delete a prompt from the user's gallery."""
    user_id = None
    if credentials:
        user_data = verify_token(credentials.credentials)
        if user_data:
            user_id = user_data.get("sub")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    deleted = delete_prompt(user_id, prompt_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return {"status": "deleted", "id": prompt_id}


@router.put("/prompts/{prompt_id}", response_model=PromptResponse)
async def edit_prompt(
    prompt_id: int,
    prompt_data: PromptCreate,
    credentials = Depends(security)
):
    """Update a prompt in the user's gallery."""
    user_id = None
    if credentials:
        user_data = verify_token(credentials.credentials)
        if user_data:
            user_id = user_data.get("sub")
    
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    updated = update_prompt(user_id, prompt_id, prompt_data.title, prompt_data.content)
    if not updated:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    # Get the updated prompt to return
    prompt = get_prompt(user_id, prompt_id)
    return PromptResponse(
        id=prompt["id"],
        title=prompt["title"],
        content=prompt["content"],
        created_at=prompt["created_at"]
    )
