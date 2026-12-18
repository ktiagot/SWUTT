import { ComponentFixture, TestBed } from '@angular/core/testing';

import { IpAddressWarningModalComponent } from './ip-address-warning-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('IpAddressWarningModalComponent', () => {
  let component: IpAddressWarningModalComponent;
  let fixture: ComponentFixture<IpAddressWarningModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [IpAddressWarningModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(IpAddressWarningModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
