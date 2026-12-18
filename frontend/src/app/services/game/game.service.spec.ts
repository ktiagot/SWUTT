import { TestBed } from '@angular/core/testing';

import { GameService } from './game.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('GameService', () => {
  let service: GameService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(GameService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
