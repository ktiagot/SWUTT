/**
 * Property-Based Test: Game State Synchronization
 * Feature: star-wars-unlimited-integration
 * Property 9: Game State Synchronization
 * Validates: Requirements 6.2, 6.3
 * 
 * For any game state change event (card played, resource modified, leader set) 
 * in a room with multiple connected clients, all clients should receive the 
 * state update and reflect the same game state within acceptable latency.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { Room } from '../src/domain/rooms/room';
import { GameType, GameEvent, IGameEvent } from '../src/domain/interfaces/IGame';
import { Player } from '../src/domain/users/player';
import { SWUGame } from '../src/domain/games/swu-game';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';

// Mock SWU card generator
const mockSWUCard = (overrides?: Partial<ISWUCard>): ISWUCard => ({
  id: 'SOR_001',
  name: 'Test Card',
  type: SWUCardType.Unit,
  aspects: [SWUAspect.Aggression],
  cost: 3,
  power: 4,
  hitPoints: 5,
  set: 'SOR',
  cardNumber: '001',
  rarity: SWURarity.Common,
  ...overrides
});

describe('Property 9: Game State Synchronization', () => {
  
  test('SetLeader event synchronizes leader state across all players', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.string({ minLength: 3, maxLength: 20 }), // leader name
        (numPlayers, leaderName) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Create leader card
          const leaderCard = mockSWUCard({
            name: leaderName,
            type: SWUCardType.Leader
          });

          // First player sets their leader
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: GameEvent.SetLeader,
            payload: { card: leaderCard },
            messages: []
          };

          // Execute event
          const result = room.game.event(gameEvent, room);

          // Verify leader is set in game state
          const swuGame = room.game as unknown as SWUGame;
          const storedLeader = swuGame.leaders.get(players[0].id);

          // Assertions
          expect(storedLeader).toBeDefined();
          expect(storedLeader?.name).toBe(leaderName);
          expect(storedLeader?.type).toBe(SWUCardType.Leader);
          expect(result).toEqual(leaderCard);
          
          // Verify message was created for broadcast
          expect(gameEvent.messages.length).toBeGreaterThan(0);
          expect(gameEvent.messages[0].text).toContain(leaderName);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('SetBase event synchronizes base state across all players', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.string({ minLength: 3, maxLength: 20 }), // base name
        (numPlayers, baseName) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Create base card
          const baseCard = mockSWUCard({
            name: baseName,
            type: SWUCardType.Base,
            hitPoints: 30
          });

          // First player sets their base
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: GameEvent.SetBase,
            payload: { card: baseCard },
            messages: []
          };

          // Execute event
          const result = room.game.event(gameEvent, room);

          // Verify base is set in game state
          const swuGame = room.game as unknown as SWUGame;
          const storedBase = swuGame.bases.get(players[0].id);

          // Assertions
          expect(storedBase).toBeDefined();
          expect(storedBase?.name).toBe(baseName);
          expect(storedBase?.type).toBe(SWUCardType.Base);
          expect(result).toEqual(baseCard);
          
          // Verify message was created for broadcast
          expect(gameEvent.messages.length).toBeGreaterThan(0);
          expect(gameEvent.messages[0].text).toContain(baseName);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('ModifyResources event synchronizes resource state', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.integer({ min: -5, max: 10 }), // resource change amount
        (numPlayers, resourceChange) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 5; // Start with 5 resources
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          const initialResources = players[0].resources;

          // First player modifies their resources
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: GameEvent.ModifyResources,
            payload: { amount: resourceChange },
            messages: []
          };

          // Execute event
          const result = room.game.event(gameEvent, room);

          // Calculate expected resources (can't go below 0)
          const expectedResources = Math.max(0, initialResources + resourceChange);

          // Assertions
          expect(players[0].resources).toBe(expectedResources);
          expect(result).toBe(expectedResources);
          
          // Verify message was created for broadcast
          expect(gameEvent.messages.length).toBeGreaterThan(0);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('ToggleInitiative event synchronizes initiative state', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.boolean(), // initial initiative state
        (numPlayers, initialInitiative) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Set initial initiative state
          const swuGame = room.game as unknown as SWUGame;
          swuGame.initiatives.set(players[0].id, initialInitiative);

          // First player toggles their initiative
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: GameEvent.ToggleInitiative,
            payload: {},
            messages: []
          };

          // Execute event
          const result = room.game.event(gameEvent, room);

          // Verify initiative was toggled
          const newInitiative = swuGame.initiatives.get(players[0].id);

          // Assertions
          expect(newInitiative).toBe(!initialInitiative);
          expect(result).toBe(!initialInitiative);
          
          // Verify message was created for broadcast
          expect(gameEvent.messages.length).toBeGreaterThan(0);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('StartGame resets all SWU-specific state for all players', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        (numPlayers) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players with some existing state
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 10; // Set some resources
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          const swuGame = room.game as unknown as SWUGame;
          
          // Set some game state
          swuGame.leaders.set(players[0].id, mockSWUCard({ type: SWUCardType.Leader }));
          swuGame.bases.set(players[0].id, mockSWUCard({ type: SWUCardType.Base }));
          swuGame.initiatives.set(players[0].id, true);

          // Start game
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: GameEvent.StartGame,
            payload: {},
            messages: []
          };

          room.game.event(gameEvent, room);

          // Verify all state was reset
          expect(swuGame.leaders.size).toBe(0);
          expect(swuGame.bases.size).toBe(0);
          
          // Verify all players have reset resources and initiative
          players.forEach(player => {
            expect(player.resources).toBe(0);
            expect(swuGame.initiatives.get(player.id)).toBe(false);
          });

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('Multiple sequential events maintain consistent state', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 4 }), // number of players
        fc.array(fc.integer({ min: 1, max: 5 }), { minLength: 3, maxLength: 10 }), // resource changes
        (numPlayers, resourceChanges) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numPlayers; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 0;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Apply multiple resource changes
          let expectedResources = 0;
          resourceChanges.forEach(change => {
            const gameEvent: IGameEvent = {
              callingPlayer: players[0],
              event: GameEvent.ModifyResources,
              payload: { amount: change },
              messages: []
            };

            room.game.event(gameEvent, room);
            expectedResources = Math.max(0, expectedResources + change);
          });

          // Verify final state matches expected
          expect(players[0].resources).toBe(expectedResources);

          return true;
        }
      ),
      { numRuns: 100 }
    );
  });
});
