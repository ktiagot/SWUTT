import { NgClass, NgFor, NgIf, NgStyle } from '@angular/common';
import { Component, ViewChild, OnInit, OnDestroy } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { TooltipDirective } from '../../../directives/tooltip.directive';
import { GameEvent, IClaimCounterResponse, IGameEvent, LocalGameEvent } from '../../../interfaces/IGame';
import { IPlayer, IUser, UserType } from '../../../interfaces/IPlayer';
import { IKickPlayerResponse, IRoom, PasswordCheckResponse } from '../../../interfaces/IRoom';
import { AlertsService } from '../../../services/alerts/alerts.service';
import { GameService } from '../../../services/game/game.service';
import { InputService } from '../../../services/input/input.service';
import { LoggerService } from '../../../services/logger/logger.service';
import { WebRTCService } from '../../../services/webRTC/web-rtc.service';
import { CardListComponent } from '../../card-list/card-list.component';
import { PasswordModalComponent } from '../../modals/password-modal/password-modal.component';
import { LocalStorageService } from '../../../services/local-storage/local-storage.service';
import { UserStreamComponent } from '../../users/user-stream/user-stream.component';

import { ReportUserModalComponent } from '../../modals/report-user-modal/report-user-modal.component';
import { LanguageToggleComponent } from '../../language-toggle/language-toggle.component';
import { CardHistoryPanelComponent } from '../../card-history-panel/card-history-panel.component';
import { ShortcutsModalComponent } from '../../modals/shortcuts-modal/shortcuts-modal.component';
import { NgIconComponent, provideIcons } from '@ng-icons/core';
import { bootstrapDice5, bootstrapKeyboard } from '@ng-icons/bootstrap-icons';
import { DiceRollComponent } from '../../dice-roll/dice-roll.component';
import { MatchTimerComponent } from '../../match-timer/match-timer.component';

@Component({
  selector: 'app-game',
  standalone: true,
  imports: [
    NgFor,
    UserStreamComponent,
    NgIf,
    NgClass,
    CardListComponent,
    PasswordModalComponent,
    TooltipDirective,

    NgStyle,
    ReportUserModalComponent,
    TranslatePipe,
    LanguageToggleComponent,
    CardHistoryPanelComponent,
    ShortcutsModalComponent,
    DiceRollComponent,
    MatchTimerComponent,
    NgIconComponent,
  ],
  templateUrl: './game.component.html',
  styleUrl: './game.component.css',
  viewProviders: [provideIcons({ bootstrapKeyboard, bootstrapDice5 })],
})
export class GameComponent implements OnInit, OnDestroy {
  @ViewChild(PasswordModalComponent) passwordModal!: PasswordModalComponent;

  @ViewChild(ReportUserModalComponent) reportUserModal!: ReportUserModalComponent;
  @ViewChild(CardListComponent) cardList!: CardListComponent;

  private subscriptions: Subscription = new Subscription();
  localPlayerId: string = '';
  roomId!: string;
  initialLoad: boolean = true;
  cardHistory: any[] = [];
  showCardHistory: boolean = true;
  showShortcuts: boolean = false;
  /** "Start game" is shown until the first player is chosen (every format). */
  get canStartGame(): boolean {
    return !this.initialLoad && !!this.gameService.room?.game && !this.gameService.room.game.setupDoneAt;
  }

  /** The D20 needs at least 2 players in the room. */
  get enoughPlayersToStart(): boolean {
    return (this.gameService.room?.players?.length ?? 0) >= 2;
  }

  /** Someone won the D20 and still has to choose who starts. */
  get chooserId(): string | undefined {
    return this.gameService.room?.game?.firstChooser;
  }

  /** "Start game": every player rolls a D20 (server side). */
  startGameRoll(): void {
    if (!this.chooserId && this.enoughPlayersToStart) {
      this.webRTC.sendGameEvent({ event: GameEvent.DrawFirstChooser });
    }
  }

  /** The D20 winner gives the initiative (the timer starts in Premier/Eternal). */
  chooseFirstPlayer(playerId: string): void {
    this.webRTC.sendGameEvent({ event: GameEvent.ChooseFirstPlayer, payload: { playerId } });
  }

  get localPlayer() {
    return this.gameService.getPlayerById(this.localPlayerId) ?? null;
  }

  constructor(
    private webRTC: WebRTCService,
    private inputService: InputService,
    public gameService: GameService,
    private router: Router,
    private route: ActivatedRoute,
    private alertService: AlertsService,
    private logger: LoggerService,
    public localStorageService: LocalStorageService,
  ) {
    this.gameService.room = {
      name: 'temp',
      players: [],
      messages: [],
    };
  }

  ngOnInit() {
    this.syncHistoryWidth();
    this.roomId = this.route.snapshot.queryParamMap.get('id')!;
    const previousRoomId = this.localStorageService.roomId;
    const hasSetSpectator = this.localStorageService.hasSetSpectator;

    if (!this.localStorageService.playerName || !hasSetSpectator || (previousRoomId && this.roomId != previousRoomId)) {
      if (this.roomId) {
        this.router.navigate(['/join'], {
          queryParams: { id: this.roomId },
          queryParamsHandling: 'merge',
        });
      } else {
        this.router.navigate(['/join']);
      }

      return;
    }

    this.subscribeToUserJoined();
    this.subscribeToGameEvent();
    this.checkPasswordProtection(this.roomId);
  }

  subscribeToGameEvent() {
    this.subscriptions.add(this.webRTC.gameEvent.subscribe((event) => this.handleGameEvent(event)));
  }

  subscribeToUserJoined() {
    this.subscriptions.add(this.webRTC.userJoined.subscribe((user) => this.userJoined(user)));
  }

  checkPasswordProtection = async (roomId: string) => {
    const storedPassword = this.localStorageService.password;

    if (storedPassword) {
      this.loadIntoGame(storedPassword);
      return;
    }

    this.subscriptions.add(
      this.gameService.checkPasswordProtection(roomId).subscribe({
        next: (response: PasswordCheckResponse) => {
          if (response.result === true) {
            this.passwordModal.open();
          } else {
            this.loadIntoGame(null);
          }
        },
        error: (error: any) => {
          this.logger.error('Error joining game: ', error);
          const errorMsg = error?.message || error?.statusText || JSON.stringify(error);
          this.alertService.addAlert('error', 'game.joinError', 8, { error: errorMsg });
        },
      }),
    );
  };

  loadIntoGame(password: string | null) {
    this.localStorageService.setPassword(password + '');

    this.webRTC.joinRoom(this.roomId, password, (me: IUser, roomName: string, room: IRoom) => {
      this.gameService.setRoom(room);
      this.passwordModal.close();
      this.localPlayerId = me.id;

      this.localStorageService.setRoomId(room.id + '');
      this.localStorageService.setPlayerId(me.id);
      this.router.navigate([], {
        queryParams: { id: room.id },
        queryParamsHandling: 'merge', // This merges with any existing query params
        replaceUrl: true, // Replace the current URL in history
      });

      if (me.type == UserType.Player) {
        this.addPlayer(me as IPlayer);
      }

      room.players.forEach((p: IPlayer) => {
        if (p.id != me.id) {
          this.addPlayer(p);
        }
      });

      this.initialLoad = false;
    });
  }

  ngOnDestroy(): void {
    // Outside the match (lobby, home) notices centre on the whole window again
    document.documentElement.style.removeProperty('--history-w');
    this.subscriptions.unsubscribe();
  }

  userJoined = ({ user }: { id: string; user: IUser }) => {
    if (user.type === UserType.Player) {
      this.addPlayer(user as IPlayer);
    }
  };

  handleGameEvent = (event: IGameEvent) => {
    this.logger.log('handling event: ', event);
    switch (event.event) {
      case GameEvent.RandomizePlayerOrder:
        this.updatePlayers(event.response);
        this.gameService.sortPlayers();
        break;
      case GameEvent.ModifyPlayerProperty:
        this.updatePlayers(event.response);
        break;
      case GameEvent.StartGame:
      case GameEvent.ResetGame:
        this.updatePlayers(event.response.players);
        if (this.gameService.room.game) {
          this.gameService.room.game.startedAt = event.response.game.startedAt;
          this.gameService.room.game.active = event.response.game.active;
          // SWU clears leaders/bases on a new game
          this.gameService.room.game.leaders = event.response.game.leaders || {};
          this.gameService.room.game.leaders2 = event.response.game.leaders2 || {};
          this.gameService.room.game.bases = event.response.game.bases || {};
          this.gameService.room.game.counters = event.response.game.counters || {};
          this.gameService.room.game.firstChooser = event.response.game.firstChooser;
          this.gameService.room.game.matchStartedAt = event.response.game.matchStartedAt;
          this.gameService.room.game.setupDoneAt = event.response.game.setupDoneAt;
        }
        break;
      case GameEvent.EndCurrentTurn:
        this.updatePlayers(event.response);
        break;
      case GameEvent.ToggleInitiative:
        this.updatePlayers(event.response);
        break;
      case GameEvent.ClaimCounter: {
        const claimed: IClaimCounterResponse = event.response;
        if (this.gameService.room.game && claimed?.counters) {
          this.gameService.room.game.counters = { ...claimed.counters };
        }
        this.updatePlayers(claimed?.players ?? []);
        this.gameService.flashAutoDamage(claimed?.damaged);
        break;
      }
      case GameEvent.DrawFirstChooser:
        if (this.gameService.room.game) {
          this.gameService.room.game.firstChooser = event.response?.chooserId;
        }
        // Everyone sees the D20 rolls; the winner's header glows green
        this.gameService.diceRoll = {
          rolls: event.response?.rolls || [],
          winnerId: event.response?.chooserId,
          at: Date.now(),
          roomId: this.gameService.room?.id,
        };
        break;
      case GameEvent.ChooseFirstPlayer:
        if (this.gameService.room.game) {
          this.gameService.room.game.firstChooser = undefined;
          this.gameService.room.game.counters = { ...(event.response?.counters || {}) };
          this.gameService.room.game.matchStartedAt = event.response?.matchStartedAt;
          this.gameService.room.game.setupDoneAt = event.response?.setupDoneAt;
        }
        this.gameService.setServerClock(event.response?.serverNow);
        break;
      case GameEvent.SetLeader:
        // Twin Suns: slot 1 is the player's second leader
        this.setTableCard(event.payload?.slot === 1 ? 'leaders2' : 'leaders', event);
        break;
      case GameEvent.SetBase:
        this.setTableCard('bases', event);
        break;
      case GameEvent.SetPlayerTurnOrders:
        this.updatePlayers(event.response);
        this.gameService.sortPlayers();
        break;
      case GameEvent.ShareCard:
        this.receiveSharedCard(event);
        break;
      case GameEvent.KickPlayer: {
        const kickedResponse: IKickPlayerResponse = event.response;

        //remove player
        this.gameService.removePlayer(kickedResponse.kickedPlayer?.id);

        //update players (turn order)
        this.updatePlayers(kickedResponse.players);
        break;
      }
    }
  };

  /** Sends a card from the local history to every player's history. */
  shareFromHistory = (card: any) => {
    if (!card || card.sharing || card.shared) {
      return;
    }
    card.sharing = true;
    this.webRTC.sendGameEvent({ event: GameEvent.ShareCard, payload: GameComponent.sharePayload(card) });
    // If the server rejects it (e.g. shared twice), let the player try again.
    setTimeout(() => {
      card.sharing = false;
    }, 5000);
  };

  /** Only what other players need to show the card (no detection data). */
  static sharePayload(card: any) {
    const payload: any = {
      id: card.id,
      name: card.name,
      subtitle: card.subtitle,
      image_uris: card.image_uris,
      frontImageUrl: card.frontImageUrl,
      backImageUrl: card.backImageUrl,
      scannedSide: card.scannedSide,
      classificationConfidence: card.classificationConfidence,
      // So the receivers also get "Additional information" (keyword and token rules)
      keywords: card.keywords?.length ? card.keywords : undefined,
      text: card.text || undefined,
    };
    Object.keys(payload).forEach((k) => payload[k] === undefined && delete payload[k]);
    return payload;
  }

  private static sameCard(a: any, b: any): boolean {
    return a.id === b.id && (a.scannedSide || 'front') === (b.scannedSide || 'front');
  }

  /**
   * ShareCard from the server: our own share comes back as confirmation;
   * cards from other players are added to the history. Events replayed on
   * (re)join have no callingPlayer and arrive newest first.
   */
  receiveSharedCard(event: IGameEvent) {
    const shared = event.response;
    if (!shared || !shared.id) {
      return;
    }
    const replay = !event.callingPlayer;

    if (shared.sharedById && shared.sharedById === this.localPlayerId) {
      const local = this.cardHistory.find((c) => !c.sharedBy && !c.shared && GameComponent.sameCard(c, shared));
      if (local) {
        local.shared = true;
        local.sharing = false;
      } else if (replay) {
        const { _sharedBy, _sharedById, ...own } = shared;
        this.cardHistory.push({ ...own, shared: true });
      }
      return;
    }

    const item = { ...shared, sharedBy: shared.sharedBy || '?' };
    if (replay) {
      this.cardHistory.push(item);
    } else {
      this.cardHistory.unshift(item);
    }
  }

  addPlayer = (newPlayer: IPlayer) => {
    const foundPlayer = this.getPlayer(newPlayer.id);

    if (!foundPlayer) {
      this.gameService.room.players.push(newPlayer);
    } else {
      //update the socketId
      foundPlayer.socketId = newPlayer.socketId;
    }

    this.gameService.sortPlayers();

    return foundPlayer;
  };

  /** A player's leader or base changed (response = the card, or null when removed). */
  private setTableCard(field: 'leaders' | 'leaders2' | 'bases', event: IGameEvent): void {
    const game = this.gameService.room?.game;
    const playerId = event.callingPlayer?.id;
    if (!game || !playerId) {
      return;
    }
    // New object so components reading it (OnPush-safe) see the change
    const cards = { ...(game[field] || {}) };
    if (event.response) {
      cards[playerId] = event.response;
    } else {
      delete cards[playerId];
    }
    game[field] = cards;
  }

  updatePlayers(newPlayers: IPlayer[]): void {
    if (!newPlayers) {
      return;
    }

    newPlayers.forEach((newPlayer) => {
      const existingPlayer = this.gameService.room.players.find((p) => p.id === newPlayer.id);
      if (existingPlayer) {
        Object.assign(existingPlayer, newPlayer); // This updates only the fields that have changed
      }
    });
  }

  getPlayer = (id: string) => {
    return this.gameService.room.players.find((p) => p.id === id);
  };

  startGame = () => {
    this.webRTC.sendGameEvent({ event: GameEvent.StartGame });
  };

  resetGame = () => {
    this.webRTC.sendGameEvent({ event: GameEvent.ResetGame });
  };

  // This is purely for the chrome autoplay policy, user needs to interact with the page before we can auto play the video streams
  rejoinGame = () => {
    this.webRTC.sendLocalGameEvent({
      event: LocalGameEvent.RejoinGame,
    });

    this.localStorageService.setUserInteractedWithSite(true);
  };

  /** Only one player in the room (shows the "waiting for opponent" panel). */
  get waitingForOpponent(): boolean {
    return !this.initialLoad && this.gameService.room?.players?.length === 1;
  }

  /** Seats still free (Twin Suns can start with 2 of 4). */
  get missingPlayers(): number {
    const room = this.gameService.room;
    if (!room?.players || this.initialLoad) return 0;
    return Math.max(0, (room.maxPlayers || 2) - room.players.length);
  }

  copyUrl() {
    const currentUrl = window.location.href;
    navigator.clipboard
      .writeText(currentUrl)
      .then(() => {
        this.alertService.addAlert('success', 'alerts.urlCopied');
      })
      .catch((err) => {
        this.logger.error('Failed to copy', err);
      });
  }

  goBack() {
    this.router.navigate(['/join']);
  }

  toggleCardHistory = () => {
    this.showCardHistory = !this.showCardHistory;
    this.syncHistoryWidth();
  };

  /** Notices centre on the play area: tell the CSS how wide the open history panel is (w-52 = 13rem). */
  private syncHistoryWidth(): void {
    document.documentElement.style.setProperty('--history-w', this.showCardHistory ? '13rem' : '0px');
  }

  openCardSearch = () => {
    this.cardList.openSearchModal();
  };

  openReportUserModal = (offenderPlayerId: string) => {
    this.reportUserModal.open(offenderPlayerId, this.gameService.room.id + '');
  };

  computeSizeClasses(i: number): string {
    const len = this.gameService.room.players.length;
    switch (len) {
      case 1:
        return 'basis-full h-full';
      case 2:
        return 'basis-1/2 h-full';
      case 3:
        return i < 2 ? 'basis-1/2 h-1/2' : 'basis-full h-1/2';
      case 4:
        return 'basis-1/2 h-1/2';
    }
    return 'basis-1/2 h-1/2';
  }

  /**
   * Returns the CSS flex‐order for the i'th player in the raw array,
   * so they appear in the correct slot in the layout.
   */
  getOrder(i: number): number {
    const n = this.gameService.room.players.length;
    const turnOrder = this.gameService.room.players[i].turnOrder;
    // Clockwise slots for 2–4 players:
    // n=1: [0]
    // n=2: [0,1]
    // n=3: [0,1,2]
    // n=4: [0,1,3,2]
    const map: Record<number, number[]> = {
      1: [0],
      2: [0, 1],
      3: [0, 1, 2],
      4: [0, 1, 3, 2],
    };

    const ordering = map[n] || map[4] || [0];
    return ordering[turnOrder] ?? turnOrder;
  }

  /**
   * Computes flex-basis (%) and height (%) for each player slot.
   * Supports 2–4 player layouts:
   *   2 players: side-by-side (50% width, 100% height each)
   *   3 players: top row 2 (50% width, 50% height), bottom 1 (100% width, 50% height)
   *   4 players: 2×2 grid (50% width, 50% height each)
   */
  computeFlexStyles(i: number): { [key: string]: string } {
    // Alone in the room: lay out 2 slots, the second one is the "waiting for opponent" panel
    const n = this.waitingForOpponent ? 2 : this.gameService.room.players.length;

    let topCount: number, bottomCount: number;
    switch (n) {
      case 1:
        topCount = 1;
        bottomCount = 0;
        break;
      case 2:
        topCount = 2;
        bottomCount = 0;
        break;
      case 3:
        topCount = 2;
        bottomCount = 1;
        break;
      case 4:
        topCount = 2;
        bottomCount = 2;
        break;
      default:
        topCount = 2;
        bottomCount = Math.max(0, n - 2);
        break;
    }

    if (i < topCount) {
      // top row
      const widthPct = 100 / topCount;
      const heightPct = bottomCount > 0 ? 50 : 100;
      return {
        flexBasis: `${widthPct}%`,
        height: `${heightPct}%`,
      };
    } else {
      // bottom row
      const widthPct = 100 / bottomCount;
      return {
        flexBasis: `${widthPct}%`,
        height: `50%`,
      };
    }
  }
}
