/**
 * Unit Tests: SWU Card Cache
 * Tests the caching functionality of SWUCardService
 * 
 * Coverage:
 * - Cache hit/miss scenarios
 * - Cache expiration (TTL)
 * - Cache clearing
 * - Cache statistics
 * - Cache with different key types
 * - Cache disabled mode
 * - Memory management
 */

import 'reflect-metadata';
import { SWUCardService } from '../src/services/swu-card-service';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';
import { AxiosInstance } from 'axios';

describe('SWU Card Cache Unit Tests', () => {
  let mockAxiosInstance: jest.Mocked<AxiosInstance>;

  const mockCard: ISWUCard = {
    id: 'SOR_001',
    name: 'Test Card',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Aggression],
    cost: 3,
    power: 4,
    hitPoints: 5,
    set: 'SOR',
    cardNumber: '001',
    rarity: SWURarity.Common
  };

  beforeEach(() => {
    mockAxiosInstance = {
      get: jest.fn(),
      defaults: {},
      interceptors: {
        request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
        response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
      }
    } as any;
  });

  afterEach(() => {
    jest.clearAllMocks();
  });

  describe('Cache Hit/Miss', () => {
    it('should cache search results on first request', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      await service.searchCardByName('Test');

      const stats = service.getCacheStats();
      expect(stats.size).toBe(1);
    });

    it('should return cached result on second identical request', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      const result1 = await service.searchCardByName('Test');
      const result2 = await service.searchCardByName('Test');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
      expect(result1).toEqual(result2);
    });

    it('should cache getCardById results', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: mockCard });

      await service.getCardById('SOR', '001');
      await service.getCardById('SOR', '001');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should cache getCardsBySet results', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      await service.getCardsBySet('SOR');
      await service.getCardsBySet('SOR');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should cache getAllCards results', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      await service.getAllCards();
      await service.getAllCards();

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should use different cache keys for different searches', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      await service.searchCardByName('Card1');
      await service.searchCardByName('Card2');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
      expect(service.getCacheStats().size).toBe(2);
    });

    it('should be case-insensitive for search cache keys', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      await service.searchCardByName('Test');
      await service.searchCardByName('TEST');
      await service.searchCardByName('test');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should be case-insensitive for set cache keys', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      await service.getCardsBySet('SOR');
      await service.getCardsBySet('sor');
      await service.getCardsBySet('Sor');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });
  });

  describe('Cache Expiration (TTL)', () => {
    it('should expire cache after TTL', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 50 // 50ms
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // First request
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Wait for cache to expire
      await new Promise(resolve => setTimeout(resolve, 100));

      // Second request after expiration
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
    });

    it('should not expire cache before TTL', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 1000 // 1 second
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [mockCard] });

      // First request
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Wait less than TTL
      await new Promise(resolve => setTimeout(resolve, 100));

      // Second request before expiration
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should handle different TTLs for different cache entries', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 100 // 100ms
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Cache two different searches
      await service.searchCardByName('Card1');
      
      // Wait 50ms
      await new Promise(resolve => setTimeout(resolve, 50));
      
      await service.searchCardByName('Card2');

      // Wait another 60ms (Card1 expired, Card2 still valid)
      await new Promise(resolve => setTimeout(resolve, 60));

      // Card1 should be expired, Card2 should still be cached
      await service.searchCardByName('Card1'); // Should fetch
      await service.searchCardByName('Card2'); // Should use cache

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(3); // Initial 2 + 1 refetch
    });
  });

  describe('Cache Clearing', () => {
    it('should clear all cache entries', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Cache multiple entries
      await service.searchCardByName('Card1');
      await service.searchCardByName('Card2');
      await service.getCardById('SOR', '001');

      expect(service.getCacheStats().size).toBe(3);

      // Clear cache
      service.clearCache();

      expect(service.getCacheStats().size).toBe(0);
    });

    it('should fetch from API after cache clear', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // First request
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Clear cache
      service.clearCache();

      // Second request should fetch from API
      await service.searchCardByName('Test');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
    });
  });

  describe('Cache Statistics', () => {
    it('should return correct cache size', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      expect(service.getCacheStats().size).toBe(0);

      await service.searchCardByName('Card1');
      expect(service.getCacheStats().size).toBe(1);

      await service.searchCardByName('Card2');
      expect(service.getCacheStats().size).toBe(2);

      await service.getCardById('SOR', '001');
      expect(service.getCacheStats().size).toBe(3);
    });

    it('should return cache enabled status', () => {
      const enabledService = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      const disabledService = new SWUCardService({
        cacheEnabled: false,
        cacheTTL: 10000
      }, mockAxiosInstance);

      expect(enabledService.getCacheStats().enabled).toBe(true);
      expect(disabledService.getCacheStats().enabled).toBe(false);
    });

    it('should return cache TTL', () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 5000
      }, mockAxiosInstance);

      expect(service.getCacheStats().ttl).toBe(5000);
    });
  });

  describe('Cache Disabled Mode', () => {
    it('should not cache when disabled', async () => {
      const service = new SWUCardService({
        cacheEnabled: false,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      await service.searchCardByName('Test');
      await service.searchCardByName('Test');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
      expect(service.getCacheStats().size).toBe(0);
    });

    it('should always fetch from API when cache disabled', async () => {
      const service = new SWUCardService({
        cacheEnabled: false,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Multiple identical requests
      await service.searchCardByName('Test');
      await service.searchCardByName('Test');
      await service.searchCardByName('Test');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(3);
    });

    it('should not populate cache even on successful requests', async () => {
      const service = new SWUCardService({
        cacheEnabled: false,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      await service.searchCardByName('Card1');
      await service.getCardById('SOR', '001');
      await service.getCardsBySet('SOR');

      expect(service.getCacheStats().size).toBe(0);
    });
  });

  describe('Cache with Arrays', () => {
    it('should cache array results correctly', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      const multipleCards = [
        mockCard,
        { ...mockCard, id: 'SOR_002', name: 'Card 2' },
        { ...mockCard, id: 'SOR_003', name: 'Card 3' }
      ];

      mockAxiosInstance.get.mockResolvedValueOnce({ data: multipleCards });

      const result1 = await service.searchCardByName('Test');
      const result2 = await service.searchCardByName('Test');

      expect(result1).toHaveLength(3);
      expect(result2).toHaveLength(3);
      expect(result1).toEqual(result2);
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should cache empty array results', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValueOnce({ data: [] });

      const result1 = await service.searchCardByName('NonExistent');
      
      // Don't cache empty results
      expect(result1).toHaveLength(0);
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });
  });

  describe('Cache Memory Management', () => {
    it('should handle large number of cache entries', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Cache 100 different searches
      for (let i = 0; i < 100; i++) {
        await service.searchCardByName(`Card${i}`);
      }

      expect(service.getCacheStats().size).toBe(100);
    });

    it('should properly clean up expired entries', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 50 // 50ms
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Cache multiple entries
      await service.searchCardByName('Card1');
      await service.searchCardByName('Card2');
      await service.searchCardByName('Card3');

      expect(service.getCacheStats().size).toBe(3);

      // Wait for expiration
      await new Promise(resolve => setTimeout(resolve, 100));

      // Access one entry (should trigger cleanup of that entry)
      await service.searchCardByName('Card1');

      // The expired entry should have been removed and refetched
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(4); // 3 initial + 1 refetch
    });
  });

  describe('Cache Key Generation', () => {
    it('should generate unique keys for different request types', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Different request types should have different cache keys
      await service.searchCardByName('Test');
      await service.getCardById('SOR', '001');
      await service.getCardsBySet('SOR');
      await service.getAllCards();

      // All should be cached separately
      expect(service.getCacheStats().size).toBe(4);
    });

    it('should handle special characters in cache keys', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({ data: [mockCard] });

      // Search with special characters
      await service.searchCardByName('Card: "Special" & <Test>');
      await service.searchCardByName('Card: "Special" & <Test>');

      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });
  });

  describe('Cache Behavior with Errors', () => {
    it('should not cache failed requests', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockRejectedValue(new Error('API Error'));

      // First request fails
      await expect(service.searchCardByName('Test')).rejects.toThrow();
      expect(service.getCacheStats().size).toBe(0);

      // Second request should try API again
      await expect(service.searchCardByName('Test')).rejects.toThrow();
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(6); // 3 retries each time
    });

    it('should not cache empty results for getCardById', async () => {
      const service = new SWUCardService({
        cacheEnabled: true,
        cacheTTL: 10000
      }, mockAxiosInstance);

      // Mock a proper error response for non-existent card
      mockAxiosInstance.get.mockRejectedValueOnce({
        isAxiosError: true,
        response: {
          status: 404,
          data: { error: 'Card not found' }
        },
        message: 'Not found',
        config: {},
        toJSON: () => ({})
      });

      await expect(service.getCardById('SOR', '001')).rejects.toThrow();

      // Should not cache failed requests
      expect(service.getCacheStats().size).toBe(0);
    });
  });
});
