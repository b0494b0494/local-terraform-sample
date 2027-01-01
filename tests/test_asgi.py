"""
Tests for FastAPI (ASGI) application endpoints
"""
import pytest
import sys
import os
from fastapi.testclient import TestClient

# Add parent directory to path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

# Import FastAPI app
from app_asgi import app

client = TestClient(app)


def test_root_endpoint():
    """Test root endpoint"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "running"
    assert data["framework"] == "FastAPI/ASGI"
    assert "app_name" in data
    assert "version" in data
    assert "timestamp" in data


def test_health_endpoint():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["framework"] == "FastAPI/ASGI"
    assert "timestamp" in data


def test_ready_endpoint():
    """Test readiness check endpoint"""
    response = client.get("/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["framework"] == "FastAPI/ASGI"
    assert "timestamp" in data


def test_info_endpoint():
    """Test info endpoint"""
    response = client.get("/info")
    assert response.status_code == 200
    data = response.json()
    assert "app_name" in data
    assert "version" in data
    assert "environment" in data
    assert data["framework"] == "FastAPI/ASGI"
    assert "timestamp" in data


def test_nonexistent_endpoint():
    """Test 404 handling for nonexistent endpoint"""
    response = client.get("/nonexistent")
    assert response.status_code == 404


def test_db_status_endpoint():
    """Without a database the status is reported, not an error"""
    response = client.get("/db/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "not_configured"
    assert data["framework"] == "FastAPI/ASGI"



def test_ready_with_db_check():
    """Ready endpoint reports the database state"""
    response = client.get("/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["database_connected"] is False
    assert data["framework"] == "FastAPI/ASGI"



def test_cache_stats_endpoint():
    """Cache stats answer even when Redis is not available"""
    response = client.get("/cache/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["framework"] == "FastAPI/ASGI"



def test_cache_clear_endpoint():
    """Cache clear requires authentication"""
    response = client.post("/cache/clear")
    assert response.status_code in [401, 403]


def test_root_with_caching():
    """Test root endpoint with caching support"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "cached" in data
    assert data["framework"] == "FastAPI/ASGI"


def test_login_endpoint():
    """Test login endpoint"""
    response = client.post("/auth/login", json={
        "username": "admin",
        "password": os.environ["DEMO_ADMIN_PASSWORD"]
    })
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["framework"] == "FastAPI/ASGI"



def test_validate_endpoint_no_token():
    """Test validate endpoint without token"""
    response = client.get("/auth/validate")
    assert response.status_code in [401, 403]  # depends on FastAPI version


def test_api_key_test_no_key():
    """Test API key endpoint without key"""
    response = client.get("/api-key-test")
    assert response.status_code == 401


def test_metrics_endpoint():
    """Test metrics endpoint"""
    response = client.get("/metrics")
    assert response.status_code == 200
    # Should return Prometheus format text
    assert "text/plain" in response.headers.get("content-type", "")


def test_traces_endpoint():
    """Test traces endpoint"""
    response = client.get("/traces")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["framework"] == "FastAPI/ASGI"


def test_apm_stats_endpoint():
    """Test APM stats endpoint"""
    response = client.get("/apm/stats")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "stats" in data
    assert data["framework"] == "FastAPI/ASGI"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
