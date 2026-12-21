import { Component, OnDestroy, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';
import { GameService } from '../../services/game/game.service';
import { TooltipDirective } from '../../directives/tooltip.directive';

/** Premier/Eternal match length: 55 minutes. */
export const MATCH_MS = 55 * 60 * 1000;

/** "m:ss" (minutes can go past 59, e.g. 55:00). */
export function formatClock(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  return `${minutes}:${seconds.toString().padStart(2, '0')}`;
}

/**
 * Premier/Eternal match timer, started by the server when the first player is
 * chosen: counts down from 55:00; after that it turns red and shows the extra time.
 */
@Component({
  selector: 'app-match-timer',
  standalone: true,
  imports: [NgIf, TranslatePipe, TooltipDirective],
  template: `
    <div
      *ngIf="startedAt"
      class="match-timer flex items-center gap-1.5 rounded border px-2 py-1 font-mono text-sm tabular-nums"
      [class.border-base-300]="!over"
      [class.text-base-content]="!over"
      [class.border-error]="over"
      [class.text-error]="over"
      [appTooltip]="'components.matchTimer.tooltip' | translate"
      [tooltipDirection]="'top'"
      role="timer"
      [attr.aria-label]="'components.matchTimer.tooltip' | translate"
    >
      <span>{{ remaining }}</span>
      <span *ngIf="over" class="font-semibold">+{{ extra }}</span>
    </div>
  `,
})
export class MatchTimerComponent implements OnInit, OnDestroy {
  /** Re-render once per second. */
  private tick?: ReturnType<typeof setInterval>;
  now = Date.now();

  constructor(private gameService: GameService) {}

  ngOnInit(): void {
    this.update();
    this.tick = setInterval(() => this.update(), 1000);
  }

  ngOnDestroy(): void {
    clearInterval(this.tick);
  }

  private update(): void {
    this.now = this.gameService.serverNow();
  }

  get startedAt(): number | null {
    const iso = this.gameService.room?.game?.matchStartedAt;
    const t = iso ? Date.parse(iso) : NaN;
    return Number.isNaN(t) ? null : t;
  }

  private get elapsed(): number {
    return this.startedAt === null ? 0 : this.now - this.startedAt;
  }

  get over(): boolean {
    return this.elapsed > MATCH_MS;
  }

  get remaining(): string {
    return formatClock(MATCH_MS - this.elapsed);
  }

  get extra(): string {
    return formatClock(this.elapsed - MATCH_MS);
  }
}
