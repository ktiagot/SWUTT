import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CoinFlipperComponent } from './coin-flipper.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('CoinFlipperComponent', () => {
  let component: CoinFlipperComponent;
  let fixture: ComponentFixture<CoinFlipperComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [CoinFlipperComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(CoinFlipperComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
