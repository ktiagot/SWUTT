import { Component, EventEmitter, HostListener, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { KeywordEntry, KeywordLang, KeywordText } from '../../../services/keywords/keyword.service';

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

  /** Text in the site language (a translation, or the original English when there is none). */
  text(entry: KeywordEntry): KeywordText {
    const lang = (this.translate.getCurrentLang() || 'pt-br') as KeywordLang;
    return entry[lang] || entry.en;
  }

  @HostListener('document:keydown.escape')
  close(): void {
    this.closed.emit();
  }
}
