import { ComponentFixture, TestBed } from '@angular/core/testing';

import { AiTestComponent } from './ai-test.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('AiTestComponent', () => {
  let component: AiTestComponent;
  let fixture: ComponentFixture<AiTestComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [AiTestComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(AiTestComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
