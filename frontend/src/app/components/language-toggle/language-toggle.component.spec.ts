import { ComponentFixture, TestBed } from '@angular/core/testing';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';
import { LanguageToggleComponent } from './language-toggle.component';

describe('LanguageToggleComponent', () => {
  let component: LanguageToggleComponent;
  let fixture: ComponentFixture<LanguageToggleComponent>;
  let translateService: TranslateService;

  beforeEach(async () => {
    // Clear localStorage before each test
    localStorage.removeItem('swu-language');

    await TestBed.configureTestingModule({
      imports: [LanguageToggleComponent],
      providers: [
        provideTranslateService({
          lang: 'pt-br',
          fallbackLang: 'pt-br',
        }),
      ],
    }).compileComponents();

    translateService = TestBed.inject(TranslateService);
    spyOn(translateService, 'use').and.callThrough();
  });

  afterEach(() => {
    localStorage.removeItem('swu-language');
  });

  function createComponent(): void {
    fixture = TestBed.createComponent(LanguageToggleComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  }

  it('should create', () => {
    createComponent();
    expect(component).toBeTruthy();
  });

  it('should default to pt-br when localStorage is empty', () => {
    // Validates: Requirements 4.3
    spyOn(localStorage, 'getItem').and.returnValue(null);
    createComponent();
    expect(component.currentLang).toBe('pt-br');
  });

  it('should read language from localStorage on init', () => {
    // Validates: Requirements 4.2
    spyOn(localStorage, 'getItem').and.returnValue('en');
    createComponent();
    expect(component.currentLang).toBe('en');
    expect(translateService.use).toHaveBeenCalledWith('en');
  });

  it('should call TranslateService.use() with correct lang on switchLanguage', () => {
    // Validates: Requirements 3.3
    createComponent();
    component.switchLanguage('en');
    expect(translateService.use).toHaveBeenCalledWith('en');
  });

  it('should persist language to localStorage on switchLanguage', () => {
    // Validates: Requirements 4.1
    createComponent();
    spyOn(localStorage, 'setItem');
    component.switchLanguage('en');
    expect(localStorage.setItem).toHaveBeenCalledWith('swu-language', 'en');
  });

  it('should update currentLang after switching language', () => {
    // Validates: Requirements 4.2
    createComponent();
    expect(component.currentLang).toBe('pt-br');
    component.switchLanguage('en');
    expect(component.currentLang).toBe('en');
    component.switchLanguage('pt-br');
    expect(component.currentLang).toBe('pt-br');
  });

  it('should reflect active language in button styles', () => {
    // Validates: Requirements 3.5
    createComponent();
    const buttons = fixture.nativeElement.querySelectorAll('button');
    const ptButton = buttons[0];
    const enButton = buttons[1];

    // Default: PT is active
    expect(ptButton.classList).toContain('btn-primary');
    expect(enButton.classList).toContain('btn-ghost');

    // Switch to EN
    component.switchLanguage('en');
    fixture.detectChanges();
    expect(enButton.classList).toContain('btn-primary');
    expect(ptButton.classList).toContain('btn-ghost');
  });
});
