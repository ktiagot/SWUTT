import { TestBed } from '@angular/core/testing';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';

describe('TranslateModule Configuration', () => {
  let translateService: TranslateService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideTranslateService({
          lang: 'pt-br',
          fallbackLang: 'pt-br',
        }),
      ],
    });

    translateService = TestBed.inject(TranslateService);
  });

  it('should inject TranslateService from TestBed', () => {
    // Validates: Requirements 1.4, 1.5
    expect(translateService).toBeTruthy();
    expect(translateService).toBeInstanceOf(TranslateService);
  });

  it('should set default language to pt-br', () => {
    // Validates: Requirements 1.4
    expect(translateService.getCurrentLang()).toBe('pt-br');
  });

  it('should set fallback language to pt-br', () => {
    // Validates: Requirements 1.5, 10.4
    expect(translateService.getFallbackLang()).toBe('pt-br');
  });
});
