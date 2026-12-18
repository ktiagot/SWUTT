import { TestBed } from '@angular/core/testing';

import { TwilioService } from './twilio.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('TwilioService', () => {
  let service: TwilioService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(TwilioService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
