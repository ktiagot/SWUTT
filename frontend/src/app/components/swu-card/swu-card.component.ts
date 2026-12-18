import { Component, EventEmitter, Input, Output } from '@angular/core';
import { ISWUCard, SWUAspect, SWUCardType } from '../../interfaces/swu-card.interface';
import { DecimalPipe, NgClass, NgFor, NgIf, NgStyle } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';

@Component({
  selector: 'app-swu-card',
  standalone: true,
  imports: [NgIf, NgFor, NgClass, DecimalPipe, NgStyle, TranslatePipe],
  templateUrl: './swu-card.component.html',
  styleUrl: './swu-card.component.css',
})
export class SwuCardComponent {
  @Input() card!: ISWUCard | null;
  @Input() showPopup: boolean = true;
  @Input() maximumRightMargin: number = 0;
  @Input() hoverMinDistance: number = 50;

  @Output() deleteClicked = new EventEmitter<void>();

  popupStyle: any = {};
  loadingCard: boolean = true;

  imageUrl(): string {
    if (!this.card) {
      return '';
    }
    return this.card.image_uris?.normal || this.card.image_uris?.large || this.card.image_uris?.small || '';
  }

  onMouseEnter(event: MouseEvent): void {
    const mouseX = event.clientX;
    const mouseY = event.clientY;
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;

    const popupWidth = 427;
    const popupHeight = 600;
    const xOffset = this.hoverMinDistance;

    let left = mouseX + xOffset;
    if (left + popupWidth > viewportWidth) {
      left = mouseX - popupWidth - xOffset;
    }

    if (this.maximumRightMargin > 0 && left + popupWidth > viewportWidth - this.maximumRightMargin) {
      left = viewportWidth - popupWidth - this.maximumRightMargin;
    }

    let top = mouseY - popupHeight / 2;
    if (top + popupHeight >= viewportHeight) {
      top = viewportHeight - popupHeight;
    }
    if (top < 0) {
      top = 10;
    }

    this.popupStyle = {
      left: `${left}px`,
      top: `${top}px`,
    };
  }

  onImageLoad(): void {
    this.loadingCard = false;
  }

  onDeleteClicked(): void {
    this.deleteClicked.emit();
  }

  get hasDeleteHandler(): boolean {
    return this.deleteClicked.observed;
  }

  getAspectColor(aspect: SWUAspect): string {
    const aspectColors: Record<SWUAspect, string> = {
      [SWUAspect.Vigilance]: '#2F7FE0',
      [SWUAspect.Command]: '#2EAA5C',
      [SWUAspect.Aggression]: '#D9364F',
      [SWUAspect.Cunning]: '#E0B23A',
      [SWUAspect.Heroism]: '#E8E4D8',
      [SWUAspect.Villainy]: '#2A2B31',
    };
    return aspectColors[aspect] || '#8A94A3';
  }

  getCardTypeIcon(type: SWUCardType): string {
    const typeIcons: Record<SWUCardType, string> = {
      [SWUCardType.Unit]: '⚔️',
      [SWUCardType.Event]: '⚡',
      [SWUCardType.Upgrade]: '⬆️',
      [SWUCardType.Leader]: '👑',
      [SWUCardType.Base]: '🏰',
    };
    return typeIcons[type] || '';
  }
}
