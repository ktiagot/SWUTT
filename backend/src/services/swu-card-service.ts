/**
 * SWU Card Service
 * Handles fetching and caching of Star Wars Unlimited card data from SWU-DB API
 */

import axios, { AxiosInstance, AxiosError } from 'axios';
import { ISWUCard } from '../domain/interfaces/ISWUCard';

interface CacheEntry {
  card: ISWUCard;
  timestamp: number;
}

interface SWUCardServiceConfig {
  apiBaseUrl: string;
  cacheEnabled: boolean;
  cacheTTL: number;              // Cache time-to-live in milliseconds
  retryAttempts: number;
  retryDelay: number;            // Initial retry delay in milliseconds
  timeout: number;               // Request timeout in milliseconds
}

class SWUCardService {
  private config: SWUCardServiceConfig;
  private cache: Map<string, CacheEntry>;
  private axiosInstance: AxiosInstance;

  constructor(config?: Partial<SWUCardServiceConfig>, axiosInstanceOverride?: AxiosInstance) {
    // Default configuration
    this.config = {
      apiBaseUrl: process.env.SWU_API_BASE_URL || 'https://api.swu-db.com',
      cacheEnabled: process.env.SWU_CACHE_ENABLED !== 'false',
      cacheTTL: parseInt(process.env.SWU_CACHE_TTL || '3600000'), // 1 hour default
      retryAttempts: parseInt(process.env.SWU_API_RETRY_ATTEMPTS || '3'),
      retryDelay: parseInt(process.env.SWU_API_RETRY_DELAY || '1000'),
      timeout: parseInt(process.env.SWU_API_TIMEOUT || '5000'),
      ...config
    };

    this.cache = new Map();

    // Use provided axios instance or create new one
    if (axiosInstanceOverride) {
      this.axiosInstance = axiosInstanceOverride;
    } else {
      // Configure axios instance
      this.axiosInstance = axios.create({
        baseURL: this.config.apiBaseUrl,
        timeout: this.config.timeout,
        headers: {
          'Accept': 'application/json',
          'User-Agent': 'TableStream-SWU/1.0'
        }
      });
    }

    console.log('[SWUCardService] Initialized with config:', {
      apiBaseUrl: this.config.apiBaseUrl,
      cacheEnabled: this.config.cacheEnabled,
      cacheTTL: this.config.cacheTTL,
      retryAttempts: this.config.retryAttempts
    });
  }

  /**
   * Search for cards by name
   * @param name - Card name to search for
   * @returns Array of matching cards
   */
  async searchCardByName(name: string): Promise<ISWUCard[]> {
    if (!name || name.trim().length === 0) {
      throw new Error('Card name is required');
    }

    const cacheKey = `search:${name.toLowerCase()}`;
    
    // Check cache first
    if (this.config.cacheEnabled) {
      const cached = this.getCached(cacheKey);
      if (cached) {
        console.log(`[SWUCardService] Cache hit for search: ${name}`);
        return Array.isArray(cached) ? cached : [cached];
      }
    }

    try {
      // Use search endpoint with name query
      const query = `name:"${name}"`;
      const response = await this.makeRequestWithRetry<ISWUCard[]>(
        `/cards/search?q=${encodeURIComponent(query)}`
      );

      const cards = this.normalizeCards(response);

      // Cache the results
      if (this.config.cacheEnabled && cards.length > 0) {
        this.setCached(cacheKey, cards);
      }

      console.log(`[SWUCardService] Found ${cards.length} cards for name: ${name}`);
      return cards;
    } catch (error) {
      console.error(`[SWUCardService] Error searching for card: ${name}`, error);
      throw this.handleError(error);
    }
  }

  /**
   * Get a specific card by set and card number
   * @param set - Set code (e.g., "SOR")
   * @param cardNumber - Card number in set
   * @returns Single card
   */
  async getCardById(set: string, cardNumber: string): Promise<ISWUCard> {
    if (!set || !cardNumber) {
      throw new Error('Set and card number are required');
    }

    const cacheKey = `card:${set.toLowerCase()}:${cardNumber}`;
    
    // Check cache first
    if (this.config.cacheEnabled) {
      const cached = this.getCached(cacheKey);
      if (cached) {
        console.log(`[SWUCardService] Cache hit for card: ${set}/${cardNumber}`);
        return cached as ISWUCard;
      }
    }

    try {
      const response = await this.makeRequestWithRetry<ISWUCard>(
        `/cards/${set.toLowerCase()}/${cardNumber}`
      );

      const card = this.normalizeCard(response);

      // Cache the result
      if (this.config.cacheEnabled) {
        this.setCached(cacheKey, card);
      }

      console.log(`[SWUCardService] Fetched card: ${card.name} (${set}/${cardNumber})`);
      return card;
    } catch (error) {
      console.error(`[SWUCardService] Error fetching card: ${set}/${cardNumber}`, error);
      throw this.handleError(error);
    }
  }

  /**
   * Get all cards from a specific set
   * @param setCode - Set code (e.g., "SOR")
   * @returns Array of all cards in the set
   */
  async getCardsBySet(setCode: string): Promise<ISWUCard[]> {
    if (!setCode) {
      throw new Error('Set code is required');
    }

    const cacheKey = `set:${setCode.toLowerCase()}`;
    
    // Check cache first
    if (this.config.cacheEnabled) {
      const cached = this.getCached(cacheKey);
      if (cached) {
        console.log(`[SWUCardService] Cache hit for set: ${setCode}`);
        return Array.isArray(cached) ? cached : [cached];
      }
    }

    try {
      const response = await this.makeRequestWithRetry<ISWUCard[]>(
        `/cards/${setCode.toLowerCase()}`
      );

      const cards = this.normalizeCards(response);

      // Cache the results
      if (this.config.cacheEnabled) {
        this.setCached(cacheKey, cards);
      }

      console.log(`[SWUCardService] Fetched ${cards.length} cards from set: ${setCode}`);
      return cards;
    } catch (error) {
      console.error(`[SWUCardService] Error fetching set: ${setCode}`, error);
      throw this.handleError(error);
    }
  }

  /**
   * Get all cards from the database
   * @returns Array of all cards
   */
  async getAllCards(): Promise<ISWUCard[]> {
    const cacheKey = 'all:cards';
    
    // Check cache first
    if (this.config.cacheEnabled) {
      const cached = this.getCached(cacheKey);
      if (cached) {
        console.log('[SWUCardService] Cache hit for all cards');
        return Array.isArray(cached) ? cached : [cached];
      }
    }

    try {
      // Fetch all cards using search with empty query
      const response = await this.makeRequestWithRetry<ISWUCard[]>(
        '/cards/search?q=*'
      );

      const cards = this.normalizeCards(response);

      // Cache the results
      if (this.config.cacheEnabled) {
        this.setCached(cacheKey, cards);
      }

      console.log(`[SWUCardService] Fetched all ${cards.length} cards`);
      return cards;
    } catch (error) {
      console.error('[SWUCardService] Error fetching all cards', error);
      throw this.handleError(error);
    }
  }

  /**
   * Make HTTP request with retry logic
   */
  private async makeRequestWithRetry<T>(endpoint: string, attempt: number = 1): Promise<T> {
    try {
      const response = await this.axiosInstance.get<T>(endpoint);
      return response.data;
    } catch (error) {
      if (attempt < this.config.retryAttempts) {
        const delay = this.config.retryDelay * Math.pow(2, attempt - 1); // Exponential backoff
        console.log(`[SWUCardService] Retry attempt ${attempt}/${this.config.retryAttempts} after ${delay}ms`);
        
        await this.sleep(delay);
        return this.makeRequestWithRetry<T>(endpoint, attempt + 1);
      }
      throw error;
    }
  }

  /**
   * Normalize a single card from API response
   */
  private normalizeCard(rawCard: any): ISWUCard {
    // Create ID from set and card number if not present
    const id = rawCard.id || `${rawCard.set}-${rawCard.cardNumber}`;

    return {
      id,
      name: rawCard.name,
      title: rawCard.title,
      type: rawCard.type,
      aspects: rawCard.aspects || [],
      cost: rawCard.cost || 0,
      power: rawCard.power,
      hitPoints: rawCard.hitPoints || rawCard.hp,
      traits: rawCard.traits,
      frontText: rawCard.frontText,
      backText: rawCard.backText,
      epicActionText: rawCard.epicActionText,
      set: rawCard.set,
      setName: rawCard.setName || rawCard.set_name,
      cardNumber: rawCard.cardNumber || rawCard.card_number,
      rarity: rawCard.rarity,
      images: rawCard.images,
      arena: rawCard.arena,
      unique: rawCard.unique,
      doubleSided: rawCard.doubleSided || rawCard.double_sided,
      frontLandscape: rawCard.frontLandscape,
      backLandscape: rawCard.backLandscape,
      artist: rawCard.artist,
      spoilerSourceUrl: rawCard.spoilerSourceUrl
    };
  }

  /**
   * Normalize array of cards from API response
   */
  private normalizeCards(rawCards: any): ISWUCard[] {
    if (!Array.isArray(rawCards)) {
      return [this.normalizeCard(rawCards)];
    }
    return rawCards.map(card => this.normalizeCard(card));
  }

  /**
   * Get cached value if not expired
   */
  private getCached(key: string): ISWUCard | ISWUCard[] | null {
    const entry = this.cache.get(key);
    if (!entry) {
      return null;
    }

    const now = Date.now();
    if (now - entry.timestamp > this.config.cacheTTL) {
      // Cache expired
      this.cache.delete(key);
      return null;
    }

    return entry.card;
  }

  /**
   * Set cached value with timestamp
   */
  private setCached(key: string, card: ISWUCard | ISWUCard[]): void {
    this.cache.set(key, {
      card: card as any,
      timestamp: Date.now()
    });
  }

  /**
   * Clear all cached entries
   */
  clearCache(): void {
    this.cache.clear();
    console.log('[SWUCardService] Cache cleared');
  }

  /**
   * Get cache statistics
   */
  getCacheStats(): { size: number; enabled: boolean; ttl: number } {
    return {
      size: this.cache.size,
      enabled: this.config.cacheEnabled,
      ttl: this.config.cacheTTL
    };
  }

  /**
   * Handle and normalize errors
   */
  private handleError(error: any): Error {
    if (axios.isAxiosError(error)) {
      const axiosError = error as AxiosError;
      
      if (axiosError.response) {
        // Server responded with error status
        const status = axiosError.response.status;
        const message = `SWU API error (${status}): ${axiosError.message}`;
        return new Error(message);
      } else if (axiosError.request) {
        // Request made but no response
        return new Error('SWU API request failed: No response received');
      }
    }

    // Generic error
    return error instanceof Error ? error : new Error('Unknown error occurred');
  }

  /**
   * Sleep utility for retry delays
   */
  private sleep(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
  }
}

// Export singleton instance
export default new SWUCardService();

// Export class for testing
export { SWUCardService };
