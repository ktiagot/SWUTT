import { GameType } from '../../../domain/interfaces/IGame';

export interface IRoom {
  id?: string;
  name: string;
  gameType?: GameType;
  format?: string;
  passwordProtected?: boolean;
  maxPlayers?: number;
  currentPlayers?: number;
  reactionsEnabled?: boolean;
}
