import { ComponentFixture, TestBed } from '@angular/core/testing';

import { UserStreamComponent } from './user-stream.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { GameService } from '../../../services/game/game.service';

describe('UserStreamComponent', () => {
  let component: UserStreamComponent;
  let fixture: ComponentFixture<UserStreamComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [
        ...COMMON_TEST_PROVIDERS,
        { provide: GameService, useValue: { room: { game: { gameType: 1, active: false } } } },
      ],
      imports: [UserStreamComponent],
      schemas: [NO_ERRORS_SCHEMA],
    }).compileComponents();

    fixture = TestBed.createComponent(UserStreamComponent);
    component = fixture.componentInstance;
    component.player = {
      id: 'p1',
      socketId: 's1',
      name: 'P1',
      turnOrder: 0,
      cameraFlipped: false,
      isTakingTurn: false,
      lifeTotal: 0,
    } as any;
    component.localStream = true;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
