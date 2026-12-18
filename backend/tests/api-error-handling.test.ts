/**
 * Property-Based Test: API Error Handling
 * Feature: star-wars-unlimited-integration
 * Property 4: API Error Handling
 * Validates: Requirements 3.5
 * 
 * For any API request that fails (network error, timeout, 404, 500), the system 
 * should handle the error gracefully by returning a structured error response and 
 * not crashing, and should attempt to use cached data if available.
 */

import * as fc from 'fast-check';
import axios, { AxiosError, AxiosInstance } from 'axios';
import { SWUCardService } from '../src/services/swu-card-service';

/**
 * Mock axios instance that simulates various error conditions
 */
function createMockAxiosWithError(errorType: string, statusCode?: number): AxiosInstance {
  const mockAxios = {
    get: jest.fn(),
    defaults: {
      baseURL: 'https://api.swu-db.com',
      timeout: 5000,
      headers: {}
    }
  } as any;

  switch (errorType) {
    case 'network':
      // Network error - no response received
      const networkError = new Error('Network Error') as AxiosError;
      networkError.isAxiosError = true;
      networkError.request = {};
      mockAxios.get.mockRejectedValue(networkError);
      break;

    case 'timeout':
      // Timeout error
      const timeoutError = new Error('timeout of 5000ms exceeded') as AxiosError;
      timeoutError.isAxiosError = true;
      timeoutError.code = 'ECONNABORTED';
      timeoutError.request = {};
      mockAxios.get.mockRejectedValue(timeoutError);
      break;

    case 'http':
      // HTTP error with status code
      const httpError = new Error(`Request failed with status code ${statusCode}`) as AxiosError;
      httpError.isAxiosError = true;
      httpError.response = {
        status: statusCode || 500,
        statusText: statusCode === 404 ? 'Not Found' : 'Internal Server Error',
        data: { error: 'API Error' },
        headers: {},
        config: {} as any
      };
      mockAxios.get.mockRejectedValue(httpError);
      break;

    case 'generic':
      // Generic error
      mockAxios.get.mockRejectedValue(new Error('Unknown error'));
      break;
  }

  return mockAxios;
}

/**
 * Arbitrary generator for error types
 */
const errorTypeArbitrary = fc.constantFrom('network', 'timeout', 'http', 'generic');

/**
 * Arbitrary generator for HTTP status codes
 */
const httpStatusCodeArbitrary = fc.constantFrom(400, 401, 403, 404, 429, 500, 502, 503, 504);

/**
 * Arbitrary generator for valid card identifiers
 */
const cardIdentifierArbitrary = fc.record({
  set: fc.constantFrom('SOR', 'SHD', 'TWI'),
  cardNumber: fc.integer({ min: 1, max: 250 }).map(n => n.toString().padStart(3, '0'))
});

/**
 * Arbitrary generator for search terms
 */
const searchTermArbitrary = fc.constantFrom('Luke', 'Vader', 'Leia', 'Han', 'Yoda', 'Obi-Wan');

describe('Property 4: API Error Handling', () => {
  test('handles network errors gracefully without crashing', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        async (cardId) => {
          const mockAxios = createMockAxiosWithError('network');
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardById(cardId.set, cardId.cardNumber);
            // If we get here, it means the service returned something (possibly from cache)
            return true;
          } catch (error) {
            // Error should be structured and not crash the process
            const isStructuredError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            const isNotCrash = error instanceof Error && !error.message.includes('undefined');
            
            return isStructuredError && hasMessage && isNotCrash;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('handles timeout errors gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        async (cardId) => {
          const mockAxios = createMockAxiosWithError('timeout');
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardById(cardId.set, cardId.cardNumber);
            return true;
          } catch (error) {
            // Should return structured error
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            
            return isError && hasMessage;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('handles HTTP error status codes gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        httpStatusCodeArbitrary,
        async (cardId, statusCode) => {
          const mockAxios = createMockAxiosWithError('http', statusCode);
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardById(cardId.set, cardId.cardNumber);
            return true;
          } catch (error) {
            // Should return structured error with status code info
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            const mentionsStatus = error instanceof Error && error.message.includes(statusCode.toString());
            
            return isError && hasMessage && mentionsStatus;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('handles generic errors gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        async (cardId) => {
          const mockAxios = createMockAxiosWithError('generic');
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardById(cardId.set, cardId.cardNumber);
            return true;
          } catch (error) {
            // Should return structured error
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            
            return isError && hasMessage;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('uses cached data when API fails', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        async (cardId) => {
          // Create service with working axios first
          const workingAxios = {
            get: jest.fn().mockResolvedValue({
              data: {
                id: `${cardId.set}-${cardId.cardNumber}`,
                name: 'Test Card',
                type: 'Unit',
                cost: 3,
                aspects: ['Vigilance'],
                set: cardId.set,
                cardNumber: cardId.cardNumber,
                rarity: 'Common',
                images: [{ url: 'https://example.com/image.jpg', type: 'card' }]
              }
            }),
            defaults: { baseURL: 'https://api.swu-db.com', timeout: 5000, headers: {} }
          } as any;

          const service = new SWUCardService(
            { cacheEnabled: true, cacheTTL: 60000, retryAttempts: 1, retryDelay: 10 },
            workingAxios
          );

          try {
            // First call - should succeed and cache
            const card1 = await service.getCardById(cardId.set, cardId.cardNumber);
            
            // Replace axios with failing one
            const failingAxios = createMockAxiosWithError('network');
            (service as any).axiosInstance = failingAxios;
            
            // Second call - should use cache despite API failure
            const card2 = await service.getCardById(cardId.set, cardId.cardNumber);
            
            // Both should return the same card
            return card1.id === card2.id && card1.name === card2.name;
          } catch (error) {
            // If cache is working, we shouldn't get here
            console.error('Cache failed to serve data on API error:', error);
            return false;
          }
        }
      ),
      { numRuns: 50 }
    );
  });

  test('searchCardByName handles errors gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        searchTermArbitrary,
        errorTypeArbitrary,
        async (searchTerm, errorType) => {
          const mockAxios = createMockAxiosWithError(errorType, 500);
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.searchCardByName(searchTerm);
            return true;
          } catch (error) {
            // Should return structured error
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            
            return isError && hasMessage;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('getCardsBySet handles errors gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.constantFrom('SOR', 'SHD', 'TWI'),
        errorTypeArbitrary,
        async (setCode, errorType) => {
          const mockAxios = createMockAxiosWithError(errorType, 500);
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardsBySet(setCode);
            return true;
          } catch (error) {
            // Should return structured error
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            
            return isError && hasMessage;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('getAllCards handles errors gracefully', async () => {
    await fc.assert(
      fc.asyncProperty(
        errorTypeArbitrary,
        async (errorType) => {
          const mockAxios = createMockAxiosWithError(errorType, 500);
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getAllCards();
            return true;
          } catch (error) {
            // Should return structured error
            const isError = error instanceof Error;
            const hasMessage = error instanceof Error && error.message.length > 0;
            
            return isError && hasMessage;
          }
        }
      ),
      { numRuns: 50 } // Fewer runs since this is a heavy operation
    );
  });

  test('error messages contain useful debugging information', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdentifierArbitrary,
        httpStatusCodeArbitrary,
        async (cardId, statusCode) => {
          const mockAxios = createMockAxiosWithError('http', statusCode);
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          try {
            await service.getCardById(cardId.set, cardId.cardNumber);
            return true;
          } catch (error) {
            if (!(error instanceof Error)) return false;
            
            // Error message should contain useful info
            const hasStatusCode = error.message.includes(statusCode.toString());
            const hasContext = error.message.toLowerCase().includes('api') || 
                              error.message.toLowerCase().includes('error');
            
            return hasStatusCode && hasContext;
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('service does not crash on consecutive errors', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.array(cardIdentifierArbitrary, { minLength: 3, maxLength: 10 }),
        async (cardIds) => {
          const mockAxios = createMockAxiosWithError('network');
          const service = new SWUCardService(
            { retryAttempts: 1, retryDelay: 10 },
            mockAxios
          );

          let allErrorsHandled = true;

          for (const cardId of cardIds) {
            try {
              await service.getCardById(cardId.set, cardId.cardNumber);
            } catch (error) {
              // Each error should be structured
              if (!(error instanceof Error) || !error.message) {
                allErrorsHandled = false;
                break;
              }
            }
          }

          return allErrorsHandled;
        }
      ),
      { numRuns: 50 }
    );
  });

  // Unit test: Specific error scenarios
  test('unit test: 404 error returns appropriate message', async () => {
    const mockAxios = createMockAxiosWithError('http', 404);
    const service = new SWUCardService(
      { retryAttempts: 1, retryDelay: 10 },
      mockAxios
    );

    await expect(service.getCardById('SOR', '999')).rejects.toThrow();
    
    try {
      await service.getCardById('SOR', '999');
    } catch (error) {
      expect(error).toBeInstanceOf(Error);
      expect((error as Error).message).toContain('404');
      expect((error as Error).message).toContain('API error');
    }
  });

  test('unit test: network error returns appropriate message', async () => {
    const mockAxios = createMockAxiosWithError('network');
    const service = new SWUCardService(
      { retryAttempts: 1, retryDelay: 10 },
      mockAxios
    );

    await expect(service.getCardById('SOR', '001')).rejects.toThrow();
    
    try {
      await service.getCardById('SOR', '001');
    } catch (error) {
      expect(error).toBeInstanceOf(Error);
      expect((error as Error).message).toContain('No response');
    }
  });

  test('unit test: empty search term throws validation error', async () => {
    const mockAxios = { get: jest.fn(), defaults: {} } as any;
    const service = new SWUCardService({}, mockAxios);

    await expect(service.searchCardByName('')).rejects.toThrow('Card name is required');
    await expect(service.searchCardByName('   ')).rejects.toThrow('Card name is required');
  });

  test('unit test: invalid parameters throw validation errors', async () => {
    const mockAxios = { get: jest.fn(), defaults: {} } as any;
    const service = new SWUCardService({}, mockAxios);

    await expect(service.getCardById('', '001')).rejects.toThrow('Set and card number are required');
    await expect(service.getCardById('SOR', '')).rejects.toThrow('Set and card number are required');
    await expect(service.getCardsBySet('')).rejects.toThrow('Set code is required');
  });
});
