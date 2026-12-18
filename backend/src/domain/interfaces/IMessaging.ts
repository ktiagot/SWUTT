import { IUser } from './IPlayer';

export interface IMessage {
  /** English text (fallback for clients without the translation key). */
  text: string;
  date: Date;
  player: IUser;
  /** System messages: translation key (frontend i18n, "gameMessages.*") and its parameters. */
  key?: string;
  params?: Record<string, string | number | string[]>;
}
