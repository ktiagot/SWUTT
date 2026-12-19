import { Injectable } from '@angular/core';
import { Howl } from 'howler';
import { SettingsService } from '../settings/settings.service';

export interface ISound {
  name: string;
  url: string;
}

@Injectable({
  providedIn: 'root',
})
export class SoundService {
  constructor(private settingService: SettingsService) {}

  playSound(sound: ISound) {
    const audio = new Howl({
      src: [sound.url],
      volume: this.settingService.effectVolume,
    });
    audio.play();
  }
}
