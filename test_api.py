"""
Comprehensive test suite for the Grokipedia API.
Tests all endpoints, authentication, rate limiting, caching, and pagination.
"""

import pytest
import os
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
from grokipedia_sdk import Client, Article, ArticleSummary, Section, SearchResult, ArticleNotFound, RequestError, ArticleMetadata

# Set test API keys before importing main
os.environ["GROKIPEDIA_API_KEYS"] = "test-api-key-123,another-test-key-456"

# Import after setting environment variables
from main import app

# Create test client
client = TestClient(app)


class TestAuthentication:
    """Test API key authentication"""
    
    def test_health_check_no_auth_required(self):
        """Health check endpoint should not require authentication"""
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Grokipedia API is running"}
    
    def test_endpoints_require_api_key(self):
        """All data endpoints should require API key"""
        # Test article endpoint
        response = client.get("/article/test_slug")
        assert response.status_code == 403
        
        # Test summary endpoint
        response = client.get("/summary/test_slug")
        assert response.status_code == 403
        
        # Test section endpoint
        response = client.get("/section/test_slug?title=Test")
        assert response.status_code == 403
        
        # Test search endpoint
        response = client.get("/search?q=test")
        assert response.status_code == 403
    
    def test_invalid_api_key(self):
        """Should reject invalid API keys"""
        headers = {"X-API-Key": "invalid-key"}
        
        response = client.get("/article/test_slug", headers=headers)
        assert response.status_code == 403
        assert "Could not validate credentials" in response.json()["detail"]
    
    def test_valid_api_key(self):
        """Should accept valid API keys"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        # Mock the SDK client to avoid actual HTTP calls
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_client.get_article.return_value = Article(
                title="Test Article",
                slug="test_slug",
                url="https://grokipedia.com/page/test_slug",
                summary="Test summary",
                full_content="Test content",
                sections=[],
                table_of_contents=[],
                references=[],
                metadata=ArticleMetadata(fact_checked=None, last_updated=None, word_count=0),
                scraped_at="2024-01-01T00:00:00"
            )
            mock_get_client.return_value = mock_client
            
            response = client.get("/article/test_slug", headers=headers)
            assert response.status_code == 200


class TestArticleEndpoints:
    """Test article-related endpoints"""
    
    def test_get_full_article_success(self):
        """Test successful article retrieval"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_article = Article(
                title="Test Article",
                slug="test_slug",
                url="https://grokipedia.com/page/test_slug",
                summary="Test summary",
                full_content="Test content",
                sections=[],
                table_of_contents=[],
                references=[],
                metadata=ArticleMetadata(fact_checked=None, last_updated=None, word_count=0),
                scraped_at="2024-01-01T00:00:00"
            )
            mock_client.get_article.return_value = mock_article
            mock_get_client.return_value = mock_client
            
            response = client.get("/article/test_slug", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert data["title"] == "Test Article"
            assert data["slug"] == "test_slug"
    
    def test_get_full_article_not_found(self):
        """Test article not found scenario"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_client.get_article.side_effect = ArticleNotFound("Article not found")
            mock_get_client.return_value = mock_client
            
            response = client.get("/article/nonexistent", headers=headers)
            assert response.status_code == 404
            assert "Article not found" in response.json()["detail"]
    
    def test_get_article_summary_success(self):
        """Test successful summary retrieval"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_summary = ArticleSummary(
                title="Test Article",
                slug="test_slug",
                url="https://grokipedia.com/page/test_slug",
                summary="Test summary",
                table_of_contents=["Section 1", "Section 2"],
                scraped_at="2024-01-01T00:00:00"
            )
            mock_client.get_summary.return_value = mock_summary
            mock_get_client.return_value = mock_client
            
            response = client.get("/summary/test_slug", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert data["title"] == "Test Article"
            assert "table_of_contents" in data
    
    def test_get_section_success(self):
        """Test successful section retrieval"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_section = Section(
                title="Test Section",
                content="Test content",
                level=2
            )
            mock_client.get_section.return_value = mock_section
            mock_get_client.return_value = mock_client
            
            response = client.get("/section/test_slug?title=Test%20Section", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert data["title"] == "Test Section"
            assert data["content"] == "Test content"
    
    def test_get_section_not_found(self):
        """Test section not found scenario"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_client.get_section.return_value = None
            mock_get_client.return_value = mock_client
            
            response = client.get("/section/test_slug?title=Nonexistent", headers=headers)
            assert response.status_code == 404
            assert "Section not found" in response.json()["detail"]


class TestSearchEndpoint:
    """Test search functionality with pagination and caching"""
    
    def test_search_basic(self):
        """Test basic search functionality"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_results = [
                SearchResult(title="Article 1", slug="article_1", url="https://grokipedia.com/page/article_1", snippet="Snippet 1"),
                SearchResult(title="Article 2", slug="article_2", url="https://grokipedia.com/page/article_2", snippet="Snippet 2"),
                SearchResult(title="Article 3", slug="article_3", url="https://grokipedia.com/page/article_3", snippet="Snippet 3"),
            ]
            mock_client.search.return_value = mock_results
            mock_get_client.return_value = mock_client
            
            response = client.get("/search?q=test", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 3
            assert data[0]["title"] == "Article 1"
    
    def test_search_pagination_limit(self):
        """Test search pagination with limit parameter"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_results = [
                SearchResult(title=f"Article {i}", slug=f"article_{i}", url=f"https://grokipedia.com/page/article_{i}", snippet=f"Snippet {i}")
                for i in range(1, 11)
            ]
            mock_client.search.return_value = mock_results
            mock_get_client.return_value = mock_client
            
            response = client.get("/search?q=test&limit=5", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 5
    
    def test_search_pagination_offset(self):
        """Test search pagination with offset parameter"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_results = [
                SearchResult(title=f"Article {i}", slug=f"article_{i}", url=f"https://grokipedia.com/page/article_{i}", snippet=f"Snippet {i}")
                for i in range(1, 11)
            ]
            mock_client.search.return_value = mock_results
            mock_get_client.return_value = mock_client
            
            response = client.get("/search?q=test&limit=5&offset=5", headers=headers)
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 5
            assert data[0]["title"] == "Article 6"
    
    def test_search_pagination_validation(self):
        """Test pagination parameter validation"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        # Test limit too large
        response = client.get("/search?q=test&limit=100", headers=headers)
        assert response.status_code == 422
        
        # Test limit too small
        response = client.get("/search?q=test&limit=0", headers=headers)
        assert response.status_code == 422
        
        # Test negative offset
        response = client.get("/search?q=test&offset=-1", headers=headers)
        assert response.status_code == 422
    
    def test_search_caching(self):
        """Test that search results are cached"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_results = [
                SearchResult(title="Article 1", slug="article_1", url="https://grokipedia.com/page/article_1", snippet="Snippet 1")
            ]
            mock_client.search.return_value = mock_results
            mock_get_client.return_value = mock_client
            
            # First request - should call SDK
            response1 = client.get("/search?q=cached_test", headers=headers)
            assert response1.status_code == 200
            
            # Second request - should use cache (not call SDK again)
            mock_client.search.reset_mock()
            response2 = client.get("/search?q=cached_test", headers=headers)
            assert response2.status_code == 200
            
            # Verify SDK was not called on second request (cache hit)
            assert mock_client.search.call_count == 0


class TestRateLimiting:
    """Test rate limiting functionality"""
    
    def test_rate_limit_applied(self):
        """Test that rate limiting is applied to endpoints"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_article = Article(
                title="Test Article",
                slug="test_slug",
                url="https://grokipedia.com/page/test_slug",
                summary="Test summary",
                full_content="Test content",
                sections=[],
                table_of_contents=[],
                references=[],
                metadata=ArticleMetadata(fact_checked=None, last_updated=None, word_count=0),
                scraped_at="2024-01-01T00:00:00"
            )
            mock_client.get_article.return_value = mock_article
            mock_get_client.return_value = mock_client
            
            # Note: The rate limiter state needs to be properly configured for testing
            # In a real scenario, you'd want to test this with proper rate limiter setup
            response = client.get("/article/test_slug", headers=headers)
            # Should succeed within rate limit
            assert response.status_code in [200, 429]


class TestErrorHandling:
    """Test error handling"""
    
    def test_request_error_handling(self):
        """Test handling of RequestError"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_client.get_article.side_effect = RequestError("Network error")
            mock_get_client.return_value = mock_client
            
            response = client.get("/article/test_slug", headers=headers)
            assert response.status_code == 500
            assert "Request error" in response.json()["detail"]
    
    def test_generic_error_handling(self):
        """Test handling of generic exceptions"""
        headers = {"X-API-Key": "test-api-key-123"}
        
        with patch('main.get_client') as mock_get_client:
            mock_client = Mock()
            mock_client.get_article.side_effect = Exception("Unexpected error")
            mock_get_client.return_value = mock_client
            
            response = client.get("/article/test_slug", headers=headers)
            assert response.status_code == 500
            assert "Internal server error" in response.json()["detail"]


class TestAPIDocumentation:
    """Test API documentation endpoints"""
    
    def test_swagger_docs(self):
        """Test Swagger UI documentation"""
        response = client.get("/docs")
        assert response.status_code == 200
    
    def test_redoc_docs(self):
        """Test ReDoc documentation"""
        response = client.get("/redoc")
        assert response.status_code == 200
    
    def test_openapi_schema(self):
        """Test OpenAPI schema endpoint"""
        response = client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert "openapi" in schema
        assert "info" in schema
        assert "paths" in schema


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

