"""
User prompt gallery operations.
"""
from typing import Optional, Dict, Any, List
from sqlalchemy import desc
from .base import get_session
from .models import Prompt

def save_prompt(user_id: str, title: str, content: str) -> int:
    """Save a new prompt to user's gallery."""
    with get_session() as session:
        prompt = Prompt(user_id=user_id, title=title, content=content)
        session.add(prompt)
        session.flush()
        return prompt.id

def get_user_prompts(user_id: str) -> List[Dict[str, Any]]:
    """Get all prompts for a user."""
    with get_session() as session:
        prompts = session.query(Prompt).filter(Prompt.user_id == user_id)\
            .order_by(desc(Prompt.created_at)).all()
        
        return [
            {
                "id": p.id,
                "user_id": p.user_id,
                "title": p.title,
                "content": p.content,
                "created_at": p.created_at.isoformat() if p.created_at else None
            }
            for p in prompts
        ]

def get_prompt(user_id: str, prompt_id: int) -> Optional[Dict[str, Any]]:
    """Get a single prompt by ID."""
    with get_session() as session:
        p = session.query(Prompt).filter(
            Prompt.id == prompt_id,
            Prompt.user_id == user_id
        ).first()
        
        if p:
            return {
                "id": p.id,
                "user_id": p.user_id,
                "title": p.title,
                "content": p.content,
                "created_at": p.created_at.isoformat() if p.created_at else None
            }
        return None

def update_prompt(user_id: str, prompt_id: int, title: str, content: str) -> bool:
    """Update a prompt by ID. Returns True if updated."""
    with get_session() as session:
        p = session.query(Prompt).filter(
            Prompt.id == prompt_id,
            Prompt.user_id == user_id
        ).first()
        
        if p:
            p.title = title
            p.content = content
            return True
        return False

def delete_prompt(user_id: str, prompt_id: int) -> bool:
    """Delete a prompt by ID. Returns True if deleted."""
    with get_session() as session:
        count = session.query(Prompt).filter(
            Prompt.id == prompt_id,
            Prompt.user_id == user_id
        ).delete()
        return count > 0
