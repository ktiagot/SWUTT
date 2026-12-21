/** Leader or base a player keeps on the table all game (shown in their header). */
export type TableCardKind = 'leader' | 'leader2' | 'base';

/** Slim card stored in the room for every player (sent to the server and to the other players). */
export interface ITableCard {
  id: string;
  name: string;
  subtitle?: string;
  type: 'Leader' | 'Base';
  /** Base HP (bases) / leader unit HP. */
  hp?: number;
  set?: string;
  collector_number?: string;
  variant?: string;
  aspects?: string[];
  frontImageUrl: string;
  /** Leader unit side / some bases. */
  backImageUrl?: string;
}
