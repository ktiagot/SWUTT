import { Game } from './game';
import {
  GameError,
  GameErrorSeverity,
  GameErrorType,
  GameEvent,
  GameType,
  IGameEvent,
  PlayerProperties,
  FORMAT_COUNTERS,
  TableCounter,
} from '../interfaces/IGame';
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
  leaders2: Map<string, ISWUCard>; // Twin Suns: each player's second leader (keyed by player ID)
  initiatives: Map<string, boolean>; // Who has initiative (keyed by player ID)
  /** Holder (player id) of each table counter: initiative, and in Twin Suns plan and blast. */
  counters: Partial<Record<TableCounter, string>> = {};

  constructor() {
    super();
    this.bases = new Map();
    this.leaders = new Map();
    this.leaders2 = new Map();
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
      leaders2: Object.fromEntries(this.leaders2),
      initiatives: Object.fromEntries(this.initiatives),
    };
  }

  /** Rebuild the maps after the room was loaded from Redis (see RoomManager.parseRoom). */
  hydrate(): void {
    super.hydrate();
    this.bases = toMap<ISWUCard>(this.bases);
    this.leaders = toMap<ISWUCard>(this.leaders);
    this.leaders2 = toMap<ISWUCard>(this.leaders2);
    this.initiatives = toMap<boolean>(this.initiatives);
    if (!this.counters || typeof this.counters !== 'object') {
      this.counters = {};
    }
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
        return this.setLeader(gameEvent, room);
      case GameEvent.SetBase:
        return this.setBase(gameEvent);
      case GameEvent.ModifyResources:
        return this.modifyResources(gameEvent);
      case GameEvent.ToggleInitiative:
        return this.toggleInitiative(gameEvent);
      case GameEvent.ClaimCounter:
        return this.claimCounter(gameEvent, room);
      default:
        // Delegate to base Game class for common events
        return super.event(gameEvent, room);
    }
  }

  /**
   * SWU has no "start the game" step: the table is live as soon as players
   * join, so base damage can be tracked right away (the base Game refuses
   * player changes until StartGame, which the SWU client never sends).
   */
  modifyPlayerPropertySecurityCheck = (_gameEvent: IGameEvent): void => {};

  /** Base damage: a player is defeated when the damage reaches their base's HP (if a base is set). */
  modifyPlayerProperty(gameEvent: IGameEvent, room: Room): Player[] {
    const updated = super.modifyPlayerProperty(gameEvent, room);
    if (gameEvent.payload?.property === PlayerProperties.lifeTotal) {
      const player = gameEvent.callingPlayer;
      player.isDead = this.isDefeated(player);
    }
    return updated;
  }

  /**
   * Set (payload.card) or clear (payload.card = null) a player's leader card.
   * Twin Suns players have two leaders: payload.slot = 1 is the second one.
   */
  setLeader(gameEvent: IGameEvent, room?: Room): ISWUCard | null {
    if (gameEvent.payload?.slot === 1) {
      if (room?.format !== 'twinsuns') {
        throw new GameError(
          GameErrorType.GenericWarning,
          'Only Twin Suns has a second leader',
          GameErrorSeverity.Warning,
        );
      }
      return this.setTableCard(gameEvent, this.leaders2, 'second leader', 'setLeader');
    }
    return this.setTableCard(gameEvent, this.leaders, 'leader', 'setLeader');
  }

  /**
   * Set (payload.card) or clear (payload.card = null) a player's base card
   */
  setBase(gameEvent: IGameEvent): ISWUCard | null {
    return this.setTableCard(gameEvent, this.bases, 'base', 'setBase');
  }

  private setTableCard(
    gameEvent: IGameEvent,
    cards: Map<string, ISWUCard>,
    label: string,
    messageKey: string,
  ): ISWUCard | null {
    const playerId = gameEvent.callingPlayer.id;
    const card: ISWUCard | null = gameEvent.payload?.card ?? null;

    if (card === null) {
      cards.delete(playerId);
      return null;
    }
    if (!card.name) {
      throw new GameError(GameErrorType.GenericWarning, `Invalid ${label} card`, GameErrorSeverity.Warning);
    }

    cards.set(playerId, card);
    this.addGameMessage(`set their ${label} to ${card.name}`, gameEvent, messageKey, { name: card.name });
    return card;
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
   * The calling player takes a counter from whoever had it (one holder each,
   * and one counter per player: the one they held is released).
   * Taking the blast counter (Twin Suns) deals 1 damage to each opponent's base.
   * Taking a counter you already hold does nothing.
   */
  claimCounter(
    gameEvent: IGameEvent,
    room: Room,
  ): { counters: Partial<Record<TableCounter, string>>; players?: Player[]; damaged?: string[] } {
    const counter = gameEvent.payload?.counter as TableCounter;
    const allowed = FORMAT_COUNTERS[room.format] ?? FORMAT_COUNTERS.premier;
    if (!allowed.includes(counter)) {
      throw new GameError(
        GameErrorType.GenericWarning,
        'That counter is not used in this format',
        GameErrorSeverity.Warning,
      );
    }

    const player = gameEvent.callingPlayer;
    if (this.counters[counter] === player.id) {
      return { counters: this.counters };
    }
    // One counter per player: taking a new one releases the one they had (it is left with no holder).
    const counters: Partial<Record<TableCounter, string>> = {};
    for (const [key, holder] of Object.entries(this.counters) as [TableCounter, string][]) {
      if (holder !== player.id) {
        counters[key] = holder;
      }
    }
    counters[counter] = player.id;
    this.counters = counters;
    this.addGameMessage(`took the ${counter} counter`, gameEvent, `took_${counter}`);

    if (counter !== 'blast') {
      return { counters: this.counters };
    }

    const opponents = room.players.filter((p) => p.id !== player.id);
    for (const opponent of opponents) {
      opponent.lifeTotal = (Number(opponent.lifeTotal) || 0) + 1;
      opponent.isDead = this.isDefeated(opponent);
    }
    return { counters: this.counters, players: room.players, damaged: opponents.map((p) => p.id) };
  }

  /** Base damage reached the base's HP (only when the base is set). */
  private isDefeated(player: Player): boolean {
    // Cards come from the frontend search ("hp"); ISWUCard names it hitPoints
    const base = this.bases.get(player.id) as (ISWUCard & { hp?: number }) | undefined;
    const baseHp = Number(base?.hp ?? base?.hitPoints) || 0;
    return baseHp > 0 && player.lifeTotal >= baseHp;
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
    this.leaders2.clear();
    this.counters = {};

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
