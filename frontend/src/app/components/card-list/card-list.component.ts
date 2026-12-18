import { NgFor, NgIf } from '@angular/common';
import { Component, ElementRef, EventEmitter, HostListener, Output, ViewChild, OnInit, OnDestroy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { BehaviorSubject, catchError, debounceTime, EMPTY, filter, Subscription, switchMap, tap } from 'rxjs';
import { GameEvent, LocalGameEvent } from '../../interfaces/IGame';
import { UserInputAction } from '../../interfaces/inputs';
import { GameService } from '../../services/game/game.service';
import { InputService } from '../../services/input/input.service';
import { LoggerService } from '../../services/logger/logger.service';
import { CardSearchService } from '../../services/search/card-search.service';
import { WebRTCService } from '../../services/webRTC/web-rtc.service';
import { LoadingSpinnerComponent } from '../loading-spinner/loading-spinner.component';
import { TranslatePipe } from '@ngx-translate/core';

@Component({
  selector: 'app-card-list',
  standalone: true,
  imports: [NgFor, NgIf, FormsModule, LoadingSpinnerComponent, TranslatePipe],
  templateUrl: './card-list.component.html',
  styleUrl: './card-list.component.css',
})
export class CardListComponent implements OnInit, OnDestroy {
  @ViewChild('cardInput', { static: false }) cardInput!: ElementRef<HTMLInputElement>;
  @Output() cardSelected = new EventEmitter<any>();

  private subscriptions: Subscription = new Subscription();
  searchString: string = '';
  searchSubject: BehaviorSubject<string | null> = new BehaviorSubject<string | null>(null);
  searchResults: any[] = [];
  hasSearched: boolean = false;
  searching: boolean = false;

  constructor(
    private cardSearchService: CardSearchService,
    private inputService: InputService,
    private webRtc: WebRTCService,
    public gameService: GameService,
    private logger: LoggerService,
  ) {}

  @HostListener('document:keydown.escape', ['$event'])
  onEscape(_event: KeyboardEvent) {
    const modal = document.getElementById('searchModal') as HTMLDialogElement;
    if (modal && modal.open) {
      if (this.cardInput?.nativeElement) {
        this.cardInput.nativeElement.blur();
      }
    }
  }

  ngOnInit(): void {
    this.subscriptions.add(
      this.inputService.subscribe(({ action, payload }: { action: UserInputAction; payload?: any }) => {
        if (action === UserInputAction.JumpToSearch) {
          this.openSearchModal(payload);
        }
        if (action === UserInputAction.StartTyping) {
          this.openSearchModal(payload);
        }
      }),
    );

    this.subscriptions.add(
      this.webRtc.localGameEvent.subscribe((localGameEvent: any) => {
        if (localGameEvent.event === LocalGameEvent.ShareCard) {
          if (localGameEvent.payload?.card && localGameEvent.payload?.sharePublic) {
            this.shareCardToRoom(localGameEvent.payload.card);
          }
        }
      }),
    );

    this.subscribeToSearch();
  }

  subscribeToSearch() {
    this.subscriptions.add(
      this.searchSubject
        .pipe(
          filter((s: string | null) => !!s && s.length >= 2),
          debounceTime(400),
          switchMap(() => {
            this.searching = true;
            return this.cardSearchService.searchCards(this.searchString, true, this.gameService.room.game!, {}).pipe(
              catchError((error: any) => {
                this.logger.error('Error fetching cards: ', error);
                this.searchResults = [];
                this.hasSearched = true;
                this.searching = false;
                return EMPTY;
              }),
            );
          }),
          tap((response: any) => {
            this.searchResults = response.data || [];
            this.hasSearched = true;
            this.searching = false;
          }),
        )
        .subscribe(),
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }

  searchStringChanged(value: string): void {
    if (value.length < 2) return;
    this.searchSubject.next(value);
  }

  sendSearch = () => {
    if (this.searchString.length >= 2) {
      this.searchSubject.next(this.searchString);
    }
  };

  selectCard(card: any) {
    this.cardSelected.emit(card);
    this.closeModal();
  }

  shareCard(card: any) {
    this.shareCardToRoom(card);
    this.cardSelected.emit(card);
    this.closeModal();
  }

  openSearchModal = (initialText: string = '') => {
    this.searchString = initialText || '';
    this.searchResults = [];
    this.hasSearched = false;

    const modal = document.getElementById('searchModal') as HTMLDialogElement;
    if (modal) {
      modal.showModal();
    }

    setTimeout(() => {
      if (this.cardInput?.nativeElement) {
        this.cardInput.nativeElement.focus();
        if (initialText) {
          this.searchStringChanged(initialText);
        }
      }
    }, 50);
  };

  private closeModal() {
    const modal = document.getElementById('searchModal') as HTMLDialogElement;
    if (modal) {
      modal.close();
    }
  }

  private shareCardToRoom(card: any) {
    this.webRtc.sendGameEvent({ event: GameEvent.ShareCard, payload: card });
  }
}
