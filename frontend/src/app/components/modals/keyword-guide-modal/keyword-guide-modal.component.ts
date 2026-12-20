import { Component, EventEmitter, HostListener, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { KeywordEntry, KeywordText } from '../../../services/keywords/keyword.service';

/**
 * Guide with the rules of a card's keywords (Comprehensive Rules v9.0).
 * Closes with the X, a click outside the box or Esc.
 */
@Component({
  selector: 'app-keyword-guide-modal',
  standalone: true,
  imports: [NgFor, NgIf, TranslatePipe],
  templateUrl: './keyword-guide-modal.component.html',
})
export class KeywordGuideModalComponent {
  @Input() cardName = '';
  @Input() keywords: KeywordEntry[] = [];
  @Output() closed = new EventEmitter<void>();

  /** Official PDF the guide was taken from. */
  readonly rulesUrl = 'https://cdn.svc.asmodee.net/production-payload-swu/media/SWH_Comp_Rules_v9_0.pdf';

  constructor(private translate: TranslateService) {}

  /** Text in the site language (Portuguese translation or the original English). */
  text(entry: KeywordEntry): KeywordText {
    const lang = this.translate.getCurrentLang() || 'pt-br';
    return lang === 'en' ? entry.en : entry['pt-br'] || entry.en;
  }

  @HostListener('document:keydown.escape')
  close(): void {
    this.closed.emit();
  }
}
