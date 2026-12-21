import { Component, EventEmitter, HostListener, Input, OnDestroy, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { GuideCard, hasGuideInfo, KeywordEntry, KeywordService } from '../../services/keywords/keyword.service';
import { KeywordGuideModalComponent } from '../modals/keyword-guide-modal/keyword-guide-modal.component';
import { TooltipDirective } from '../../directives/tooltip.directive';

/**
 * History of cards read by the camera (newest first), plus cards shared by
 * other players. Local cards have a share button that sends them to everyone's
 * history, so a player with a better camera can help the others.
 */
@Component({
  selector: 'app-card-history-panel',
  standalone: true,
  imports: [NgFor, NgIf, TranslatePipe, KeywordGuideModalComponent, TooltipDirective],
  templateUrl: './card-history-panel.component.html',
  styleUrl: './card-history-panel.component.css',
})
export class CardHistoryPanelComponent implements OnDestroy {
  @Input() cards: any[] = [];
  @Input() visible: boolean = false;
  @Output() share = new EventEmitter<any>();
  /** "Search cards" at the top of the panel (opens the card search modal). */
  @Output() search = new EventEmitter<void>();

  /** Open keyword guide (null = closed). */
  guide: { cardName: string; keywords: KeywordEntry[] } | null = null;
  private guideSub?: Subscription;

  /** Card shown enlarged over the page (null = closed). */
  zoomed: any = null;

  @HostListener('document:keydown.escape')
  closeZoom(): void {
    this.zoomed = null;
  }

  constructor(private keywordService: KeywordService) {}

  /** The card has keywords (cards API) or mentions tokens: show "Additional information". */
  hasKeywords(card: GuideCard | null | undefined): boolean {
    return hasGuideInfo(card);
  }

  openKeywordGuide(card: GuideCard & { name?: string; title?: string }): void {
    this.guideSub?.unsubscribe();
    this.guideSub = this.keywordService.forCard(card).subscribe((keywords) => {
      this.guide = keywords.length ? { cardName: this.getCardName(card), keywords } : null;
    });
  }

  ngOnDestroy(): void {
    this.guideSub?.unsubscribe();
  }

  getImageUrl(card: any): string {
    if (!card) return '';
    if (card.image_uris?.normal) return card.image_uris.normal;
    if (card.frontImageUrl) return card.frontImageUrl;
    if (card.front_image_url) return card.front_image_url;
    if (card.images && card.images.length > 0) {
      const front = card.images.find((i: any) => i.face === 'front');
      return front?.url || card.images[0]?.url || '';
    }
    if (card.card_faces?.[0]?.image_uris?.normal) return card.card_faces[0].image_uris.normal;
    return '';
  }

  getCardName(card: any): string {
    if (!card) return '';
    return card.name || card.title || '';
  }

  /** Cards received from another player cannot be re-shared from here. */
  canShare(card: any): boolean {
    return !!card && !card.sharedBy && !card.shared && !card.sharing;
  }

  isLowConfidence(card: any): boolean {
    return (
      typeof card?.classificationConfidence === 'number' &&
      card.classificationConfidence > 0 &&
      card.classificationConfidence < 0.5
    );
  }

  onShare(card: any): void {
    if (this.canShare(card)) {
      this.share.emit(card);
    }
  }
}
