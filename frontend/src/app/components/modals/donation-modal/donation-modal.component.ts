import { Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

@Component({
  selector: 'app-donation-modal',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './donation-modal.component.html',
  styleUrl: './donation-modal.component.css'
})
export class DonationModalComponent {

  constructor() {
  }

  ngOnDestroy(): void {
  }

  open() {
    const dialogCheckbox = document.getElementById('donationToggleModal');
    if (dialogCheckbox) {
      dialogCheckbox.click();
    }
  }

  close() {
    const closeModalButton = document.getElementById('closeDonationModal');
    if (closeModalButton) {
      closeModalButton.click();
    }
  }
}
