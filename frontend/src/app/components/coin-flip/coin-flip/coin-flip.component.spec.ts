import { ComponentFixture, TestBed } from '@angular/core/testing';

import { CoinFlipComponent } from './coin-flip.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';
import { GameService } from '../../../services/game/game.service';

describe('CoinFlipComponent', () => {
  let component: CoinFlipComponent;
  let fixture: ComponentFixture<CoinFlipComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [
        ...COMMON_TEST_PROVIDERS,
        { provide: GameService, useValue: { room: { game: { coinImagePathPrefix: 'coin' } } } },
      ],
      imports: [CoinFlipComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(CoinFlipComponent);
    component = fixture.componentInstance;
    component.result = 'heads';
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
