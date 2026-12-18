import { TestBed } from '@angular/core/testing';

import { AnalyticsService } from './analytics.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('AnalyticsService', () => {
  let service: AnalyticsService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(AnalyticsService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
