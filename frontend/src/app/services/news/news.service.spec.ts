import { TestBed } from '@angular/core/testing';

import { NewsService } from './news.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('NewsService', () => {
  let service: NewsService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(NewsService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
