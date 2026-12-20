/**
 * Property Test: Translation key parity between language files
 *
 * For any translation key present in pt-br.json, that same key SHALL exist
 * in en.json, and vice versa — the set of keys in both files must be identical.
 *
 * **Validates: Requirements 2.5**
 */

import ptBr from '../../../assets/i18n/pt-br.json';
import en from '../../../assets/i18n/en.json';
import es from '../../../assets/i18n/es.json';

/**
 * Recursively extracts all dot-separated keys from a nested JSON object.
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

describe('Property 1: Translation key parity between language files', () => {
  const ptBrKeys = extractKeys(ptBr as Record<string, unknown>).sort();
  const enKeys = extractKeys(en as Record<string, unknown>).sort();

  it('es.json SHALL have the same keys as en.json', () => {
    const esKeys = extractKeys(es as Record<string, unknown>).sort();
    expect(esKeys).withContext('es.json and en.json keys differ').toEqual(enKeys);
  });

  it('pt-br.json and en.json SHALL have identical sets of translation keys', () => {
    const ptBrSet = new Set(ptBrKeys);
    const enSet = new Set(enKeys);

    const missingInEn = ptBrKeys.filter((k) => !enSet.has(k));
    const missingInPtBr = enKeys.filter((k) => !ptBrSet.has(k));

    if (missingInEn.length > 0 || missingInPtBr.length > 0) {
      let message = 'Translation key parity violation:\n';
      if (missingInEn.length > 0) {
        message += `  Keys in pt-br.json missing from en.json: ${JSON.stringify(missingInEn)}\n`;
      }
      if (missingInPtBr.length > 0) {
        message += `  Keys in en.json missing from pt-br.json: ${JSON.stringify(missingInPtBr)}\n`;
      }
      fail(message);
    }

    expect(ptBrKeys.length).toBe(enKeys.length);
  });

  it('every key in pt-br.json SHALL exist in en.json', () => {
    const enSet = new Set(enKeys);
    for (const key of ptBrKeys) {
      expect(enSet.has(key)).withContext(`Key "${key}" exists in pt-br.json but is missing from en.json`).toBeTrue();
    }
  });

  it('every key in en.json SHALL exist in pt-br.json', () => {
    const ptBrSet = new Set(ptBrKeys);
    for (const key of enKeys) {
      expect(ptBrSet.has(key)).withContext(`Key "${key}" exists in en.json but is missing from pt-br.json`).toBeTrue();
    }
  });

  it('both files SHALL have the same total number of leaf keys', () => {
    expect(ptBrKeys.length).toBe(enKeys.length);
  });
});
