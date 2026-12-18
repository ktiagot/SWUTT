import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CardHistoryPanelComponent } from './card-history-panel.component';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('CardHistoryPanelComponent', () => {
  let component: CardHistoryPanelComponent;
  let fixture: ComponentFixture<CardHistoryPanelComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [CardHistoryPanelComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(CardHistoryPanelComponent);
    component = fixture.componentInstance;
    component.visible = true;
  });

  function render(cards: any[]) {
    component.cards = cards;
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows a share button only on local cards and emits the card', () => {
    const mine = { id: 'a', name: 'Leia', image_uris: { normal: 'x.png' } };
    const theirs = { id: 'b', name: 'Scorch', sharedBy: 'Ana' };
    const el = render([mine, theirs]);
    const buttons = el.querySelectorAll<HTMLButtonElement>('.share-btn');
    expect(buttons.length).toBe(1);
    expect(el.querySelector('.shared-by')).toBeTruthy();

    const emitted: any[] = [];
    component.share.subscribe((c) => emitted.push(c));
    buttons[0].click();
    expect(emitted).toEqual([mine]);
  });

  it('disables the button once shared', () => {
    const el = render([{ id: 'a', name: 'Leia', shared: true }]);
    expect(el.querySelector<HTMLButtonElement>('.share-btn')!.disabled).toBeTrue();
    const emitted: any[] = [];
    component.share.subscribe((c) => emitted.push(c));
    component.onShare(component.cards[0]);
    expect(emitted.length).toBe(0);
  });
});
