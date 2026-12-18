import { Component, ViewChild } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { RouterLink } from '@angular/router';
import { DonationModalComponent } from '../../modals/donation-modal/donation-modal.component';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-index',
  standalone: true,
  imports: [RouterLink, DonationModalComponent, TranslatePipe],
  templateUrl: './index.component.html',
  styleUrl: './index.component.css'
})
export class IndexComponent {
  @ViewChild(DonationModalComponent) donationModal!: DonationModalComponent;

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

  constructor(private titleService: Title) {}

  ngOnInit() {
    this.titleService.setTitle('Cantina SWU');
  }

  openDonationModel = () => {
    this.donationModal.open();
  }

  get tcgAffiliateLink(): string {
    return environment.tcgPlayerAffiliateLink;
  }
}
