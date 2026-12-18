import { TestBed } from '@angular/core/testing';

import { UserService } from './user.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('UserService', () => {
  let service: UserService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(UserService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
