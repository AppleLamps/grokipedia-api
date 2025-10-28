@echo off
REM Test runner script for Grokipedia API (Windows)

echo ==========================================
echo Running Grokipedia API Test Suite
echo ==========================================
echo.

REM Set environment variables for testing
set GROKIPEDIA_API_KEYS=test-api-key-123,another-test-key-456

REM Run pytest with verbose output
pytest test_api.py -v --tb=short

echo.
echo ==========================================
echo Test Suite Complete
echo ==========================================
pause

