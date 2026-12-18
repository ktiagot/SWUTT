/**
 * Star Wars Unlimited Configuration
 * Centralizes all SWU-related configuration with environment variable support
 */

export interface SWUConfig {
  // API Configuration
  api: {
    baseUrl: string;
    timeout: number;
    retryAttempts: number;
    retryDelay: number;
    rateLimit: number;
    rateWindow: number;
  };

  // Cache Configuration
  cache: {
    enabled: boolean;
    ttl: number;
    maxSize: number;
  };

  // Local Database Fallback
  localDb: {
    path: string;
    updateInterval: number;
  };
}

/**
 * Load SWU configuration from environment variables with defaults
 */
export const loadSWUConfig = (): SWUConfig => {
  return {
    api: {
      baseUrl: process.env.SWU_API_BASE_URL || 'https://api.swu-db.com',
      timeout: parseInt(process.env.SWU_API_TIMEOUT || '5000'),
      retryAttempts: parseInt(process.env.SWU_API_RETRY_ATTEMPTS || '3'),
      retryDelay: parseInt(process.env.SWU_API_RETRY_DELAY || '1000'),
      rateLimit: parseInt(process.env.SWU_API_RATE_LIMIT || '10'),
      rateWindow: parseInt(process.env.SWU_API_RATE_WINDOW || '1000')
    },
    cache: {
      enabled: process.env.SWU_CACHE_ENABLED !== 'false',
      ttl: parseInt(process.env.SWU_CACHE_TTL || '3600000'), // 1 hour
      maxSize: parseInt(process.env.SWU_CACHE_MAX_SIZE || '10000')
    },
    localDb: {
      path: process.env.SWU_LOCAL_DB_PATH || './data/swu_cards.json',
      updateInterval: parseInt(process.env.SWU_LOCAL_DB_UPDATE_INTERVAL || '604800') // 1 week
    }
  };
};

/**
 * Validate SWU configuration
 * Throws error if configuration is invalid
 */
export const validateSWUConfig = (config: SWUConfig): void => {
  // Validate API base URL
  if (!config.api.baseUrl || !config.api.baseUrl.startsWith('http')) {
    throw new Error('Invalid SWU_API_BASE_URL: Must be a valid HTTP(S) URL');
  }

  // Validate timeout
  if (config.api.timeout < 1000 || config.api.timeout > 30000) {
    console.warn('[SWUConfig] API timeout should be between 1000ms and 30000ms');
  }

  // Validate retry attempts
  if (config.api.retryAttempts < 0 || config.api.retryAttempts > 10) {
    throw new Error('Invalid SWU_API_RETRY_ATTEMPTS: Must be between 0 and 10');
  }

  // Validate cache TTL
  if (config.cache.enabled && config.cache.ttl < 60000) {
    console.warn('[SWUConfig] Cache TTL is very low (< 1 minute), may cause excessive API calls');
  }

  // Validate cache max size
  if (config.cache.enabled && config.cache.maxSize < 100) {
    console.warn('[SWUConfig] Cache max size is very low (< 100), may not be effective');
  }

  console.log('[SWUConfig] Configuration validated successfully');
};

/**
 * Get default SWU configuration
 * Useful for testing and development
 */
export const getDefaultSWUConfig = (): SWUConfig => {
  return {
    api: {
      baseUrl: 'https://api.swu-db.com',
      timeout: 5000,
      retryAttempts: 3,
      retryDelay: 1000,
      rateLimit: 10,
      rateWindow: 1000
    },
    cache: {
      enabled: true,
      ttl: 3600000, // 1 hour
      maxSize: 10000
    },
    localDb: {
      path: './data/swu_cards.json',
      updateInterval: 604800 // 1 week in seconds
    }
  };
};

/**
 * Print SWU configuration (for debugging)
 * Masks sensitive information
 */
export const printSWUConfig = (config: SWUConfig): void => {
  console.log('[SWUConfig] Current configuration:');
  console.log('  API:');
  console.log(`    Base URL: ${config.api.baseUrl}`);
  console.log(`    Timeout: ${config.api.timeout}ms`);
  console.log(`    Retry Attempts: ${config.api.retryAttempts}`);
  console.log(`    Retry Delay: ${config.api.retryDelay}ms`);
  console.log(`    Rate Limit: ${config.api.rateLimit} req/${config.api.rateWindow}ms`);
  console.log('  Cache:');
  console.log(`    Enabled: ${config.cache.enabled}`);
  console.log(`    TTL: ${config.cache.ttl}ms (${Math.round(config.cache.ttl / 60000)} minutes)`);
  console.log(`    Max Size: ${config.cache.maxSize} entries`);
  console.log('  Local DB:');
  console.log(`    Path: ${config.localDb.path}`);
  console.log(`    Update Interval: ${config.localDb.updateInterval}s (${Math.round(config.localDb.updateInterval / 86400)} days)`);
};

// Export singleton instance
let swuConfig: SWUConfig | null = null;

/**
 * Get or initialize SWU configuration
 */
export const getSWUConfig = (): SWUConfig => {
  if (!swuConfig) {
    swuConfig = loadSWUConfig();
    validateSWUConfig(swuConfig);
    
    if (process.env.NODE_ENV === 'development' || process.env.DEBUG === 'true') {
      printSWUConfig(swuConfig);
    }
  }
  return swuConfig;
};

/**
 * Reset configuration (useful for testing)
 */
export const resetSWUConfig = (): void => {
  swuConfig = null;
};
