/**
 * Jest setup file for environment configuration
 */

// Set environment variables for tests BEFORE any imports
process.env.REDIS_HOST = 'localhost';
process.env.REDIS_PORT = '6379';
process.env.REDIS_PASSWORD = '';
process.env.NODE_ENV = 'test';

// Suppress console output during tests to reduce noise
const originalConsole = global.console;
global.console = {
  ...originalConsole,
  log: jest.fn(),
  debug: jest.fn(),
  info: jest.fn(),
  // Keep warn and error for debugging test failures
  warn: originalConsole.warn,
  error: originalConsole.error,
};
