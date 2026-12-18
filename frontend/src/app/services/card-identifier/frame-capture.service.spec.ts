import { TestBed } from '@angular/core/testing';
import { FrameCaptureService } from './frame-capture.service';
import { CardIdentifierService } from './card-identifier.service';
import { HttpClientTestingModule } from '@angular/common/http/testing';

describe('FrameCaptureService', () => {
  let service: FrameCaptureService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpClientTestingModule],
      providers: [CardIdentifierService],
    });
    service = TestBed.inject(FrameCaptureService);
  });

  it('should be created', () => {
    expect(service).toBeTruthy();
  });
});
