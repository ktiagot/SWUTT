import { TestBed } from '@angular/core/testing';

import { LoggerService } from './logger.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('LoggerService', () => {
  let service: LoggerService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(LoggerService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
