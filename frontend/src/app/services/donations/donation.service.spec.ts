import { TestBed } from '@angular/core/testing';

import { DonationService } from './donation.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';

describe('DonationService', () => {
  let service: DonationService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],});
    service = TestBed.inject(DonationService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
