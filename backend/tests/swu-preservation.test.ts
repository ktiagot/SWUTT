/**
 * Property-Based Test: SWU Feature Preservation
 * Spec: swu-gameplay-cleanup (bugfix)
 * Property 2: Preservation — SWU Features Unchanged After MTG Removal
 * 
 * **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10**
 * 
 * These tests observe and assert the current behavior of SWU-specific features
 * on UNFIXED code. They should all PASS, establishing a baseline that will be
 * re-run after the fix to confirm no regressions.
 */

import 'reflect-metadata';
import * as fc from 'fast-check';
import { Player } from '../src/domain/users/player';
import { Room } from '../src/domain/rooms/room';
import { SWUGame } from '../src/domain/games/swu-game';
import {
  GameEvent,
  GameType,
  IGameEvent,
  PlayerProperties,
  IModifyPlayerProperty,
} from '../src/domain/interfaces/IGame';

describe('Property 2: Preservation — SWU Features Unchanged After MTG Removal', () => {

  /**
   * Property: Player construction always initializes SWU-relevant fields correctly
   * (lifeTotal=startingLifeTotal, resources=0, initiative=false)
   * 
   * **Validates: Requirements 3.2, 3.3, 3.5, 3.10**
   */
  describe('Player construction initializes SWU-relevant fields correctly', () => {
    test('for any valid player name, socketId, turnOrder, and startingLifeTotal, SWU fields are initialized', () => {
      fc.assert(
        fc.property(
          fc.string({ minLength: 1, maxLength: 30 }),   // player name
          fc.string({ minLength: 1, maxLength: 30 }),   // socketId
          fc.integer({ min: 0, max: 10 }),              // turnOrder
          fc.integer({ min: 0, max: 100 }),             // startingLifeTotal (SWU uses 0 for damage counting up)
          (name, socketId, turnOrder, startingLifeTotal) => {
            const player = new Player(name, socketId, turnOrder, startingLifeTotal);

            // SWU-relevant fields are initialized correctly
            expect(player.lifeTotal).toBe(startingLifeTotal);
            expect(player.hasInitiative).toBe(false);
            expect(player.isSharingImages).toBe(true);
            expect(player.turnOrder).toBe(turnOrder);
            expect(player.totalTurns).toBe(0);
            expect(player.totalTurnTime).toBe(0);
            expect(player.isDead).toBe(false);
          }
        ),
        { numRuns: 100 }
      );
    });

    test('for SWU games (startingLifeTotal=0), damage counter starts at 0', () => {
      fc.assert(
        fc.property(
          fc.string({ minLength: 1, maxLength: 20 }),   // player name
          fc.string({ minLength: 1, maxLength: 20 }),   // socketId
          fc.integer({ min: 0, max: 7 }),               // turnOrder
          (name, socketId, turnOrder) => {
            // SWU uses startingLifeTotal=0 for damage counting up
            const player = new Player(name, socketId, turnOrder, 0);
            expect(player.lifeTotal).toBe(0);
          }
        ),
        { numRuns: 50 }
      );
    });
  });

  /**
   * Property: For all retained PlayerProperties values (lifeTotal, resources),
   * ModifyPlayerProperty event correctly updates player state.
   * 
   * **Validates: Requirements 3.2, 3.3, 3.10**
   */
  describe('ModifyPlayerProperty event correctly updates player state for retained properties', () => {
    test('for all random lifeTotal modifications, player.lifeTotal is updated correctly', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 2, max: 4 }),               // numPlayers
          fc.integer({ min: -20, max: 20 }),            // amountToModify
          (numPlayers, amountToModify) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);

            // Add players and start game
            const players: Player[] = [];
            for (let i = 0; i < numPlayers; i++) {
              const player = new Player(`Player${i}`, `socket${i}`, i, 30);
              room.players.push(player);
              room.game.setPlayerDefaults(player, room);
              players.push(player);
            }

            // Start game (required for modifyPlayerProperty to work)
            const startEvent: IGameEvent = {
              callingPlayer: players[0],
              event: GameEvent.StartGame,
              payload: {},
              messages: []
            };
            room.game.event(startEvent, room);

            const initialLifeTotal = players[0].lifeTotal;

            // Modify lifeTotal via ModifyPlayerProperty event
            const modifyEvent: IGameEvent = {
              callingPlayer: players[0],
              event: GameEvent.ModifyPlayerProperty,
              payload: {
                property: PlayerProperties.lifeTotal,
                amountToModify: amountToModify,
              } as IModifyPlayerProperty,
              messages: []
            };

            const result = room.game.event(modifyEvent, room);

            // Verify lifeTotal is updated
            expect(players[0].lifeTotal).toBe(initialLifeTotal + amountToModify);
            // Verify result returns updated players array
            expect(result).toContain(players[0]);
          }
        ),
        { numRuns: 100 }
      );
    });

    test('ModifyPlayerProperty for sharingImages updates correctly', () => {
      fc.assert(
        fc.property(
          fc.boolean(), // new sharing images value
          (newValue) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            // Start game
            const startEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.StartGame,
              payload: {},
              messages: []
            };
            room.game.event(startEvent, room);

            // Modify sharingImages
            const modifyEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.ModifyPlayerProperty,
              payload: {
                property: PlayerProperties.sharingImages,
                amountToModify: 0,
                value: newValue,
              } as IModifyPlayerProperty,
              messages: []
            };

            room.game.event(modifyEvent, room);

            expect(player.isSharingImages).toBe(newValue);
          }
        ),
        { numRuns: 50 }
      );
    });
  });

  /**
   * Property: For all random +1/-1/+10/-10 button click sequences,
   * damage value is correctly computed and broadcast.
   * 
   * **Validates: Requirements 3.2, 3.10**
   */
  describe('+1/-1/+10/-10 button click sequences correctly compute damage', () => {
    test('for any sequence of damage modifications, final value equals sum of all modifications', () => {
      const buttonValues = fc.oneof(
        fc.constant(1),
        fc.constant(-1),
        fc.constant(10),
        fc.constant(-10)
      );

      fc.assert(
        fc.property(
          fc.array(buttonValues, { minLength: 1, maxLength: 20 }), // sequence of button clicks
          (clickSequence) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 0); // SWU starts at 0
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 0);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            // Start game
            const startEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.StartGame,
              payload: {},
              messages: []
            };
            room.game.event(startEvent, room);

            // Apply each button click
            clickSequence.forEach((amount) => {
              const modifyEvent: IGameEvent = {
                callingPlayer: player,
                event: GameEvent.ModifyPlayerProperty,
                payload: {
                  property: PlayerProperties.lifeTotal,
                  amountToModify: amount,
                } as IModifyPlayerProperty,
                messages: []
              };
              room.game.event(modifyEvent, room);
            });

            // Expected: starting at game's startingLifeTotal (0 for SWU after startGame resets)
            // plus sum of all clicks
            const expectedTotal = room.game.startingLifeTotal + clickSequence.reduce((sum, v) => sum + v, 0);
            expect(player.lifeTotal).toBe(expectedTotal);
          }
        ),
        { numRuns: 100 }
      );
    });
  });

  /**
   * Property: ToggleInitiative event correctly toggles initiative state for any player.
   * 
   * **Validates: Requirements 3.5**
   */
  describe('ToggleInitiative event correctly toggles initiative state', () => {
    test('for any player and any initial initiative state, toggle flips the value', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 2, max: 4 }),   // numPlayers
          fc.integer({ min: 0, max: 3 }),   // which player toggles (index)
          fc.boolean(),                      // initial initiative state
          (numPlayers, playerIdx, initialState) => {
            const actualPlayerIdx = playerIdx % numPlayers;

            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, numPlayers);

            const players: Player[] = [];
            for (let i = 0; i < numPlayers; i++) {
              const player = new Player(`Player${i}`, `socket${i}`, i, 30);
              room.players.push(player);
              room.game.setPlayerDefaults(player, room);
              players.push(player);
            }

            // Set initial initiative state
            const swuGame = room.game as unknown as SWUGame;
            swuGame.initiatives.set(players[actualPlayerIdx].id, initialState);

            // Toggle initiative
            const gameEvent: IGameEvent = {
              callingPlayer: players[actualPlayerIdx],
              event: GameEvent.ToggleInitiative,
              payload: {},
              messages: []
            };

            const result = room.game.event(gameEvent, room);

            // Verify initiative was toggled
            const newInitiative = swuGame.initiatives.get(players[actualPlayerIdx].id);
            expect(newInitiative).toBe(!initialState);
            expect(result).toBe(!initialState);

            // Verify message was broadcast
            expect(gameEvent.messages.length).toBeGreaterThan(0);
          }
        ),
        { numRuns: 100 }
      );
    });

    test('toggling initiative twice returns to original state', () => {
      fc.assert(
        fc.property(
          fc.boolean(), // initial state
          (initialState) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            const swuGame = room.game as unknown as SWUGame;
            swuGame.initiatives.set(player.id, initialState);

            // Toggle twice
            const event1: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.ToggleInitiative,
              payload: {},
              messages: []
            };
            room.game.event(event1, room);

            const event2: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.ToggleInitiative,
              payload: {},
              messages: []
            };
            room.game.event(event2, room);

            expect(swuGame.initiatives.get(player.id)).toBe(initialState);
          }
        ),
        { numRuns: 50 }
      );
    });
  });

  /**
   * Property: For all retained GameEvent dispatches, events are handled without errors
   * and produce expected state changes.
   * 
   * **Validates: Requirements 3.2, 3.3, 3.5, 3.6, 3.7**
   */
  describe('Retained GameEvent dispatches are handled without errors', () => {
    test('ModifyResources event updates resources correctly for any amount', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: -10, max: 10 }), // resource change
          fc.integer({ min: 0, max: 20 }),    // initial resources
          (resourceChange, initialResources) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            player.resources = initialResources;
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            // Modify resources
            const gameEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.ModifyResources,
              payload: { amount: resourceChange },
              messages: []
            };

            const result = room.game.event(gameEvent, room);

            // Resources can't go below 0
            const expectedResources = Math.max(0, initialResources + resourceChange);
            expect(player.resources).toBe(expectedResources);
            expect(result).toBe(expectedResources);
            expect(gameEvent.messages.length).toBeGreaterThan(0);
          }
        ),
        { numRuns: 100 }
      );
    });

    test('FlipCoins event produces valid coin flip results without errors', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 1, max: 10 }), // number of coins to flip
          (coinsToFlip) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            // Start game
            const startEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.StartGame,
              payload: {},
              messages: []
            };
            room.game.event(startEvent, room);

            // Flip coins
            const gameEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.FlipCoins,
              payload: { coinsToFlip },
              messages: []
            };

            const result = room.game.event(gameEvent, room);

            expect(result.results).toHaveLength(coinsToFlip);
            result.results.forEach((flip: string) => {
              expect(['heads', 'tails']).toContain(flip);
            });
            expect(gameEvent.messages.length).toBeGreaterThan(0);
          }
        ),
        { numRuns: 50 }
      );
    });

    test('RollDice event produces valid dice roll results without errors', () => {
      fc.assert(
        fc.property(
          fc.integer({ min: 1, max: 5 }),  // number of dice
          fc.integer({ min: 2, max: 20 }), // sides per die
          (dicesToRoll, sidedDice) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            // Start game
            const startEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.StartGame,
              payload: {},
              messages: []
            };
            room.game.event(startEvent, room);

            // Roll dice
            const gameEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.RollDice,
              payload: { dicesToRoll, sidedDice },
              messages: []
            };

            const result = room.game.event(gameEvent, room);

            expect(result.results).toHaveLength(dicesToRoll);
            result.results.forEach((roll: string) => {
              const value = parseInt(roll);
              expect(value).toBeGreaterThanOrEqual(1);
              expect(value).toBeLessThanOrEqual(sidedDice);
            });
            expect(gameEvent.messages.length).toBeGreaterThan(0);
          }
        ),
        { numRuns: 50 }
      );
    });

    test('SetLeader and SetBase events work correctly for SWU games', () => {
      fc.assert(
        fc.property(
          fc.string({ minLength: 1, maxLength: 20 }), // leader name
          fc.string({ minLength: 1, maxLength: 20 }), // base name
          (leaderName, baseName) => {
            const room = new Room('Test Room', '', GameType.StarWarsUnlimited, 2);

            const player = new Player('Player0', 'socket0', 0, 30);
            room.players.push(player);
            room.game.setPlayerDefaults(player, room);

            const player2 = new Player('Player1', 'socket1', 1, 30);
            room.players.push(player2);
            room.game.setPlayerDefaults(player2, room);

            const swuGame = room.game as unknown as SWUGame;

            // Set leader
            const leaderEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.SetLeader,
              payload: { card: { name: leaderName, type: 'Leader' } },
              messages: []
            };
            const leaderResult = room.game.event(leaderEvent, room);
            expect(leaderResult.name).toBe(leaderName);
            expect(swuGame.leaders.get(player.id)?.name).toBe(leaderName);

            // Set base
            const baseEvent: IGameEvent = {
              callingPlayer: player,
              event: GameEvent.SetBase,
              payload: { card: { name: baseName, type: 'Base', hitPoints: 30 } },
              messages: []
            };
            const baseResult = room.game.event(baseEvent, room);
            expect(baseResult.name).toBe(baseName);
            expect(swuGame.bases.get(player.id)?.name).toBe(baseName);
          }
        ),
        { numRuns: 50 }
      );
    });
  });
});
