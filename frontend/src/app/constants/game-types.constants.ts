import { GameType } from '../interfaces/IGame';

export const GAME_TYPES = [
  { value: GameType.StarWarsUnlimited, label: 'home.gameTypes.premier', defaultMaxPlayers: 2, format: 'premier' },
  { value: GameType.StarWarsUnlimited, label: 'home.gameTypes.eternal', defaultMaxPlayers: 2, format: 'eternal' },
  { value: GameType.StarWarsUnlimited, label: 'home.gameTypes.twinSuns', defaultMaxPlayers: 4, format: 'twinsuns' },
];
