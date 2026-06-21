#!/usr/bin/env python3
"""
responsive-audit.py — Scan codebase for responsive issues
Usage: python3 responsive-audit.py <directory> [--fix] [--format text|json|md]

Scans .tsx/.jsx/.vue/.svelte files for common responsive problems:
- Grid without mobile base class
- Horizontal scroll on content grids
- Hidden elements on mobile
- Font sizes too small for mobile
- Missing touch target sizes
- Image optimization issues
- Flex direction issues on cards

Examples:
  python3 responsive-audit.py ./src
  python3 responsive-audit.py ./src --format json --output audit.json
  python3 responsive-audit.py ./src --fix  # auto-fix safe issues
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional

# ═══════════════════════════════════════════
# ISSUE DEFINITIONS
# ═══════════════════════════════════════════

@dataclass
class Issue:
    file: str
    line: int
    column: int
    rule: str
    severity: str  # error, warning, info
    message: str
    suggestion: str
    auto_fixable: bool
    current_code: str
    fixed_code: Optional[str] = None

# ═══════════════════════════════════════════
# RULES
# ═══════════════════════════════════════════

RULES = {
    "no-mobile-grid": {
        "severity": "error",
        "description": "Grid uses sm: prefix without base mobile class",
        "pattern": re.compile(r'sm:grid-cols-\d+'),
        "check": lambda line, m: 'grid-cols-' not in line.split('sm:grid')[0] and 'grid-cols-1' not in line,
        "message": "Grid uses `sm:grid-cols-{n}` without base `grid-cols-*` class. Mobile (<640px) won't have grid layout.",
        "suggestion": "Add base `grid-cols-{n}` class for mobile, or use `grid-cols-1 sm:grid-cols-2`",
    },
    "horizontal-scroll-grid": {
        "severity": "error",
        "description": "Content grid uses overflow-x-auto instead of proper grid",
        "pattern": re.compile(r'overflow-x-auto.*grid|flex.*overflow-x-auto.*gap'),
        "check": lambda line, m: 'carousel' not in line.lower() and 'scroll-snap' not in line,
        "message": "Content grid uses `overflow-x-auto` which creates horizontal scroll on mobile.",
        "suggestion": "Use `grid grid-cols-2` instead of `flex overflow-x-auto` for product/content grids",
    },
    "hidden-mobile": {
        "severity": "warning",
        "description": "Element hidden on mobile with sm:inline-flex",
        "pattern": re.compile(r'hidden\s+sm:(inline-flex|flex|block|inline)'),
        "check": lambda line, m: True,
        "message": "Element uses `hidden sm:{display}` — invisible on mobile. Is this intentional?",
        "suggestion": "Consider making visible on mobile: remove `hidden sm:` prefix, or use responsive sizing instead",
    },
    "card-flex-horizontal": {
        "severity": "warning",
        "description": "Card uses flex (horizontal) with sm:flex-col (stacked on desktop)",
        "pattern": re.compile(r'flex\s+.*sm:flex-col'),
        "check": lambda line, m: 'flex-col' not in line.split('sm:')[0],
        "message": "Card uses `flex` (horizontal) on mobile, `sm:flex-col` (stacked) on desktop. This is backwards for product cards.",
        "suggestion": "Use `flex-col` (stacked) on all sizes. Image + text side-by-side is too cramped on 375px.",
    },
    "small-font": {
        "severity": "warning",
        "description": "Font size below 14px on mobile",
        "pattern": re.compile(r'text-\[([0-9]+)px\]|text-xs|text-\[([0-9]+)\.?[0-9]*rem\]'),
        "check": lambda line, m: _check_font_size(m),
        "message": "Font size may be too small for mobile readability.",
        "suggestion": "Use minimum 14px (text-sm) for body text, 16px (text-base) for primary content",
    },
    "missing-touch-target": {
        "severity": "info",
        "description": "Button/link may have small touch target",
        "pattern": re.compile(r'<(button|a|Link)\s[^>]*(size-[3-5]|p-1\b|p-1\.5\b|text-xs)'),
        "check": lambda line, m: 'aria-label' not in line and 'hidden' not in line,
        "message": "Element may have touch target < 44px. Hard to tap on mobile.",
        "suggestion": "Add min-w-[44px] min-h-[44px] or increase padding to p-2.5+",
    },
    "img-no-sizes": {
        "severity": "warning",
        "description": "Image without sizes attribute",
        "pattern": re.compile(r'<[Ii]mg\s|<Image\s'),
        "check": lambda line, m: 'sizes=' not in line and 'srcset=' not in line and 'fill' not in line,
        "message": "Image missing `sizes` attribute. Browser may download oversized images on mobile.",
        "suggestion": "Add sizes=\"(max-width: 768px) 100vw, 50vw\" or appropriate value",
    },
    "table-no-responsive": {
        "severity": "warning",
        "description": "Table without mobile fallback",
        "pattern": re.compile(r'<table'),
        "check": lambda line, m: True,
        "message": "Table detected. Ensure it has horizontal scroll wrapper or card view for mobile.",
        "suggestion": "Wrap in `<div className=\"overflow-x-auto\">` or use card view on mobile",
    },
    "fixed-width": {
        "severity": "warning",
        "description": "Fixed width that may break on mobile",
        "pattern": re.compile(r'w-\[([0-9]+)px\]|w-([6-9][0-9]|w-[1-9][0-9]{2,})'),
        "check": lambda line, m: _check_fixed_width(m),
        "message": "Fixed width element may overflow on mobile screens.",
        "suggestion": "Use max-w-*, min-w-*, or responsive width classes",
    },
    "modal-centered-mobile": {
        "severity": "info",
        "description": "Centered modal may be too wide on mobile",
        "pattern": re.compile(r'max-w-(lg|xl|2xl|3xl|4xl).*mx-auto'),
        "check": lambda line, m: 'hidden' not in line,
        "message": "Large centered modal/container. Consider using full-width on mobile.",
        "suggestion": "Add `w-full md:max-w-lg` or use bottom sheet on mobile",
    },
}

def _check_font_size(match):
    """Check if font size is below 14px."""
    groups = match.groups()
    if groups[0]:
        return int(groups[0]) < 14
    if groups[1]:
        return float(groups[1]) < 0.875  # 14px = 0.875rem
    # text-xs = 12px
    if 'text-xs' in match.group(0):
        return True
    return False

def _check_fixed_width(match):
    """Check if fixed width is too large for mobile."""
    groups = match.groups()
    if groups[0]:
        return int(groups[0]) > 350
    return False

# ═══════════════════════════════════════════
# SCANNER
# ═══════════════════════════════════════════

FILE_EXTENSIONS = {'.tsx', '.jsx', '.vue', '.svelte', '.html'}

def scan_file(filepath: str) -> list[Issue]:
    """Scan a single file for responsive issues."""
    issues = []
    try:
        with open(filepath, 'r', errors='ignore') as f:
            lines = f.readlines()
    except:
        return issues

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith('//') or stripped.startswith('#'):
            continue

        for rule_name, rule in RULES.items():
            for match in rule["pattern"].finditer(stripped):
                try:
                    if rule["check"](stripped, match):
                        # Get column position
                        col = match.start() + 1

                        # Get surrounding context
                        current_code = stripped

                        issues.append(Issue(
                            file=filepath,
                            line=i,
                            column=col,
                            rule=rule_name,
                            severity=rule["severity"],
                            message=rule["message"],
                            suggestion=rule["suggestion"],
                            auto_fixable=False,
                            current_code=current_code,
                        ))
                except:
                    continue

    return issues

def scan_directory(directory: str, exclude: list[str] = None) -> list[Issue]:
    """Scan all source files in directory."""
    exclude = exclude or ['node_modules', '.next', 'dist', 'build', '.git', '__pycache__']
    all_issues = []

    for root, dirs, files in os.walk(directory):
        # Skip excluded directories
        dirs[:] = [d for d in dirs if d not in exclude]

        for filename in files:
            if Path(filename).suffix in FILE_EXTENSIONS:
                filepath = os.path.join(root, filename)
                issues = scan_file(filepath)
                all_issues.extend(issues)

    return all_issues

# ═══════════════════════════════════════════
# REPORT
# ═══════════════════════════════════════════

def format_text(issues: list[Issue], directory: str) -> str:
    """Format issues as colored text output."""
    if not issues:
        return "✅ No responsive issues found!"

    lines = []
    lines.append("=" * 60)
    lines.append("📱 RESPONSIVE AUDIT REPORT")
    lines.append("=" * 60)

    # Summary
    errors = sum(1 for i in issues if i.severity == "error")
    warnings = sum(1 for i in issues if i.severity == "warning")
    infos = sum(1 for i in issues if i.severity == "info")

    lines.append(f"\n📊 SUMMARY")
    lines.append(f"   🔴 Errors:   {errors}")
    lines.append(f"   🟡 Warnings: {warnings}")
    lines.append(f"   🔵 Info:     {infos}")
    lines.append(f"   📁 Files:    {len(set(i.file for i in issues))}")

    # Score
    score = max(0, 100 - (errors * 15) - (warnings * 5) - (infos * 1))
    grade = 'A' if score >= 90 else 'B' if score >= 75 else 'C' if score >= 60 else 'D' if score >= 40 else 'F'
    lines.append(f"\n🏆 RESPONSIVE SCORE: {score}/100 (Grade: {grade})")

    # Group by file
    by_file = {}
    for issue in issues:
        rel_path = os.path.relpath(issue.file, directory)
        by_file.setdefault(rel_path, []).append(issue)

    for filepath, file_issues in sorted(by_file.items()):
        lines.append(f"\n📄 {filepath}")
        for issue in sorted(file_issues, key=lambda x: x.line):
            icon = {"error": "🔴", "warning": "🟡", "info": "🔵"}[issue.severity]
            lines.append(f"   {icon} L{issue.line}:{issue.column} [{issue.rule}]")
            lines.append(f"      {issue.message}")
            lines.append(f"      💡 {issue.suggestion}")
            if issue.current_code:
                code_preview = issue.current_code[:100]
                lines.append(f"      📝 {code_preview}")

    # Recommendations
    lines.append(f"\n{'=' * 60}")
    lines.append("🎯 TOP RECOMMENDATIONS")
    lines.append("=" * 60)

    rule_counts = {}
    for issue in issues:
        rule_counts[issue.rule] = rule_counts.get(issue.rule, 0) + 1

    for rule, count in sorted(rule_counts.items(), key=lambda x: -x[1])[:5]:
        lines.append(f"   • {RULES[rule]['description']} ({count} occurrences)")

    return "\n".join(lines)

def format_json(issues: list[Issue], directory: str) -> str:
    """Format issues as JSON."""
    data = {
        "summary": {
            "total": len(issues),
            "errors": sum(1 for i in issues if i.severity == "error"),
            "warnings": sum(1 for i in issues if i.severity == "warning"),
            "info": sum(1 for i in issues if i.severity == "info"),
            "files": len(set(i.file for i in issues)),
        },
        "issues": [asdict(i) for i in issues],
    }
    return json.dumps(data, indent=2)

def format_markdown(issues: list[Issue], directory: str) -> str:
    """Format issues as Markdown report."""
    if not issues:
        return "# ✅ No responsive issues found!"

    lines = []
    lines.append("# 📱 Responsive Audit Report\n")

    errors = sum(1 for i in issues if i.severity == "error")
    warnings = sum(1 for i in issues if i.severity == "warning")
    infos = sum(1 for i in issues if i.severity == "info")
    score = max(0, 100 - (errors * 15) - (warnings * 5) - (infos * 1))
    grade = 'A' if score >= 90 else 'B' if score >= 75 else 'C' if score >= 60 else 'D' if score >= 40 else 'F'

    lines.append(f"## Summary\n")
    lines.append(f"| Metric | Count |")
    lines.append(f"|---|---|")
    lines.append(f"| 🔴 Errors | {errors} |")
    lines.append(f"| 🟡 Warnings | {warnings} |")
    lines.append(f"| 🔵 Info | {infos} |")
    lines.append(f"| 📁 Files affected | {len(set(i.file for i in issues))} |")
    lines.append(f"| 🏆 Score | **{score}/100** (Grade: {grade}) |\n")

    by_file = {}
    for issue in issues:
        rel_path = os.path.relpath(issue.file, directory)
        by_file.setdefault(rel_path, []).append(issue)

    for filepath, file_issues in sorted(by_file.items()):
        lines.append(f"### `{filepath}`\n")
        for issue in sorted(file_issues, key=lambda x: x.line):
            icon = {"error": "🔴", "warning": "🟡", "info": "🔵"}[issue.severity]
            lines.append(f"- {icon} **L{issue.line}** `[{issue.rule}]` — {issue.message}")
            lines.append(f"  - 💡 {issue.suggestion}")
        lines.append("")

    return "\n".join(lines)

# ═══════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Scan codebase for responsive issues")
    parser.add_argument("directory", help="Directory to scan")
    parser.add_argument("--format", choices=["text", "json", "md"], default="text", help="Output format")
    parser.add_argument("--output", "-o", help="Output file (default: stdout)")
    parser.add_argument("--exclude", nargs="*", help="Directories to exclude")
    parser.add_argument("--severity", choices=["error", "warning", "info"], help="Filter by minimum severity")

    args = parser.parse_args()

    if not os.path.isdir(args.directory):
        print(f"Error: {args.directory} is not a directory", file=sys.stderr)
        sys.exit(1)

    exclude = args.exclude or ['node_modules', '.next', 'dist', 'build', '.git']
    issues = scan_directory(args.directory, exclude)

    # Filter by severity
    if args.severity:
        severity_order = {"error": 0, "warning": 1, "info": 2}
        min_level = severity_order[args.severity]
        issues = [i for i in issues if severity_order[i.severity] <= min_level]

    # Format output
    if args.format == "json":
        output = format_json(issues, args.directory)
    elif args.format == "md":
        output = format_markdown(issues, args.directory)
    else:
        output = format_text(issues, args.directory)

    # Write output
    if args.output:
        with open(args.output, 'w') as f:
            f.write(output)
        print(f"✅ Report saved to {args.output}")
    else:
        print(output)

if __name__ == "__main__":
    main()
