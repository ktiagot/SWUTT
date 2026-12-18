import { Component, EventEmitter, Output } from '@angular/core';

@Component({
  selector: 'app-speech-to-text',
  standalone: true,
  template: '',
})
export class SpeechToTextComponent {
  @Output() transcription = new EventEmitter<string>();
}
