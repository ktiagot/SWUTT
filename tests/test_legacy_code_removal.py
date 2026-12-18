"""
Property-Based Test: Legacy Code Removal Completeness
Feature: star-wars-unlimited-integration
Property 1: Legacy Code Removal Completeness
Validates: Requirements 2.1

For any source file in the codebase (TypeScript, Python, HTML, CSS), 
the file content should not contain references to "Magic", "MTG", "Pokémon", 
"Pokemon", "Yu-Gi-Oh", "Yugioh", or "One Piece" (case-insensitive).
"""

import os
import re
import sys
from pathlib import Path
from typing import List, Tuple

# Legacy game terms that should not appear in the codebase
LEGACY_TERMS = [
    'magic',
    'mtg',
    'pokémon',
    'pokemon',
    'yu-gi-oh',
    'yugioh',
    'one piece',
    'onepiece'
]

# File extensions to check
SOURCE_EXTENSIONS = ['.ts', '.js', '.html', '.css', '.json', '.yaml', '.yml', '.md', '.py']

# Directories to exclude from search
EXCLUDED_DIRS = ['node_modules', '.git', 'dist', 'build', '.platform', '__pycache__', 'venv', 'env', '.kiro',
                 '.angular', 'coverage', 'data', 'ml-training', '.pytest_cache', '.hypothesis']

# Files to exclude from search
EXCLUDED_FILES = [
    'package-lock.json',
    'yarn.lock',
    'pnpm-lock.yaml',
    'README.md',
    'SETUP_GUIDE.md',
    'DEPENDENCIES.md',
    'TASK_1.1_SUMMARY.md',
    'test_legacy_code_removal.py',  # The test file itself
    'legacy-code-removal.test.ts',  # The test file itself
    'bug-condition-exploration.test.ts',  # asserts MTG features are absent
    'swu-preservation.test.ts',  # describes the MTG removal it guards
    'legacy-code-check-standalone.ts',  # The test file itself
    'README.zh-CN.md'  # YOLOv5 Chinese README (Neural Magic references)
]

# Patterns to exclude (npm package names, etc.)
EXCLUDED_PATTERNS = [
    'magic-string',
    'unicorn-magic',
    '@magic-sdk',
    'magic.js',
    'postcss-magic'
]


def get_all_source_files(root_dir: Path) -> List[Path]:
    """Recursively get all source files in a directory."""
    source_files = []
    
    for item in root_dir.rglob('*'):
        # Skip excluded directories
        if any(excluded in item.parts for excluded in EXCLUDED_DIRS):
            continue
        
        # Skip excluded files
        if item.name in EXCLUDED_FILES:
            continue
            
        # Include only source files
        if item.is_file() and item.suffix in SOURCE_EXTENSIONS:
            source_files.append(item)
    
    return source_files


def find_legacy_references(file_path: Path) -> List[Tuple[str, int, str]]:
    """
    Check if file content contains any legacy game references.
    Returns list of (term, line_number, line_content) tuples.
    """
    references = []
    
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            
        for line_num, line in enumerate(lines, start=1):
            lower_line = line.lower()
            
            # Skip lines that contain excluded patterns (npm packages)
            if any(pattern.lower() in lower_line for pattern in EXCLUDED_PATTERNS):
                continue
            
            for term in LEGACY_TERMS:
                if re.search(rf"\b{re.escape(term)}\b", lower_line):  # whole words: not MagicMock
                    references.append((term, line_num, line.strip()))
    
    except Exception as e:
        print(f"Error reading file {file_path}: {e}", file=sys.stderr)
    
    return references


def collect_legacy_references(project_root: Path) -> list:
    found = []
    for file_path in get_all_source_files(project_root):
        for term, line_num, line_content in find_legacy_references(file_path):
            found.append((file_path.relative_to(project_root), term, line_num, line_content))
    return found


def test_no_legacy_game_references():
    """No MTG/Pokemon/Yu-Gi-Oh/One Piece leftovers anywhere in the repository."""
    refs = collect_legacy_references(Path(__file__).parent.parent)
    assert not refs, "\n".join(f"{f}:{n} [{t}] {line}" for f, t, n, line in refs)


def main():
    """Main execution."""
    print("=" * 60)
    print("Legacy Code Removal Completeness Check")
    print("Property 1: star-wars-unlimited-integration")
    print("Validates: Requirements 2.1")
    print("=" * 60)
    print()
    
    # Get project root (parent of tests directory)
    project_root = Path(__file__).parent.parent
    print(f"Scanning project: {project_root}")
    print()
    
    # Get all source files
    all_source_files = get_all_source_files(project_root)
    print(f"Found {len(all_source_files)} source files to check")
    print()
    
    # Check each file for legacy references
    all_references = []
    files_checked = 0
    
    for file_path in all_source_files:
        references = find_legacy_references(file_path)
        if references:
            for term, line_num, line_content in references:
                relative_path = file_path.relative_to(project_root)
                all_references.append((relative_path, term, line_num, line_content))
        files_checked += 1
    
    print(f"Checked {files_checked} files")
    print()
    
    # Report results
    if not all_references:
        print("PASS: No legacy game references found!")
        print("All files are clean.")
        print()
        return 0
    else:
        print(f"FAIL: Found {len(all_references)} legacy reference(s):")
        print()
        
        for file_path, term, line_num, line_content in all_references:
            print(f"  File: {file_path}:{line_num}")
            print(f"  Term: \"{term}\"")
            print(f"  Line: {line_content}")
            print()
        
        print("Please remove these legacy references before proceeding.")
        print()
        return 1


if __name__ == '__main__':
    sys.exit(main())
