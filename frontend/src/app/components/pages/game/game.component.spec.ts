import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router } from '@angular/router';
import { Component, Input, Output, EventEmitter } from '@angular/core';
import { of, Subject } from 'rxjs';
import { provideTranslateService } from '@ngx-translate/core';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { NgFor, NgIf, NgClass, NgStyle } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';

import { GameComponent } from './game.component';
import { GameService } from '../../../services/game/game.service';
import { WebRTCService } from '../../../services/webRTC/web-rtc.service';
import { InputService } from '../../../services/input/input.service';
import { AlertsService } from '../../../services/alerts/alerts.service';
import { LoggerService } from '../../../services/logger/logger.service';
import { LocalStorageService } from '../../../services/local-storage/local-storage.service';
import { TooltipDirective } from '../../../directives/tooltip.directive';
import { NgIconComponent } from '@ng-icons/core';

// Stub components to avoid resolving deep dependency trees
@Component({ selector: 'app-user-stream', standalone: true, template: '' })
class UserStreamStubComponent {
  @Input() player: any;
  @Input() localStream: any;
  @Output() reportPlayerEvent = new EventEmitter<string>();
}

@Component({ selector: 'app-password-modal', standalone: true, template: '' })
class PasswordModalStubComponent {
  @Output() joinGame = new EventEmitter<string>();
  @Output() goBackEvent = new EventEmitter<void>();
  open() {}
  close() {}
}

@Component({ selector: 'app-report-user-modal', standalone: true, template: '' })
class ReportUserModalStubComponent {
  open(_offenderId: string, _roomId: string) {}
}

@Component({ selector: 'app-card-list', standalone: true, template: '' })
class CardListStubComponent {}

@Component({ selector: 'app-language-toggle', standalone: true, template: '' })
class LanguageToggleStubComponent {}

@Component({ selector: 'app-match-timer', standalone: true, template: '' })
class MatchTimerStubComponent {}

@Component({ selector: 'app-setup-modal', standalone: true, template: '' })
class SetupModalStubComponent {
  @Input() localPlayerId = '';
  @Output() closed = new EventEmitter<void>();
}

@Component({ selector: 'app-card-history-panel', standalone: true, template: '' })
class CardHistoryPanelStubComponent {
  @Input() cards: any;
  @Input() visible: any;
  @Output() share = new EventEmitter<any>();
}

describe('GameComponent — Removed Components & Essential Controls', () => {
  let component: GameComponent;
  let fixture: ComponentFixture<GameComponent>;
  let nativeElement: HTMLElement;

  const mockGameService = {
    room: {
      name: 'test-room',
      players: [
        { id: 'player-1', name: 'Player 1', turnOrder: 0, socketId: 's1' },
        { id: 'player-2', name: 'Player 2', turnOrder: 1, socketId: 's2' },
      ],
      messages: [],
      game: null,
    },
    setRoom: jasmine.createSpy('setRoom'),
    getPlayerById: jasmine.createSpy('getPlayerById').and.returnValue(null),
    sortPlayers: jasmine.createSpy('sortPlayers'),
    removePlayer: jasmine.createSpy('removePlayer'),
    checkPasswordProtection: jasmine.createSpy('checkPasswordProtection').and.returnValue(of({ result: false })),
  };

  const mockWebRTCService = {
    userJoined: new Subject().asObservable(),
    gameEvent: new Subject().asObservable(),
    localGameEvent: new Subject().asObservable(),
    joinRoom: jasmine.createSpy('joinRoom'),
    sendGameEvent: jasmine.createSpy('sendGameEvent'),
    sendLocalGameEvent: jasmine.createSpy('sendLocalGameEvent'),
    resetRoomPasswordInvalid: jasmine.createSpy('resetRoomPasswordInvalid'),
  };

  const mockInputService = {
    subscribe: jasmine.createSpy('subscribe').and.returnValue({ unsubscribe: () => {} }),
  };

  const mockAlertsService = {
    addAlert: jasmine.createSpy('addAlert'),
  };

  const mockLoggerService = {
    log: jasmine.createSpy('log'),
    error: jasmine.createSpy('error'),
  };

  const mockLocalStorageService = {
    playerName: 'TestPlayer',
    hasSetSpectator: true,
    roomId: 'room-123',
    hasUserInteractedWithSite: true,
    password: null,
    setPassword: jasmine.createSpy('setPassword'),
    setRoomId: jasmine.createSpy('setRoomId'),
    setPlayerId: jasmine.createSpy('setPlayerId'),
    setUserInteractedWithSite: jasmine.createSpy('setUserInteractedWithSite'),
  };

  const mockRouter = {
    navigate: jasmine.createSpy('navigate'),
  };

  const mockActivatedRoute = {
    snapshot: {
      queryParamMap: {
        get: (_key: string) => 'room-123',
      },
    },
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [GameComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTranslateService(),
        { provide: GameService, useValue: mockGameService },
        { provide: WebRTCService, useValue: mockWebRTCService },
        { provide: InputService, useValue: mockInputService },
        { provide: AlertsService, useValue: mockAlertsService },
        { provide: LoggerService, useValue: mockLoggerService },
        { provide: LocalStorageService, useValue: mockLocalStorageService },
        { provide: Router, useValue: mockRouter },
        { provide: ActivatedRoute, useValue: mockActivatedRoute },
      ],
    })
      .overrideComponent(GameComponent, {
        set: {
          imports: [
            NgFor,
            NgIf,
            NgClass,
            NgStyle,
            TranslatePipe,
            TooltipDirective,
            UserStreamStubComponent,
            PasswordModalStubComponent,
            ReportUserModalStubComponent,
            CardListStubComponent,
            LanguageToggleStubComponent,
            CardHistoryPanelStubComponent,
            MatchTimerStubComponent,
            SetupModalStubComponent,
            NgIconComponent,
          ],
        },
      })
      .compileComponents();

    fixture = TestBed.createComponent(GameComponent);
    component = fixture.componentInstance;
    component.initialLoad = false;
    // Re-set room players after constructor clears them
    mockGameService.room.players = [
      { id: 'player-1', name: 'Player 1', turnOrder: 0, socketId: 's1' },
      { id: 'player-2', name: 'Player 2', turnOrder: 1, socketId: 's2' },
    ];
    fixture.detectChanges();
    nativeElement = fixture.nativeElement;
  });

  describe('Requirement 1: Removed components are NOT rendered', () => {
    it('1.1 — should NOT render the sidebar panel or sidebar toggle button', () => {
      const sidebar = nativeElement.querySelector('app-sidebar-game-info');
      const sidebarToggle = nativeElement.querySelector('[data-testid="sidebar-toggle"]');
      const sidebarByClass = nativeElement.querySelector('.sidebar');

      expect(sidebar).toBeNull();
      expect(sidebarToggle).toBeNull();
      expect(sidebarByClass).toBeNull();
    });

    it('1.2 — should NOT render the chat/messenger component', () => {
      const messenger = nativeElement.querySelector('app-messenger');

      expect(messenger).toBeNull();
    });

    it('1.3 — should NOT render the token system or token modal', () => {
      const cardToken = nativeElement.querySelector('app-card-token');
      const tokenModal = nativeElement.querySelector('app-token-modal');

      expect(cardToken).toBeNull();
      expect(tokenModal).toBeNull();
    });

    it('1.4 — should NOT render dice roll buttons or dice dropdown', () => {
      const diceButtons = nativeElement.querySelectorAll('[data-testid="dice-button"]');
      const diceDropdown = nativeElement.querySelector('.dice-dropdown');

      expect(diceButtons.length).toBe(0);
      expect(diceDropdown).toBeNull();
    });

    it('1.5 — should NOT render the soundboard modal', () => {
      const soundEffect = nativeElement.querySelector('app-sound-effect-modal');

      expect(soundEffect).toBeNull();
    });

    it('1.6 — should NOT render the game log button or game log modal', () => {
      const gameLogModal = nativeElement.querySelector('app-game-log-modal');

      expect(gameLogModal).toBeNull();
    });

    it('1.7 — should NOT render the layout selection dropdown', () => {
      const layoutDropdown = nativeElement.querySelector('[data-testid="layout-dropdown"]');
      const layoutSelect = nativeElement.querySelector('select[name="layout"]');

      expect(layoutDropdown).toBeNull();
      expect(layoutSelect).toBeNull();
    });

    it('1.8 — should NOT render the hotkeys toggle or hotkeys list', () => {
      const hotkeysToggle = nativeElement.querySelector('[data-testid="hotkeys-toggle"]');
      const hotkeysList = nativeElement.querySelector('.hotkeys-list');

      expect(hotkeysToggle).toBeNull();
      expect(hotkeysList).toBeNull();
    });

    it('1.9 — should NOT render the sidebar report modal (app-report-modal)', () => {
      // The sidebar-specific report modal (app-report-modal) should be gone
      // Note: app-report-user-modal is kept for player kick/report functionality
      const reportModal = nativeElement.querySelector('app-report-modal');

      expect(reportModal).toBeNull();
    });

    it('1.10 — should NOT render the turn order/timer display or player turn order modal', () => {
      const turnOrderModal = nativeElement.querySelector('app-player-turn-order-modal');
      const turnOrderDisplay = nativeElement.querySelector('[data-testid="turn-order"]');

      expect(turnOrderModal).toBeNull();
      expect(turnOrderDisplay).toBeNull();
    });
  });

  describe('Requirement 2: Essential controls and elements ARE rendered', () => {
    it('2.1 — should render the camera grid container (userStreams)', () => {
      const cameraGrid = nativeElement.querySelector('#userStreams');

      expect(cameraGrid).not.toBeNull();
    });

    it('2.1 — should render app-user-stream elements for each player in the room', () => {
      const userStreams = nativeElement.querySelectorAll('app-user-stream');

      expect(userStreams.length).toBe(2);
    });

    it('2.6 — should render the report-user-modal for player reporting', () => {
      const reportUserModal = nativeElement.querySelector('app-report-user-modal');

      expect(reportUserModal).not.toBeNull();
    });

    it('should render the password modal', () => {
      const passwordModal = nativeElement.querySelector('app-password-modal');

      expect(passwordModal).not.toBeNull();
    });
  });

  describe('Card sharing through the history', () => {
    beforeEach(() => {
      component.localPlayerId = 'player-1';
      component.cardHistory = [];
      mockWebRTCService.sendGameEvent.calls.reset();
    });

    it('shares a slim copy of a history card', () => {
      const card: any = {
        id: 'leia',
        name: 'Leia',
        image_uris: { normal: 'l.png' },
        boundingBox: { x1: 0 },
        allGuesses: [],
      };
      component.shareFromHistory(card);
      const sent = mockWebRTCService.sendGameEvent.calls.mostRecent().args[0];
      expect(sent.event).toBe(5); // GameEvent.ShareCard
      expect(sent.payload).toEqual({ id: 'leia', name: 'Leia', image_uris: { normal: 'l.png' } });
      expect(card.sharing).toBeTrue();
      component.shareFromHistory(card);
      expect(mockWebRTCService.sendGameEvent).toHaveBeenCalledTimes(1);
    });

    it('marks our own card as shared when the server echoes it', () => {
      const card: any = { id: 'leia', name: 'Leia', scannedSide: 'back', sharing: true };
      component.cardHistory = [card];
      component.receiveSharedCard({
        event: 5,
        callingPlayer: { id: 'player-1' } as any,
        response: { id: 'leia', name: 'Leia', scannedSide: 'back', sharedById: 'player-1', sharedBy: 'Player 1' },
      });
      expect(card.shared).toBeTrue();
      expect(component.cardHistory.length).toBe(1);
    });

    it('adds cards shared by other players to the top of the history', () => {
      component.cardHistory = [{ id: 'old', name: 'Old' }];
      component.receiveSharedCard({
        event: 5,
        callingPlayer: { id: 'player-2' } as any,
        response: { id: 'scorch', name: 'Scorch', sharedById: 'player-2', sharedBy: 'Player 2' },
      });
      expect(component.cardHistory[0].id).toBe('scorch');
      expect(component.cardHistory[0].sharedBy).toBe('Player 2');
    });

    it('keeps the server order when shared cards are replayed on join', () => {
      for (const id of ['newest', 'older']) {
        component.receiveSharedCard({ event: 5, response: { id, name: id, sharedById: 'player-2', sharedBy: 'P2' } });
      }
      expect(component.cardHistory.map((c) => c.id)).toEqual(['newest', 'older']);
    });
  });
});
