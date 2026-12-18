# Property-Based Tests

This directory contains property-based tests for the Star Wars Unlimited integration.

## Setup

Before running tests, install dependencies:

```bash
npm install
```

## Running Tests

Run all tests:

```bash
npm test
```

Run tests in watch mode:

```bash
npm run test:watch
```

Run tests with coverage:

```bash
npm run test:coverage
```

## Test: Legacy Code Removal Completeness

**File:** `legacy-code-removal.test.ts`

**Property 1:** For any source file in the codebase (TypeScript, Python, HTML, CSS), the file content should not contain references to "Magic", "MTG", "Pokémon", "Pokemon", "Yu-Gi-Oh", "Yugioh", or "One Piece" (case-insensitive).

**Validates:** Requirements 2.1

This test scans all source files in the project and verifies that no legacy game references remain after the cleanup phase.

### What it checks:

- All `.ts`, `.js`, `.html`, `.css`, `.json`, `.yaml`, `.yml`, `.md` files
- Excludes: `node_modules`, `.git`, `dist`, `build`, `.platform`
- Searches for case-insensitive matches of legacy game terms

### Expected behavior:

- Test should PASS after all legacy code has been removed
- Test will FAIL if any legacy references are found, showing:
  - File path
  - Legacy term found
  - Line number

## Manual Installation (if npm is not in PATH)

If you encounter issues with npm not being found, you need to:

1. Install Node.js v19.2.0 (or compatible version)
2. Add Node.js to your system PATH
3. Restart your terminal/IDE
4. Run `npm install` in the backend directory
