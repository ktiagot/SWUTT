import { Component, OnInit } from '@angular/core';
import { NgClass } from '@angular/common';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

@Component({
  selector: 'app-language-toggle',
  standalone: true,
  imports: [TranslatePipe, NgClass],
  template: `
    <div class="flex gap-1 bg-base-300/60 rounded-lg p-1 border border-secondary/20">
      <button
        (click)="switchLanguage('pt-br')"
        [ngClass]="{ 'btn-primary': currentLang === 'pt-br', 'btn-ghost': currentLang !== 'pt-br' }"
        class="btn btn-xs"
      >
        PT
      </button>
      <button
        (click)="switchLanguage('en')"
        [ngClass]="{ 'btn-primary': currentLang === 'en', 'btn-ghost': currentLang !== 'en' }"
        class="btn btn-xs"
      >
        EN
      </button>
    </div>
  `,
})
export class LanguageToggleComponent implements OnInit {
  currentLang: string = 'pt-br';

  constructor(private translate: TranslateService) {}

  ngOnInit(): void {
    const stored = localStorage.getItem('swu-language');
    this.currentLang = stored || 'pt-br';
    this.translate.use(this.currentLang);
  }

  switchLanguage(lang: string): void {
    this.currentLang = lang;
    this.translate.use(lang);
    localStorage.setItem('swu-language', lang);
  }
}
