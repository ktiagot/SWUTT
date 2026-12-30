import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { CardIdentifierService } from './card-identifier.service';
import { COMMON_TEST_PROVIDERS } from '../../../testing/test-providers';
import { environment } from '../../../environments/environment';

describe('CardIdentifierService', () => {
  let service: CardIdentifierService;
  let http: HttpTestingController;
  const url = `${environment.cardIdentifierUrl}/classify`;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS, provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(CardIdentifierService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('should be created', () => {
    expect(service).toBeTruthy();
  });

  it('retries a "busy" click once after Retry-After, then succeeds', fakeAsync(() => {
    let result: unknown;
    service.classifyCard(new Blob(['x']), 0.5, 0.5).subscribe((r) => (result = r));

    http.expectOne(url).flush({ detail: 'busy' }, { status: 503, statusText: 'Busy', headers: { 'Retry-After': '2' } });
    tick(1999);
    http.expectNone(url);
    tick(1);
    http.expectOne(url).flush({ detected_card_id: 'abc' });

    expect(result).toEqual(jasmine.objectContaining({ detected_card_id: 'abc' }));
  }));

  it('gives up with the busy error when still busy after the retry', fakeAsync(() => {
    let error: unknown;
    service.classifyCard(new Blob(['x']), 0.5, 0.5).subscribe({ error: (e) => (error = e) });

    http.expectOne(url).flush({ detail: 'busy' }, { status: 503, statusText: 'Busy' });
    tick(3000);
    http.expectOne(url).flush({ detail: 'busy' }, { status: 503, statusText: 'Busy' });

    expect(CardIdentifierService.isBusy(error)).toBeTrue();
  }));

  it('does not retry other errors', () => {
    let error: unknown;
    service.classifyCard(new Blob(['x']), 0.5, 0.5).subscribe({ error: (e) => (error = e) });

    http.expectOne(url).flush({ detail: 'Classifier unavailable' }, { status: 503, statusText: 'Unavailable' });
    http.expectNone(url);

    expect(CardIdentifierService.isBusy(error)).toBeFalse();
  });
});
