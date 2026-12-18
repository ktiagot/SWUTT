import { ComponentFixture, TestBed } from '@angular/core/testing';

import { UserLoginModalComponent } from './user-login-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('UserLoginModalComponent', () => {
  let component: UserLoginModalComponent;
  let fixture: ComponentFixture<UserLoginModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [UserLoginModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(UserLoginModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
