import { ComponentFixture, TestBed } from '@angular/core/testing';

import { GameLogModalComponent } from './game-log-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';
import { GameService } from '../../../services/game/game.service';

describe('GameLogModalComponent', () => {
  let component: GameLogModalComponent;
  let fixture: ComponentFixture<GameLogModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [
        ...COMMON_TEST_PROVIDERS,
        { provide: GameService, useValue: { room: { history: [], name: 'Test Room' } } },
      ],
      imports: [GameLogModalComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(GameLogModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
