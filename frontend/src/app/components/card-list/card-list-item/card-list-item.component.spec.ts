import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CardListItemComponent } from './card-list-item.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('CardListItemComponent', () => {
  let component: CardListItemComponent;
  let fixture: ComponentFixture<CardListItemComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [CardListItemComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(CardListItemComponent);
    component = fixture.componentInstance;
    component.card = { id: '1', name: 'Test Card' } as any;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
