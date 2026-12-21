import { Component, EventEmitter, HostListener, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';
import { GameEvent } from '../../../interfaces/IGame';
import { IPlayer } from '../../../interfaces/IPlayer';
import { GameService } from '../../../services/game/game.service';
import { WebRTCService } from '../../../services/webRTC/web-rtc.service';

/**
 * Start of the game (rule 5.2; multiplayer 11.2.1; Twin Suns 12.4): a random
 * player is drawn and decides who begins with the initiative, then the setup
 * steps are listed. The draw and the choice are shared with every player.
 */
@Component({
  selector: 'app-setup-modal',
  standalone: true,
  imports: [NgFor, NgIf, TranslatePipe],
  templateUrl: './setup-modal.component.html',
})
export class SetupModalComponent {
  @Input() localPlayerId = '';
  @Output() closed = new EventEmitter<void>();

  constructor(
    public gameService: GameService,
    private webRtc: WebRTCService,
  ) {}

  get players(): IPlayer[] {
    return this.gameService.room?.players ?? [];
  }

  get chooser(): IPlayer | undefined {
    const id = this.gameService.room?.game?.firstChooser;
    return id ? this.players.find((p) => p.id === id) : undefined;
  }

  get firstPlayer(): IPlayer | undefined {
    const id = this.gameService.room?.game?.counters?.initiative;
    return id ? this.players.find((p) => p.id === id) : undefined;
  }

  get iChoose(): boolean {
    return !!this.chooser && this.chooser.id === this.localPlayerId;
  }

  get multiplayer(): boolean {
    return this.players.length > 2 || this.gameService.room?.format === 'twinsuns';
  }

  get twinSuns(): boolean {
    return this.gameService.room?.format === 'twinsuns';
  }

  draw(): void {
    this.webRtc.sendGameEvent({ event: GameEvent.DrawFirstChooser });
  }

  choose(player: IPlayer): void {
    this.webRtc.sendGameEvent({ event: GameEvent.ChooseFirstPlayer, payload: { playerId: player.id } });
  }

  @HostListener('document:keydown.escape')
  close(): void {
    this.closed.emit();
  }
}
