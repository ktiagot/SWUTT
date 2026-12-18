import { TestBed } from '@angular/core/testing';

import { RoomListService } from './room-list.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('RoomListService', () => {
  let service: RoomListService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(RoomListService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
