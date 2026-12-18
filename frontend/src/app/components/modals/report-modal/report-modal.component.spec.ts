import { ComponentFixture, TestBed } from '@angular/core/testing';

import { ReportModalComponent } from './report-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('ReportModalComponent', () => {
  let component: ReportModalComponent;
  let fixture: ComponentFixture<ReportModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [ReportModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(ReportModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
