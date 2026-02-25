import pytest

from db.users import create_or_update_user
from routes.dependencies import create_access_token, oauth
from unittest.mock import patch, AsyncMock
from fastapi.responses import RedirectResponse

def test_get_me_unauthorized(client):
    """Ensure accessing /auth/me without an auth token returns 401."""
    response = client.get("/auth/me")
    assert response.status_code == 401

def test_get_me_authorized(client, db_session):
    """Ensure authorized requests return the user details."""
    user_id = "api_user_1"
    create_or_update_user(user_id=user_id, email="apiuser@example.com", name="API User")
    
    # Generate a valid access token
    token = create_access_token({"sub": user_id, "email": "apiuser@example.com"})
    
    # Set the cookie in the client
    client.cookies.set("access_token", token)
    
    response = client.get("/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "apiuser@example.com"
    assert data["name"] == "API User"
    assert "api_keys" in data

    assert "api_keys" in data

def test_login_success_redirect(client, monkeypatch):
    """Test successful generation of the authorize redirect."""
    monkeypatch.setattr("routes.auth.GOOGLE_CLIENT_ID", "fake-client-id")
    
    # Patch the class-level method to avoid instance scope resolution
    with patch.object(oauth.google, "authorize_redirect", new_callable=AsyncMock) as mock_auth_req:
        mock_auth_req.return_value = RedirectResponse(url="https://google.com/oauth")
        response = client.get("/auth/login", follow_redirects=False)
        assert response.status_code in (302, 303, 307)
        assert response.headers["location"] == "https://google.com/oauth"

def test_callback_success(client, db_session):
    """Test successful OAuth callback user logic flow and JWT creation."""
    with patch.object(oauth.google, "authorize_access_token", new_callable=AsyncMock) as mock_access_req:
        mock_access_req.return_value = {
            "userinfo": {
                "sub": "oauth_user_1",
                "email": "oauth@example.com",
                "name": "OAuth User",
                "picture": "https://example.com/pic.jpg"
            }
        }
        
        response = client.get("/auth/callback", follow_redirects=False)
        assert response.status_code in (302, 303, 307)
        assert "scriptorium" in response.headers["location"]
        
        # Check that HTTPOnly cookie was set securely
        cookies = [cookie for cookie in response.headers.get_list("set-cookie") if "access_token=" in cookie]
        assert len(cookies) == 1
        assert "HttpOnly" in cookies[0]

def test_callback_missing_userinfo(client):
    """Test OAuth callback logic edgecase when provider drops userinfo block."""
    with patch.object(oauth.google, "authorize_access_token", new_callable=AsyncMock) as mock_access_req:
        mock_access_req.return_value = {}
        
        response = client.get("/auth/callback", follow_redirects=False)
        assert response.status_code in (302, 303, 307)
        # Redirects back to homepage with error string attached
        assert "error=" in response.headers["location"]

def test_callback_internal_exception(client):
    """Test fallback exception handler."""
    with patch.object(oauth.google, "authorize_access_token", new_callable=AsyncMock) as mock_access_req:
        mock_access_req.side_effect = Exception("Auth Server Timeout")
        
        response = client.get("/auth/callback", follow_redirects=False)
        assert response.status_code in (302, 303, 307)
        assert "Auth%20Server%20Timeout" in response.headers["location"]

def test_logout(client):
    """Test JWT logout clear properties."""
    # Simulate someone with a login token
    client.cookies.set("access_token", "dummy_token")
    response = client.get("/auth/logout", follow_redirects=False)
    
    assert response.status_code == 307
    # Ensures cookie clear flag string is generated
    cookies = response.headers.get_list("set-cookie")
    assert any("access_token=" in c and "Max-Age=0" in c for c in cookies) or \
           any("access_token=\"\";" in c for c in cookies)
