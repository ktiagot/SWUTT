import { ComponentFixture, TestBed } from '@angular/core/testing';

import { BarGraphComponent } from './bar-graph.component';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('BarGraphComponent', () => {
  let component: BarGraphComponent;
  let fixture: ComponentFixture<BarGraphComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [BarGraphComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(BarGraphComponent);
    component = fixture.componentInstance;
    component.id = 'barGraphTest';
    component.seriesName = 'Test';
    component.xAxis = ['A', 'B'];
    component.yAxis = [1, 2];
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
