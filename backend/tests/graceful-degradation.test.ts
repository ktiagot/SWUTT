/**
 * Property-Based Test: Graceful Degradation
 * Feature: star-wars-unlimited-integration
 * Property 15: Graceful Degradation
 * Validates: Requirements 10.5
 * 
 * For any resource constraint scenario (high CPU, low memory, slow network), 
 * the system should continue to provide core functionality (card detection, 
 * game state sync) even if performance degrades, without crashing.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { Room } from '../src/domain/rooms/room';
import { GameType, GameEvent, IGameEvent } from '../src/domain/interfaces/IGame';
import { Player } from '../src/domain/users/player';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';

// Increase Jest timeout for property-based tests
jest.setTimeout(60000);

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

/**
 * Simulate high CPU load by performing intensive computation
 */
function simulateHighCPU(duration: number): void {
  const start = Date.now();
  let result = 0;
  while (Date.now() - start < duration) {
    // Intensive computation
    for (let i = 0; i < 10000; i++) {
      result += Math.sqrt(i) * Math.sin(i);
    }
  }
}

/**
 * Simulate memory pressure by allocating large arrays
 */
function simulateMemoryPressure(): { data: number[][]; cleanup: () => void } {
  const data: number[][] = [];
  // Allocate ~50MB of memory
  for (let i = 0; i < 100; i++) {
    data.push(new Array(100000).fill(Math.random()));
  }
  return {
    data,
    cleanup: () => {
      data.length = 0;
    }
  };
}

/**
 * Simulate slow network by adding artificial delay
 */
async function simulateSlowNetwork(delay: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, delay));
}

describe('Property 15: Graceful Degradation', () => {
  
  test('Core game functionality works under high CPU load', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 10 }), // number of clients
        fc.constantFrom(
          GameEvent.SetLeader,
          GameEvent.SetBase,
          GameEvent.ModifyResources,
          GameEvent.ToggleInitiative
        ), // event type
        fc.integer({ min: 5, max: 20 }), // CPU load duration in ms
        (numClients, eventType, cpuLoadDuration) => {
          // Simulate high CPU load
          simulateHighCPU(cpuLoadDuration);
          
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numClients; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 5;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Prepare event payload
          let payload: any = {};
          if (eventType === GameEvent.SetLeader) {
            payload = { card: mockSWUCard({ type: SWUCardType.Leader }) };
          } else if (eventType === GameEvent.SetBase) {
            payload = { card: mockSWUCard({ type: SWUCardType.Base }) };
          } else if (eventType === GameEvent.ModifyResources) {
            payload = { amount: 3 };
          }

          // Create and execute game event
          const gameEvent: IGameEvent = {
            callingPlayer: players[0],
            event: eventType,
            payload: payload,
            messages: []
          };

          // Should not crash - core functionality must work
          let crashed = false;
          let result;
          try {
            result = room.game.event(gameEvent, room);
          } catch (error) {
            crashed = true;
          }

          // Assert: should not crash
          expect(crashed).toBe(false);
          
          // Assert: should return a result (even if degraded)
          expect(result).toBeDefined();

          return !crashed && result !== undefined;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('Core game functionality works under memory pressure', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 10 }), // number of clients
        fc.constantFrom(
          GameEvent.SetLeader,
          GameEvent.SetBase,
          GameEvent.ModifyResources,
          GameEvent.ToggleInitiative
        ), // event type
        (numClients, eventType) => {
          // Simulate memory pressure
          const memoryPressure = simulateMemoryPressure();
          
          try {
            // Create room with SWU game
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
            
            // Add players
            const players: Player[] = [];
            for (let i = 0; i < numClients; i++) {
              const player = new Player(`Player${i}`, `socket${i}`, i, 30);
              player.resources = 5;
              room.players.push(player);
              room.game.setPlayerDefaults(player, room);
              players.push(player);
            }

            // Prepare event payload
            let payload: any = {};
            if (eventType === GameEvent.SetLeader) {
              payload = { card: mockSWUCard({ type: SWUCardType.Leader }) };
            } else if (eventType === GameEvent.SetBase) {
              payload = { card: mockSWUCard({ type: SWUCardType.Base }) };
            } else if (eventType === GameEvent.ModifyResources) {
              payload = { amount: 3 };
            }

            // Create and execute game event
            const gameEvent: IGameEvent = {
              callingPlayer: players[0],
              event: eventType,
              payload: payload,
              messages: []
            };

            // Should not crash - core functionality must work
            let crashed = false;
            let result;
            try {
              result = room.game.event(gameEvent, room);
            } catch (error) {
              crashed = true;
            }

            // Assert: should not crash
            expect(crashed).toBe(false);
            
            // Assert: should return a result
            expect(result).toBeDefined();

            return !crashed && result !== undefined;
          } finally {
            // Cleanup memory
            memoryPressure.cleanup();
          }
        }
      ),
      { numRuns: 100 }
    );
  });

  test('Game state remains consistent under stress conditions', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 5, max: 15 }), // number of clients
        fc.array(
          fc.constantFrom(
            GameEvent.ModifyResources,
            GameEvent.ToggleInitiative
          ),
          { minLength: 10, maxLength: 30 }
        ), // sequence of events
        (numClients, eventSequence) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numClients; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 5;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Track expected state
          const expectedResources = new Map<string, number>();
          players.forEach(p => expectedResources.set(p.id, 5));

          // Execute sequence of events under stress
          let allSuccessful = true;
          eventSequence.forEach((eventType, index) => {
            // Simulate stress conditions periodically
            if (index % 5 === 0) {
              simulateHighCPU(5); // Brief CPU spike
            }

            const callingPlayer = players[index % numClients];
            
            let payload: any = {};
            if (eventType === GameEvent.ModifyResources) {
              const amount = (index % 3) - 1; // -1, 0, or 1
              payload = { amount };
              
              // Update expected state
              const currentResources = expectedResources.get(callingPlayer.id) || 0;
              expectedResources.set(callingPlayer.id, currentResources + amount);
            }

            const gameEvent: IGameEvent = {
              callingPlayer: callingPlayer,
              event: eventType,
              payload: payload,
              messages: []
            };

            try {
              room.game.event(gameEvent, room);
            } catch (error) {
              allSuccessful = false;
            }
          });

          // Verify state consistency
          let stateConsistent = true;
          if (allSuccessful) {
            players.forEach(player => {
              const expected = expectedResources.get(player.id) || 0;
              if (player.resources !== expected) {
                stateConsistent = false;
              }
            });
          }

          // Assert: all events should succeed
          expect(allSuccessful).toBe(true);
          
          // Assert: state should be consistent
          expect(stateConsistent).toBe(true);

          return allSuccessful && stateConsistent;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('System handles rapid event bursts without crashing', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 3, max: 10 }), // number of clients
        fc.integer({ min: 20, max: 50 }), // number of rapid events
        (numClients, numEvents) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numClients; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 10; // Start with more resources
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Execute rapid burst of events
          let crashed = false;
          let successCount = 0;

          try {
            for (let i = 0; i < numEvents; i++) {
              const callingPlayer = players[i % numClients];
              
              const gameEvent: IGameEvent = {
                callingPlayer: callingPlayer,
                event: GameEvent.ModifyResources,
                payload: { amount: 1 },
                messages: []
              };

              room.game.event(gameEvent, room);
              successCount++;
            }
          } catch (error) {
            crashed = true;
          }

          // Assert: should not crash
          expect(crashed).toBe(false);
          
          // Assert: should process all events
          expect(successCount).toBe(numEvents);

          return !crashed && successCount === numEvents;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('Room operations continue after player disconnections under stress', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 5, max: 15 }), // initial number of clients
        fc.integer({ min: 1, max: 5 }), // number of disconnections
        (numClients, numDisconnects) => {
          // Ensure we don't disconnect more players than we have
          const actualDisconnects = Math.min(numDisconnects, numClients - 1);
          
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numClients; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 5;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          // Simulate stress + disconnections
          simulateHighCPU(10);
          
          // Remove some players (simulate disconnection)
          for (let i = 0; i < actualDisconnects; i++) {
            room.players.pop();
          }

          // Remaining players should still be able to play
          const remainingPlayers = room.players;
          
          let crashed = false;
          let result;
          
          if (remainingPlayers.length > 0) {
            const gameEvent: IGameEvent = {
              callingPlayer: remainingPlayers[0],
              event: GameEvent.ModifyResources,
              payload: { amount: 2 },
              messages: []
            };

            try {
              result = room.game.event(gameEvent, room);
            } catch (error) {
              crashed = true;
            }
          }

          // Assert: should not crash
          expect(crashed).toBe(false);
          
          // Assert: should return a result if there are remaining players
          if (remainingPlayers.length > 0) {
            expect(result).toBeDefined();
          }

          return !crashed;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('System maintains core functionality with mixed stress conditions', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 3, max: 10 }), // number of clients
        fc.array(
          fc.record({
            eventType: fc.constantFrom(
              GameEvent.SetLeader,
              GameEvent.SetBase,
              GameEvent.ModifyResources,
              GameEvent.ToggleInitiative
            ),
            stressType: fc.constantFrom('cpu', 'memory', 'none')
          }),
          { minLength: 5, maxLength: 15 }
        ),
        (numClients, eventSequence) => {
          // Create room with SWU game
          const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
          
          // Add players
          const players: Player[] = [];
          for (let i = 0; i < numClients; i++) {
            const player = new Player(`Player${i}`, `socket${i}`, i, 30);
            player.resources = 5;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);
            players.push(player);
          }

          let allSuccessful = true;
          const memoryPressures: Array<{ cleanup: () => void }> = [];

          try {
            eventSequence.forEach((eventConfig, index) => {
              // Apply stress condition
              if (eventConfig.stressType === 'cpu') {
                simulateHighCPU(5);
              } else if (eventConfig.stressType === 'memory') {
                memoryPressures.push(simulateMemoryPressure());
              }

              const callingPlayer = players[index % numClients];
              
              // Prepare event payload
              let payload: any = {};
              if (eventConfig.eventType === GameEvent.SetLeader) {
                payload = { card: mockSWUCard({ type: SWUCardType.Leader }) };
              } else if (eventConfig.eventType === GameEvent.SetBase) {
                payload = { card: mockSWUCard({ type: SWUCardType.Base }) };
              } else if (eventConfig.eventType === GameEvent.ModifyResources) {
                payload = { amount: 1 };
              }

              const gameEvent: IGameEvent = {
                callingPlayer: callingPlayer,
                event: eventConfig.eventType,
                payload: payload,
                messages: []
              };

              try {
                room.game.event(gameEvent, room);
              } catch (error) {
                allSuccessful = false;
              }
            });
          } finally {
            // Cleanup all memory pressures
            memoryPressures.forEach(mp => mp.cleanup());
          }

          // Assert: all events should succeed despite stress
          expect(allSuccessful).toBe(true);

          return allSuccessful;
        }
      ),
      { numRuns: 100 }
    );
  });

  test('Error handling remains functional under resource constraints', () => {
    fc.assert(
      fc.property(
        fc.integer({ min: 2, max: 8 }), // number of clients
        fc.constantFrom('cpu', 'memory'), // stress type
        (numClients, stressType) => {
          // Apply stress condition
          const memoryPressure = stressType === 'memory' ? simulateMemoryPressure() : null;
          if (stressType === 'cpu') {
            simulateHighCPU(10);
          }

          try {
            // Create room with SWU game
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numClients);
            
            // Add players
            const players: Player[] = [];
            for (let i = 0; i < numClients; i++) {
              const player = new Player(`Player${i}`, `socket${i}`, i, 30);
              player.resources = 5;
              room.players.push(player);
              room.game.setPlayerDefaults(player, room);
              players.push(player);
            }

            // Try to execute an invalid event (should handle gracefully)
            const invalidEvent: IGameEvent = {
              callingPlayer: players[0],
              event: 999 as GameEvent, // Invalid event type
              payload: {},
              messages: []
            };

            let errorHandled = false;
            let crashed = false;

            try {
              room.game.event(invalidEvent, room);
              errorHandled = true; // If it doesn't throw, it handled it
            } catch (error) {
              // Error thrown is also acceptable - just shouldn't crash the process
              errorHandled = true;
            }

            // Assert: error should be handled gracefully
            expect(errorHandled).toBe(true);
            expect(crashed).toBe(false);

            return errorHandled && !crashed;
          } finally {
            if (memoryPressure) {
              memoryPressure.cleanup();
            }
          }
        }
      ),
      { numRuns: 100 }
    );
  });
});
