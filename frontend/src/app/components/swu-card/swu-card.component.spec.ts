import { ComponentFixture, TestBed } from '@angular/core/testing';
import { SwuCardComponent } from './swu-card.component';
import { ISWUCard, SWUCardType, SWUAspect, SWURarity, SWUArena } from '../../interfaces/swu-card.interface';

describe('SwuCardComponent', () => {
  let component: SwuCardComponent;
  let fixture: ComponentFixture<SwuCardComponent>;

  const mockCard: ISWUCard = {
    id: 'test-card-1',
    name: 'Luke Skywalker',
    subtitle: 'Jedi Knight',
    type: SWUCardType.Unit,
    aspects: [SWUAspect.Heroism, SWUAspect.Vigilance],
    cost: 5,
    power: 4,
    hp: 5,
    traits: ['Jedi', 'Force'],
    abilities: ['When Played: Draw a card'],
    set: 'SOR',
    set_name: 'Spark of Rebellion',
    rarity: SWURarity.Legendary,
    collector_number: '001',
    image_uris: {
      small: 'https://example.com/small.jpg',
      normal: 'https://example.com/normal.jpg',
      large: 'https://example.com/large.jpg',
    },
    arena: SWUArena.Ground,
    unique: true,
  };

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SwuCardComponent],
    }).compileComponents();

    fixture = TestBed.createComponent(SwuCardComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  describe('imageUrl', () => {
    it('should return normal image URL when available', () => {
      component.card = mockCard;
      expect(component.imageUrl()).toBe('https://example.com/normal.jpg');
    });

    it('should return large image URL when normal is not available', () => {
      const cardWithoutNormal = { ...mockCard, image_uris: { ...mockCard.image_uris, normal: '' } };
      component.card = cardWithoutNormal;
      expect(component.imageUrl()).toBe('https://example.com/large.jpg');
    });

    it('should return small image URL when normal and large are not available', () => {
      const cardWithOnlySmall = {
        ...mockCard,
        image_uris: { small: 'https://example.com/small.jpg', normal: '', large: '' },
      };
      component.card = cardWithOnlySmall;
      expect(component.imageUrl()).toBe('https://example.com/small.jpg');
    });

    it('should return empty string when card is null', () => {
      component.card = null;
      expect(component.imageUrl()).toBe('');
    });

    it('should return empty string when no image URIs are available', () => {
      const cardWithoutImages = { ...mockCard, image_uris: { small: '', normal: '', large: '' } };
      component.card = cardWithoutImages;
      expect(component.imageUrl()).toBe('');
    });
  });

  describe('delete functionality', () => {
    it('should emit delete event when delete is clicked', () => {
      spyOn(component.deleteClicked, 'emit');
      component.onDeleteClicked();
      expect(component.deleteClicked.emit).toHaveBeenCalled();
    });

    it('should return true for hasDeleteHandler when delete is observed', () => {
      component.deleteClicked.subscribe(() => {});
      expect(component.hasDeleteHandler).toBe(true);
    });

    it('should return false for hasDeleteHandler when delete is not observed', () => {
      expect(component.hasDeleteHandler).toBe(false);
    });
  });

  describe('image loading', () => {
    it('should set loadingCard to false on image load', () => {
      component.loadingCard = true;
      component.onImageLoad();
      expect(component.loadingCard).toBe(false);
    });

    it('should start with loadingCard as true', () => {
      expect(component.loadingCard).toBe(true);
    });
  });

  describe('aspect colors', () => {
    it('should return correct color for Heroism', () => {
      expect(component.getAspectColor(SWUAspect.Heroism)).toBe('#E8E4D8');
    });

    it('should return correct color for Villainy', () => {
      expect(component.getAspectColor(SWUAspect.Villainy)).toBe('#2A2B31');
    });

    it('should return correct color for Aggression', () => {
      expect(component.getAspectColor(SWUAspect.Aggression)).toBe('#D9364F');
    });

    it('should return correct color for Vigilance', () => {
      expect(component.getAspectColor(SWUAspect.Vigilance)).toBe('#2F7FE0');
    });

    it('should return correct color for Command', () => {
      expect(component.getAspectColor(SWUAspect.Command)).toBe('#2EAA5C');
    });

    it('should return correct color for Cunning', () => {
      expect(component.getAspectColor(SWUAspect.Cunning)).toBe('#E0B23A');
    });

    it('should return default color for unknown aspect', () => {
      expect(component.getAspectColor('Unknown' as SWUAspect)).toBe('#8A94A3');
    });
  });

  describe('card type icons', () => {
    it('should return correct icon for Unit', () => {
      expect(component.getCardTypeIcon(SWUCardType.Unit)).toBe('⚔️');
    });

    it('should return correct icon for Leader', () => {
      expect(component.getCardTypeIcon(SWUCardType.Leader)).toBe('👑');
    });

    it('should return correct icon for Event', () => {
      expect(component.getCardTypeIcon(SWUCardType.Event)).toBe('⚡');
    });

    it('should return correct icon for Upgrade', () => {
      expect(component.getCardTypeIcon(SWUCardType.Upgrade)).toBe('⬆️');
    });

    it('should return correct icon for Base', () => {
      expect(component.getCardTypeIcon(SWUCardType.Base)).toBe('🏰');
    });

    it('should return empty string for unknown type', () => {
      expect(component.getCardTypeIcon('Unknown' as SWUCardType)).toBe('');
    });
  });

  describe('popup positioning', () => {
    it('should calculate popup position on mouse enter', () => {
      const mockEvent = {
        clientX: 500,
        clientY: 300,
      } as MouseEvent;

      component.onMouseEnter(mockEvent);

      expect(component.popupStyle).toBeDefined();
      expect(component.popupStyle.left).toBeDefined();
      expect(component.popupStyle.top).toBeDefined();
    });

    it('should position popup to the right of cursor by default', () => {
      const mockEvent = {
        clientX: 100,
        clientY: 100,
      } as MouseEvent;

      component.hoverMinDistance = 50;
      component.onMouseEnter(mockEvent);

      const leftValue = parseInt(component.popupStyle.left);
      expect(leftValue).toBeGreaterThan(100);
    });

    it('should position popup to the left if not enough space on right', () => {
      spyOn(window, 'innerWidth').and.returnValue(600);

      const mockEvent = {
        clientX: 500,
        clientY: 100,
      } as MouseEvent;

      component.onMouseEnter(mockEvent);

      const leftValue = parseInt(component.popupStyle.left);
      expect(leftValue).toBeLessThan(500);
    });

    it('should respect maximum right margin', () => {
      spyOn(window, 'innerWidth').and.returnValue(1000);

      const mockEvent = {
        clientX: 800,
        clientY: 100,
      } as MouseEvent;

      component.maximumRightMargin = 200;
      component.onMouseEnter(mockEvent);

      const leftValue = parseInt(component.popupStyle.left);
      expect(leftValue).toBeLessThanOrEqual(1000 - 427 - 200);
    });

    it('should adjust top position if popup would go below viewport', () => {
      spyOn(window, 'innerHeight').and.returnValue(700);

      const mockEvent = {
        clientX: 100,
        clientY: 650,
      } as MouseEvent;

      component.onMouseEnter(mockEvent);

      const topValue = parseInt(component.popupStyle.top);
      expect(topValue).toBeLessThanOrEqual(700 - 600);
    });

    it('should not position popup above viewport', () => {
      const mockEvent = {
        clientX: 100,
        clientY: 50,
      } as MouseEvent;

      component.onMouseEnter(mockEvent);

      const topValue = parseInt(component.popupStyle.top);
      expect(topValue).toBeGreaterThanOrEqual(10);
    });
  });

  describe('input properties', () => {
    it('should have default showPopup as true', () => {
      expect(component.showPopup).toBe(true);
    });

    it('should have default maximumRightMargin as 0', () => {
      expect(component.maximumRightMargin).toBe(0);
    });

    it('should have default hoverMinDistance as 50', () => {
      expect(component.hoverMinDistance).toBe(50);
    });

    it('should accept card input', () => {
      component.card = mockCard;
      expect(component.card).toEqual(mockCard);
    });
  });
});
