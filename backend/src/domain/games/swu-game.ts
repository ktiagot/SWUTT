import { Game } from './game';
import { GameType, IGameEvent, GameEvent } from '../interfaces/IGame';
import { Player } from '../users/player';
import { Room } from '../rooms/room';
import { ISWUCard } from '../interfaces/ISWUCard';

/** A Map from a Map, a plain object (as stored in JSON) or nothing. */
function toMap<T>(value: unknown): Map<string, T> {
  if (value instanceof Map) {
    return value as Map<string, T>;
  }
  if (value && typeof value === 'object') {
    return new Map(Object.entries(value as Record<string, T>));
  }
  return new Map();
}

/**
 * Star Wars Unlimited Game Implementation
 * Extends the base Game class with SWU-specific functionality
 */
export class SWUGame extends Game {
  gameType: GameType = GameType.StarWarsUnlimited;
  classifierActive: boolean = true; // Enable card detection via camera click for SWU games

  // SWU-specific game state
  bases: Map<string, ISWUCard>; // Player bases (keyed by player ID)
  leaders: Map<string, ISWUCard>; // Player leaders (keyed by player ID)
  initiatives: Map<string, boolean>; // Who has initiative (keyed by player ID)

  constructor() {
    super();
    this.bases = new Map();
    this.leaders = new Map();
    this.initiatives = new Map();
    this.startingLifeTotal = 0; // SWU: damage starts at 0 and goes up
  }

  /**
   * Rooms are stored in Redis with JSON.stringify, which turns a Map into {}.
   * Write the maps as plain objects so their content survives the round trip.
   */
  toJSON(): object {
    return {
      ...this,
      bases: Object.fromEntries(this.bases),
      leaders: Object.fromEntries(this.leaders),
      initiatives: Object.fromEntries(this.initiatives),
    };
  }

  /** Rebuild the maps after the room was loaded from Redis (see RoomManager.parseRoom). */
  hydrate(): void {
    super.hydrate();
    this.bases = toMap<ISWUCard>(this.bases);
    this.leaders = toMap<ISWUCard>(this.leaders);
    this.initiatives = toMap<boolean>(this.initiatives);
  }

  /**
   * Set player defaults for SWU game
   * Called when a player joins the room
   */
  setPlayerDefaults(player: Player, room: Room): void {
    super.setPlayerDefaults(player, room);

    // Initialize SWU-specific player properties
    this.initiatives.set(player.id, false);

    // Set default resources to 0 (will be tracked in player.resources)
    if (player.resources === undefined) {
      player.resources = 0;
    }
  }

  /**
   * Handle SWU-specific game events
   */
  public event(gameEvent: IGameEvent, room: Room): any {
    switch (gameEvent.event) {
      case GameEvent.SetLeader:
        return this.setLeader(gameEvent);
      case GameEvent.SetBase:
        return this.setBase(gameEvent);
      case GameEvent.ModifyResources:
        return this.modifyResources(gameEvent);
      case GameEvent.ToggleInitiative:
        return this.toggleInitiative(gameEvent);
      default:
        // Delegate to base Game class for common events
        return super.event(gameEvent, room);
    }
  }

  /**
   * Set a player's leader card
   */
  setLeader(gameEvent: IGameEvent): ISWUCard {
    const playerId = gameEvent.callingPlayer.id;
    const leader: ISWUCard = gameEvent.payload.card;

    this.leaders.set(playerId, leader);

    this.addGameMessage(`set their leader to ${leader.name}`, gameEvent, 'setLeader', { name: leader.name });

    return leader;
  }

  /**
   * Set a player's base card
   */
  setBase(gameEvent: IGameEvent): ISWUCard {
    const playerId = gameEvent.callingPlayer.id;
    const base: ISWUCard = gameEvent.payload.card;

    this.bases.set(playerId, base);

    this.addGameMessage(`set their base to ${base.name}`, gameEvent, 'setBase', { name: base.name });

    return base;
  }

  /**
   * Toggle initiative for a player
   */
  toggleInitiative(gameEvent: IGameEvent): boolean {
    const playerId = gameEvent.callingPlayer.id;
    const currentInitiative = this.initiatives.get(playerId) || false;
    const newInitiative = !currentInitiative;

    this.initiatives.set(playerId, newInitiative);

    const message = newInitiative ? 'gained initiative' : 'lost initiative';
    this.addGameMessage(message, gameEvent, newInitiative ? 'gainedInitiative' : 'lostInitiative');

    return newInitiative;
  }

  /**
   * Modify a player's resources
   */
  modifyResources(gameEvent: IGameEvent): number {
    const player = gameEvent.callingPlayer;
    const amount: number = gameEvent.payload.amount;

    // Initialize resources if not set
    if (player.resources === undefined) {
      player.resources = 0;
    }

    player.resources += amount;

    // Ensure resources don't go below 0
    if (player.resources < 0) {
      player.resources = 0;
    }

    const action = amount > 0 ? 'gained' : 'spent';
    const count = Math.abs(amount);
    this.addGameMessage(
      `${action} ${count} resource${count !== 1 ? 's' : ''}`,
      gameEvent,
      `${action}Resource${count !== 1 ? 's' : ''}`,
      { count },
    );

    return player.resources;
  }

  /**
   * Override startGame to reset SWU-specific state
   */
  startGame(room: Room): Room {
    // Call parent startGame first
    super.startGame(room);

    // Reset SWU-specific state
    this.bases.clear();
    this.leaders.clear();

    // Reset initiatives for all players
    room.players.forEach((player) => {
      this.initiatives.set(player.id, false);
      player.resources = 0;
    });

    return room;
  }

  /**
   * Helper method to send messages
   */
  private addGameMessage(
    message: string,
    gameEvent: IGameEvent,
    key?: string,
    params?: Record<string, string | number>,
  ): void {
    gameEvent.messages.push({
      text: message,
      date: new Date(),
      player: gameEvent.callingPlayer,
      key: key ? `gameMessages.${key}` : undefined,
      params,
    });
  }
}
