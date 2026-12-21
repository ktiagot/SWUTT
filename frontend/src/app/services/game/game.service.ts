import { Injectable } from '@angular/core';
import { IRoom, PasswordCheckResponse } from '../../interfaces/IRoom';
import { IPlayer } from '../../interfaces/IPlayer';
import { FORMAT_COUNTERS, GameType, TableCounter } from '../../interfaces/IGame';
import { Game } from '../../classes/game/game';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../environments/environment';

import { Observable } from 'rxjs';

@Injectable({
  providedIn: 'root',
})
export class GameService {
  public room!: IRoom;

  /** Players whose base just took automatic damage (blast counter); their header glows briefly. */
  readonly autoDamaged = new Set<string>();
  static readonly AUTO_DAMAGE_GLOW_MS = 1800;

  constructor(private http: HttpClient) {}

  /** Counters used by the room's format (Twin Suns: initiative, plan, blast). */
  get counters(): TableCounter[] {
    return FORMAT_COUNTERS[this.room?.format || 'premier'] ?? FORMAT_COUNTERS['premier'];
  }

  /** Last "Start game" D20 roll, shown to every player for a few seconds (null = hidden). */
  diceRoll: {
    rolls: { playerId: string; value: number }[];
    winnerId: string;
    at: number;
    /** Room the roll belongs to. */
    roomId?: string;
  } | null = null;

  /** Server clock minus this browser's clock (ms), so the match timer is the same for everyone. */
  serverClockOffset = 0;

  setServerClock(serverNow: string | undefined): void {
    const server = serverNow ? Date.parse(serverNow) : NaN;
    if (!Number.isNaN(server)) {
      this.serverClockOffset = server - Date.now();
    }
  }

  /** Now on the server clock (ms). */
  serverNow(): number {
    return Date.now() + this.serverClockOffset;
  }

  /** Mark players as automatically damaged for a short glow. */
  flashAutoDamage(playerIds: string[] | undefined): void {
    for (const id of playerIds ?? []) {
      this.autoDamaged.add(id);
      setTimeout(() => this.autoDamaged.delete(id), GameService.AUTO_DAMAGE_GLOW_MS);
    }
  }

  public setRoom(room: IRoom) {
    if (room.game?.gameType) {
      const newGame = GameService.createGame(room.game?.gameType);
      room.game = Object.assign(newGame, room.game);
    }

    // This service outlives the room: a new room must not replay the last one's dice or glows
    if (this.room?.id !== room.id) {
      this.diceRoll = null;
      this.autoDamaged.clear();
    }
    this.room = room;
  }

  public getPlayerById = (playerId: string): IPlayer | undefined => {
    if (this.room && this.room.players) {
      return this.room.players.find((p) => p.id == playerId);
    }

    return undefined;
  };

  public removePlayer(playerId: string) {
    this.room.players = this.room.players.filter((p) => p.id != playerId);
    this.sortPlayers();
  }

  sortPlayers(): void {
    if (this.room && this.room.players) {
      this.room.players.sort((a, b) => a.turnOrder - b.turnOrder);
    }
  }

  public getPlayerTakingTurnIndex = (): number => {
    return this.room?.players?.findIndex((p) => p.isTakingTurn) ?? 0;
  };

  public isStarWarsUnlimitedGame = (): boolean => {
    return this.room.game?.gameType == GameType.StarWarsUnlimited;
  };

  public isCommanderGame = (): boolean => {
    // Commander is not a supported game type in this SWU version
    return false;
  };

  public isDomainGame = (): boolean => {
    // Domain is not a supported game type in this SWU version
    return false;
  };

  static createGame(gameType: GameType): Game {
    switch (gameType) {
      case GameType.StarWarsUnlimited: {
        const game = new Game();
        game.classifierActive = true;
        game.startingLifeTotal = 0; // SWU: damage starts at 0 and goes up
        return game;
      }
      default:
        return new Game();
    }
  }

  public checkPasswordProtection(roomId: string): Observable<PasswordCheckResponse> {
    return this.http.post<PasswordCheckResponse>(environment.socketUrl + '/password-check', { roomId: roomId });
  }
}
