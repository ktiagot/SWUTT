import { Component, EventEmitter, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';

/**
 * History of cards read by the camera (newest first), plus cards shared by
 * other players. Local cards have a share button that sends them to everyone's
 * history, so a player with a better camera can help the others.
 */
@Component({
  selector: 'app-card-history-panel',
  standalone: true,
  imports: [NgFor, NgIf, TranslatePipe],
  templateUrl: './card-history-panel.component.html',
  styleUrl: './card-history-panel.component.css',
})
export class CardHistoryPanelComponent {
  @Input() cards: any[] = [];
  @Input() visible: boolean = false;
  @Output() share = new EventEmitter<any>();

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
