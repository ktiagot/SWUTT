import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { provideRouter } from '@angular/router';

import { IndexComponent } from './index.component';

describe('IndexComponent', () => {
  let component: IndexComponent;
  let fixture: ComponentFixture<IndexComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [IndexComponent],
      providers: [
        provideTranslateService({
          lang: 'pt-br',
          fallbackLang: 'pt-br'
        }),
        provideRouter([])
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(IndexComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should render "CANTINA SWU" as the main heading', () => {
    // Validates: Requirements 5.1
    const h1 = fixture.nativeElement.querySelector('h1');
    expect(h1).toBeTruthy();
    expect(h1.textContent).toContain('CANTINA SWU');
  });

  it('should have a CTA button that navigates to /join', () => {
    // Validates: Requirements 5.3
    const links: HTMLAnchorElement[] = fixture.nativeElement.querySelectorAll('a[routerLink]');
    const ctaLink = Array.from(links).find(
      (link) => link.getAttribute('routerLink') === '/join'
    );
    expect(ctaLink).toBeTruthy();
  });

  it('should NOT display any "Table Stream" text', () => {
    // Validates: Requirements 10.1
    const pageText = fixture.nativeElement.textContent;
    expect(pageText.toLowerCase()).not.toContain('table stream');
  });

  it('should use translate pipe for all visible text content', () => {
    // Validates: Requirements 5.7, 5.6
    const compiled = fixture.nativeElement as HTMLElement;

    // The translate pipe renders the key itself when no translation is loaded.
    // Verify that known translate keys are present in the rendered output,
    // confirming the translate pipe is being applied.
    const pageText = compiled.textContent || '';
    expect(pageText).toContain('index.hero.tagline');
    expect(pageText).toContain('index.hero.ctaButton');
    expect(pageText).toContain('index.hero.explanation');
    expect(pageText).toContain('index.howItWorks.title');
    expect(pageText).toContain('index.buttons.buyCards');
  });

  it('shows the community link only when configured', () => {
    const compiled = fixture.nativeElement as HTMLElement;
    expect(component.discordUrl).toBe('');
    expect(compiled.textContent).not.toContain('index.buttons.joinDiscord');
  });
});
