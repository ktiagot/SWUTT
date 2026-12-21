import { IPlayingCard } from '../../interfaces/IPlayingCard';
import { GameType, TableCounter } from '../../interfaces/IGame';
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
  /** Twin Suns: each player's second leader. */
  leaders2?: Record<string, ITableCard>;
  bases?: Record<string, ITableCard>;
  /** SWU: holder (player id) of each table counter. */
  counters?: Partial<Record<TableCounter, string>>;
  /** SWU setup: player drawn to decide who starts with the initiative (until they choose). */
  firstChooser?: string;
  /** Premier/Eternal: when the 55-minute match timer started (ISO, server clock). */
  matchStartedAt?: string;
  /** Every format: when the first player was chosen (hides "Start game"). */
  setupDoneAt?: string;
}
