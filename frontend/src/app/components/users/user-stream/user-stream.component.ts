import {
  Component,
  ElementRef,
  EventEmitter,
  Input,
  NgZone,
  Output,
  ViewChild,
  OnDestroy,
  AfterViewInit,
} from '@angular/core';
import { WebRTCService } from '../../../services/webRTC/web-rtc.service';
import { NgIconComponent, provideIcons } from '@ng-icons/core';
import {
  bootstrapCameraVideoFill,
  bootstrapCameraVideoOffFill,
  bootstrapGearFill,
  bootstrapMicFill,
  bootstrapMicMuteFill,
} from '@ng-icons/bootstrap-icons';
import { IPlayer, IUser, PlayerProperties } from '../../../interfaces/IPlayer';
import { GameEvent, IGameEvent, IModifyPlayerProperty, LocalGameEvent, GameType } from '../../../interfaces/IGame';
import { LifeTotalComponent } from '../../life-total/life-total.component';
import { CommonModule, NgClass, NgIf } from '@angular/common';
import { GameService } from '../../../services/game/game.service';
import { TooltipDirective } from '../../../directives/tooltip.directive';
import { CardIdentifierService } from '../../../services/card-identifier/card-identifier.service';
import { CardMetadataIntegrationService } from '../../../services/card-identifier/card-metadata-integration.service';
import { SWUCardService } from '../../../services/swu-card.service';
import { LoggerService } from '../../../services/logger/logger.service';
import { AlertsService } from '../../../services/alerts/alerts.service';
import { environment } from '../../../../environments/environment';
import { CoinFlipperComponent } from '../../coin-flip/coin-flipper/coin-flipper.component';
import { TimerComponent } from '../../timer/timer.component';
import { BoundingBoxComponent } from '../../bounding-box/bounding-box.component';
import { LocalStorageService } from '../../../services/local-storage/local-storage.service';
import { Router } from '@angular/router';
import { Subscription } from 'rxjs';
import { IKickPlayerResponse } from '../../../interfaces/IRoom';
import { gamePowerLightning } from '@ng-icons/game-icons';
import { PropertyCounterComponent } from '../../property-counter/property-counter.component';
import { TranslatePipe } from '@ngx-translate/core';
import { elementToFrame, readVideoLayout } from '../../../utils/video-coords';

/** Why the own camera is not showing. */
export type CameraProblem = 'notFound' | 'denied' | 'inUse';

@Component({
  selector: 'app-user-stream',
  standalone: true,
  imports: [
    NgIconComponent,
    LifeTotalComponent,
    NgClass,
    NgIf,
    CommonModule,
    TooltipDirective,
    CoinFlipperComponent,
    TimerComponent,
    BoundingBoxComponent,
    PropertyCounterComponent,
    TranslatePipe,
  ],
  templateUrl: './user-stream.component.html',
  styleUrl: './user-stream.component.css',
  viewProviders: [
    provideIcons({
      bootstrapGearFill,
      bootstrapMicFill,
      bootstrapMicMuteFill,
      bootstrapCameraVideoFill,
      bootstrapCameraVideoOffFill,
      gamePowerLightning,
    }),
  ],
})
export class UserStreamComponent implements OnDestroy, AfterViewInit {
  @Input() player!: IPlayer;
  @Input() localStream: boolean = false;
  @Input() focusedLayout: boolean = false;
  @Output() reportPlayerEvent: EventEmitter<string> = new EventEmitter<string>();
  @Output() cardDetectedEvent: EventEmitter<any> = new EventEmitter<any>();

  @ViewChild('videoElement') video!: ElementRef<HTMLVideoElement>;

  private subscriptions: Subscription = new Subscription();
  muted: boolean = false;
  volume: number = 1;
  audioInputDevices: MediaDeviceInfo[] = [];
  videoInputDevices: MediaDeviceInfo[] = [];
  selectedAudioDeviceId: string = '';
  selectedVideoDeviceId: string = '';
  videoQuality: string;
  isMutedSelf: boolean = false;
  isVideoOff: boolean = false;
  /** Own camera could not start (shown over the black video, with "Try again"). */
  cameraProblem: CameraProblem | null = null;
  /** Another player's video has arrived. */
  hasRemoteVideo: boolean = false;
  loadingCardIdentification: boolean = false;
  boundingBox: any;
  /** Video shown upside down (180°); saved for the local camera. */
  cameraRotated: boolean = false;

  constructor(
    private webRTC: WebRTCService,
    public gameService: GameService,
    private cardIdentifierService: CardIdentifierService,
    private cardMetadataIntegration: CardMetadataIntegrationService,
    private swuCardService: SWUCardService,
    private logger: LoggerService,
    private alertService: AlertsService,
    private ngZone: NgZone,
    private localStorageService: LocalStorageService,
    private router: Router,
  ) {
    this.videoQuality = localStorageService.videoQuality || WebRTCService.BEST_VIDEO_QUALITY;
    this.subscribeToEvents();
  }

  ngOnDestroy() {
    this.subscriptions.unsubscribe();
  }

  subscribeToEvents() {
    this.subscriptions.add(
      this.webRTC.kickedPlayerEvent$.subscribe((event) => {
        if (this.imKicked(event.response)) {
          this.router.navigate(['/join']);
        }
      }),
    );

    //local events
    this.subscriptions.add(
      this.webRTC.localGameEvent.subscribe((localGameEvent: IGameEvent) => {
        if (localGameEvent.event === LocalGameEvent.RejoinGame && !this.localStream) {
          this.video.nativeElement.play().catch((err) => {
            console.error('Error auto-playing:', err);
          });
        }
      }),
    );
  }

  imKicked(kickedEvent: IKickPlayerResponse) {
    return this.player.id == kickedEvent.kickedPlayer?.id && this.localStream;
  }

  ngAfterViewInit() {
    if (!this.localStream) {
      this.webRTC.subscribeToStreamAdd(this.streamAdded);
      // this.webRTC.subscribeToStreamRemove(this.streamRemoved);
      this.setStream(this.webRTC.getStream(this.player.socketId));
    } else {
      // Local stream
      // Initialize device lists
      navigator.mediaDevices.enumerateDevices().then((devices) => {
        this.audioInputDevices = devices.filter((device) => device.kind === 'audioinput');
        this.videoInputDevices = devices.filter((device) => device.kind === 'videoinput');

        // Set default selected devices
        if (this.videoInputDevices.length > 0) {
          this.selectedVideoDeviceId = this.videoInputDevices[0].deviceId;
        }
        if (this.audioInputDevices.length > 0) {
          this.selectedAudioDeviceId = this.audioInputDevices[0].deviceId;
        }

        // Initialize local stream with selected devices
        this.initLocalStream();
      });

      this.cameraRotated = this.localStorageService.cameraRotated;
    }

    this.setFlip();
  }

  initLocalStream() {
    this.webRTC
      .initLocalStream(this.selectedVideoDeviceId, this.selectedAudioDeviceId)
      .then((stream) => {
        this.cameraProblem = stream?.getVideoTracks().length ? null : 'denied';
        this.onLocalStream(stream);
      })
      .catch((err) => {
        this.cameraProblem = UserStreamComponent.cameraProblemFor(err);
        this.logger.error('Could not start the camera', err);
      });
  }

  /** Why the browser gave no camera, from the getUserMedia error. */
  static cameraProblemFor(err: unknown): CameraProblem {
    const name = (err as { name?: string })?.name;
    if (name === 'NotAllowedError' || name === 'PermissionDeniedError' || name === 'SecurityError') return 'denied';
    if (name === 'NotReadableError' || name === 'TrackStartError' || name === 'AbortError') return 'inUse';
    return 'notFound';
  }

  /** "Try again" on the camera message: asks the browser again and sends the camera to the other players. */
  retryCamera(): void {
    this.cameraProblem = null;
    this.webRTC
      .changeDevice(this.selectedVideoDeviceId, this.selectedAudioDeviceId)
      .then(() => this.initLocalStream())
      .catch((err) => {
        this.cameraProblem = UserStreamComponent.cameraProblemFor(err);
      });
  }

  private onLocalStream(stream: MediaStream | null) {
    if (this.video.nativeElement) {
      this.video.nativeElement.srcObject = stream;
      this.video.nativeElement.muted = true; // Mute local video to prevent echo
    }

    navigator.mediaDevices.enumerateDevices().then((devices) => {
      this.audioInputDevices = devices.filter((device) => device.kind === 'audioinput');
      this.videoInputDevices = devices.filter((device) => device.kind === 'videoinput');
    });

    //check if we have saved a mic muted preference
    const isMicMuted = this.localStorageService.isMicMuted;
    this.isMutedSelf = isMicMuted && isMicMuted == 'true' ? true : false;
  }

  streamAdded = (id: string, stream: MediaStream, user: IUser) => {
    if (user.id === this.player.id) {
      //this.setStream(stream);
      this.setStream(this.webRTC.getStream(this.player.socketId));
    }
  };

  streamRemoved = (id: string) => {
    if (id === this.player.socketId) {
      this.setStream(null);
    }
  };

  setStream = (stream: MediaStream | null) => {
    // The video element's loadeddata/playing events also set it (tracks can arrive after the stream)
    this.hasRemoteVideo = this.hasRemoteVideo || !!stream?.getVideoTracks().length;
    if (this.video.nativeElement && stream) {
      this.video.nativeElement.srcObject = stream;
      this.video.nativeElement.volume = this.volume;
      this.video.nativeElement.muted = this.muted;
    }
  };

  // Methods for device selection
  onAudioDeviceChange(event: any) {
    this.selectedAudioDeviceId = event.target.value;
    this.changeDevice();
  }

  onVideoDeviceChange(event: any) {
    this.selectedVideoDeviceId = event.target.value;
    this.changeDevice();
  }

  changeDevice() {
    this.webRTC
      .changeDevice(this.selectedVideoDeviceId, this.selectedAudioDeviceId)
      .then(() => {
        this.initLocalStream();
      })
      .catch((err) => {
        this.logger.error('Could not play the video stream', err);
      });
  }

  onVideoQualityChange(event: any) {
    this.videoQuality = event.target.value;
    this.localStorageService.setVideoQuality(this.videoQuality);
    this.changeDevice();
  }

  toggleMuteSelf() {
    this.isMutedSelf = !this.isMutedSelf;
    this.localStorageService.setMicMuted(this.isMutedSelf + '');
    if (this.isMutedSelf) {
      this.webRTC.muteSelf();
    } else {
      this.webRTC.unmuteSelf();
    }
  }

  toggleVideo() {
    this.isVideoOff = !this.isVideoOff;
    if (this.isVideoOff) {
      this.webRTC.turnOffVideo();
    } else {
      this.webRTC.turnOnVideo();
    }
  }

  // Volume control for remote streams
  onVolumeChange(event: any) {
    this.volume = event.target.value;
    if (this.video.nativeElement) {
      this.video.nativeElement.volume = this.volume;
    }
  }

  muteRemoteUser(): void {
    const remoteStream = this.webRTC.getRemoteStream(this.player.socketId);
    if (remoteStream) {
      remoteStream.getAudioTracks().forEach((track) => (track.enabled = false));
      this.muted = true;
    }
  }

  unmuteRemoteUser(): void {
    const remoteStream = this.webRTC.getRemoteStream(this.player.socketId);
    if (remoteStream) {
      remoteStream.getAudioTracks().forEach((track) => (track.enabled = true));
      this.muted = false;
    }
  }

  makeAdmin = (player: IPlayer) => {
    const payload: IModifyPlayerProperty = {
      property: PlayerProperties.isAdmin,
      value: player.id,
    };
    this.webRTC.sendGameEvent({
      event: GameEvent.ModifyPlayerProperty,
      payload: payload,
    });
    this.alertService.addAlert('success', 'alerts.adminGiven', 3, { name: player.name });
  };

  modifyLifeTotal = (amount: number) => {
    const payload: IModifyPlayerProperty = {
      amountToModify: amount,
      property: PlayerProperties.lifeTotal,
    };
    this.webRTC.sendGameEvent({
      event: GameEvent.ModifyPlayerProperty,
      payload: payload,
    });
  };

  // SWU-specific methods
  modifyResources = (amount: number) => {
    const payload: IModifyPlayerProperty = {
      amountToModify: amount,
      property: PlayerProperties.resources,
    };
    this.webRTC.sendGameEvent({
      event: GameEvent.ModifyPlayerProperty,
      payload: payload,
    });
  };

  /**
   * Display orientation of this stream (local to this viewer). Mirror and 180°
   * rotation combine into one scale(sx, sy); captureScale() applies the same to
   * the frame sent for recognition so clicks and outlines stay aligned.
   */
  private orientationScale(): { sx: number; sy: number } {
    const rotate = this.cameraRotated ? -1 : 1;
    return { sx: (this.player.cameraFlipped ? -1 : 1) * rotate, sy: rotate };
  }

  setFlip() {
    const { sx, sy } = this.orientationScale();
    this.video.nativeElement.style.transform = `scale(${sx}, ${sy})`;
  }

  toggleFlip(): void {
    this.player.cameraFlipped = !this.player.cameraFlipped;
    this.setFlip();
  }

  /** Turn the video upside down (webcam pointed at the table from the opponent's side). */
  toggleRotate(): void {
    this.cameraRotated = !this.cameraRotated;
    if (this.localStream) {
      this.localStorageService.setCameraRotated(this.cameraRotated);
    }
    this.setFlip();
  }

  kickPlayer(_playerId: string) {
    // this.webRTC.sendGameEvent({
    //   event: GameEvent.KickPlayer,
    //   payload: {
    //     playerId: playerId,
    //   },
    // });
    this.reportPlayerEvent.emit(this.player.id);
  }

  getKeys(object: any): string[] {
    return Object.keys(object);
  }

  isSWUGame(): boolean {
    return this.gameService.room?.game?.gameType === GameType.StarWarsUnlimited;
  }

  isFirefox(): boolean {
    return /firefox/i.test(navigator.userAgent);
  }

  // only used to change the direction the settings menu renders
  get isBottomRow(): boolean {
    if (!this.focusedLayout) {
      return false;
    }
    if (!this.gameService.room?.game?.active) {
      return this.player.turnOrder != 0;
    }

    return !this.player.isTakingTurn;
  }

  get currentResolution(): string {
    return this.localStream ? this.webRTC.localVideoResolution : '';
  }

  /** Clears the "identifying" state; also used as a safety net if a request never returns. */
  private finishCardIdentification = () => {
    clearTimeout(this.identificationTimeout);
    this.loadingCardIdentification = false;
  };
  private identificationTimeout: any;

  onVideoClick(event: MouseEvent) {
    // A request is already running (e.g. double click, or the first, slower
    // request while models warm up). Ignore the extra click; the on-screen
    // "identifying" badge already tells the user to wait.
    if (this.loadingCardIdentification) {
      return;
    }

    if (!environment.cardIdentifierActive || !this.gameService.room.game?.classifierActive) {
      return;
    }

    this.loadingCardIdentification = true;
    clearTimeout(this.identificationTimeout);
    this.identificationTimeout = setTimeout(() => this.ngZone.run(this.finishCardIdentification), 60000);

    // Get the click position relative to the video
    const videoElement = this.video.nativeElement; // Access the video element from ElementRef
    const rect = videoElement.getBoundingClientRect();

    // Video not ready yet (no frame to capture)
    if (!videoElement.videoWidth || !videoElement.videoHeight) {
      this.finishCardIdentification();
      return;
    }

    // Map the click to frame pixels (object-contain shows the whole frame, with
    // bars when the tile has another shape), then normalise to 0..1 of the frame.
    const framePoint = elementToFrame(
      event.clientX - rect.left,
      event.clientY - rect.top,
      readVideoLayout(videoElement),
    );
    // A click on the black bars is outside the picture: nothing to identify
    if (
      framePoint.x < 0 ||
      framePoint.y < 0 ||
      framePoint.x > videoElement.videoWidth ||
      framePoint.y > videoElement.videoHeight
    ) {
      this.finishCardIdentification();
      return;
    }
    const normalizedX = Math.min(1, Math.max(0, framePoint.x / videoElement.videoWidth));
    const normalizedY = Math.min(1, Math.max(0, framePoint.y / videoElement.videoHeight));

    // Create a canvas to capture the current frame from the video
    const canvas = document.createElement('canvas');
    canvas.width = videoElement.videoWidth;
    canvas.height = videoElement.videoHeight;
    const context = canvas.getContext('2d');

    if (context) {
      // Capture the frame as displayed (mirror / 180° rotation)
      const { sx, sy } = this.orientationScale();
      context.translate(sx < 0 ? canvas.width : 0, sy < 0 ? canvas.height : 0);
      context.scale(sx, sy);

      // Draw the current frame of the video onto the canvas
      context.drawImage(videoElement, 0, 0, canvas.width, canvas.height);

      // Convert the canvas content to a Blob (image file)
      canvas.toBlob(
        (blob) => {
          if (blob) {
            // Create a file from the Blob to send to the service
            const photoFile = new File([blob], 'current_frame.jpg', {
              type: 'image/jpeg',
            });

            // Identify the card via the SWU Card Identifier API with metadata fetching
            this.cardMetadataIntegration.detectAndFetchMetadata(photoFile, normalizedX, normalizedY).subscribe(
              (result) => {
                this.ngZone.run(() => {
                  if (result.success && result.card) {
                    // The card goes to the history panel (cardDetectedEvent); the
                    // outline on the video shows which card was read.
                    this.boundingBox = result.card.boundingBox || null;
                    this.cardDetectedEvent.emit(result.card);

                    const confidenceStr = result.card.classificationConfidence.toFixed(2);
                    this.logger.log(`Card identified: ${result.card.name} (confidence: ${confidenceStr})`);

                    if (result.usedFallback) {
                      this.logger.log('Using fallback card data from the Card Identifier');
                    }
                  } else {
                    const notRecognized =
                      result.error === 'alerts.cardNotRecognized' || result.error === 'alerts.recognitionBusy';
                    this.alertService.addAlert(
                      notRecognized ? 'warning' : 'error',
                      result.error || 'alerts.cardDetectionFailed',
                    );
                  }
                  this.finishCardIdentification();
                });
              },
              (error) => {
                this.logger.error('Error during card detection:', error);
                this.ngZone.run(() => {
                  this.alertService.addAlert('error', 'alerts.cardDetectionFailed');
                  this.finishCardIdentification();
                });
              },
            );
          } else {
            this.ngZone.run(this.finishCardIdentification);
          }

          canvas.remove();
        },
        'image/jpeg',
        0.95,
      );
    } else {
      this.finishCardIdentification();
    }
  }
}
