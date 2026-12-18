/**
 * Bug Condition Exploration Test - MTG Features Present in SWU-Only Application
 * 
 * Property 1: Bug Condition — MTG Features Present in SWU-Only Application
 * 
 * This test asserts the ABSENCE of MTG-specific features from the codebase.
 * On UNFIXED code, this test MUST FAIL — confirming the bug exists.
 * 
 * Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 1.10, 1.11, 1.12, 1.13
 */

import * as fc from 'fast-check';
import * as fs from 'fs';
import * as path from 'path';

// File paths relative to project root
const PROJECT_ROOT = path.resolve(__dirname, '..', '..');
const FRONTEND_IPLAYER_PATH = path.join(PROJECT_ROOT, 'frontend', 'src', 'app', 'interfaces', 'IPlayer.ts');
const FRONTEND_IGAME_PATH = path.join(PROJECT_ROOT, 'frontend', 'src', 'app', 'interfaces', 'IGame.ts');
const BACKEND_IGAME_PATH = path.join(PROJECT_ROOT, 'backend', 'src', 'domain', 'interfaces', 'IGame.ts');
const BACKEND_PLAYER_PATH = path.join(PROJECT_ROOT, 'backend', 'src', 'domain', 'users', 'player.ts');
const LIFE_TOTAL_TEMPLATE_PATH = path.join(PROJECT_ROOT, 'frontend', 'src', 'app', 'components', 'life-total', 'life-total.component.html');

describe('Bug Condition Exploration: MTG Features Present in SWU-Only Application', () => {

  // Read source files once for all tests
  let frontendIPlayerContent: string;
  let frontendIGameContent: string;
  let backendIGameContent: string;
  let backendPlayerContent: string;
  let lifeTotalTemplateContent: string;

  beforeAll(() => {
    frontendIPlayerContent = fs.readFileSync(FRONTEND_IPLAYER_PATH, 'utf-8');
    frontendIGameContent = fs.readFileSync(FRONTEND_IGAME_PATH, 'utf-8');
    backendIGameContent = fs.readFileSync(BACKEND_IGAME_PATH, 'utf-8');
    backendPlayerContent = fs.readFileSync(BACKEND_PLAYER_PATH, 'utf-8');
    lifeTotalTemplateContent = fs.readFileSync(LIFE_TOTAL_TEMPLATE_PATH, 'utf-8');
  });

  /**
   * **Validates: Requirements 1.9**
   * 
   * Property: For any MTG-specific property identifier from the set
   * {poisonTotal, energyTotal, radiationTotal, commanderDamages, commanders, prizeCards, isMonarch, hasCitiesBlessing},
   * the IPlayer interface SHALL NOT contain that property.
   */
  it('IPlayer interface does NOT contain MTG properties', () => {
    const mtgInterfaceProps = [
      'poisonTotal',
      'energyTotal',
      'radiationTotal',
      'commanderDamages',
      'commanders',
      'prizeCards',
      'isMonarch',
      'hasCitiesBlessing',
    ];

    fc.assert(
      fc.property(
        fc.constantFrom(...mtgInterfaceProps),
        (prop: string) => {
          // Assert that the IPlayer interface does NOT contain this MTG property
          const propPattern = new RegExp(`\\b${prop}\\b`);
          const found = propPattern.test(frontendIPlayerContent);
          return !found; // Property holds if MTG prop is NOT found
        }
      ),
      { verbose: true }
    );
  });

  /**
   * **Validates: Requirements 1.10**
   * 
   * Property: For any MTG-specific GameEvent enum value from the set
   * {ModifyPlayerCommanderDamage, SetCommander, ToggleMonarch},
   * the GameEvent enum SHALL NOT contain that value.
   */
  it('GameEvent enum does NOT contain MTG events', () => {
    const mtgGameEvents = [
      'ModifyPlayerCommanderDamage',
      'SetCommander',
      'ToggleMonarch',
    ];

    fc.assert(
      fc.property(
        fc.constantFrom(...mtgGameEvents),
        (eventName: string) => {
          // Check both frontend and backend GameEvent enums
          const eventPattern = new RegExp(`\\b${eventName}\\b`);
          const foundInFrontend = eventPattern.test(frontendIGameContent);
          const foundInBackend = eventPattern.test(backendIGameContent);
          // Property holds if NOT found in either location
          return !foundInFrontend && !foundInBackend;
        }
      ),
      { verbose: true }
    );
  });

  /**
   * **Validates: Requirements 1.11**
   * 
   * Property: For any MTG-specific PlayerProperties enum value from the set
   * {poisonTotal, energyTotal, monarch, citiesBlessing, prizeCards, commanderCastAmount, radiationTotal},
   * the PlayerProperties enum SHALL NOT contain that value.
   */
  it('PlayerProperties enum does NOT contain MTG values', () => {
    const mtgPlayerProperties = [
      'poisonTotal',
      'energyTotal',
      'monarch',
      'citiesBlessing',
      'prizeCards',
      'commanderCastAmount',
      'radiationTotal',
    ];

    fc.assert(
      fc.property(
        fc.constantFrom(...mtgPlayerProperties),
        (propName: string) => {
          // Check both frontend IPlayer.ts and backend IGame.ts for PlayerProperties enum
          const propPattern = new RegExp(`\\b${propName}\\b`);
          const foundInFrontend = propPattern.test(frontendIPlayerContent);
          const foundInBackend = propPattern.test(backendIGameContent);
          // Property holds if NOT found in either location
          return !foundInFrontend && !foundInBackend;
        }
      ),
      { verbose: true }
    );
  });

  /**
   * **Validates: Requirements 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.12, 1.13**
   * 
   * Property: For any MTG-specific UI element identifier from the set
   * {Counters submenu, Modifiers submenu, heart emoji, Monarch icon, Poison, Energy, Rad,
   *  Become Monarch, Cities Blessing, Day/Night},
   * the LifeTotalComponent template SHALL NOT render that element.
   */
  it('LifeTotalComponent template does NOT render MTG UI elements', () => {
    const mtgUIElements = [
      { name: 'Counters submenu', pattern: /components\.lifeTotal\.counters/ },
      { name: 'Modifiers submenu', pattern: /components\.lifeTotal\.modifiers/ },
      { name: 'heart emoji display', pattern: /❤️/ },
      { name: 'Monarch icon', pattern: /player\.isMonarch/ },
      { name: 'Poison counter', pattern: /gamePoisonBottle/ },
      { name: 'Energy counter', pattern: /gamePowerLightning/ },
      { name: 'Radiation counter', pattern: /gameRadioactive/ },
      { name: 'Become Monarch option', pattern: /Become Monarch/ },
      { name: 'Cities Blessing option', pattern: /toggleCitiesBlessing/ },
      { name: 'Day/Night option', pattern: /toggleDayNightCycle/ },
    ];

    fc.assert(
      fc.property(
        fc.constantFrom(...mtgUIElements),
        (element: { name: string; pattern: RegExp }) => {
          // Assert that the template does NOT contain this MTG UI element
          const found = element.pattern.test(lifeTotalTemplateContent);
          return !found; // Property holds if element is NOT found
        }
      ),
      { verbose: true }
    );
  });

  /**
   * **Validates: Requirements 1.9**
   * 
   * Property: For any MTG-specific property or method from the set
   * {isMonarch, hasCitiesBlessing, poisonTotal, energyTotal, radiationTotal, commanderDamages,
   *  commanders, prizeCards, takeCommanderDamage},
   * the Player backend class SHALL NOT contain that property/method.
   */
  it('Player backend class does NOT contain MTG properties or takeCommanderDamage method', () => {
    const mtgPlayerElements = [
      'isMonarch',
      'hasCitiesBlessing',
      'poisonTotal',
      'energyTotal',
      'radiationTotal',
      'commanderDamages',
      'commanders',
      'prizeCards',
      'takeCommanderDamage',
    ];

    fc.assert(
      fc.property(
        fc.constantFrom(...mtgPlayerElements),
        (element: string) => {
          // Assert that the Player class does NOT contain this MTG element
          const elementPattern = new RegExp(`\\b${element}\\b`);
          const found = elementPattern.test(backendPlayerContent);
          return !found; // Property holds if element is NOT found
        }
      ),
      { verbose: true }
    );
  });

  /**
   * **Validates: Requirements 1.8**
   * 
   * Property: The damage display SHALL show a "Damage" label (not heart emoji counting down).
   * On unfixed code, the template uses ❤️ and lifeTotal (counting down) instead of "Damage" (counting up from 0).
   */
  it('damage display shows "Damage" label counting up from 0 (not heart emoji counting down)', () => {
    // Assert: template should NOT contain heart emoji display pattern
    const hasHeartEmoji = /❤️/.test(lifeTotalTemplateContent);
    expect(hasHeartEmoji).toBe(false);

    // Assert: template SHOULD contain a "Damage" label
    const hasDamageLabel = /Damage/i.test(lifeTotalTemplateContent);
    expect(hasDamageLabel).toBe(true);
  });
});
