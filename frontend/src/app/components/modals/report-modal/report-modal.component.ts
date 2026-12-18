import { HttpClient } from '@angular/common/http';
import { Component } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { AlertsService } from '../../../services/alerts/alerts.service';
import { LoggerService } from '../../../services/logger/logger.service';
import { NgIf } from '@angular/common';

@Component({
  selector: 'app-report-modal',
  standalone: true,
  imports: [FormsModule, NgIf, TranslatePipe],
  templateUrl: './report-modal.component.html',
  styleUrl: './report-modal.component.css',
})
export class ReportModalComponent {
  report = {
    title: '',
    body: '',
    email: null,
  };

  loading: boolean = false;
  acceptedKnownBugs: boolean = false;
  /** Configured contact e-mail (runtime config); empty hides the hint. */
  readonly contactEmail = environment.contactEmail;

  constructor(
    private http: HttpClient,
    private alertService: AlertsService,
    private logger: LoggerService,
  ) {}

  open = () => {
    const dialogCheckbox = document.getElementById('toggleReportModal');
    if (dialogCheckbox) {
      dialogCheckbox.click();
    }
  };

  submitIssue() {
    this.loading = true;
    this.http.post(environment.socketUrl + '/report-issue', this.report).subscribe(
      (_response) => {
        this.alertService.addAlert('success', 'alerts.issueSubmitted');
        //close modal
        const closeModalButton = document.getElementById('closeReportModal');
        if (closeModalButton) {
          closeModalButton.click();
        }

        this.loading = false;
      },
      (error) => {
        this.logger.error('Error submitting issue:', error);
        this.alertService.addAlert('error', 'modals.report.submitFailed', 5);
        this.loading = false;
      },
    );
  }
}
