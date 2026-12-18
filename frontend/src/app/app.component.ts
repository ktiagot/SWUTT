import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { AlertsComponent } from './components/alerts/alerts.component';
import { NewsComponent } from './components/news/news.component';
import { LanguageToggleComponent } from './components/language-toggle/language-toggle.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet, AlertsComponent, NewsComponent, LanguageToggleComponent],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css'
})
export class AppComponent {
  title = 'Cantina SWU';

  ngOnInit(): void {
  }
}
