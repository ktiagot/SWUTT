import { DecimalPipe } from '@angular/common';
import { Component } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import {
  CardIdentifierService,
  ClassificationResponse,
} from '../../../services/card-identifier/card-identifier.service';

/**
 * Developer page (/classify) to exercise the Star Wars Unlimited card identifier:
 * upload a photo, click a card, and inspect how it was recognized.
 */
@Component({
  selector: 'app-ai-test',
  standalone: true,
  imports: [DecimalPipe, TranslatePipe],
  templateUrl: './ai-test.component.html',
  styleUrl: './ai-test.component.css',
})
export class AiTestComponent {
  photoFile: File | null = null;
  photoPreview: string | ArrayBuffer | null | undefined = null;
  imageElement: HTMLImageElement | null = null;

  loading = false;
  failed = false;
  result: ClassificationResponse | null = null;

  constructor(private cardIdentifierService: CardIdentifierService) {}

  get topMatchName(): string {
    const top = this.result?.top_matches?.[0];
    return top?.card_data?.name || this.result?.detected_card_id || '';
  }

  get topMatchSubtitle(): string {
    return this.result?.top_matches?.[0]?.card_data?.subtitle || '';
  }

  onPhotoSelected(event: any) {
    const file = event.target.files[0];
    if (!file) {
      return;
    }

    this.photoFile = file;
    this.result = null;
    this.failed = false;

    const reader = new FileReader();
    reader.onload = (e) => {
      this.photoPreview = e.target?.result;
    };
    reader.readAsDataURL(file);
  }

  onImageClick(event: MouseEvent) {
    if (!this.photoFile || !this.imageElement || this.loading) {
      return;
    }

    const rect = this.imageElement.getBoundingClientRect();
    const normalizedX = (event.clientX - rect.left) / rect.width;
    const normalizedY = (event.clientY - rect.top) / rect.height;

    this.loading = true;
    this.failed = false;
    this.result = null;

    this.cardIdentifierService.classifyCard(this.photoFile, normalizedX, normalizedY).subscribe({
      next: (response) => {
        this.loading = false;
        if (response?.detected_card_id) {
          this.result = response;
        } else {
          this.failed = true;
        }
      },
      error: () => {
        this.loading = false;
        this.failed = true;
      },
    });
  }

  onImageLoad(event: Event) {
    this.imageElement = event.target as HTMLImageElement;
  }
}
