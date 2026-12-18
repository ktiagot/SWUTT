import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DonationBubbleComponent } from './donation-bubble.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('DonationBubbleComponent', () => {
  let component: DonationBubbleComponent;
  let fixture: ComponentFixture<DonationBubbleComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [DonationBubbleComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(DonationBubbleComponent);
    component = fixture.componentInstance;
    component.donation = { from: 'Fan', amount: 5, message: 'nice' } as any;
    component.callbackWhenDead = () => {};
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
