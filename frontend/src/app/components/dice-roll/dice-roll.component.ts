import { Component, DoCheck, OnDestroy } from '@angular/core';
import { NgClass, NgFor, NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';
import { GameService } from '../../services/game/game.service';

/** Numbers spin this long before showing the real rolls, then the result stays for HOLD_MS. */
const SPIN_MS = 1400;
const HOLD_MS = 3500;

/**
 * "Start game" D20 roll for every player: random numbers spin for a moment,
 * then each player's roll appears and the winner (who chooses who starts) is
 * highlighted. Shown to everyone, then it fades away on its own.
 */
@Component({
  selector: 'app-dice-roll',
  standalone: true,
  imports: [NgClass, NgFor, NgIf, TranslatePipe],
  template: `
    <div
      *ngIf="visible"
      class="dice-roll fixed center-play top-1/3 -translate-x-1/2 -translate-y-1/2 z-[60] rounded border border-base-300 bg-base-200/95 px-5 py-4 shadow-2xl"
      role="status"
      aria-live="polite"
    >
      <p class="label-mono text-center mb-3">D20</p>
      <div class="flex items-end justify-center gap-5">
        <div *ngFor="let roll of rows" class="flex flex-col items-center gap-1 min-w-[4.5rem]">
          <span
            class="font-heading text-5xl font-bold tabular-nums leading-none"
            [ngClass]="spinning ? 'text-base-content/60' : roll.winner ? 'text-success' : 'text-base-content'"
            >{{ roll.shown }}</span
          >
          <span class="text-xs truncate max-w-[7rem]" [class.font-semibold]="!spinning && roll.winner">{{
            roll.name
          }}</span>
        </div>
      </div>
      <p *ngIf="!spinning && winnerName" class="mt-3 text-center text-sm text-success">
        {{ 'components.setup.won' | translate: { name: winnerName } }}
      </p>
    </div>
  `,
})
export class DiceRollComponent implements DoCheck, OnDestroy {
  rows: { name: string; shown: number; winner: boolean }[] = [];
  spinning = false;
  visible = false;
  winnerName = '';

  private shownAt = 0;
  private spin?: ReturnType<typeof setInterval>;
  private hide?: ReturnType<typeof setTimeout>;

  constructor(private gameService: GameService) {}

  /** A new roll arrived (the service holds it): start the animation. */
  ngDoCheck(): void {
    const roll = this.gameService.diceRoll;
    if (!roll || roll.at === this.shownAt) return;
    this.shownAt = roll.at;
    // Only a fresh roll of this room: not one kept from the previous room or already shown
    const room = this.gameService.room;
    const players = room?.players ?? [];
    const fresh = Date.now() - roll.at < SPIN_MS + HOLD_MS;
    const sameRoom = !roll.roomId || roll.roomId === room?.id;
    const knownPlayers = roll.rolls.length > 0 && roll.rolls.every((r) => players.some((p) => p.id === r.playerId));
    if (fresh && sameRoom && knownPlayers) {
      this.start(roll);
    }
  }

  ngOnDestroy(): void {
    clearInterval(this.spin);
    clearTimeout(this.hide);
  }

  private start(roll: NonNullable<GameService['diceRoll']>): void {
    clearInterval(this.spin);
    clearTimeout(this.hide);
    const players = this.gameService.room?.players ?? [];
    const nameOf = (id: string) => players.find((p) => p.id === id)?.name ?? '?';
    this.winnerName = nameOf(roll.winnerId);
    this.rows = roll.rolls.map((r) => ({ name: nameOf(r.playerId), shown: 1, winner: r.playerId === roll.winnerId }));
    this.visible = true;
    this.spinning = true;

    this.spin = setInterval(() => {
      this.rows.forEach((r) => (r.shown = 1 + Math.floor(Math.random() * 20)));
    }, 70);
    setTimeout(() => {
      clearInterval(this.spin);
      this.spinning = false;
      roll.rolls.forEach((r, i) => (this.rows[i].shown = r.value));
      this.hide = setTimeout(() => (this.visible = false), HOLD_MS);
    }, SPIN_MS);
  }
}
