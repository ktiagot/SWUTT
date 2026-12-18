/**
 * Shared testing providers for Cantina SWU unit tests.
 *
 * Many auto-generated `should create` specs instantiate standalone components
 * or services that transitively depend on HttpClient, TranslateService, the
 * router, and ActivatedRoute. Rather than repeating the same provider list in
 * every spec, import COMMON_TEST_PROVIDERS into the TestBed configuration.
 *
 * Usage:
 *   TestBed.configureTestingModule({
 *     imports: [MyComponent],
 *     providers: [...COMMON_TEST_PROVIDERS],
 *   });
 */
import { Provider, EnvironmentProviders } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';

export const COMMON_TEST_PROVIDERS: (Provider | EnvironmentProviders)[] = [
  provideHttpClient(),
  provideHttpClientTesting(),
  provideRouter([]),
  provideTranslateService(),
];
