/**
 * Property-Based Test: Legacy Code Removal Completeness
 * Feature: star-wars-unlimited-integration
 * Property 1: Legacy Code Removal Completeness
 * Validates: Requirements 2.1
 * 
 * For any source file in the codebase (TypeScript, Python, HTML, CSS), 
 * the file content should not contain references to "Magic", "MTG", "Pokémon", 
 * "Pokemon", "Yu-Gi-Oh", "Yugioh", or "One Piece" (case-insensitive).
 * 
 * Excludes: Documentation files, spec files (.kiro/specs/), test files (tests/),
 * and lock files which may legitimately reference legacy games for context.
 */

import * as fc from 'fast-check';
import * as fs from 'fs';
import * as path from 'path';

// Legacy game terms that should not appear in the codebase
const LEGACY_TERMS = [
  'magic',
  'mtg',
  'pokémon',
  'pokemon',
  'yu-gi-oh',
  'yugioh',
  'one piece',
  'onepiece'
];

// File extensions to check
const SOURCE_EXTENSIONS = ['.ts', '.js', '.html', '.css', '.json', '.yaml', '.yml', '.md'];

// Directories to exclude from search
const EXCLUDED_DIRS = ['node_modules', '.git', 'dist', 'build', '.platform', '.kiro', 'tests'];

// Files to exclude from search (documentation and setup files)
const EXCLUDED_FILES = [
  'README.md',
  'SETUP_GUIDE.md',
  'DEPENDENCIES.md',
  'SETUP_CHECKLIST.md',
  'VALIDATION_CHECKLIST.md',
  'TEST_RESULTS.md',
  'TASK_1.1_SUMMARY.md',
  'package-lock.json',
  'yarn.lock',
  'pnpm-lock.yaml',
  'test_legacy_code_removal.py',
  'legacy-code-removal.test.ts',
  'legacy-code-check-standalone.ts',
  'README.zh-CN.md'  // YOLOv5 Chinese README
];

// Patterns to exclude (npm package names, etc.)
const EXCLUDED_PATTERNS = [
  /magic-string/i,           // npm package
  /unicorn-magic/i,          // npm package
  /@magic-sdk/i,             // npm package
  /magic\.js/i,              // npm package
  /postcss-magic/i,          // npm package
];

/**
 * Recursively get all source files in a directory
 */
function getAllSourceFiles(dir: string, fileList: string[] = []): string[] {
  const files = fs.readdirSync(dir);

  files.forEach(file => {
    const filePath = path.join(dir, file);
    const stat = fs.statSync(filePath);

    if (stat.isDirectory()) {
      // Skip excluded directories
      if (!EXCLUDED_DIRS.includes(file)) {
        getAllSourceFiles(filePath, fileList);
      }
    } else {
      // Include only source files
      const ext = path.extname(file);
      const fileName = path.basename(file);
      
      // Skip excluded files
      if (EXCLUDED_FILES.includes(fileName)) {
        return;
      }
      
      if (SOURCE_EXTENSIONS.includes(ext)) {
        fileList.push(filePath);
      }
    }
  });

  return fileList;
}

/**
 * Check if file content contains any legacy game references
 */
function containsLegacyReferences(filePath: string): { hasLegacy: boolean; term?: string; line?: number } {
  const content = fs.readFileSync(filePath, 'utf-8');
  const lines = content.split('\n');
  const lowerContent = content.toLowerCase();

  for (const term of LEGACY_TERMS) {
    if (lowerContent.includes(term)) {
      // Check if this is an excluded pattern (npm package name, etc.)
      const isExcludedPattern = EXCLUDED_PATTERNS.some(pattern => pattern.test(content));
      if (isExcludedPattern) {
        continue;
      }

      // Find the line number
      const lineIndex = lines.findIndex(line => {
        const lowerLine = line.toLowerCase();
        if (!lowerLine.includes(term)) return false;
        
        // Check if this specific line matches an excluded pattern
        return !EXCLUDED_PATTERNS.some(pattern => pattern.test(line));
      });
      
      if (lineIndex >= 0) {
        return {
          hasLegacy: true,
          term,
          line: lineIndex + 1
        };
      }
    }
  }

  return { hasLegacy: false };
}

describe('Property 1: Legacy Code Removal Completeness', () => {
  const projectRoot = path.resolve(__dirname, '..');
  let allSourceFiles: string[];

  beforeAll(() => {
    // Get all source files once before running tests
    allSourceFiles = getAllSourceFiles(projectRoot);
    console.log(`Found ${allSourceFiles.length} source files to check`);
  });

  test('no legacy game references in any source file', () => {
    fc.assert(
      fc.property(
        fc.constantFrom(...allSourceFiles),
        (filePath) => {
          const result = containsLegacyReferences(filePath);
          
          if (result.hasLegacy) {
            console.error(`Legacy reference found in ${filePath}:`);
            console.error(`  Term: "${result.term}" at line ${result.line}`);
          }

          return !result.hasLegacy;
        }
      ),
      { 
        numRuns: Math.min(allSourceFiles.length, 100),
        verbose: true
      }
    );
  });

  test('comprehensive check: all files are clean', () => {
    const filesWithLegacy: Array<{ file: string; term: string; line: number }> = [];

    allSourceFiles.forEach(filePath => {
      const result = containsLegacyReferences(filePath);
      if (result.hasLegacy) {
        filesWithLegacy.push({
          file: path.relative(projectRoot, filePath),
          term: result.term!,
          line: result.line!
        });
      }
    });

    if (filesWithLegacy.length > 0) {
      console.error('\nFiles with legacy references:');
      filesWithLegacy.forEach(({ file, term, line }) => {
        console.error(`  - ${file}:${line} contains "${term}"`);
      });
    }

    expect(filesWithLegacy).toHaveLength(0);
  });
});
