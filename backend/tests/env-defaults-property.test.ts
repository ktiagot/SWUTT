/**
 * Property-Based Test: Environment Variable Defaults
 * Feature: star-wars-unlimited-integration
 * Property 11: Environment Variable Defaults
 * 
 * Validates: Requirements 7.5
 * 
 * For any required configuration parameter, if the corresponding environment 
 * variable is not set, the system should use a documented default value and 
 * not fail to start.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { SWUCardService } from '../src/services/swu-card-service';
import { AxiosInstance } from 'axios';

describe('Property 11: Environment Variable Defaults', () => {
  
  // Test that SWUCardService uses defaults when config is not provided
  test('SWUCardService uses default configuration when not provided', () => {
    fc.assert(
      fc.property(
        fc.record({
          cacheEnabled: fc.option(fc.boolean(), { nil: undefined }),
          cacheTTL: fc.option(fc.integer({ min: 0, max: 10000 }), { nil: undefined }),
          retryAttempts: fc.option(fc.integer({ min: 0, max: 5 }), { nil: undefined }),
          retryDelay: fc.option(fc.integer({ min: 0, max: 5000 }), { nil: undefined })
        }),
        (partialConfig) => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create service with partial config (some values undefined)
          const service = new SWUCardService(partialConfig as any, mockAxios);
          
          // Verify: Service should be created successfully
          expect(service).toBeDefined();
          
          // Verify: Cache stats should return valid values (using defaults if needed)
          const stats = service.getCacheStats();
          expect(stats).toBeDefined();
          expect(typeof stats.enabled).toBe('boolean');
          expect(typeof stats.ttl).toBe('number');
          expect(typeof stats.size).toBe('number');
          expect(stats.ttl).toBeGreaterThanOrEqual(0);
          expect(stats.size).toBeGreaterThanOrEqual(0);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that service works with completely empty config
  test('SWUCardService works with empty configuration object', () => {
    fc.assert(
      fc.property(
        fc.constant({}),
        (emptyConfig) => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create service with empty config
          const service = new SWUCardService(emptyConfig as any, mockAxios);
          
          // Verify: Service should be created successfully
          expect(service).toBeDefined();
          
          // Verify: Service should have default values
          const stats = service.getCacheStats();
          expect(stats.enabled).toBeDefined();
          expect(stats.ttl).toBeGreaterThan(0); // Should have a default TTL
          expect(stats.size).toBe(0); // Cache should be empty initially
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that default cache TTL is reasonable
  test('Default cache TTL is within reasonable range', () => {
    fc.assert(
      fc.property(
        fc.constant(undefined),
        () => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create service without specifying cacheTTL
          const service = new SWUCardService({} as any, mockAxios);
          
          const stats = service.getCacheStats();
          
          // Verify: Default TTL should be reasonable (between 1 second and 1 hour)
          expect(stats.ttl).toBeGreaterThanOrEqual(1000); // At least 1 second
          expect(stats.ttl).toBeLessThanOrEqual(3600000); // At most 1 hour
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that cache is enabled by default
  test('Cache is enabled by default when not specified', () => {
    fc.assert(
      fc.property(
        fc.constant(undefined),
        () => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create service without specifying cacheEnabled
          const service = new SWUCardService({} as any, mockAxios);
          
          const stats = service.getCacheStats();
          
          // Verify: Cache should be enabled by default
          expect(stats.enabled).toBe(true);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that service handles mix of provided and default values
  test('Service correctly uses mix of provided and default configuration', () => {
    fc.assert(
      fc.property(
        fc.boolean(),
        fc.option(fc.integer({ min: 100, max: 10000 }), { nil: undefined }),
        (cacheEnabled, cacheTTL) => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create config with some values provided, some undefined
          const config: any = { cacheEnabled };
          if (cacheTTL !== undefined) {
            config.cacheTTL = cacheTTL;
          }
          
          // Create service
          const service = new SWUCardService(config, mockAxios);
          
          const stats = service.getCacheStats();
          
          // Verify: Provided values should be used
          expect(stats.enabled).toBe(cacheEnabled);
          
          if (cacheTTL !== undefined) {
            expect(stats.ttl).toBe(cacheTTL);
          } else {
            // Should use default TTL
            expect(stats.ttl).toBeGreaterThan(0);
          }
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that service doesn't crash with invalid config values
  test('Service handles invalid configuration gracefully', () => {
    fc.assert(
      fc.property(
        fc.oneof(
          fc.constant(null),
          fc.constant(undefined),
          fc.record({
            cacheEnabled: fc.anything(),
            cacheTTL: fc.anything()
          })
        ),
        (config) => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          try {
            // Try to create service with potentially invalid config
            const service = new SWUCardService(config as any, mockAxios);
            
            // If service is created, it should be functional
            expect(service).toBeDefined();
            
            // Should be able to get cache stats without crashing
            const stats = service.getCacheStats();
            expect(stats).toBeDefined();
            
            return true;
          } catch (error) {
            // If it throws, it should be a clear error message
            expect(error).toBeDefined();
            expect(error instanceof Error).toBe(true);
            return true;
          }
        }
      ),
      { numRuns: 100 }
    );
  });
  
  // Test that default retry attempts is reasonable
  test('Default retry configuration is reasonable', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.constant({}),
        async (emptyConfig) => {
          // Setup mock axios that fails
          const mockAxios = {
            get: jest.fn().mockRejectedValue(new Error('Network error')),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Create service with empty config (should use defaults)
          const service = new SWUCardService(emptyConfig as any, mockAxios);
          
          // Try to fetch a card (will fail)
          try {
            await service.getCardById('SOR', '001');
          } catch (error) {
            // Expected to fail
          }
          
          // Verify: Should have retried a reasonable number of times
          // Default should be between 1 and 5 retries
          const callCount = mockAxios.get.mock.calls.length;
          expect(callCount).toBeGreaterThanOrEqual(1);
          expect(callCount).toBeLessThanOrEqual(6); // Initial + 5 retries max
          
          return true;
        }
      ),
      { numRuns: 50 } // Fewer runs due to async nature
    );
  });
  
  // Test that service can be created with various combinations of config
  test('Service creation succeeds with any valid configuration combination', () => {
    fc.assert(
      fc.property(
        fc.record({
          cacheEnabled: fc.option(fc.boolean()),
          cacheTTL: fc.option(fc.integer({ min: 0, max: 100000 })),
          retryAttempts: fc.option(fc.integer({ min: 0, max: 10 })),
          retryDelay: fc.option(fc.integer({ min: 0, max: 10000 }))
        }),
        (config) => {
          // Setup mock axios
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Remove undefined values to simulate partial config
          const cleanConfig = Object.fromEntries(
            Object.entries(config).filter(([_, v]) => v !== undefined)
          );
          
          // Create service
          const service = new SWUCardService(cleanConfig as any, mockAxios);
          
          // Verify: Service should be created successfully
          expect(service).toBeDefined();
          
          // Verify: Service should be functional
          const stats = service.getCacheStats();
          expect(stats).toBeDefined();
          expect(typeof stats.enabled).toBe('boolean');
          expect(typeof stats.ttl).toBe('number');
          expect(stats.ttl).toBeGreaterThanOrEqual(0);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
});
