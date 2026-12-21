import { Player } from '../users/player';
import { IMessage } from './IMessaging';

export interface IGameEvent {
  callingPlayer: Player;
  event: GameEvent;
  payload?: any;
  response?: any;
  messages?: IMessage[];
  isPrivate?: boolean;
}

export interface IModifyPlayerProperty {
  property: PlayerProperties;
  amountToModify: number;
  value?: any;
}

export enum PlayerProperties {
  lifeTotal = 0,
  sharingImages = 6,
  initiative = 8,
  isAdmin = 10,
  resources = 11,
}

export enum GameEvent {
  RandomizePlayerOrder = 0,
  ModifyPlayerProperty = 1,
  StartGame = 2,
  ResetGame = 3,
  EndCurrentTurn = 4,
  ShareCard = 5,
  FlipCoins = 9,
  SetPlayerTurnOrders = 11,
  RollDice = 15,
  KickPlayer = 16,
  ToggleInitiative = 18,
  // SWU-specific events
  SetLeader = 19,
  SetBase = 20,
  ModifyResources = 21,
  /** Take a table counter (initiative; Twin Suns also plan and blast). payload: { counter } */
  ClaimCounter = 22,
  /** Setup (5.2.1c): randomly choose the player who decides who starts with the initiative. */
  DrawFirstChooser = 23,
  /** Setup: the drawn player gives the initiative to someone (themselves included). payload: { playerId } */
  ChooseFirstPlayer = 24,
}

/** Counters a player can take; only one player holds each. */
export type TableCounter = 'initiative' | 'plan' | 'blast';

/** Counters per format (Twin Suns adds plan and blast). */
export const FORMAT_COUNTERS: Record<string, TableCounter[]> = {
  premier: ['initiative'],
  eternal: ['initiative'],
  twinsuns: ['initiative', 'plan', 'blast'],
};

// Preserve order of enums!
export enum GameType {
  Game,
  StarWarsUnlimited,
}

export class GameError extends Error {
  type: GameErrorType;
  severity: GameErrorSeverity;

  constructor(type: GameErrorType, message: string, severity: GameErrorSeverity) {
    super(message); // Pass the message to the base Error class
    this.type = type;
    this.severity = severity;
  }
}

export enum GameErrorSeverity {
  Warning,
  Error,
}

export enum GameErrorType {
  GameNotStarted,
  InvalidAction,
  NoRoomName,
  InvalidPassword,
  GenericWarning,
  RoomFull,
  EnteringBannedRoom,
}

export enum UserType {
  Player,
  Spectator,
}

export interface ICoinFlipResults {
  results: string[];
}
