"""
User account management operations.
"""
from typing import Optional, Dict, Any
from .base import get_session
from .models import User

def get_user(user_id: str) -> Optional[Dict[str, Any]]:
    """Get user by ID."""
    with get_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            return {
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "picture": user.picture,
                "created_at": user.created_at.isoformat() if user.created_at else None
            }
        return None

def create_or_update_user(user_id: str, email: str, name: str = None, picture: str = None) -> Dict[str, Any]:
    """Create or update a user."""
    with get_session() as session:
        # Check if exists
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            user.email = email
            user.name = name
            user.picture = picture
        else:
            user = User(id=user_id, email=email, name=name, picture=picture)
            session.add(user)
        
        # Commit handled by context manager
        session.flush() # flush to ensure we return what will be saved
        
        return {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "picture": user.picture
        }
