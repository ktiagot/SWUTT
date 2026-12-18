import { TestBed } from '@angular/core/testing';

import { CardIdentifierService } from './card-identifier.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('CardIdentifierService', () => {
  let service: CardIdentifierService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
    });
    service = TestBed.inject(CardIdentifierService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
