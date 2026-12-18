import { IPlayer } from './IPlayer';

export interface IMessage {
  /** English text; used when there is no translation key (player chat, old servers). */
  text: string;
  date: Date;
  player: IPlayer;
  /** System messages from the server: translation key and its parameters. */
  key?: string;
  params?: Record<string, string | number | string[]>;
}
