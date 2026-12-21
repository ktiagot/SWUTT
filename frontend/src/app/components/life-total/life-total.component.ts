import { NgClass, NgFor, NgIf, NgStyle } from '@angular/common';
import { Component, Input, AfterViewInit, OnDestroy, ElementRef, HostListener } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { Subject, Subscription, debounceTime, distinctUntilChanged, switchMap, tap } from 'rxjs';
import { InputService } from '../../services/input/input.service';
import { UserInputAction } from '../../interfaces/inputs';
import { WebRTCService } from '../../services/webRTC/web-rtc.service';
import { TooltipDirective } from '../../directives/tooltip.directive';
import { GameService } from '../../services/game/game.service';
import { CardSearchService } from '../../services/search/card-search.service';
import { IPlayer } from '../../interfaces/IPlayer';
import { GameEvent, TableCounter } from '../../interfaces/IGame';
import { ITableCard, TableCardKind } from '../../interfaces/ITableCard';

interface PickerState {
  query: string;
  results: ITableCard[];
  searching: boolean;
  search$: Subject<string>;
}

/**
 * Player header over the video (SpellTable-like): base damage with -/+, the
 * player's name and their leader / base. Hovering the leader or base shows the
 * card; the player edits them in a panel opened by clicking their name.
 */
@Component({
  selector: 'app-life-total',
  standalone: true,
  imports: [NgClass, NgFor, NgIf, NgStyle, TooltipDirective, FormsModule, TranslatePipe],
  templateUrl: './life-total.component.html',
  styleUrl: './life-total.component.css',
})
export class LifeTotalComponent implements AfterViewInit, OnDestroy {
  @Input() player!: IPlayer;
  @Input() modifyCallback!: (amount: number) => void;
  @Input() editable!: boolean;
  @Input() id!: string;

  private static readonly ALL_KINDS: TableCardKind[] = ['leader', 'leader2', 'base'];
  /** Fixed arrays: *ngFor would rebuild the search inputs if a new array came on every check. */
  private static readonly ONE_LEADER: TableCardKind[] = ['leader', 'base'];
  panelOpen = false;
  pickers: Record<TableCardKind, PickerState> = {
    leader: { query: '', results: [], searching: false, search$: new Subject<string>() },
    leader2: { query: '', results: [], searching: false, search$: new Subject<string>() },
    base: { query: '', results: [], searching: false, search$: new Subject<string>() },
  };

  /** Table cards of the room's format: Twin Suns players have two leaders. */
  get kinds(): TableCardKind[] {
    return this.gameService.room?.format === 'twinsuns' ? LifeTotalComponent.ALL_KINDS : LifeTotalComponent.ONE_LEADER;
  }

  /** Card shown on hover (fixed position next to the label). */
  preview: ITableCard | null = null;
  previewStyle: Record<string, string> = {};

  private subscriptions = new Subscription();

  constructor(
    private inputService: InputService,
    private webRtc: WebRTCService,
    public gameService: GameService,
    private cardSearch: CardSearchService,
    private host: ElementRef<HTMLElement>,
  ) {
    for (const kind of LifeTotalComponent.ALL_KINDS) {
      const picker = this.pickers[kind];
      this.subscriptions.add(
        picker.search$
          .pipe(
            debounceTime(300),
            distinctUntilChanged(),
            tap(() => (picker.searching = true)),
            switchMap((q) => this.cardSearch.searchTableCards(q, kind === 'base' ? 'Base' : 'Leader')),
          )
          .subscribe((results) => {
            picker.results = results.slice(0, 8);
            picker.searching = false;
          }),
      );
    }
  }

  ngAfterViewInit() {
    if (this.editable) {
      this.subscriptions.add(
        this.inputService.subscribe(({ action }: { action: UserInputAction; payload?: any }) => {
          if (action == UserInputAction.ModifyHealth1) {
            this.modifyCallback(1);
          } else if (action == UserInputAction.ModifyHealthMinus1 && this.player.lifeTotal > 0) {
            this.modifyCallback(-1);
          }
        }),
      );
    }
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }

  // ---- table cards -------------------------------------------------------

  get leader(): ITableCard | undefined {
    return this.gameService.room?.game?.leaders?.[this.player?.id];
  }

  /** Twin Suns second leader (only read in that format). */
  get leader2(): ITableCard | undefined {
    return this.kinds.includes('leader2') ? this.gameService.room?.game?.leaders2?.[this.player?.id] : undefined;
  }

  get base(): ITableCard | undefined {
    return this.gameService.room?.game?.bases?.[this.player?.id];
  }

  card(kind: TableCardKind): ITableCard | undefined {
    return kind === 'leader' ? this.leader : kind === 'leader2' ? this.leader2 : this.base;
  }

  /** Cards set by the player, in header order (leader, second leader, base). */
  get tableCards(): ITableCard[] {
    return this.kinds.map((k) => this.card(k)).filter((c): c is ITableCard => !!c);
  }

  /** "Name, Subtitle" for leaders, "Name" for bases. */
  label(card: ITableCard | undefined): string {
    if (!card) return '';
    return card.subtitle ? `${card.name}, ${card.subtitle}` : card.name;
  }

  get baseHp(): number {
    return Number(this.base?.hp) || 0;
  }

  /** Base damage reached the base's HP. */
  get defeated(): boolean {
    return this.baseHp > 0 && this.player.lifeTotal >= this.baseHp;
  }

  // ---- table counters (initiative; Twin Suns also plan and blast) ---------

  static readonly COUNTER_IMAGES: Record<TableCounter, string> = {
    initiative: '/initiative-counter.png',
    plan: '/plan-counter.png',
    blast: '/blast-counter.png',
  };

  counterImage(counter: TableCounter): string {
    return LifeTotalComponent.COUNTER_IMAGES[counter];
  }

  /** Counters of the room's format. */
  private get formatCounters(): TableCounter[] {
    return this.gameService.counters ?? [];
  }

  private holds(counter: TableCounter): boolean {
    return this.gameService.room?.game?.counters?.[counter] === this.player?.id;
  }

  /** Counters this player holds (shown next to the name for everyone). */
  get heldCounters(): TableCounter[] {
    return this.formatCounters.filter((c) => this.holds(c));
  }

  /** Counters this player can still take (own header only). */
  get claimableCounters(): TableCounter[] {
    return this.formatCounters.filter((c) => !this.holds(c));
  }

  /** Only the initiative exists in this format: the button gets the full "Pegar Iniciativa" label. */
  get singleCounter(): boolean {
    return this.formatCounters.length === 1;
  }

  claim(counter: TableCounter): void {
    this.webRtc.sendGameEvent({ event: GameEvent.ClaimCounter, payload: { counter } });
  }

  /** This player won the "Start game" D20 and is choosing who starts (green pulse). */
  get choosingFirstPlayer(): boolean {
    const id = this.gameService.room?.game?.firstChooser;
    return !!id && id === this.player?.id;
  }

  /** The base just took automatic damage (another player took the blast counter). */
  get autoDamaged(): boolean {
    return this.gameService.autoDamaged?.has(this.player?.id) ?? false;
  }

  togglePanel(): void {
    if (this.editable) {
      this.panelOpen = !this.panelOpen;
    }
  }

  onQuery(kind: TableCardKind, value: string): void {
    const picker = this.pickers[kind];
    picker.query = value;
    if (value.trim().length < 2) {
      picker.results = [];
    }
    picker.search$.next(value);
  }

  select(kind: TableCardKind, card: ITableCard): void {
    this.send(kind, card);
    const picker = this.pickers[kind];
    picker.query = '';
    picker.results = [];
  }

  clear(kind: TableCardKind): void {
    this.send(kind, null);
  }

  private send(kind: TableCardKind, card: ITableCard | null): void {
    this.webRtc.sendGameEvent({
      event: kind === 'base' ? GameEvent.SetBase : GameEvent.SetLeader,
      payload: kind === 'leader2' ? { card, slot: 1 } : { card },
    });
  }

  // ---- damage ------------------------------------------------------------

  /** -/+ buttons; Shift changes 5 at a time. Damage does not go below 0. */
  change(amount: number, event?: MouseEvent): void {
    if (!this.editable) return;
    const step = event?.shiftKey ? amount * 5 : amount;
    const next = Math.max(0, this.player.lifeTotal + step);
    if (next !== this.player.lifeTotal) {
      this.modifyCallback(next - this.player.lifeTotal);
    }
  }

  /** Mouse wheel over the number: up adds, down removes. */
  onWheel(event: WheelEvent): void {
    if (!this.editable) return;
    event.preventDefault();
    this.change(event.deltaY < 0 ? 1 : -1);
  }

  // ---- hover preview -----------------------------------------------------

  showPreview(card: ITableCard | undefined, event: MouseEvent): void {
    if (!card?.frontImageUrl) return;
    const rect = (event.target as HTMLElement).getBoundingClientRect();
    // Landscape front (leader/base, up to 420px) + portrait back (up to 300px)
    const width = card.backImageUrl ? 730 : 430;
    const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
    this.previewStyle = { left: `${left}px`, top: `${rect.bottom + 8}px` };
    this.preview = card;
  }

  hidePreview(): void {
    this.preview = null;
  }

  /** Clicking outside the header closes the panel. */
  @HostListener('document:mousedown', ['$event'])
  onDocumentMouseDown(event: MouseEvent): void {
    if (this.panelOpen && !this.host.nativeElement.contains(event.target as Node)) {
      this.panelOpen = false;
    }
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.panelOpen = false;
  }
}
