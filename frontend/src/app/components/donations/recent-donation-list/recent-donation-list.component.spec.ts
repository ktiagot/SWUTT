import { ComponentFixture, TestBed } from '@angular/core/testing';

import { RecentDonationListComponent } from './recent-donation-list.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('RecentDonationListComponent', () => {
  let component: RecentDonationListComponent;
  let fixture: ComponentFixture<RecentDonationListComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [RecentDonationListComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(RecentDonationListComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
