import { Game } from '../classes/game/game';
import { GameType } from './IGame';
import { IMessage } from './IMessage';
import { IPlayer } from './IPlayer';

export interface IRoom {
  id?: string;
  name: string;
  players: IPlayer[];
  messages: IMessage[];
  gameType?: GameType;
  game?: Game;
  passwordProtected?: boolean;
  maxPlayers?: number;
  /** SWU format: premier, eternal or twinsuns. */
  format?: string;
  currentPlayers?: number;
  reactionsEnabled?: boolean;
  allowPlayerKicking?: boolean;
  iceServerList?: any[];
  history?: IRoomHistoryEvent[];
}

export interface PasswordCheckResponse {
  result: boolean;
}

export interface IKickPlayerResponse {
  kickedPlayer: IPlayer;
  players: IPlayer[];
}

export interface IRoomHistoryEvent {
  createdAt: Date;
  player: {
    id: string;
    name: string;
  };
  property?: string;
  type?: string;
  value?: any;
  currentValue?: any;
}
