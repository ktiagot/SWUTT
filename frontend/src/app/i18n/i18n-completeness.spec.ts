/**
 * i18n Completeness Tests
 *
 * Validates:
 * - Requirement 8.4: PT-BR translations exist for all keys referenced by Game_Page essential controls
 * - Requirement 8.5: No English-only fallback values in pt-br.json
 * - Requirement 10.5: No "Table Stream" values in translation files
 */

import enTranslations from '../../assets/i18n/en.json';
import ptBrTranslations from '../../assets/i18n/pt-br.json';

/**
 * Recursively flattens a nested object into dot-notation keys.
 * e.g., { a: { b: "val" } } => { "a.b": "val" }
 */
function flattenKeys(obj: Record<string, unknown>, prefix = ''): Record<string, string> {
  const result: Record<string, string> = {};

  for (const key of Object.keys(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    const value = obj[key];

    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      Object.assign(result, flattenKeys(value as Record<string, unknown>, fullKey));
    } else {
      result[fullKey] = String(value);
    }
  }

  return result;
}

describe('i18n Completeness', () => {
  let enFlat: Record<string, string>;
  let ptBrFlat: Record<string, string>;

  beforeAll(() => {
    enFlat = flattenKeys(enTranslations as unknown as Record<string, unknown>);
    ptBrFlat = flattenKeys(ptBrTranslations as unknown as Record<string, unknown>);
  });

  describe('Key parity', () => {
    it('every key in en.json should have a corresponding entry in pt-br.json', () => {
      const missingInPtBr = Object.keys(enFlat).filter((key) => !(key in ptBrFlat));

      expect(missingInPtBr)
        .withContext(`Keys present in en.json but missing in pt-br.json:\n${missingInPtBr.join('\n')}`)
        .toEqual([]);
    });

    it('every key in pt-br.json should have a corresponding entry in en.json', () => {
      const missingInEn = Object.keys(ptBrFlat).filter((key) => !(key in enFlat));

      expect(missingInEn)
        .withContext(`Keys present in pt-br.json but missing in en.json:\n${missingInEn.join('\n')}`)
        .toEqual([]);
    });
  });

  describe('No English-only fallback values in pt-br.json', () => {
    // Allowlist of values that legitimately match between EN and PT-BR:
    // - Proper nouns and brand names
    // - Technical terms commonly used in Portuguese without translation
    // - URLs, emails, single characters, symbols
    // - Numbers and format strings
    // - Short universal tokens (HP, etc.)
    const allowlist = new Set([
      'Blast', // Twin Suns counter names (kept in English)
      'Plan',
      'Email',
      'Layout',
      'HP',
      'Griefing',
      '✕',
      '0s',
      'Star Wars Unlimited',
      'Premier',
      // Official SWU format names (not translated in PT-BR)
      'Eternal',
      'Twin Suns',
      'base',
      'Base',
    ]);

    // Patterns that should be allowed (regex-based)
    const allowlistPatterns: RegExp[] = [
      /^\d+$/, // Pure numbers
      /^{{.*}}$/, // Pure interpolation tokens like {{name}}
      /^https?:\/\//, // URLs
      /^[a-z]$/i, // Single characters
      /^\W$/, // Single non-word characters (symbols)
      /^\(.*\)$/, // Parenthetical shortcuts like (ctrl+q)
    ];

    it('pt-br.json values should differ from en.json values (with reasonable exceptions)', () => {
      const identicalValues: string[] = [];

      for (const key of Object.keys(ptBrFlat)) {
        if (!(key in enFlat)) continue;

        const enValue = enFlat[key];
        const ptBrValue = ptBrFlat[key];

        if (enValue === ptBrValue) {
          // Check if value is in the allowlist
          if (allowlist.has(enValue)) continue;

          // Check if value matches any allowlist pattern
          if (allowlistPatterns.some((pattern) => pattern.test(enValue))) continue;

          identicalValues.push(`${key}: "${enValue}"`);
        }
      }

      expect(identicalValues)
        .withContext(
          `These pt-br.json values are identical to their en.json counterparts (possible untranslated strings):\n${identicalValues.join('\n')}`,
        )
        .toEqual([]);
    });
  });

  describe('No "Table Stream" references', () => {
    it('no value in en.json should contain "Table Stream" (case-insensitive)', () => {
      const tableStreamKeys: string[] = [];

      for (const [key, value] of Object.entries(enFlat)) {
        if (value.toLowerCase().includes('table stream')) {
          tableStreamKeys.push(`${key}: "${value}"`);
        }
      }

      expect(tableStreamKeys)
        .withContext(`en.json values containing "Table Stream":\n${tableStreamKeys.join('\n')}`)
        .toEqual([]);
    });

    it('no value in pt-br.json should contain "Table Stream" (case-insensitive)', () => {
      const tableStreamKeys: string[] = [];

      for (const [key, value] of Object.entries(ptBrFlat)) {
        if (value.toLowerCase().includes('table stream')) {
          tableStreamKeys.push(`${key}: "${value}"`);
        }
      }

      expect(tableStreamKeys)
        .withContext(`pt-br.json values containing "Table Stream":\n${tableStreamKeys.join('\n')}`)
        .toEqual([]);
    });
  });
});
