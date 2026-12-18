import { ComponentFixture, TestBed } from '@angular/core/testing';

import { SoundEffectModalComponent } from './sound-effect-modal.component';
import { COMMON_TEST_PROVIDERS } from '../../../../testing/test-providers';

describe('SoundEffectModalComponent', () => {
  let component: SoundEffectModalComponent;
  let fixture: ComponentFixture<SoundEffectModalComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      providers: [...COMMON_TEST_PROVIDERS],
      imports: [SoundEffectModalComponent]
    })
    .compileComponents();

    fixture = TestBed.createComponent(SoundEffectModalComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
