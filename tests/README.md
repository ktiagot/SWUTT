# Integration Tests

This directory contains integration tests for the Star Wars Unlimited Table Stream platform.

## Overview

The integration tests validate the interaction between the three main components:
- **frontend** (Frontend)
- **backend** (Backend/WebSocket server)
- **Card_Identifier** (ML service)

## Test Coverage

### Task 16.4: Integration Tests

The integration tests cover the following flows:

1. **UI → Signaller → Redis Flow**
   - Room creation and persistence
   - Player join and state synchronization
   - Game state retrieval

2. **UI → Card_Identifier Flow**
   - Health check endpoint
   - Card detection endpoint
   - Error handling for invalid images

3. **Multi-Client Synchronization**
   - Two-client game state sync
   - Player disconnect notifications
   - Real-time event broadcasting

4. **End-to-End Flow**
   - Complete game flow from room creation to game state updates

## Prerequisites

### Services Running

Before running integration tests, ensure all three services are running:

```bash
# Terminal 1: Start Signaller
cd backend
npm run dev

# Terminal 2: Start Card Identifier
cd ml-service
python api_swu.py

# Terminal 3: Start UI (optional for manual testing)
cd frontend
npm start
```

### Install Test Dependencies

```bash
cd tests
pip install -r requirements.txt
```

## Running Tests

### Run All Integration Tests

```bash
cd tests
pytest test_integration.py -v
```

### Run Specific Test Class

```bash
# Test UI → Signaller → Redis integration
pytest test_integration.py::TestUISignallerRedisIntegration -v

# Test UI → Card_Identifier integration
pytest test_integration.py::TestUICardIdentifierIntegration -v

# Test multi-client synchronization
pytest test_integration.py::TestMultiClientSynchronization -v

# Test end-to-end flow
pytest test_integration.py::TestEndToEndFlow -v
```

### Run Specific Test

```bash
pytest test_integration.py::TestUISignallerRedisIntegration::test_room_creation_and_persistence -v
```

### Run with Output

```bash
pytest test_integration.py -v -s
```

## Configuration

The tests use environment variables for service URLs:

```bash
export SIGNALLER_URL=http://localhost:3001
export CARD_IDENTIFIER_URL=http://localhost:5000
```

Default values are used if environment variables are not set.

## Test Structure

### TestUISignallerRedisIntegration
- `test_room_creation_and_persistence`: Validates room creation via WebSocket and Redis persistence
- `test_player_join_and_state_sync`: Validates player joins are synced through Redis

### TestUICardIdentifierIntegration
- `test_card_identifier_health_check`: Validates Card_Identifier service is accessible
- `test_card_detection_endpoint`: Validates card detection endpoint accepts requests
- `test_card_detection_with_invalid_image`: Validates error handling

### TestMultiClientSynchronization
- `test_two_clients_game_state_sync`: Validates game state changes sync between clients
- `test_player_disconnect_notification`: Validates disconnect notifications (Property 10)

### TestEndToEndFlow
- `test_complete_game_flow`: Validates complete flow from room creation to game state updates

## Troubleshooting

### Connection Errors

If tests fail with connection errors:
1. Verify all services are running
2. Check service URLs match configuration
3. Verify no firewall blocking localhost connections

### Timeout Errors

If tests timeout:
1. Increase `TEST_TIMEOUT` in test file
2. Check service logs for errors
3. Verify Redis is running (for Signaller)

### Import Errors

If you get import errors:
```bash
pip install -r requirements.txt
```

## CI/CD Integration

These tests can be integrated into CI/CD pipelines. Example GitHub Actions workflow:

```yaml
name: Integration Tests

on: [push, pull_request]

jobs:
  integration-tests:
    runs-on: ubuntu-latest
    
    services:
      redis:
        image: redis:latest
        ports:
          - 6379:6379
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Node.js
        uses: actions/setup-node@v3
        with:
          node-version: '19.2.0'
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install Signaller dependencies
        run: |
          cd backend
          npm install
          npm run build
      
      - name: Install Card_Identifier dependencies
        run: |
          cd ml-service
          pip install -r requirements.txt
      
      - name: Start services
        run: |
          cd backend && npm start &
          cd ml-service && python api_swu.py &
          sleep 10
      
      - name: Run integration tests
        run: |
          cd tests
          pip install -r requirements.txt
          pytest test_integration.py -v
```

## Related Tests

- **Unit Tests**: See individual repositories for unit tests
  - `backend/tests/`
  - `frontend/src/app/**/*.spec.ts`
  - `ml-service/test_unit_*.py`

- **Property-Based Tests**: See individual repositories for property tests
  - `backend/tests/*property*.test.ts`
  - `ml-service/test_property_*.py`

## Validation

These integration tests validate:
- **Requirement 8.3**: Integration testing between UI, Signaller, and Card_Identifier
- **Requirement 6.2**: Game state synchronization
- **Requirement 6.3**: Multi-player interaction
- **Property 10**: Player disconnect notification

## Notes

- Tests use async/await patterns for WebSocket communication
- Tests create temporary rooms with timestamps to avoid conflicts
- Tests clean up connections in finally blocks
- Some tests may be skipped if services are not available
