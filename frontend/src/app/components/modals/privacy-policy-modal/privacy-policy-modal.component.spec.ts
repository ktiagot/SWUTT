import { ComponentFixture, TestBed } from '@angular/core/testing';

import { PrivacyPolicyModalComponent } from './privacy-policy-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('PrivacyPolicyModalComponent', () => {
  let component: PrivacyPolicyModalComponent;
  let fixture: ComponentFixture<PrivacyPolicyModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [PrivacyPolicyModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(PrivacyPolicyModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
