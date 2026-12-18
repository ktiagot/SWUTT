import { GameType } from '../interfaces/IGame';

export const GAME_TYPES = [
  { value: GameType.StarWarsUnlimited, label: 'Premier (2 jogadores)', defaultMaxPlayers: 2, format: 'premier' },
  { value: GameType.StarWarsUnlimited, label: 'Eternal (2 jogadores)', defaultMaxPlayers: 2, format: 'eternal' },
  { value: GameType.StarWarsUnlimited, label: 'Twin Suns (4 jogadores)', defaultMaxPlayers: 4, format: 'twinsuns' },
];
