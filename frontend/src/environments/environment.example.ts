// =============================================================================
// Cantina SWU - Frontend Environment Configuration Example
// =============================================================================
// Copy this file to environment.development.ts for development
// Copy this file to environment.ts for production
// =============================================================================

export const environment = {
  // Environment flag
  production: false,

  // Backend WebSocket URL
  // This is where the backend service is running
  socketUrl: 'http://localhost:3001',

  // Card Identifier ML Service URL
  // This is where the card detection service is running
  cardIdentifierUrl: 'http://localhost:5050',

  // Star Wars Unlimited API URL
  // This is the external API for card data
  swuApiUrl: 'https://api.swudb.com/v1',

  // Game type - should always be StarWarsUnlimited for this project
  gameType: 'StarWarsUnlimited',

  // Enable debug logging in console
  enableDebugLogs: true,

  // WebSocket configuration
  socketOptions: {
    reconnection: true,
    reconnectionDelay: 1000,
    reconnectionDelayMax: 5000,
    reconnectionAttempts: 5,
    transports: ['websocket', 'polling']
  },

  // Card detection configuration
  cardDetection: {
    // How often to send frames to the card identifier (in milliseconds)
    frameInterval: 500,
    
    // Minimum confidence threshold for card detection
    confidenceThreshold: 0.75,
    
    // Maximum number of cards to detect per frame
    maxCardsPerFrame: 10
  },

  // Cache configuration
  cache: {
    // Enable local caching of card data
    enabled: true,
    
    // Cache TTL in seconds
    ttl: 3600
  },

  // API configuration
  api: {
    // Request timeout in milliseconds
    timeout: 10000,
    
    // Number of retry attempts for failed requests
    retryAttempts: 3
  }
};
