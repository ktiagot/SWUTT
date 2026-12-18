import { Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

@Component({
  selector: 'app-privacy-policy-modal',
  standalone: true,
  imports: [TranslatePipe],
  templateUrl: './privacy-policy-modal.component.html',
  styleUrl: './privacy-policy-modal.component.css'
})
export class PrivacyPolicyModalComponent {

  constructor(){
  }

  ngOnDestroy(): void {
  }

  open() {
    const dialogCheckbox = document.getElementById('privacyPolicyToggle');
    if (dialogCheckbox) {
      dialogCheckbox.click();
    }
  }

  close(){
    const closeModalButton = document.getElementById('closePrivacyPolicy');
    if (closeModalButton) {
      closeModalButton.click();
    }
  }
}
