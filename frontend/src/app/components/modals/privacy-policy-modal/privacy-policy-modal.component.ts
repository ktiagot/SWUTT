import { NgIf } from '@angular/common';
import { Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';

@Component({
  selector: 'app-privacy-policy-modal',
  standalone: true,
  imports: [NgIf, TranslatePipe],
  templateUrl: './privacy-policy-modal.component.html',
  styleUrl: './privacy-policy-modal.component.css',
})
export class PrivacyPolicyModalComponent {
  /** Configured contact e-mail (runtime config); empty hides the contact section. */
  readonly contactEmail = environment.contactEmail;

  open() {
    const dialogCheckbox = document.getElementById('privacyPolicyToggle');
    if (dialogCheckbox) {
      dialogCheckbox.click();
    }
  }

  close() {
    const closeModalButton = document.getElementById('closePrivacyPolicy');
    if (closeModalButton) {
      closeModalButton.click();
    }
  }
}
