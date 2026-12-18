/**
 * Property Test: Nested key naming convention
 *
 * For any translation key in the translation files, it SHALL follow the
 * dot-separated nested structure with at least 2 segments.
 * Example: "index.hero.welcome" has 3 segments (valid), "index" has 1 segment (invalid).
 *
 * **Validates: Requirements 2.3**
 */

import ptBr from '../../../assets/i18n/pt-br.json';
import en from '../../../assets/i18n/en.json';

/**
 * Recursively extracts all fully-qualified dot-separated keys (leaf nodes only)
 * from a nested JSON object.
 */
function extractKeys(obj: Record<string, unknown>, prefix: string = ''): string[] {
  const keys: string[] = [];

  for (const key of Object.keys(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    const value = obj[key];

    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      keys.push(...extractKeys(value as Record<string, unknown>, fullKey));
    } else {
      keys.push(fullKey);
    }
  }

  return keys;
}

describe('Property 2: Nested key naming convention', () => {
  const ptBrKeys = extractKeys(ptBr as Record<string, unknown>);
  const enKeys = extractKeys(en as Record<string, unknown>);
  const allKeys = [...new Set([...ptBrKeys, ...enKeys])].sort();

  it('every translation key SHALL have at least 2 dot-separated segments', () => {
    const violations: string[] = [];

    for (const key of allKeys) {
      const segments = key.split('.');
      if (segments.length < 2) {
        violations.push(`"${key}" has only ${segments.length} segment(s)`);
      }
    }

    expect(violations.length)
      .withContext(
        `Nested key naming convention violation — keys with fewer than 2 segments:\n` +
        violations.map(v => `  - ${v}`).join('\n')
      )
      .toBe(0);
  });

  it('all keys in pt-br.json SHALL follow the dot-separated convention with >= 2 segments', () => {
    for (const key of ptBrKeys) {
      const segments = key.split('.');
      expect(segments.length)
        .withContext(`Key "${key}" in pt-br.json must have at least 2 segments`)
        .toBeGreaterThanOrEqual(2);
    }
  });

  it('all keys in en.json SHALL follow the dot-separated convention with >= 2 segments', () => {
    for (const key of enKeys) {
      const segments = key.split('.');
      expect(segments.length)
        .withContext(`Key "${key}" in en.json must have at least 2 segments`)
        .toBeGreaterThanOrEqual(2);
    }
  });

  it('no key segment SHALL be empty', () => {
    const violations: string[] = [];

    for (const key of allKeys) {
      const segments = key.split('.');
      const hasEmpty = segments.some(s => s.trim() === '');
      if (hasEmpty) {
        violations.push(key);
      }
    }

    expect(violations.length)
      .withContext(
        `Keys with empty segments found:\n` +
        violations.map(v => `  - "${v}"`).join('\n')
      )
      .toBe(0);
  });
});
