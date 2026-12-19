import { GameType } from './IGame';

export interface ICreateRoomParams {
  roomId?: string;
  roomName: string;
  private?: boolean;
  password?: string;
  gameType: GameType;
  /** SWU format chosen at creation: premier, eternal or twinsuns. */
  format?: string;
  maxPlayers?: number;
  scheduledRoom?: boolean;
  initialScheduleTTLInSeconds?: number;
  reactionsEnabled?: boolean;
  allowPlayerKicking?: boolean;
  allowSpectators?: boolean;
  public?: boolean;
  creatorJwtToken?: string;
}
