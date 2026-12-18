import { ComponentFixture, TestBed } from '@angular/core/testing';

import { ReportUserModalComponent } from './report-user-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('ReportUserModalComponent', () => {
  let component: ReportUserModalComponent;
  let fixture: ComponentFixture<ReportUserModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [ReportUserModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(ReportUserModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
