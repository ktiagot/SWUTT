import { Component } from '@angular/core';
import { NgIf } from '@angular/common';
import { NavigationEnd, Router, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { AlertsComponent } from './components/alerts/alerts.component';
import { NewsComponent } from './components/news/news.component';
import { LanguageToggleComponent } from './components/language-toggle/language-toggle.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [NgIf, RouterOutlet, AlertsComponent, NewsComponent, LanguageToggleComponent],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent {
  title = 'Cantina SWU';
  /** The match screen has its own PT/EN in the toolbar (the corner is taken by the video controls). */
  showLanguageToggle = true;

  constructor(router: Router) {
    router.events.pipe(filter((e): e is NavigationEnd => e instanceof NavigationEnd)).subscribe((e) => {
      this.showLanguageToggle = !e.urlAfterRedirects.startsWith('/game');
    });
  }
}
