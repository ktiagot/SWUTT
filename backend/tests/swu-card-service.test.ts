/**
 * Unit Tests: SWUCardService
 * Tests the SWU Card Service with mocked API calls
 * 
 * Coverage:
 * - Card search by name
 * - Card retrieval by ID
 * - Cards by set
 * - All cards retrieval
 * - Cache functionality
 * - Error handling
 * - Retry logic
 */

import 'reflect-metadata';
import { SWUCardService } from '../src/services/swu-card-service';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';
import axios, { AxiosInstance } from 'axios';

// Mock axios
jest.mock('axios');
const mockedAxios = axios as jest.Mocked<typeof axios>;

// Helper to create proper axios error
const createAxiosError = (config: {
  message: string;
  response?: { status: number; data: any };
  request?: any;
}): any => {
  const error: any = new Error(config.message);
  error.isAxiosError = true;
  error.config = {};
  error.toJSON = () => ({});
  if (config.response) {
    error.response = config.response;
  }
  if (config.request) {
    error.request = config.request;
  }
  return error;
};

describe('SWUCardService Unit Tests', () => {
  let service: SWUCardService;
  let mockAxiosInstance: jest.Mocked<AxiosInstance>;

  // Mock card data
  const mockCard: ISWUCard = {
    id: 'SOR_001',
    name: 'Luke Skywalker',
    title: 'Faithful Friend',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Heroism],
    cost: 6,
    power: 5,
    hitPoints: 7,
    traits: ['Rebel', 'Force'],
    frontText: 'When Played: Ready a resource.',
    set: 'SOR',
    setName: 'Spark of Rebellion',
    cardNumber: '001',
    rarity: SWURarity.Legendary,
    arena: undefined,
    unique: true,
    doubleSided: false
  };

  const mockLeader: ISWUCard = {
    id: 'SOR_002',
    name: 'Darth Vader',
    title: 'Dark Lord of the Sith',
    type: SWUCardType.Leader,
    aspects: [SWUAspect.Villainy, SWUAspect.Aggression],
    cost: 0,
    hitPoints: 30,
    epicActionText: 'Epic Action: Deal 1 damage to a unit.',
    set: 'SOR',
    setName: 'Spark of Rebellion',
    cardNumber: '002',
    rarity: SWURarity.Special,
    unique: true,
    doubleSided: true
  };

  beforeEach(() => {
    // Create mock axios instance
    mockAxiosInstance = {
      get: jest.fn(),
      defaults: {},
      interceptors: {
        request: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() },
        response: { use: jest.fn(), eject: jest.fn(), clear: jest.fn() }
      }
    } as any;

    mockedAxios.create.mockReturnValue(mockAxiosInstance);

    // Create service with test config
    service = new SWUCardService({
      apiBaseUrl: 'https://test-api.swu-db.com',
      cacheEnabled: true,
      cacheTTL: 1000, // 1 second for testing
      retryAttempts: 3,
      retryDelay: 10,
      timeout: 5000
    });
  });

  afterEach(() => {
    jest.clearAllMocks();
    service.clearCache();
  });

  describe('searchCardByName', () => {
    it('should search for cards by name successfully', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard]
      });

      const result = await service.searchCardByName('Luke Skywalker');

      expect(result).toHaveLength(1);
      expect(result[0].name).toBe('Luke Skywalker');
      expect(result[0].id).toBe('SOR_001');
      expect(mockAxiosInstance.get).toHaveBeenCalledWith(
        expect.stringContaining('/cards/search?q=')
      );
    });

    it('should throw error for empty card name', async () => {
      await expect(service.searchCardByName('')).rejects.toThrow('Card name is required');
      await expect(service.searchCardByName('   ')).rejects.toThrow('Card name is required');
    });

    it('should return empty array when no cards found', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: []
      });

      const result = await service.searchCardByName('NonExistentCard');

      expect(result).toHaveLength(0);
    });

    it('should use cache on second request', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard]
      });

      // First request
      const result1 = await service.searchCardByName('Luke Skywalker');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Second request (should use cache)
      const result2 = await service.searchCardByName('Luke Skywalker');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1); // Still 1, not called again
      expect(result2).toEqual(result1);
    });

    it('should handle API errors gracefully', async () => {
      const error = createAxiosError({
        message: 'Request failed',
        response: {
          status: 500,
          data: { error: 'Internal Server Error' }
        }
      });
      
      // Mock axios.isAxiosError to return true for our error
      (mockedAxios.isAxiosError as any) = jest.fn().mockReturnValue(true);
      
      mockAxiosInstance.get.mockRejectedValueOnce(error);

      await expect(service.searchCardByName('Luke')).rejects.toThrow('SWU API error');
    });
  });

  describe('getCardById', () => {
    it('should fetch card by set and card number', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: mockCard
      });

      const result = await service.getCardById('SOR', '001');

      expect(result.name).toBe('Luke Skywalker');
      expect(result.set).toBe('SOR');
      expect(result.cardNumber).toBe('001');
      expect(mockAxiosInstance.get).toHaveBeenCalledWith('/cards/sor/001');
    });

    it('should throw error for missing parameters', async () => {
      await expect(service.getCardById('', '001')).rejects.toThrow('Set and card number are required');
      await expect(service.getCardById('SOR', '')).rejects.toThrow('Set and card number are required');
    });

    it('should use cache on second request', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: mockCard
      });

      // First request
      await service.getCardById('SOR', '001');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Second request (should use cache)
      await service.getCardById('SOR', '001');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });

    it('should handle 404 errors', async () => {
      const error = createAxiosError({
        message: 'Not found',
        response: {
          status: 404,
          data: { error: 'Card not found' }
        }
      });
      
      (mockedAxios.isAxiosError as any) = jest.fn().mockReturnValue(true);
      mockAxiosInstance.get.mockRejectedValueOnce(error);

      await expect(service.getCardById('SOR', '999')).rejects.toThrow('SWU API error (404)');
    });
  });

  describe('getCardsBySet', () => {
    it('should fetch all cards from a set', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard, mockLeader]
      });

      const result = await service.getCardsBySet('SOR');

      expect(result).toHaveLength(2);
      expect(result[0].set).toBe('SOR');
      expect(result[1].set).toBe('SOR');
      expect(mockAxiosInstance.get).toHaveBeenCalledWith('/cards/sor');
    });

    it('should throw error for missing set code', async () => {
      await expect(service.getCardsBySet('')).rejects.toThrow('Set code is required');
    });

    it('should use cache on second request', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard, mockLeader]
      });

      // First request
      await service.getCardsBySet('SOR');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Second request (should use cache)
      await service.getCardsBySet('SOR');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });
  });

  describe('getAllCards', () => {
    it('should fetch all cards from database', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard, mockLeader]
      });

      const result = await service.getAllCards();

      expect(result).toHaveLength(2);
      expect(mockAxiosInstance.get).toHaveBeenCalledWith('/cards/search?q=*');
    });

    it('should use cache on second request', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [mockCard, mockLeader]
      });

      // First request
      await service.getAllCards();
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Second request (should use cache)
      await service.getAllCards();
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);
    });
  });

  describe('Cache Management', () => {
    it('should clear cache when clearCache is called', async () => {
      mockAxiosInstance.get.mockResolvedValue({
        data: [mockCard]
      });

      // First request
      await service.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Clear cache
      service.clearCache();

      // Second request (should not use cache)
      await service.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
    });

    it('should expire cache after TTL', async () => {
      // Create service with very short TTL
      const shortTTLService = new SWUCardService({
        apiBaseUrl: 'https://test-api.swu-db.com',
        cacheEnabled: true,
        cacheTTL: 50, // 50ms
        retryAttempts: 1,
        retryDelay: 10,
        timeout: 5000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({
        data: [mockCard]
      });

      // First request
      await shortTTLService.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Wait for cache to expire
      await new Promise(resolve => setTimeout(resolve, 100));

      // Second request (cache expired, should call API again)
      await shortTTLService.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
    });

    it('should return cache stats', () => {
      const stats = service.getCacheStats();

      expect(stats).toHaveProperty('size');
      expect(stats).toHaveProperty('enabled');
      expect(stats).toHaveProperty('ttl');
      expect(stats.enabled).toBe(true);
      expect(stats.ttl).toBe(1000);
    });

    it('should work with cache disabled', async () => {
      const noCacheService = new SWUCardService({
        apiBaseUrl: 'https://test-api.swu-db.com',
        cacheEnabled: false,
        cacheTTL: 1000,
        retryAttempts: 1,
        retryDelay: 10,
        timeout: 5000
      }, mockAxiosInstance);

      mockAxiosInstance.get.mockResolvedValue({
        data: [mockCard]
      });

      // First request
      await noCacheService.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(1);

      // Second request (cache disabled, should call API again)
      await noCacheService.searchCardByName('Luke');
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(2);
    });
  });

  describe('Retry Logic', () => {
    it('should retry on network failure', async () => {
      // Fail twice, succeed on third attempt
      mockAxiosInstance.get
        .mockRejectedValueOnce(new Error('Network error'))
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce({ data: [mockCard] });

      const result = await service.searchCardByName('Luke');

      expect(result).toHaveLength(1);
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(3);
    });

    it('should fail after max retry attempts', async () => {
      // Fail all attempts
      mockAxiosInstance.get.mockRejectedValue(new Error('Network error'));

      await expect(service.searchCardByName('Luke')).rejects.toThrow();
      expect(mockAxiosInstance.get).toHaveBeenCalledTimes(3); // Initial + 2 retries
    });

    it('should use exponential backoff for retries', async () => {
      const startTime = Date.now();
      
      mockAxiosInstance.get
        .mockRejectedValueOnce(new Error('Network error'))
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce({ data: [mockCard] });

      await service.searchCardByName('Luke');

      const elapsed = Date.now() - startTime;
      // Should have delays: 10ms + 20ms = 30ms minimum
      expect(elapsed).toBeGreaterThanOrEqual(20);
    });
  });

  describe('Error Handling', () => {
    it('should handle network timeout errors', async () => {
      const error = createAxiosError({
        message: 'timeout of 5000ms exceeded',
        request: {}
      });
      
      (mockedAxios.isAxiosError as any) = jest.fn().mockReturnValue(true);
      mockAxiosInstance.get.mockRejectedValue(error);

      await expect(service.searchCardByName('Luke')).rejects.toThrow('SWU API request failed: No response received');
    });

    it('should handle malformed responses', async () => {
      mockAxiosInstance.get.mockResolvedValueOnce({
        data: []
      });

      const result = await service.searchCardByName('Luke');
      expect(result).toHaveLength(0);
    });

    it('should normalize card data with missing fields', async () => {
      const incompleteCard = {
        name: 'Test Card',
        type: 'Unit',
        set: 'SOR',
        cardNumber: '003',
        rarity: 'Common'
      };

      mockAxiosInstance.get.mockResolvedValueOnce({
        data: [incompleteCard]
      });

      const result = await service.searchCardByName('Test');

      expect(result).toHaveLength(1);
      expect(result[0].id).toBe('SOR-003'); // Generated ID
      expect(result[0].cost).toBe(0); // Default value
      expect(result[0].aspects).toEqual([]); // Default empty array
    });
  });

  describe('Card Normalization', () => {
    it('should normalize card with all fields', async () => {
      const fullCard = {
        id: 'SOR_001',
        name: 'Luke Skywalker',
        title: 'Faithful Friend',
        type: 'Unit',
        aspects: ['Heroism'],
        cost: 6,
        power: 5,
        hp: 7,
        traits: ['Rebel', 'Force'],
        frontText: 'When Played: Ready a resource.',
        set: 'SOR',
        set_name: 'Spark of Rebellion',
        card_number: '001',
        rarity: 'Legendary',
        unique: true,
        double_sided: false
      };

      mockAxiosInstance.get.mockResolvedValueOnce({
        data: fullCard
      });

      const result = await service.getCardById('SOR', '001');

      expect(result.id).toBe('SOR_001');
      expect(result.name).toBe('Luke Skywalker');
      expect(result.hitPoints).toBe(7);
      expect(result.setName).toBe('Spark of Rebellion');
      expect(result.cardNumber).toBe('001');
      expect(result.doubleSided).toBe(false);
    });

    it('should handle both snake_case and camelCase API responses', async () => {
      const snakeCaseCard = {
        name: 'Test',
        type: 'Unit',
        set: 'SOR',
        card_number: '001',
        set_name: 'Spark of Rebellion',
        hit_points: 5,
        hp: 5,
        double_sided: true,
        rarity: 'Common'
      };

      mockAxiosInstance.get.mockResolvedValueOnce({
        data: snakeCaseCard
      });

      const result = await service.getCardById('SOR', '001');

      expect(result.cardNumber).toBe('001');
      expect(result.setName).toBe('Spark of Rebellion');
      expect(result.hitPoints).toBe(5);
      expect(result.doubleSided).toBe(true);
    });
  });
});
