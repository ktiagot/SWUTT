#!/bin/bash

# Integration Test Runner Script
# Task 16.4: Implementar testes de integração

set -e

echo "=========================================="
echo "Star Wars Unlimited Integration Tests"
echo "Task 16.4: Integration Testing"
echo "=========================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if services are running
check_service() {
    local url=$1
    local name=$2
    
    echo -n "Checking $name... "
    if curl -s -f -o /dev/null "$url"; then
        echo -e "${GREEN}OK${NC}"
        return 0
    else
        echo -e "${RED}NOT RUNNING${NC}"
        return 1
    fi
}

# Check prerequisites
echo "Checking prerequisites..."
echo ""

SIGNALLER_URL=${SIGNALLER_URL:-http://localhost:3001}
CARD_IDENTIFIER_URL=${CARD_IDENTIFIER_URL:-http://localhost:5000}

SERVICES_OK=true

if ! check_service "$SIGNALLER_URL/health" "TableStreamSignaller"; then
    SERVICES_OK=false
fi

if ! check_service "$CARD_IDENTIFIER_URL/health" "Card_Identifier"; then
    SERVICES_OK=false
fi

echo ""

if [ "$SERVICES_OK" = false ]; then
    echo -e "${YELLOW}WARNING: Some services are not running${NC}"
    echo "Some tests may be skipped or fail."
    echo ""
    echo "To start services:"
    echo "  Terminal 1: cd TableStreamSignaller && npm run dev"
    echo "  Terminal 2: cd card-identifier && python api_swu.py"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Install test dependencies if needed
if ! python -c "import pytest" 2>/dev/null; then
    echo "Installing test dependencies..."
    pip install -r requirements.txt
    echo ""
fi

# Run tests
echo "Running integration tests..."
echo ""

# Export URLs for tests
export SIGNALLER_URL
export CARD_IDENTIFIER_URL

# Run pytest with verbose output
if pytest test_integration.py -v --tb=short; then
    echo ""
    echo -e "${GREEN}=========================================="
    echo "All integration tests passed!"
    echo -e "==========================================${NC}"
    exit 0
else
    echo ""
    echo -e "${RED}=========================================="
    echo "Some integration tests failed!"
    echo -e "==========================================${NC}"
    exit 1
fi
