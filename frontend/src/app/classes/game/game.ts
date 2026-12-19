import { IPlayingCard } from '../../interfaces/IPlayingCard';
import { GameType } from '../../interfaces/IGame';
import { ITableCard } from '../../interfaces/ITableCard';

export class Game {
  startingLifeTotal = 20;
  active: boolean = false;
  sharedCards: IPlayingCard[] = [];
  gameType: GameType = GameType.Game;
  searchTag: string = 'game';
  coinImagePathPrefix: string = 'swu';
  name: string = 'game';
  classifierActive: boolean = false;
  transcribeActive: boolean = true;
  startedAt!: Date;
  /** SWU: each player's leader and base (keyed by player id), as sent by the server. */
  leaders?: Record<string, ITableCard>;
  bases?: Record<string, ITableCard>;
}
