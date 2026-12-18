import { Component, Input } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { IMessage } from '../../../interfaces/IMessage';

@Component({
  selector: 'app-message',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './message.component.html',
  styleUrl: './message.component.css',
})
export class MessageComponent {
  @Input() message!: IMessage;

  constructor(private translate: TranslateService) {}

  /** Parameters for the translation; coin results ("heads"/"tails") are translated too. */
  get params(): Record<string, string | number> {
    const out: Record<string, string | number> = {};
    for (const [name, value] of Object.entries(this.message.params ?? {})) {
      out[name] = Array.isArray(value)
        ? value.map((v) => this.translate.instant(`gameMessages.coin.${v}`)).join(', ')
        : value;
    }
    return out;
  }
}
