/**
 * Unit Tests: SWUGame
 * Tests the SWU Game class events and state management
 *
 * Coverage:
 * - Player defaults initialization
 * - SetLeader event
 * - SetBase event
 * - ModifyResources event
 * - ToggleInitiative event
 * - StartGame reset logic
 * - State persistence across events
 * - Edge cases and error conditions
 */

import 'reflect-metadata';
import { SWUGame } from '../src/domain/games/swu-game';
import { Room } from '../src/domain/rooms/room';
import { Player } from '../src/domain/users/player';
import { GameType, GameEvent, IGameEvent } from '../src/domain/interfaces/IGame';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity } from '../src/domain/interfaces/ISWUCard';

describe('SWUGame Unit Tests', () => {
  let game: SWUGame;
  let room: Room;
  let player1: Player;
  let player2: Player;

  // Helper to create mock SWU cards
  const createMockCard = (overrides?: Partial<ISWUCard>): ISWUCard => ({
    id: 'TEST_001',
    name: 'Test Card',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Aggression],
    cost: 3,
    power: 4,
    hitPoints: 5,
    set: 'TEST',
    cardNumber: '001',
    rarity: SWURarity.Common,
    ...overrides,
  });

  beforeEach(() => {
    // Create fresh game and room for each test
    room = new Room('Test Room', '', GameType.StarWarsUnlimited, 4);
    game = new SWUGame();
    room.game = game;

    // Create test players
    player1 = new Player('Player1', 'socket1', 0, 30);
    player2 = new Player('Player2', 'socket2', 1, 30);

    room.players.push(player1, player2);

    // Initialize player defaults
    game.setPlayerDefaults(player1, room);
    game.setPlayerDefaults(player2, room);
  });

  describe('Initialization', () => {
    it('should initialize with correct game type', () => {
      expect(game.gameType).toBe(GameType.StarWarsUnlimited);
    });

    it('should initialize with empty state maps', () => {
      const freshGame = new SWUGame();
      expect(freshGame.bases.size).toBe(0);
      expect(freshGame.leaders.size).toBe(0);
      expect(freshGame.initiatives.size).toBe(0);
    });

    it('should set starting damage total to 0 (SWU: damage counts up from 0)', () => {
      expect(game.startingLifeTotal).toBe(0);
    });
  });

  describe('setPlayerDefaults', () => {
    it('should initialize player with default resources', () => {
      const newPlayer = new Player('NewPlayer', 'socket3', 2, 30);
      game.setPlayerDefaults(newPlayer, room);

      expect(newPlayer.resources).toBe(0);
    });

    it('should initialize player initiative to false', () => {
      const newPlayer = new Player('NewPlayer', 'socket3', 2, 30);
      game.setPlayerDefaults(newPlayer, room);

      expect(game.initiatives.get(newPlayer.id)).toBe(false);
    });

    it('should not override existing resources', () => {
      const newPlayer = new Player('NewPlayer', 'socket3', 2, 30);
      newPlayer.resources = 5;
      game.setPlayerDefaults(newPlayer, room);

      expect(newPlayer.resources).toBe(5);
    });
  });

  describe('SetLeader Event', () => {
    it('should set leader for a player', () => {
      const leaderCard = createMockCard({
        name: 'Darth Vader',
        type: SWUCardType.Leader,
        aspects: [SWUAspect.Villainy],
      });

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: leaderCard },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toEqual(leaderCard);
      expect(game.leaders.get(player1.id)).toEqual(leaderCard);
      expect(game.leaders.get(player1.id)?.name).toBe('Darth Vader');
    });

    it('should create message when leader is set', () => {
      const leaderCard = createMockCard({
        name: 'Luke Skywalker',
        type: SWUCardType.Leader,
      });

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: leaderCard },
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('Luke Skywalker');
      expect(gameEvent.messages[0].text).toContain('leader');
      expect(gameEvent.messages[0].player).toBe(player1);
    });

    it('should allow different leaders for different players', () => {
      const leader1 = createMockCard({ name: 'Leader 1', type: SWUCardType.Leader });
      const leader2 = createMockCard({ name: 'Leader 2', type: SWUCardType.Leader });

      const event1: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: leader1 },
        messages: [],
      };

      const event2: IGameEvent = {
        callingPlayer: player2,
        event: GameEvent.SetLeader,
        payload: { card: leader2 },
        messages: [],
      };

      game.event(event1, room);
      game.event(event2, room);

      expect(game.leaders.get(player1.id)?.name).toBe('Leader 1');
      expect(game.leaders.get(player2.id)?.name).toBe('Leader 2');
    });

    it('should allow replacing existing leader', () => {
      const leader1 = createMockCard({ name: 'First Leader', type: SWUCardType.Leader });
      const leader2 = createMockCard({ name: 'Second Leader', type: SWUCardType.Leader });

      const event1: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: leader1 },
        messages: [],
      };

      const event2: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: leader2 },
        messages: [],
      };

      game.event(event1, room);
      game.event(event2, room);

      expect(game.leaders.get(player1.id)?.name).toBe('Second Leader');
    });
  });

  describe('SetBase Event', () => {
    it('should set base for a player', () => {
      const baseCard = createMockCard({
        name: 'Echo Base',
        type: SWUCardType.Base,
        hitPoints: 30,
      });

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetBase,
        payload: { card: baseCard },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toEqual(baseCard);
      expect(game.bases.get(player1.id)).toEqual(baseCard);
      expect(game.bases.get(player1.id)?.name).toBe('Echo Base');
    });

    it('should create message when base is set', () => {
      const baseCard = createMockCard({
        name: 'Death Star',
        type: SWUCardType.Base,
      });

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetBase,
        payload: { card: baseCard },
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('Death Star');
      expect(gameEvent.messages[0].text).toContain('base');
    });

    it('should allow different bases for different players', () => {
      const base1 = createMockCard({ name: 'Base 1', type: SWUCardType.Base });
      const base2 = createMockCard({ name: 'Base 2', type: SWUCardType.Base });

      const event1: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetBase,
        payload: { card: base1 },
        messages: [],
      };

      const event2: IGameEvent = {
        callingPlayer: player2,
        event: GameEvent.SetBase,
        payload: { card: base2 },
        messages: [],
      };

      game.event(event1, room);
      game.event(event2, room);

      expect(game.bases.get(player1.id)?.name).toBe('Base 1');
      expect(game.bases.get(player2.id)?.name).toBe('Base 2');
    });
  });

  describe('ModifyResources Event', () => {
    it('should increase player resources', () => {
      player1.resources = 5;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 3 },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(8);
      expect(player1.resources).toBe(8);
    });

    it('should decrease player resources', () => {
      player1.resources = 5;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: -2 },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(3);
      expect(player1.resources).toBe(3);
    });

    it('should not allow resources to go below 0', () => {
      player1.resources = 2;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: -5 },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(0);
      expect(player1.resources).toBe(0);
    });

    it('should initialize resources if undefined', () => {
      player1.resources = undefined;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 3 },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(3);
      expect(player1.resources).toBe(3);
    });

    it('should create appropriate message for gaining resources', () => {
      player1.resources = 5;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 3 },
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('gained');
      expect(gameEvent.messages[0].text).toContain('3');
      expect(gameEvent.messages[0].text).toContain('resources');
    });

    it('should create appropriate message for spending resources', () => {
      player1.resources = 5;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: -2 },
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('spent');
      expect(gameEvent.messages[0].text).toContain('2');
    });

    it('should use singular "resource" for amount of 1', () => {
      player1.resources = 0;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 1 },
        messages: [],
      };

      game.event(gameEvent, room);

      // Check that message contains "1 resource" (not "1 resources")
      expect(gameEvent.messages[0].text).toContain('1 resource');
      expect(gameEvent.messages[0].text).not.toContain('1 resources');
    });

    it('should handle zero resource change', () => {
      player1.resources = 5;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 0 },
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(5);
      expect(player1.resources).toBe(5);
    });
  });

  describe('ToggleInitiative Event', () => {
    it('should toggle initiative from false to true', () => {
      game.initiatives.set(player1.id, false);

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(true);
      expect(game.initiatives.get(player1.id)).toBe(true);
    });

    it('should toggle initiative from true to false', () => {
      game.initiatives.set(player1.id, true);

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(false);
      expect(game.initiatives.get(player1.id)).toBe(false);
    });

    it('should create message when gaining initiative', () => {
      game.initiatives.set(player1.id, false);

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('gained initiative');
    });

    it('should create message when losing initiative', () => {
      game.initiatives.set(player1.id, true);

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      game.event(gameEvent, room);

      expect(gameEvent.messages.length).toBe(1);
      expect(gameEvent.messages[0].text).toContain('lost initiative');
    });

    it('should handle undefined initiative (defaults to false)', () => {
      game.initiatives.delete(player1.id);

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(true); // false -> true
      expect(game.initiatives.get(player1.id)).toBe(true);
    });

    it('should allow independent initiative for each player', () => {
      game.initiatives.set(player1.id, false);
      game.initiatives.set(player2.id, false);

      const event1: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };

      game.event(event1, room);

      expect(game.initiatives.get(player1.id)).toBe(true);
      expect(game.initiatives.get(player2.id)).toBe(false);
    });
  });

  describe('StartGame Event', () => {
    it('should reset all SWU-specific state', () => {
      // Set up some game state
      game.leaders.set(player1.id, createMockCard({ type: SWUCardType.Leader }));
      game.bases.set(player1.id, createMockCard({ type: SWUCardType.Base }));
      game.initiatives.set(player1.id, true);
      player1.resources = 10;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.StartGame,
        payload: {},
        messages: [],
      };

      game.event(gameEvent, room);

      // Verify state was reset
      expect(game.leaders.size).toBe(0);
      expect(game.bases.size).toBe(0);
      expect(game.initiatives.get(player1.id)).toBe(false);
      expect(player1.resources).toBe(0);
    });

    it('should reset state for all players', () => {
      // Set up state for both players
      game.leaders.set(player1.id, createMockCard({ type: SWUCardType.Leader }));
      game.leaders.set(player2.id, createMockCard({ type: SWUCardType.Leader }));
      game.initiatives.set(player1.id, true);
      game.initiatives.set(player2.id, true);
      player1.resources = 10;
      player2.resources = 8;

      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.StartGame,
        payload: {},
        messages: [],
      };

      game.event(gameEvent, room);

      // Verify all players were reset
      expect(player1.resources).toBe(0);
      expect(player2.resources).toBe(0);
      expect(game.initiatives.get(player1.id)).toBe(false);
      expect(game.initiatives.get(player2.id)).toBe(false);
    });

    it('should return the room', () => {
      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.StartGame,
        payload: {},
        messages: [],
      };

      const result = game.event(gameEvent, room);

      expect(result).toBe(room);
    });
  });

  describe('Event Delegation', () => {
    it('should delegate unknown events to parent Game class', () => {
      // Start the game first to avoid security check errors
      const startEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.StartGame,
        payload: {},
        messages: [],
      };
      game.event(startEvent, room);

      // Test a common game event that should be handled by parent
      const gameEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyPlayerProperty,
        payload: { property: 0, amountToModify: -5 }, // lifeTotal property
        messages: [],
      };

      // Should not throw error
      expect(() => game.event(gameEvent, room)).not.toThrow();
    });
  });

  describe('State Persistence', () => {
    it('should maintain state across multiple events', () => {
      // Set leader
      const leaderEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetLeader,
        payload: { card: createMockCard({ name: 'Leader', type: SWUCardType.Leader }) },
        messages: [],
      };
      game.event(leaderEvent, room);

      // Set base
      const baseEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.SetBase,
        payload: { card: createMockCard({ name: 'Base', type: SWUCardType.Base }) },
        messages: [],
      };
      game.event(baseEvent, room);

      // Modify resources
      const resourceEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ModifyResources,
        payload: { amount: 5 },
        messages: [],
      };
      game.event(resourceEvent, room);

      // Toggle initiative
      const initiativeEvent: IGameEvent = {
        callingPlayer: player1,
        event: GameEvent.ToggleInitiative,
        payload: {},
        messages: [],
      };
      game.event(initiativeEvent, room);

      // Verify all state is maintained
      expect(game.leaders.get(player1.id)?.name).toBe('Leader');
      expect(game.bases.get(player1.id)?.name).toBe('Base');
      expect(player1.resources).toBe(5);
      expect(game.initiatives.get(player1.id)).toBe(true);
    });
  });
});
