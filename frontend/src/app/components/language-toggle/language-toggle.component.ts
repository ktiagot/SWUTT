import { Component, OnInit } from '@angular/core';
import { NgClass, NgFor } from '@angular/common';
import { TranslateService } from '@ngx-translate/core';

/** Site languages: translation file name, button label and <html lang>. */
export const SITE_LANGUAGES = [
  { code: 'pt-br', label: 'PT', htmlLang: 'pt-BR' },
  { code: 'en', label: 'EN', htmlLang: 'en' },
  { code: 'es', label: 'ES', htmlLang: 'es' },
];

@Component({
  selector: 'app-language-toggle',
  standalone: true,
  imports: [NgClass, NgFor],
  template: `
    <div class="flex gap-1 bg-base-300/60 rounded-lg p-1 border border-secondary/20">
      <button
        *ngFor="let language of languages"
        type="button"
        (click)="switchLanguage(language.code)"
        [ngClass]="{ 'btn-primary': currentLang === language.code, 'btn-ghost': currentLang !== language.code }"
        [attr.aria-pressed]="currentLang === language.code"
        [attr.lang]="language.htmlLang"
        class="btn btn-xs"
      >
        {{ language.label }}
      </button>
    </div>
  `,
})
export class LanguageToggleComponent implements OnInit {
  readonly languages = SITE_LANGUAGES;
  currentLang: string = 'pt-br';

  constructor(private translate: TranslateService) {}

  ngOnInit(): void {
    const stored = localStorage.getItem('swu-language');
    // An unknown stored value (old or edited) falls back to Portuguese
    this.currentLang = this.languages.some((l) => l.code === stored) ? stored! : 'pt-br';
    this.apply(this.currentLang);
  }

  switchLanguage(lang: string): void {
    this.currentLang = lang;
    this.apply(lang);
    localStorage.setItem('swu-language', lang);
  }

  private apply(lang: string): void {
    this.translate.use(lang);
    // Screen readers and the browser's spell check / translate prompt read <html lang>
    document.documentElement.lang = this.languages.find((l) => l.code === lang)?.htmlLang ?? 'pt-BR';
  }
}
