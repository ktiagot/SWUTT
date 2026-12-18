import { TestBed } from '@angular/core/testing';

import { WebRTCService } from './web-rtc.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('WebRTCService', () => {
  let service: WebRTCService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(WebRTCService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
