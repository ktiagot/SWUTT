import { ComponentFixture, TestBed } from '@angular/core/testing';

import { DonationModalComponent } from './donation-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('DonationModalComponent', () => {
  let component: DonationModalComponent;
  let fixture: ComponentFixture<DonationModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [DonationModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(DonationModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
