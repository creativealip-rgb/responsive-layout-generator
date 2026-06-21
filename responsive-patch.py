#!/usr/bin/env python3
"""
responsive-patch.py — Auto-fix common responsive issues in codebases
Usage: python3 responsive-patch.py <directory> [--dry-run] [--rule RULE]

Reads audit results and applies safe auto-fixes:
- Add base grid-cols-* when sm:grid-cols-* missing
- Remove overflow-x-auto from content grids
- Fix card flex direction (flex → flex-col)
- Add sizes attribute to images

Examples:
  python3 responsive-patch.py ./src --dry-run        # Preview changes
  python3 responsive-patch.py ./src                   # Apply fixes
  python3 responsive-patch.py ./src --rule no-mobile-grid  # Fix specific rule
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

# ═══════════════════════════════════════════
# FIX RULES
# ═══════════════════════════════════════════

def fix_no_mobile_grid(line: str) -> tuple[str, str]:
    """Add base grid-cols-* when sm:grid-cols-* is missing."""
    # Pattern: sm:grid-cols-N without preceding grid-cols-*
    match = re.search(r'(className=["\'].*?)sm:grid-cols-(\d+)', line)
    if not match:
        return line, ""

    prefix = match.group(1)
    cols = match.group(2)

    # Check if base grid-cols-* already exists before sm:
    before_sm = prefix
    if 'grid-cols-' in before_sm:
        return line, ""  # Already has base class

    # Check if there's a flex/overflow-x-auto pattern to replace
    # Pattern: "flex gap-4 overflow-x-auto sm:grid sm:grid-cols-N"
    flex_pattern = re.search(r'flex\s+.*?overflow-x-auto\s+sm:grid\s+sm:grid-cols-(\d+)', line)
    if flex_pattern:
        cols = flex_pattern.group(1)
        old = flex_pattern.group(0)
        new = f"grid grid-cols-2 gap-3 lg:grid-cols-{cols}"
        fixed = line.replace(old, new, 1)
        return fixed, f"Replaced flex overflow-x-auto with grid grid-cols-2"

    # Simple case: just add grid-cols-1 before sm:grid-cols
    old = f"sm:grid-cols-{cols}"
    new = f"grid-cols-1 sm:grid-cols-{cols}"
    fixed = line.replace(old, new, 1)
    return fixed, f"Added grid-cols-1 for mobile baseline"

def fix_horizontal_scroll(line: str) -> tuple[str, str]:
    """Remove overflow-x-auto from content grids."""
    # Only fix if it's a grid container, not a carousel
    if 'carousel' in line.lower() or 'scroll-snap' in line.lower():
        return line, ""

    # Pattern: flex ... overflow-x-auto ... with grid-like children
    if 'overflow-x-auto' in line and ('grid' in line or 'flex gap' in line):
        # Remove overflow-x-auto
        fixed = re.sub(r'\s*overflow-x-auto\s*', ' ', line)
        fixed = re.sub(r'\s+', ' ', fixed)  # Clean up double spaces
        return fixed, "Removed overflow-x-auto from content grid"

    return line, ""

def fix_card_flex(line: str) -> tuple[str, str]:
    """Fix card direction: flex → flex-col for cards with sm:flex-col."""
    # Pattern: "flex ... sm:flex-col" → "flex-col ..."
    match = re.search(r'(className=["\'].*?)flex(\s+.*?)sm:flex-col', line)
    if not match:
        return line, ""

    prefix = match.group(1)
    middle = match.group(2)

    # Don't fix if already has flex-col before sm:
    before_sm = prefix + "flex" + middle.split('sm:')[0]
    if 'flex-col' in before_sm:
        return line, ""

    # Replace "flex ... sm:flex-col" with "flex-col ..."
    old = f"flex{middle}sm:flex-col"
    new = f"flex-col{middle.rstrip()} "
    fixed = line.replace(old, new, 1)
    return fixed, "Changed card direction to flex-col (stacked on all sizes)"

def fix_image_sizes(line: str) -> tuple[str, str]:
    """Add sizes attribute to images missing it."""
    if '<img' not in line.lower() and '<Image' not in line:
        return line, ""

    if 'sizes=' in line or 'srcset=' in line or 'fill' in line:
        return line, ""

    # Add sizes before closing >
    if '/>' in line:
        fixed = line.replace('/>', ' sizes="(max-width: 768px) 100vw, 50vw" />', 1)
        return fixed, 'Added sizes="(max-width: 768px) 100vw, 50vw"'

    return line, ""

# ═══════════════════════════════════════════
# RULE REGISTRY
# ═══════════════════════════════════════════

PATCH_RULES = {
    "no-mobile-grid": {
        "description": "Add base grid-cols-* for mobile",
        "pattern": re.compile(r'sm:grid-cols-\d+'),
        "fix": fix_no_mobile_grid,
    },
    "horizontal-scroll-grid": {
        "description": "Remove overflow-x-auto from content grids",
        "pattern": re.compile(r'overflow-x-auto'),
        "fix": fix_horizontal_scroll,
    },
    "card-flex-horizontal": {
        "description": "Fix card flex direction",
        "pattern": re.compile(r'flex.*sm:flex-col'),
        "fix": fix_card_flex,
    },
    "img-no-sizes": {
        "description": "Add sizes attribute to images",
        "pattern": re.compile(r'<[Ii]mg\s|<Image\s'),
        "fix": fix_image_sizes,
    },
}

# ═══════════════════════════════════════════
# PATCHER
# ═══════════════════════════════════════════

FILE_EXTENSIONS = {'.tsx', '.jsx', '.vue', '.svelte', '.html'}

def patch_file(filepath: str, rules: dict, dry_run: bool = True) -> list[dict]:
    """Apply fixes to a single file."""
    changes = []
    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()
    except:
        return changes

    new_lines = []
    modified = False

    for i, line in enumerate(lines):
        original = line
        applied_fixes = []

        for rule_name, rule in rules.items():
            if rule["pattern"].search(line):
                fixed_line, reason = rule["fix"](line)
                if fixed_line != line:
                    line = fixed_line
                    applied_fixes.append({
                        "rule": rule_name,
                        "reason": reason,
                        "original": original.rstrip(),
                        "fixed": line.rstrip(),
                    })

        new_lines.append(line)
        if applied_fixes:
            modified = True
            changes.extend([{
                "file": filepath,
                "line": i + 1,
                **fix,
            } for fix in applied_fixes])

    if modified and not dry_run:
        with open(filepath, 'w') as f:
            f.writelines(new_lines)

    return changes

def patch_directory(directory: str, rules: dict, dry_run: bool = True, exclude: list[str] = None) -> list[dict]:
    """Apply fixes to all source files."""
    exclude = exclude or ['node_modules', '.next', 'dist', 'build', '.git']
    all_changes = []

    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d not in exclude]

        for filename in files:
            if Path(filename).suffix in FILE_EXTENSIONS:
                filepath = os.path.join(root, filename)
                changes = patch_file(filepath, rules, dry_run)
                all_changes.extend(changes)

    return all_changes

# ═══════════════════════════════════════════
# REPORT
# ═══════════════════════════════════════════

def print_report(changes: list[dict], directory: str, dry_run: bool):
    """Print patch report."""
    mode = "DRY RUN" if dry_run else "APPLIED"
    print("=" * 60)
    print(f"🔧 RESPONSIVE AUTO-PATCH — {mode}")
    print("=" * 60)

    if not changes:
        print("\n✅ No auto-fixable issues found!")
        return

    # Group by file
    by_file = {}
    for change in changes:
        rel_path = os.path.relpath(change["file"], directory)
        by_file.setdefault(rel_path, []).append(change)

    total_files = len(by_file)
    total_changes = len(changes)

    print(f"\n📊 {total_changes} fixes across {total_files} files")

    for filepath, file_changes in sorted(by_file.items()):
        print(f"\n📄 {filepath}")
        for change in file_changes:
            print(f"   L{change['line']} [{change['rule']}] {change['reason']}")
            if dry_run:
                print(f"      - {change['original'][:80]}")
                print(f"      + {change['fixed'][:80]}")

    if dry_run:
        print(f"\n💡 Run without --dry-run to apply {total_changes} fixes")
    else:
        print(f"\n✅ Applied {total_changes} fixes! Review changes with git diff.")

# ═══════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Auto-fix responsive issues")
    parser.add_argument("directory", help="Directory to patch")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without applying")
    parser.add_argument("--rule", help="Fix specific rule only")
    parser.add_argument("--exclude", nargs="*", help="Directories to exclude")

    args = parser.parse_args()

    if not os.path.isdir(args.directory):
        print(f"Error: {args.directory} is not a directory", file=sys.stderr)
        sys.exit(1)

    # Select rules
    rules = PATCH_RULES
    if args.rule:
        if args.rule not in PATCH_RULES:
            print(f"Error: Unknown rule '{args.rule}'. Available: {', '.join(PATCH_RULES.keys())}", file=sys.stderr)
            sys.exit(1)
        rules = {args.rule: PATCH_RULES[args.rule]}

    exclude = args.exclude or ['node_modules', '.next', 'dist', 'build', '.git']
    changes = patch_directory(args.directory, rules, args.dry_run, exclude)
    print_report(changes, args.directory, args.dry_run)

if __name__ == "__main__":
    main()
