"""
Pytest configuration and fixtures for Grokipedia API tests.
"""

import pytest
import os
from typing import Generator

# Set test environment variables before any imports
os.environ["GROKIPEDIA_API_KEYS"] = "test-api-key-123,another-test-key-456"


@pytest.fixture(scope="session")
def test_api_keys():
    """Provide test API keys for testing"""
    return {
        "valid_key_1": "test-api-key-123",
        "valid_key_2": "another-test-key-456",
        "invalid_key": "invalid-key-789"
    }


@pytest.fixture(scope="session")
def test_client():
    """Create a test client for the API"""
    from fastapi.testclient import TestClient
    from main import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset the search cache before each test"""
    from main import search_cache
    yield
    search_cache.clear()

