@echo off
REM Integration Test Runner Script for Windows
REM Task 16.4: Implementar testes de integração

echo ==========================================
echo Star Wars Unlimited Integration Tests
echo Task 16.4: Integration Testing
echo ==========================================
echo.

REM Set default URLs if not already set
if not defined SIGNALLER_URL set SIGNALLER_URL=http://localhost:3001
if not defined CARD_IDENTIFIER_URL set CARD_IDENTIFIER_URL=http://localhost:5050

echo Checking prerequisites...
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    exit /b 1
)

REM Check if pytest is installed
python -c "import pytest" >nul 2>&1
if errorlevel 1 (
    echo Installing test dependencies...
    pip install -r requirements.txt
    echo.
)

REM Check if services are running
echo Checking services...
curl -s -f -o nul %SIGNALLER_URL%/health
if errorlevel 1 (
    echo WARNING: TableStreamSignaller is not running at %SIGNALLER_URL%
    echo Some tests may be skipped or fail.
    echo.
)

curl -s -f -o nul %CARD_IDENTIFIER_URL%/health
if errorlevel 1 (
    echo WARNING: Card_Identifier is not running at %CARD_IDENTIFIER_URL%
    echo Some tests may be skipped or fail.
    echo.
)

echo.
echo Running integration tests...
echo.

REM Run pytest
pytest test_integration.py -v --tb=short

if errorlevel 1 (
    echo.
    echo ==========================================
    echo Some integration tests failed!
    echo ==========================================
    exit /b 1
) else (
    echo.
    echo ==========================================
    echo All integration tests passed!
    echo ==========================================
    exit /b 0
)
