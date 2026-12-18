import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SidebarGameInfoComponent } from './sidebar-game-info.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';
import { GameService } from '../../../services/game/game.service';

describe('SidebarGameInfoComponent', () => {
  let component: SidebarGameInfoComponent;
  let fixture: ComponentFixture<SidebarGameInfoComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [
        ...COMMON_TEST_PROVIDERS,
        {
          provide: GameService,
          useValue: { room: { name: 'Test Room', game: { name: 'SWU', startedAt: new Date() } } },
        },
      ],
      imports: [SidebarGameInfoComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(SidebarGameInfoComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
