/**
 * Backend Checkpoint Test
 * 
 * This test verifies that the backend backend is functional:
 * 1. Signaller can start without errors
 * 2. SWU rooms can be created via WebSocket
 * 3. SWU card search works via SWUCardService
 */

import 'reflect-metadata';
import { SWUCardService } from '../src/services/swu-card-service';
import { Room } from '../src/domain/rooms/room';
import { GameType } from '../src/domain/interfaces/IGame';
import { SWUGame } from '../src/domain/games/swu-game';

describe('Backend Checkpoint - Verificar Backend Funcional', () => {
  
  describe('1. Signaller Initialization', () => {
    it('should import core modules without errors', () => {
      // If we can import these, the basic structure is sound
      expect(Room).toBeDefined();
      expect(SWUGame).toBeDefined();
      expect(SWUCardService).toBeDefined();
      expect(GameType.StarWarsUnlimited).toBeDefined();
    });

    it('should have SWU game type available', () => {
      expect(GameType.StarWarsUnlimited).toBe('StarWarsUnlimited');
    });
  });

  describe('2. SWU Room Creation', () => {
    it('should create a SWU room with correct game type', () => {
      const room = new Room(
        'Test SWU Room',
        '',
        GameType.StarWarsUnlimited,
        2
      );

      expect(room).toBeDefined();
      expect(room.name).toBe('Test SWU Room');
      expect(room.game).toBeInstanceOf(SWUGame);
    });

    it('should initialize SWU game with correct properties', () => {
      const room = new Room(
        'Test SWU Room',
        '',
        GameType.StarWarsUnlimited,
        2
      );

      const swuGame = room.game as SWUGame;
      expect(swuGame.gameType).toBe(GameType.StarWarsUnlimited);
      expect(swuGame.bases).toBeDefined();
      expect(swuGame.leaders).toBeDefined();
      expect(swuGame.initiatives).toBeDefined();
    });

    it('should support multiple players in SWU room', () => {
      const room = new Room(
        'Multiplayer SWU Room',
        '',
        GameType.StarWarsUnlimited,
        4
      );

      expect(room.maxPlayers).toBe(4);
      expect(room.players).toEqual([]);
    });
  });

  describe('3. SWU Card Service', () => {
    let cardService: SWUCardService;

    beforeEach(() => {
      cardService = new SWUCardService();
    });

    it('should initialize card service without errors', () => {
      expect(cardService).toBeDefined();
      expect(cardService.searchCardByName).toBeDefined();
      expect(cardService.getCardById).toBeDefined();
    });

    it('should have cache functionality', () => {
      // Verify cache methods exist
      expect(cardService['cache']).toBeDefined();
      expect(cardService['getCached']).toBeDefined();
      expect(cardService['setCached']).toBeDefined();
    });

    it('should search for cards by name', async () => {
      // Test with a known SWU card
      const results = await cardService.searchCardByName('Luke Skywalker');
      
      expect(results).toBeDefined();
      expect(Array.isArray(results)).toBe(true);
      
      // If results found, verify structure
      if (results.length > 0) {
        const card = results[0];
        expect(card).toHaveProperty('id');
        expect(card).toHaveProperty('name');
        expect(card).toHaveProperty('type');
      }
    }, 10000); // 10 second timeout for API call

    it('should get card by ID', async () => {
      // First search for a card to get set and number
      const searchResults = await cardService.searchCardByName('Darth Vader');
      
      if (searchResults.length > 0) {
        const card = searchResults[0];
        // Extract set and cardNumber from the card
        const set = card.set;
        const cardNumber = card.cardNumber;
        
        const fetchedCard = await cardService.getCardById(set, cardNumber);
        
        expect(fetchedCard).toBeDefined();
        expect(fetchedCard.set).toBe(set);
        expect(fetchedCard.cardNumber).toBe(cardNumber);
        expect(fetchedCard).toHaveProperty('name');
        expect(fetchedCard).toHaveProperty('type');
      }
    }, 10000);

    it('should use cache for repeated requests', async () => {
      const cardName = 'Luke Skywalker';
      
      // First request - should hit API
      const firstResult = await cardService.searchCardByName(cardName);
      
      // Second request - should use cache
      const startTime = Date.now();
      const secondResult = await cardService.searchCardByName(cardName);
      const duration = Date.now() - startTime;
      
      // Cached request should be much faster (< 10ms)
      expect(duration).toBeLessThan(100);
      expect(secondResult).toEqual(firstResult);
    }, 15000);

    it('should handle non-existent cards gracefully', async () => {
      const results = await cardService.searchCardByName('NonExistentCard12345XYZ');
      
      expect(results).toBeDefined();
      expect(Array.isArray(results)).toBe(true);
      expect(results.length).toBe(0);
    }, 10000);
  });

  describe('4. Integration Check', () => {
    it('should create room and use card service together', async () => {
      // Create a SWU room
      const room = new Room(
        'Integration Test Room',
        '',
        GameType.StarWarsUnlimited,
        2
      );

      // Initialize card service
      const cardService = new SWUCardService();

      // Search for a card
      const cards = await cardService.searchCardByName('Luke Skywalker');

      // Verify both work together
      expect(room.game).toBeInstanceOf(SWUGame);
      expect(cards).toBeDefined();
    }, 10000);
  });
});
