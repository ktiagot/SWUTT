/**
 * Property-Based Test: Cache Effectiveness
 * Feature: star-wars-unlimited-integration
 * Property 2: Cache Effectiveness
 * 
 * Validates: Requirements 3.3, 10.4
 * 
 * For any card ID that has been fetched from the SWU API, subsequent requests 
 * for the same card ID within the cache TTL period should be served from cache 
 * without making additional API calls.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { SWUCardService } from '../src/services/swu-card-service';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';
import { AxiosInstance } from 'axios';

describe('Property 2: Cache Effectiveness', () => {
  
  // Arbitrary for generating card IDs
  const cardIdArbitrary = fc.record({
    set: fc.constantFrom('SOR', 'TWI', 'SHD'),
    number: fc.integer({ min: 1, max: 250 }).map(n => n.toString().padStart(3, '0'))
  }).map(({ set, number }) => `${set}_${number}`);
  
  // Arbitrary for generating card names
  const cardNameArbitrary = fc.constantFrom(
    'Luke Skywalker',
    'Darth Vader',
    'Princess Leia',
    'Han Solo',
    'Yoda',
    'Obi-Wan Kenobi',
    'Boba Fett',
    'Chewbacca'
  );
  
  // Arbitrary for generating cache TTL values
  const cacheTTLArbitrary = fc.integer({ min: 100, max: 5000 });
  
  // Helper to create mock card
  const createMockCard = (id: string, name: string): ISWUCard => ({
    id,
    name,
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Aggression],
    cost: 3,
    power: 4,
    hitPoints: 5,
    set: id.split('_')[0],
    cardNumber: id.split('_')[1],
    rarity: SWURarity.Common
  });
  
  test('Subsequent requests for same card ID use cache within TTL', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdArbitrary,
        cardNameArbitrary,
        cacheTTLArbitrary,
        fc.integer({ min: 2, max: 5 }), // number of requests
        async (cardId, cardName, cacheTTL, numRequests) => {
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          const mockCard = createMockCard(cardId, cardName);
          mockAxios.get.mockResolvedValue({ data: mockCard });
          
          const service = new SWUCardService({
            cacheEnabled: true,
            cacheTTL
          }, mockAxios);
          
          // Execute: Make multiple requests for the same card
          const [set, number] = cardId.split('_');
          const results: ISWUCard[] = [];
          
          for (let i = 0; i < numRequests; i++) {
            const result = await service.getCardById(set, number);
            results.push(result);
          }
          
          // Verify: API should only be called once (first request)
          expect(mockAxios.get).toHaveBeenCalledTimes(1);
          
          // Verify: All results should be identical
          for (let i = 1; i < results.length; i++) {
            expect(results[i]).toEqual(results[0]);
          }
          
          // Verify: Cache should contain the entry
          const stats = service.getCacheStats();
          expect(stats.size).toBeGreaterThan(0);
          expect(stats.enabled).toBe(true);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  test('Cache serves different cards independently', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.array(cardIdArbitrary, { minLength: 2, maxLength: 5 }),
        cacheTTLArbitrary,
        async (cardIds, cacheTTL) => {
          // Ensure unique card IDs
          const uniqueCardIds = [...new Set(cardIds)];
          if (uniqueCardIds.length < 2) return true; // Skip if not enough unique IDs
          
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          // Mock different responses for different cards
          mockAxios.get.mockImplementation((url: string) => {
            const cardId = uniqueCardIds.find(id => url.includes(id.replace('_', '/')));
            if (cardId) {
              return Promise.resolve({ data: createMockCard(cardId, `Card ${cardId}`) });
            }
            return Promise.reject(new Error('Card not found'));
          });
          
          const service = new SWUCardService({
            cacheEnabled: true,
            cacheTTL
          }, mockAxios);
          
          // Execute: Fetch each card twice
          for (const cardId of uniqueCardIds) {
            const [set, number] = cardId.split('_');
            await service.getCardById(set, number);
            await service.getCardById(set, number); // Second request should use cache
          }
          
          // Verify: API should be called once per unique card
          expect(mockAxios.get).toHaveBeenCalledTimes(uniqueCardIds.length);
          
          // Verify: Cache should contain all cards
          const stats = service.getCacheStats();
          expect(stats.size).toBe(uniqueCardIds.length);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  test('Cache expires after TTL and refetches from API', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdArbitrary,
        cardNameArbitrary,
        fc.integer({ min: 50, max: 200 }), // Short TTL for testing
        async (cardId, cardName, cacheTTL) => {
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          const mockCard = createMockCard(cardId, cardName);
          mockAxios.get.mockResolvedValue({ data: mockCard });
          
          const service = new SWUCardService({
            cacheEnabled: true,
            cacheTTL
          }, mockAxios);
          
          // Execute: First request
          const [set, number] = cardId.split('_');
          await service.getCardById(set, number);
          
          expect(mockAxios.get).toHaveBeenCalledTimes(1);
          
          // Wait for cache to expire
          await new Promise(resolve => setTimeout(resolve, cacheTTL + 50));
          
          // Execute: Second request after expiration
          await service.getCardById(set, number);
          
          // Verify: API should be called again after expiration
          expect(mockAxios.get).toHaveBeenCalledTimes(2);
          
          return true;
        }
      ),
      { numRuns: 50 } // Fewer runs due to timeouts
    );
  });
  
  test('Search results are cached and reused', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardNameArbitrary,
        cacheTTLArbitrary,
        fc.integer({ min: 2, max: 5 }), // number of requests
        async (searchTerm, cacheTTL, numRequests) => {
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          const mockCards = [
            createMockCard('SOR_001', searchTerm),
            createMockCard('SOR_002', `${searchTerm} Alt`)
          ];
          mockAxios.get.mockResolvedValue({ data: mockCards });
          
          const service = new SWUCardService({
            cacheEnabled: true,
            cacheTTL
          }, mockAxios);
          
          // Execute: Make multiple identical searches
          const results: ISWUCard[][] = [];
          
          for (let i = 0; i < numRequests; i++) {
            const result = await service.searchCardByName(searchTerm);
            results.push(result);
          }
          
          // Verify: API should only be called once
          expect(mockAxios.get).toHaveBeenCalledTimes(1);
          
          // Verify: All results should be identical
          for (let i = 1; i < results.length; i++) {
            expect(results[i]).toEqual(results[0]);
          }
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  test('Cache is case-insensitive for search terms', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardNameArbitrary,
        cacheTTLArbitrary,
        async (searchTerm, cacheTTL) => {
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          const mockCards = [createMockCard('SOR_001', searchTerm)];
          mockAxios.get.mockResolvedValue({ data: mockCards });
          
          const service = new SWUCardService({
            cacheEnabled: true,
            cacheTTL
          }, mockAxios);
          
          // Execute: Search with different cases
          await service.searchCardByName(searchTerm.toLowerCase());
          await service.searchCardByName(searchTerm.toUpperCase());
          await service.searchCardByName(searchTerm);
          
          // Verify: API should only be called once (case-insensitive caching)
          expect(mockAxios.get).toHaveBeenCalledTimes(1);
          
          // Verify: Cache should have one entry
          const stats = service.getCacheStats();
          expect(stats.size).toBe(1);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
  
  test('Cache disabled mode always fetches from API', async () => {
    await fc.assert(
      fc.asyncProperty(
        cardIdArbitrary,
        cardNameArbitrary,
        fc.integer({ min: 2, max: 5 }), // number of requests
        async (cardId, cardName, numRequests) => {
          // Setup
          const mockAxios = {
            get: jest.fn(),
            defaults: {},
            interceptors: {
              request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
              response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
            }
          } as any as jest.Mocked<AxiosInstance>;
          
          const mockCard = createMockCard(cardId, cardName);
          mockAxios.get.mockResolvedValue({ data: mockCard });
          
          const service = new SWUCardService({
            cacheEnabled: false, // Cache disabled
            cacheTTL: 10000
          }, mockAxios);
          
          // Execute: Make multiple requests
          const [set, number] = cardId.split('_');
          
          for (let i = 0; i < numRequests; i++) {
            await service.getCardById(set, number);
          }
          
          // Verify: API should be called every time
          expect(mockAxios.get).toHaveBeenCalledTimes(numRequests);
          
          // Verify: Cache should be empty
          const stats = service.getCacheStats();
          expect(stats.size).toBe(0);
          expect(stats.enabled).toBe(false);
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
});
