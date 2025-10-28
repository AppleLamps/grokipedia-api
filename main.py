import contextlib
import os
import secrets  # Import secrets for key comparison
from typing import List, Set, Optional
from fastapi import FastAPI, HTTPException, Query, Security, Depends, Request  # Add Request and Depends
from fastapi.security import APIKeyHeader  # Import APIKeyHeader
from cachetools import TTLCache
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from grokipedia_sdk import (
    Client,
    Article,
    ArticleSummary,
    Section,
    SearchResult,
    ArticleNotFound,
    RequestError
)

# --- Rate Limiting Setup ---
limiter = Limiter(key_func=get_remote_address, default_limits=["15/minute"])  # Example: 15 requests per minute per IP

# --- Caching Setup for Search ---
search_cache = TTLCache(maxsize=200, ttl=600)  # Cache up to 200 search results for 10 minutes

# --- Authentication Setup ---
API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=True)

# Load valid API keys from environment variable (comma-separated)
VALID_API_KEYS_STR = os.getenv("GROKIPEDIA_API_KEYS", "")  # Default to empty string
VALID_API_KEYS: Set[str] = set(VALID_API_KEYS_STR.split(",")) if VALID_API_KEYS_STR else set()


async def get_api_key(api_key_header: str = Security(API_KEY_HEADER)):
    """Dependency to validate the API key from the X-API-Key header."""
    if not VALID_API_KEYS:
        # If no keys are configured, maybe allow access or raise an internal error
        # For now, let's raise an error indicating it's not configured
        raise HTTPException(status_code=500, detail="API Key authentication is not configured on the server.")

    # Use secrets.compare_digest for secure comparison against timing attacks
    is_valid = any(secrets.compare_digest(api_key_header, valid_key) for valid_key in VALID_API_KEYS)
    if not is_valid:
        raise HTTPException(status_code=403, detail="Could not validate credentials")
    return api_key_header
# --- End Authentication Setup ---

# Dictionary to hold our SDK client instance
client_state = {}

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # On startup, initialize the client
    client_state["client"] = Client()
    yield
    # On shutdown, close the client
    client_state["client"].close()


app = FastAPI(
    title="Grokipedia API",
    description="A REST API wrapper for the Grokipedia SDK. Requires an API key via the 'X-API-Key' header.",
    version="1.0.0",
    lifespan=lifespan
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

def get_client() -> Client:
    """Helper to get the initialized client."""
    return client_state["client"]

@app.get("/", summary="Health Check")
def read_root():
    """Returns a welcome message, indicating the API is operational."""
    return {"message": "Grokipedia API is running"}

@app.get(
    "/article/{slug}",
    response_model=Article,
    summary="Get Full Article",
    tags=["Grokipedia"])
@limiter.limit("15/minute")  # Apply the default limit
async def get_full_article(slug: str, request: Request, api_key: str = Security(get_api_key)):
    """
    Retrieves a complete article from Grokipedia by its slug. Requires API Key.
    """
    try:
        client = get_client()
        article = client.get_article(slug)
        return article
    except ArticleNotFound:
        raise HTTPException(status_code=404, detail="Article not found")
    except RequestError as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get(
    "/summary/{slug}",
    response_model=ArticleSummary,
    summary="Get Article Summary",
    tags=["Grokipedia"])
@limiter.limit("15/minute")  # Apply the default limit
async def get_article_summary(slug: str, request: Request, api_key: str = Security(get_api_key)):
    """
    Retrieves just the summary and table of contents for an article. Requires API Key.
    """
    try:
        client = get_client()
        summary = client.get_summary(slug)
        return summary
    except ArticleNotFound:
        raise HTTPException(status_code=404, detail="Article not found")
    except RequestError as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get(
    "/section/{slug}",
    response_model=Section,
    summary="Get Specific Section",
    tags=["Grokipedia"])
@limiter.limit("15/minute")  # Apply the default limit
async def get_article_section(
    slug: str,
    request: Request,
    title: str = Query(..., description="The title of the section to retrieve (case-insensitive search)."),
    api_key: str = Security(get_api_key)
):
    """
    Retrieves a specific section from an article by its title. Requires API Key.
    """
    try:
        client = get_client()
        section = client.get_section(slug, title)
        if not section:
            raise HTTPException(status_code=404, detail="Section not found with that title")
        return section
    except HTTPException:
        raise
    except ArticleNotFound:
        raise HTTPException(status_code=404, detail="Article not found")
    except RequestError as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get(
    "/search",
    response_model=List[SearchResult],
    summary="Search Grokipedia Articles",
    tags=["Grokipedia"])
@limiter.limit("15/minute")  # Apply the default limit
async def search_articles(
    request: Request,
    q: str = Query(..., description="The search query term."),
    limit: Optional[int] = Query(10, ge=1, le=50, description="Maximum number of results per page."),
    offset: Optional[int] = Query(0, ge=0, description="Number of results to skip for pagination."),
    api_key: str = Security(get_api_key)
):
    """
    Searches for articles matching the query term. Requires API Key.
    Supports pagination and caching for improved performance.
    """
    try:
        # Check cache first
        cache_key = f"search:{q}:{limit}:{offset}"
        cached_result = search_cache.get(cache_key)
        if cached_result is not None:
            return cached_result
        
        # Get results from SDK
        client = get_client()
        results = client.search(q)
        
        # Apply pagination AFTER getting all results from SDK
        paginated_results = results[offset : offset + limit]
        
        # Store the paginated result in cache
        search_cache[cache_key] = paginated_results
        
        return paginated_results
    except RequestError as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

