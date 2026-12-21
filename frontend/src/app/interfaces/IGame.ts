import { IPlayer, PlayerProperties } from './IPlayer';

export interface IGameEvent {
  callingPlayer?: IPlayer;
  event: GameEvent | LocalGameEvent;
  payload?: any;
  response?: any;
}

//needs to be synced with back end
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
  SetLeader = 19,
  SetBase = 20,
  ModifyResources = 21,
  ClaimCounter = 22,
  /** Setup: draw the player who decides who starts with the initiative. */
  DrawFirstChooser = 23,
  /** Setup: the drawn player gives the initiative. payload: { playerId } */
  ChooseFirstPlayer = 24,
}

/** Counters a player can take; only one player holds each. */
export type TableCounter = 'initiative' | 'plan' | 'blast';

/** Counters per format (Twin Suns adds plan and blast). Mirrors the backend. */
export const FORMAT_COUNTERS: Record<string, TableCounter[]> = {
  premier: ['initiative'],
  eternal: ['initiative'],
  twinsuns: ['initiative', 'plan', 'blast'],
};

/** ClaimCounter response: who holds each counter and, for blast, the players damaged. */
export interface IClaimCounterResponse {
  counters: Partial<Record<TableCounter, string>>;
  players?: IPlayer[];
  damaged?: string[];
}

//fine to change on front end only
export enum LocalGameEvent {
  FlipCoins,
  RejoinGame,
  ShareCard,
}

// Preserve order of enums!
export enum GameType {
  Game,
  StarWarsUnlimited,
}

export interface IModifyPlayerProperty {
  property: PlayerProperties;
  amountToModify?: number;
  value?: any;
}

export interface IGameError {
  type: GameErrorType;
  severity: GameErrorSeverity;
  message: string;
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

export interface IAlert {
  type: 'success' | 'error' | 'info' | 'warning';
  message: string;
  id: number;
  params?: Record<string, string>;
}

export interface ILog {
  message: string;
  data?: any;
  source: string;
  application: string;
  severity: string;
}

export interface ICoinFlipResults {
  results: string[];
}
