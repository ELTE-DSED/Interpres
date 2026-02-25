import pytest

def test_health_check(client):
    """Test health check logic."""
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

def test_serve_uploaded_image(client, tmp_path, monkeypatch):
    """Test uploaded image rendering directly linking isolation bounds natively avoiding filesystem corruption."""
    # Point upload dir to Pytest isolated tmp
    monkeypatch.setattr("routes.utils.UPLOADS_PATH", tmp_path)
    
    # 1. 404 Missing Image
    res_404 = client.get("/uploads/missing.png")
    assert res_404.status_code == 404
    assert res_404.json() == {"detail": "Image not found"}
    
    # 2. 200 Present Image
    test_file = tmp_path / "exist.png"
    test_file.write_bytes(b"dummy image bytes content")
    
    res_200 = client.get("/uploads/exist.png")
    assert res_200.status_code == 200
    assert res_200.content == b"dummy image bytes content"
