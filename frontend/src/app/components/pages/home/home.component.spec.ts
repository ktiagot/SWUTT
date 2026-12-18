import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { provideRouter } from '@angular/router';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideHttpClient } from '@angular/common/http';
import { BehaviorSubject } from 'rxjs';

import { HomeComponent } from './home.component';
import { WebRTCService } from '../../../services/webRTC/web-rtc.service';
import { LocalStorageService } from '../../../services/local-storage/local-storage.service';
import { UserService } from '../../../services/user/user.service';

describe('HomeComponent', () => {
  let component: HomeComponent;
  let fixture: ComponentFixture<HomeComponent>;

  const mockWebRTCService = {
    disconnect: jasmine.createSpy('disconnect'),
  };

  const mockLocalStorageService = {
    removeStorageOnHomeLoad: jasmine.createSpy('removeStorageOnHomeLoad'),
    setUserInteractedWithSite: jasmine.createSpy('setUserInteractedWithSite'),
    playerName: null as string | null,
    agreedToDisclaimer: 'true',
  };

  const userSubject = new BehaviorSubject<any>(null);

  const mockUserService = {
    user$: userSubject.asObservable(),
    isLoggedIn: false,
    user: null,
    getAuthHeaders: jasmine.createSpy('getAuthHeaders').and.returnValue({ Authorization: 'Bearer test' }),
    jwtToken: null,
  };

  beforeEach(async () => {
    mockWebRTCService.disconnect.calls.reset();
    mockLocalStorageService.removeStorageOnHomeLoad.calls.reset();
    mockLocalStorageService.setUserInteractedWithSite.calls.reset();
    mockLocalStorageService.playerName = null;

    await TestBed.configureTestingModule({
      imports: [HomeComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTranslateService({
          lang: 'pt-br',
          fallbackLang: 'pt-br',
        }),
        provideRouter([]),
        { provide: WebRTCService, useValue: mockWebRTCService },
        { provide: LocalStorageService, useValue: mockLocalStorageService },
        { provide: UserService, useValue: mockUserService },
      ],
    }).compileComponents();

    fixture = TestBed.createComponent(HomeComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  describe('Reactions Enabled checkbox removal', () => {
    // Validates: Requirement 6.5
    it('should NOT render a "Reactions Enabled" checkbox in the create form', () => {
      component.activeTab = 'create';
      fixture.detectChanges();

      const allLabels = fixture.nativeElement.querySelectorAll('label');
      const reactionsLabel = Array.from(allLabels).find((label: any) =>
        label.textContent.toLowerCase().includes('reaction'),
      );
      expect(reactionsLabel).toBeFalsy();

      const allCheckboxes = fixture.nativeElement.querySelectorAll('input[type="checkbox"]');
      const reactionsCheckbox = Array.from(allCheckboxes).find(
        (input: any) => input.name === 'reactionsEnabled' || input.id === 'reactionsEnabled',
      );
      expect(reactionsCheckbox).toBeFalsy();
    });
  });

  describe('Form input styling', () => {
    // Validates: Requirement 6.6
    it('should have correct styling classes on form inputs in the create form', () => {
      component.activeTab = 'create';
      fixture.detectChanges();

      const inputs = fixture.nativeElement.querySelectorAll('input[type="text"], input[type="number"], select');
      expect(inputs.length).toBeGreaterThan(0);

      inputs.forEach((input: HTMLElement) => {
        expect(input.classList).toContain('bg-base-300');
        expect(input.className).toContain('border-steel/20');
        expect(input.className).toContain('focus:ring-steel/50');
      });
    });
  });

  describe('Translation pipe usage', () => {
    // Validates: Requirement 6.6
    it('should use translate pipe for all text in the create form', () => {
      component.activeTab = 'create';
      fixture.detectChanges();

      const compiled = fixture.nativeElement as HTMLElement;
      const pageText = compiled.textContent || '';

      expect(pageText).toContain('home.createGame.title');
      expect(pageText).toContain('home.createGame.playerName');
      expect(pageText).toContain('home.createGame.roomName');
      expect(pageText).toContain('home.createGame.password');
      expect(pageText).toContain('home.createGame.submit');
    });
  });

  describe('Table Stream references removal', () => {
    // Validates: Requirement 10.2
    it('should NOT display any "Table Stream" text in the create tab', () => {
      component.activeTab = 'create';
      fixture.detectChanges();

      const pageText = fixture.nativeElement.textContent;
      expect(pageText.toLowerCase()).not.toContain('table stream');
    });

    it('should NOT display any "Table Stream" text in the join tab', () => {
      component.activeTab = 'join';
      component.showRoomList = false;
      fixture.detectChanges();

      const pageText = fixture.nativeElement.textContent;
      expect(pageText.toLowerCase()).not.toContain('table stream');
    });
  });
});
