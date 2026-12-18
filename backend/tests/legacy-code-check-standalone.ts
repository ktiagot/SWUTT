/**
 * Standalone Legacy Code Removal Check
 * Can be run directly with: npx ts-node tests/legacy-code-check-standalone.ts
 * 
 * Property 1: Legacy Code Removal Completeness
 * Validates: Requirements 2.1
 */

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
const EXCLUDED_DIRS = ['node_modules', '.git', 'dist', 'build', '.platform', 'tests'];

interface LegacyReference {
  file: string;
  term: string;
  line: number;
  content: string;
}

/**
 * Recursively get all source files in a directory
 */
function getAllSourceFiles(dir: string, fileList: string[] = []): string[] {
  try {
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
        if (SOURCE_EXTENSIONS.includes(ext)) {
          fileList.push(filePath);
        }
      }
    });
  } catch (error) {
    console.error(`Error reading directory ${dir}:`, error);
  }

  return fileList;
}

/**
 * Check if file content contains any legacy game references
 */
function findLegacyReferences(filePath: string): LegacyReference[] {
  const references: LegacyReference[] = [];
  
  try {
    const content = fs.readFileSync(filePath, 'utf-8');
    const lines = content.split('\n');

    lines.forEach((line, index) => {
      const lowerLine = line.toLowerCase();
      
      for (const term of LEGACY_TERMS) {
        if (lowerLine.includes(term)) {
          references.push({
            file: filePath,
            term,
            line: index + 1,
            content: line.trim()
          });
        }
      }
    });
  } catch (error) {
    console.error(`Error reading file ${filePath}:`, error);
  }

  return references;
}

/**
 * Main execution
 */
function main() {
  console.log('========================================');
  console.log('Legacy Code Removal Completeness Check');
  console.log('Property 1: star-wars-unlimited-integration');
  console.log('Validates: Requirements 2.1');
  console.log('========================================\n');

  const projectRoot = path.resolve(__dirname, '..');
  console.log(`Scanning project: ${projectRoot}\n`);

  // Get all source files
  const allSourceFiles = getAllSourceFiles(projectRoot);
  console.log(`Found ${allSourceFiles.length} source files to check\n`);

  // Check each file for legacy references
  const allReferences: LegacyReference[] = [];
  let filesChecked = 0;

  allSourceFiles.forEach(filePath => {
    const references = findLegacyReferences(filePath);
    if (references.length > 0) {
      allReferences.push(...references);
    }
    filesChecked++;
  });

  console.log(`Checked ${filesChecked} files\n`);

  // Report results
  if (allReferences.length === 0) {
    console.log('✓ PASS: No legacy game references found!');
    console.log('All files are clean.\n');
    process.exit(0);
  } else {
    console.log(`✗ FAIL: Found ${allReferences.length} legacy reference(s):\n`);
    
    allReferences.forEach(ref => {
      const relativePath = path.relative(projectRoot, ref.file);
      console.log(`  File: ${relativePath}:${ref.line}`);
      console.log(`  Term: "${ref.term}"`);
      console.log(`  Line: ${ref.content}`);
      console.log('');
    });

    console.log('Please remove these legacy references before proceeding.\n');
    process.exit(1);
  }
}

// Run the check
main();
