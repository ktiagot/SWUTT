/**
 * Property Test: No forbidden content in translation values
 *
 * **Validates: Requirements 8.2, 9.1, 9.2, 9.3**
 *
 * For any string value in the translation files, it SHALL NOT contain references to:
 * "Commander" (as game format), "Standard" (as game format), "Modern" (as game format),
 * "Lorcana", "Poison" (as game mechanic), "Monarch", "Cities Blessing",
 * "Energy" (as game mechanic), "Prize Cards", or "Commander Damage".
 */

import ptBr from '../../../assets/i18n/pt-br.json';
import en from '../../../assets/i18n/en.json';

describe('Property 6: No forbidden content in translation values', () => {
  /**
   * Known exceptions: keys that currently contain terms that match patterns
   * but are legacy/intentional and tracked separately for cleanup.
   */
  const KNOWN_EXCEPTIONS: Set<string> = new Set([]);

  /**
   * Forbidden patterns with word-boundary matching.
   * Each entry has:
   * - pattern: regex to match
   * - label: human-readable description of what's being detected
   * - exclude: optional regex to exclude false positives (e.g., "industry-standard")
   */
  const FORBIDDEN_PATTERNS: Array<{
    pattern: RegExp;
    label: string;
    exclude?: RegExp;
  }> = [
    {
      pattern: /\bCommander\s+Damage\b/i,
      label: 'Commander Damage',
    },
    {
      pattern: /\bCommander\b/i,
      label: 'Commander (game format)',
      exclude: /\bCommander\s+Damage\b/i, // handled above
    },
    {
      pattern: /\bStandard\b/i,
      label: 'Standard (game format)',
      // Exclude compound words like "industry-standard"
      exclude: /\bindustry[- ]standard\b/i,
    },
    {
      pattern: /\bModern\b/i,
      label: 'Modern (game format)',
    },
    {
      pattern: /\bLorcana\b/i,
      label: 'Lorcana',
    },
    {
      pattern: /\bPoison\b/i,
      label: 'Poison (game mechanic)',
    },
    {
      pattern: /\bMonarch\b/i,
      label: 'Monarch',
    },
    {
      pattern: /\bCities\s+Blessing\b/i,
      label: 'Cities Blessing',
    },
    {
      pattern: /\bPrize\s+Cards?\b/i,
      label: 'Prize Cards',
    },
    {
      pattern: /\bEnergy\b/i,
      label: 'Energy (game mechanic)',
      // Exclude contexts where energy is used in non-mechanic sense
      // e.g., "energy efficiency", "energy saving", "renewable energy"
      exclude: /\benergy\s+(efficien|sav|consum|renew|sector|industr|sourc|cost|usage)/i,
    },
  ];

  /**
   * Recursively extracts all string values from a nested object,
   * returning tuples of [keyPath, value].
   */
  function extractAllStrings(obj: unknown, prefix: string = ''): Array<[string, string]> {
    const results: Array<[string, string]> = [];

    if (obj === null || obj === undefined) {
      return results;
    }

    if (typeof obj === 'string') {
      results.push([prefix, obj]);
      return results;
    }

    if (typeof obj === 'object') {
      for (const [key, value] of Object.entries(obj as Record<string, unknown>)) {
        const fullKey = prefix ? `${prefix}.${key}` : key;
        results.push(...extractAllStrings(value, fullKey));
      }
    }

    return results;
  }

  /**
   * Checks a single value against all forbidden patterns.
   * Returns list of violations found.
   */
  function checkForbiddenContent(
    value: string,
    keyPath: string,
  ): Array<{ keyPath: string; matched: string; label: string }> {
    const violations: Array<{ keyPath: string; matched: string; label: string }> = [];

    if (KNOWN_EXCEPTIONS.has(keyPath)) {
      return violations;
    }

    for (const { pattern, label, exclude } of FORBIDDEN_PATTERNS) {
      const match = value.match(pattern);
      if (match) {
        // Check if this match is excluded by the false-positive exclusion pattern
        if (exclude && exclude.test(value)) {
          continue;
        }
        violations.push({
          keyPath,
          matched: match[0],
          label,
        });
      }
    }

    return violations;
  }

  describe('pt-br.json', () => {
    const allStrings = extractAllStrings(ptBr);

    it('should have extracted translation strings', () => {
      expect(allStrings.length).toBeGreaterThan(0);
    });

    it('should not contain forbidden game references in any translation value', () => {
      const allViolations: Array<{ keyPath: string; matched: string; label: string }> = [];

      for (const [keyPath, value] of allStrings) {
        const violations = checkForbiddenContent(value, keyPath);
        allViolations.push(...violations);
      }

      expect(allViolations.length).toBe(
        0,
        allViolations.length > 0
          ? `Found ${allViolations.length} forbidden content violation(s) in pt-br.json:\n` +
              allViolations.map((v) => `  Key: "${v.keyPath}" | Found: "${v.matched}" (${v.label})`).join('\n')
          : '',
      );
    });
  });

  describe('en.json', () => {
    const allStrings = extractAllStrings(en);

    it('should have extracted translation strings', () => {
      expect(allStrings.length).toBeGreaterThan(0);
    });

    it('should not contain forbidden game references in any translation value', () => {
      const allViolations: Array<{ keyPath: string; matched: string; label: string }> = [];

      for (const [keyPath, value] of allStrings) {
        const violations = checkForbiddenContent(value, keyPath);
        allViolations.push(...violations);
      }

      expect(allViolations.length).toBe(
        0,
        allViolations.length > 0
          ? `Found ${allViolations.length} forbidden content violation(s) in en.json:\n` +
              allViolations.map((v) => `  Key: "${v.keyPath}" | Found: "${v.matched}" (${v.label})`).join('\n')
          : '',
      );
    });
  });

  describe('both language files combined', () => {
    it('should have no forbidden content across all translation values', () => {
      const allViolations: Array<{ file: string; keyPath: string; matched: string; label: string }> = [];

      const ptBrStrings = extractAllStrings(ptBr);
      for (const [keyPath, value] of ptBrStrings) {
        const violations = checkForbiddenContent(value, keyPath);
        for (const v of violations) {
          allViolations.push({ file: 'pt-br.json', ...v });
        }
      }

      const enStrings = extractAllStrings(en);
      for (const [keyPath, value] of enStrings) {
        const violations = checkForbiddenContent(value, keyPath);
        for (const v of violations) {
          allViolations.push({ file: 'en.json', ...v });
        }
      }

      expect(allViolations.length).toBe(
        0,
        allViolations.length > 0
          ? `Found ${allViolations.length} forbidden content violation(s) across translation files:\n` +
              allViolations
                .map((v) => `  [${v.file}] Key: "${v.keyPath}" | Found: "${v.matched}" (${v.label})`)
                .join('\n')
          : '',
      );
    });
  });
});
