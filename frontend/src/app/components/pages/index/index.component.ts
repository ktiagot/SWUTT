import { Component, OnInit } from '@angular/core';
import { NgIf } from '@angular/common';
import { Title } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-index',
  standalone: true,
  imports: [NgIf, RouterLink, TranslatePipe],
  templateUrl: './index.component.html',
  styleUrl: './index.component.css',
})
export class IndexComponent implements OnInit {
  readonly featureKeys = [
    'twoPlayers',
    'cardSearch',
    'audioVideo',
    'spectators',
    'passwordProtected',
    'hpTracking',
    'baseDamage',
    'cardScanner',
  ];

  /** Community invite link (runtime config); empty hides the link. */
  readonly discordUrl = environment.discordUrl;

  constructor(private titleService: Title) {}

  ngOnInit() {
    this.titleService.setTitle('Cantina SWU');
  }

  get tcgAffiliateLink(): string {
    return environment.tcgPlayerAffiliateLink;
  }
}
