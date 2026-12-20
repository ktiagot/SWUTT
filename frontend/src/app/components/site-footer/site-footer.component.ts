import { Component } from '@angular/core';
import { NgIf } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../environments/environment';

/** Page footer: contact e-mail and the unofficial fan project notice. */
@Component({
  selector: 'app-site-footer',
  standalone: true,
  imports: [NgIf, TranslatePipe],
  template: `
    <footer class="w-full border-t border-base-300/60 mt-10 px-6 py-5 text-xs text-base-content/55">
      <div class="max-w-5xl mx-auto flex flex-col gap-2 text-center">
        <p *ngIf="contactEmail">
          {{ 'footer.contact' | translate }}
          <a class="link link-hover text-primary" [href]="'mailto:' + contactEmail">{{ contactEmail }}</a>
        </p>
        <p class="leading-relaxed">{{ 'footer.fanProject' | translate }}</p>
      </div>
    </footer>
  `,
})
export class SiteFooterComponent {
  /** Configured contact e-mail (runtime config); empty hides the line. */
  readonly contactEmail = environment.contactEmail;
}
