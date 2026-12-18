import { TestBed } from '@angular/core/testing';

import { CardSearchService } from './card-search.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('CardSearchService', () => {
  let service: CardSearchService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(CardSearchService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
