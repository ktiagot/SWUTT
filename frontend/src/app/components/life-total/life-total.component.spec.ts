import { ComponentFixture, TestBed } from '@angular/core/testing';

import { LifeTotalComponent } from './life-total.component';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('LifeTotalComponent', () => {
  let component: LifeTotalComponent;
  let fixture: ComponentFixture<LifeTotalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [LifeTotalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(LifeTotalComponent);
    component = fixture.componentInstance;
    component.player = { lifeTotal: 0, hasInitiative: false, name: 'P1' } as any;
    component.modifyCallback = () => {};
    component.editable = true;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
