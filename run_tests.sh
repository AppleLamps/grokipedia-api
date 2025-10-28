#!/bin/bash
# Test runner script for Grokipedia API

echo "=========================================="
echo "Running Grokipedia API Test Suite"
echo "=========================================="
echo ""

# Set environment variables for testing
export GROKIPEDIA_API_KEYS="test-api-key-123,another-test-key-456"

# Run pytest with verbose output
pytest test_api.py -v --tb=short

echo ""
echo "=========================================="
echo "Test Suite Complete"
echo "=========================================="

