#!/usr/bin/env python3
"""
responsive-gen.py — Generate responsive layouts from any URL
Usage: python3 responsive-gen.py <url> [--output ./output] [--format tailwind|css|all]

Examples:
  python3 responsive-gen.py https://example.com
  python3 responsive-gen.py https://example.com --output ./my-output --format css
  python3 responsive-gen.py https://example.com --viewport mobile
"""

import argparse
import json
import os
import re
import sys
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime

# ═══════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════

BREAKPOINTS = {
    "mobile": {"width": 375, "height": 812, "label": "Mobile (<768px)"},
    "tablet": {"width": 768, "height": 1024, "label": "Tablet (768-1023px)"},
    "desktop": {"width": 1440, "height": 900, "label": "Desktop (1024px+)"},
}

TAILWIND_BREAKPOINTS = {
    "sm": "640px",
    "md": "768px",
    "lg": "1024px",
    "xl": "1280px",
    "2xl": "1536px",
}

# ═══════════════════════════════════════════
# BROWSERLESS CLIENT
# ═══════════════════════════════════════════

def get_api_key():
    """Get Browserless API key from env or config file."""
    # 1. Environment variable
    key = os.environ.get("BROWSERLESS_API_KEY")
    if key:
        return key
    
    # 2. Config file locations
    config_paths = [
        Path.home() / ".hermes" / "credentials" / "browserless.json",
        Path.home() / ".config" / "responsive-gen" / "browserless.json",
        Path(".env"),
    ]
    
    for path in config_paths:
        if path.exists():
            try:
                with open(path) as f:
                    if path.suffix == ".json":
                        data = json.load(f)
                        return data.get("api_key")
                    else:
                        # .env file
                        for line in f:
                            if line.startswith("BROWSERLESS_API_KEY="):
                                return line.split("=", 1)[1].strip().strip('"').strip("'")
            except:
                continue
    
    return None

def screenshot_url(url, width, height, api_key, output_path):
    """Take screenshot via Browserless."""
    data = json.dumps({
        "url": url,
        "options": {
            "viewport": {"width": width, "height": height},
            "fullPage": True
        }
    }).encode()
    
    req = urllib.request.Request(
        f"https://chrome.browserless.io/screenshot?token={api_key}",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        with open(output_path, "wb") as f:
            f.write(resp.read())
        return True
    except urllib.error.HTTPError as e:
        print(f"  ❌ Browserless error: {e.code} {e.reason}")
        return False
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False

def fetch_html(url, api_key):
    """Fetch rendered HTML via Browserless /content."""
    data = json.dumps({
        "url": url,
        "waitForTimeout": 5000
    }).encode()
    
    req = urllib.request.Request(
        f"https://chrome.browserless.io/content?token={api_key}",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        return resp.read().decode("utf-8", errors="ignore")
    except:
        return None

# ═══════════════════════════════════════════
# LAYOUT ANALYSIS
# ═══════════════════════════════════════════

def analyze_html(html):
    """Analyze HTML structure to detect layout patterns."""
    analysis = {
        "has_sidebar": False,
        "has_nav": False,
        "has_hero": False,
        "has_grid": False,
        "has_footer": False,
        "grid_cols": 1,
        "nav_type": "horizontal",
        "sections": [],
    }
    
    html_lower = html.lower()
    
    # Detect sidebar
    if re.search(r'<(aside|nav)[^>]*class="[^"]*sidebar', html_lower):
        analysis["has_sidebar"] = True
    
    # Detect navigation
    if re.search(r'<(nav|header)[^>]*class="[^"]*nav', html_lower):
        analysis["has_nav"] = True
    
    # Detect hero/banner
    if re.search(r'class="[^"]*hero|class="[^"]*banner', html_lower):
        analysis["has_hero"] = True
    
    # Detect grid columns
    grid_match = re.search(r'grid-cols-(\d+)', html_lower)
    if grid_match:
        analysis["has_grid"] = True
        analysis["grid_cols"] = int(grid_match.group(1))
    
    # Detect footer
    if re.search(r'<footer', html_lower):
        analysis["has_footer"] = True
    
    # Detect sections
    sections = re.findall(r'<section[^>]*>', html_lower)
    analysis["sections"] = [f"section_{i+1}" for i in range(len(sections))]
    
    return analysis

def detect_layout_type(html):
    """Detect what type of layout this page uses."""
    html_lower = html.lower()
    
    patterns = {
        "dashboard": [r'sidebar', r'dashboard', r'stat-card', r'chart'],
        "ecommerce": [r'product', r'cart', r'price', r'add-to-cart'],
        "blog": [r'article', r'post', r'blog', r'author'],
        "landing": [r'hero', r'cta', r'pricing', r'feature'],
        "form": [r'<form', r'input', r'submit'],
        "settings": [r'settings', r'profile', r'account'],
    }
    
    scores = {}
    for layout_type, pattern_list in patterns.items():
        score = sum(1 for p in pattern_list if re.search(p, html_lower))
        if score > 0:
            scores[layout_type] = score
    
    if scores:
        return max(scores, key=scores.get)
    return "generic"

# ═══════════════════════════════════════════
# CODE GENERATION
# ═══════════════════════════════════════════

def generate_responsive_decisions(analysis, layout_type):
    """Generate responsive layout decisions."""
    decisions = []
    
    # Navigation
    if analysis["has_nav"]:
        decisions.append({
            "element": "Navigation",
            "mobile": "Hamburger menu → slide-in drawer",
            "tablet": "Horizontal nav, compact",
            "desktop": "Full horizontal nav with search",
        })
    
    # Sidebar
    if analysis["has_sidebar"]:
        decisions.append({
            "element": "Sidebar",
            "mobile": "Hidden → hamburger drawer overlay",
            "tablet": "Collapsed icon rail (64px)",
            "desktop": "Full sidebar (240px)",
        })
    
    # Hero
    if analysis["has_hero"]:
        decisions.append({
            "element": "Hero Section",
            "mobile": "Stacked (text above, image below), centered",
            "tablet": "Stacked, wider text",
            "desktop": "Side-by-side (text left, image right)",
        })
    
    # Grid
    if analysis["has_grid"]:
        cols = analysis["grid_cols"]
        decisions.append({
            "element": "Content Grid",
            "mobile": "1 column (stacked)",
            "tablet": "2 columns" if cols >= 3 else "1-2 columns",
            "desktop": f"{cols} columns",
        })
    
    # Footer
    if analysis["has_footer"]:
        decisions.append({
            "element": "Footer",
            "mobile": "Stacked sections",
            "tablet": "2-column grid",
            "desktop": "3-4 column grid",
        })
    
    # Generic content area
    decisions.append({
        "element": "Content Area",
        "mobile": "Full width, 16px padding",
        "tablet": "Full width, 24px padding",
        "desktop": "Max 1280px centered, 32px padding",
    })
    
    decisions.append({
        "element": "Typography",
        "mobile": "H1: 28px, Body: 16px",
        "tablet": "H1: 36px, Body: 16px",
        "desktop": "H1: 48px, Body: 16px",
    })
    
    return decisions

def generate_tailwind_code(analysis, layout_type):
    """Generate Tailwind responsive code."""
    code_sections = []
    
    # Navigation
    if analysis["has_nav"]:
        code_sections.append("""## Navigation
```html
<!-- Mobile: hamburger + logo + icons -->
<!-- Desktop: full nav + search -->
<header class="sticky top-0 z-50 bg-white border-b">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
    <div class="flex items-center justify-between h-14 lg:h-16">
      <!-- Mobile hamburger -->
      <button class="lg:hidden p-2 -ml-2" aria-label="Menu">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/>
        </svg>
      </button>

      <!-- Logo -->
      <a href="/" class="text-xl font-bold">Logo</a>

      <!-- Search (hidden on mobile) -->
      <div class="hidden sm:flex flex-1 max-w-md mx-4 lg:mx-8">
        <input type="search" placeholder="Search..." class="w-full h-9 px-4 text-sm border rounded-full">
      </div>

      <!-- Nav links (desktop only) -->
      <nav class="hidden lg:flex items-center gap-6">
        <a href="#" class="text-sm text-gray-600 hover:text-gray-900">Link 1</a>
        <a href="#" class="text-sm text-gray-600 hover:text-gray-900">Link 2</a>
      </nav>

      <!-- Actions -->
      <div class="flex items-center gap-2">
        <button class="sm:hidden p-2" aria-label="Search">🔍</button>
        <a href="#" class="bg-blue-600 text-white text-sm px-3 py-1.5 rounded-lg">CTA</a>
      </div>
    </div>
  </div>
</header>
```""")
    
    # Sidebar
    if analysis["has_sidebar"]:
        code_sections.append("""## Sidebar Layout
```html
<div class="min-h-screen">
  <!-- Mobile sidebar overlay -->
  <aside class="fixed inset-0 z-40 lg:hidden" id="sidebar-overlay">
    <div class="fixed inset-0 bg-gray-600/75"></div>
    <div class="fixed inset-y-0 left-0 w-64 bg-white shadow-xl transform -translate-x-full" id="mobile-sidebar">
      <!-- Sidebar content -->
    </div>
  </aside>

  <!-- Desktop sidebar -->
  <aside class="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col lg:bg-white lg:border-r">
    <!-- Sidebar content -->
  </aside>

  <!-- Main content -->
  <div class="lg:pl-64">
    <main class="p-4 sm:p-6 lg:p-8">
      <!-- Page content -->
    </main>
  </div>
</div>
```""")
    
    # Hero
    if analysis["has_hero"]:
        code_sections.append("""## Hero Section
```html
<section class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 lg:py-16">
  <!-- Stacked mobile → side-by-side desktop -->
  <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 lg:gap-12 items-center">
    <div class="text-center lg:text-left">
      <h1 class="text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight">
        Headline
      </h1>
      <p class="mt-4 text-lg text-gray-600 max-w-xl mx-auto lg:mx-0">
        Subtitle text
      </p>
      <div class="mt-8 flex flex-col sm:flex-row gap-4 justify-center lg:justify-start">
        <a href="#" class="bg-blue-600 text-white px-6 py-3 rounded-lg font-semibold text-center">Primary CTA</a>
        <a href="#" class="border border-gray-300 px-6 py-3 rounded-lg font-semibold text-center">Secondary CTA</a>
      </div>
    </div>
    <div class="order-first lg:order-last">
      <img src="hero.png" alt="Hero" class="w-full rounded-xl shadow-lg">
    </div>
  </div>
</section>
```""")
    
    # Grid
    if analysis["has_grid"]:
        cols = analysis["grid_cols"]
        code_sections.append(f"""## Content Grid
```html
<!-- 1-col mobile → 2-col tablet → {cols}-col desktop -->
<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-{cols} gap-4 sm:gap-6">
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 1</div>
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 2</div>
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 3</div>
  <!-- More items... -->
</div>
```""")
    
    # Footer
    if analysis["has_footer"]:
        code_sections.append("""## Footer
```html
<footer class="bg-gray-900 text-gray-300">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 lg:py-12">
    <!-- Logo + description -->
    <div class="mb-8">
      <a href="/" class="text-xl font-bold text-white">Logo</a>
      <p class="mt-2 text-sm text-gray-400 max-w-md">Description</p>
    </div>

    <!-- 1-col mobile → 2-col tablet → 3-col desktop -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-8">
      <nav>
        <h3 class="text-sm font-semibold text-white mb-3">Section 1</h3>
        <ul class="space-y-2 text-sm">
          <li><a href="#" class="hover:text-white transition">Link 1</a></li>
          <li><a href="#" class="hover:text-white transition">Link 2</a></li>
        </ul>
      </nav>
      <!-- More sections... -->
    </div>
  </div>
</footer>
```""")
    
    # General responsive utilities
    code_sections.append("""## Responsive Utilities
```css
/* Hide on mobile, show on desktop */
.hidden lg:block

/* Show on mobile, hide on desktop */
lg:hidden

/* Responsive padding */
px-4 sm:px-6 lg:px-8

/* Responsive text */
text-2xl sm:text-3xl lg:text-4xl

/* Responsive gap */
gap-4 sm:gap-6 lg:gap-8

/* Responsive grid */
grid-cols-1 sm:grid-cols-2 lg:grid-cols-3

/* Touch-friendly mobile targets */
min-h-[44px] min-w-[44px]
```""")
    
    return "\n\n".join(code_sections)

def generate_css_code(analysis):
    """Generate pure CSS responsive code."""
    css = """/* ═══════════════════════════════════════════
   Responsive Layout — Auto-generated
   Generated: {date}
   ═══════════════════════════════════════════ */

/* ── Base (Mobile-first) ── */
.container {{
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 16px;
}}

.grid {{
  display: grid;
  grid-template-columns: 1fr;
  gap: 12px;
}}
""".format(date=datetime.now().strftime("%Y-%m-%d %H:%M"))
    
    if analysis["has_nav"]:
        css += """
/* ── Navigation ── */
.nav-desktop { display: none; }
.nav-mobile-toggle { display: block; }

@media (min-width: 1024px) {
  .nav-desktop { display: flex; }
  .nav-mobile-toggle { display: none; }
}
"""
    
    if analysis["has_sidebar"]:
        css += """
/* ── Sidebar ── */
.sidebar { display: none; }
.sidebar-overlay { display: block; }

@media (min-width: 1024px) {
  .sidebar { display: flex; width: 256px; position: fixed; }
  .sidebar-overlay { display: none; }
  .main-content { margin-left: 256px; }
}
"""
    
    cols = analysis.get("grid_cols", 3)
    css += f"""
/* ── Grid ── */
@media (min-width: 640px) {{
  .grid {{ grid-template-columns: repeat(2, 1fr); gap: 16px; }}
}}

@media (min-width: 1024px) {{
  .grid {{ grid-template-columns: repeat({cols}, 1fr); gap: 24px; }}
}}

/* ── Typography ── */
h1 {{ font-size: 1.75rem; /* 28px */ }}

@media (min-width: 768px) {{
  h1 {{ font-size: 2.25rem; /* 36px */ }}
}}

@media (min-width: 1024px) {{
  h1 {{ font-size: 3rem; /* 48px */ }}
}}

/* ── Spacing ── */
.section {{ padding: 32px 0; }}

@media (min-width: 768px) {{
  .section {{ padding: 48px 0; }}
}}

@media (min-width: 1024px) {{
  .section {{ padding: 64px 0; }}
}}

/* ── Touch Targets (Mobile) ── */
@media (max-width: 767px) {{
  button, a[class*="btn"], [role="button"] {{
    min-height: 44px;
    min-width: 44px;
  }}
}}
"""
    
    return css

# ═══════════════════════════════════════════
# MARKDOWN OUTPUT
# ═══════════════════════════════════════════

def generate_spec_md(url, analysis, layout_type, decisions):
    """Generate full responsive spec in Markdown."""
    lines = []
    lines.append(f"# Responsive Layout Spec")
    lines.append(f"")
    lines.append(f"> Generated from: `{url}`")
    lines.append(f"> Layout type: **{layout_type}**")
    lines.append(f"> Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"")
    lines.append(f"---")
    lines.append(f"")
    lines.append(f"## Breakpoints")
    lines.append(f"")
    lines.append(f"| Name | Min Width | Target | Tailwind |")
    lines.append(f"|---|---|---|---|")
    lines.append(f"| sm | 640px | Mobile landscape | `sm:` |")
    lines.append(f"| md | 768px | Tablet | `md:` |")
    lines.append(f"| lg | 1024px | Desktop | `lg:` |")
    lines.append(f"| xl | 1280px | Large desktop | `xl:` |")
    lines.append(f"")
    lines.append(f"## Responsive Decisions")
    lines.append(f"")
    lines.append(f"| Element | 📱 Mobile | 📟 Tablet | 💻 Desktop |")
    lines.append(f"|---|---|---|---|")
    for d in decisions:
        lines.append(f"| {d['element']} | {d['mobile']} | {d['tablet']} | {d['desktop']} |")
    lines.append(f"")
    lines.append(f"## Layout Analysis")
    lines.append(f"")
    lines.append(f"- **Has Navigation:** {'✅' if analysis['has_nav'] else '❌'}")
    lines.append(f"- **Has Sidebar:** {'✅' if analysis['has_sidebar'] else '❌'}")
    lines.append(f"- **Has Hero:** {'✅' if analysis['has_hero'] else '❌'}")
    lines.append(f"- **Has Grid:** {'✅' if analysis['has_grid'] else '❌'} ({analysis['grid_cols']} columns)")
    lines.append(f"- **Has Footer:** {'✅' if analysis['has_footer'] else '❌'}")
    lines.append(f"- **Sections:** {len(analysis['sections'])}")
    lines.append(f"")
    
    return "\n".join(lines)

# ═══════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Generate responsive layouts from any URL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://example.com
  %(prog)s https://example.com --output ./my-output
  %(prog)s https://example.com --format css
  %(prog)s https://example.com --no-screenshot
        """
    )
    parser.add_argument("url", help="URL to analyze")
    parser.add_argument("--output", "-o", default="./output", help="Output directory (default: ./output)")
    parser.add_argument("--format", "-f", choices=["tailwind", "css", "all"], default="all", help="Output format")
    parser.add_argument("--no-screenshot", action="store_true", help="Skip screenshots (HTML analysis only)")
    parser.add_argument("--api-key", help="Browserless API key (overrides env/config)")
    
    args = parser.parse_args()
    
    # Get API key
    api_key = args.api_key or get_api_key()
    if not api_key and not args.no_screenshot:
        print("❌ No Browserless API key found!")
        print("   Set BROWSERLESS_API_KEY env var, or use --api-key flag")
        print("   Or create ~/.config/responsive-gen/browserless.json")
        print("   Free key: https://www.browserless.io/sign-up")
        sys.exit(1)
    
    # Create output directory
    domain = re.sub(r'[^a-zA-Z0-9]', '-', re.sub(r'https?://', '', args.url).split('/')[0])
    output_dir = Path(args.output) / domain
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"═══════════════════════════════════════════")
    print(f"🔄 Responsive Layout Generator")
    print(f"═══════════════════════════════════════════")
    print(f"URL: {args.url}")
    print(f"Output: {output_dir}")
    print()
    
    # Step 1: Fetch HTML
    print("📥 Fetching HTML...")
    html = None
    if api_key:
        html = fetch_html(args.url, api_key)
    
    if not html:
        print("  ⚠️  Could not fetch HTML, using basic analysis")
        html = "<html><body></body></html>"
    else:
        print(f"  ✅ HTML fetched ({len(html)} bytes)")
    
    # Step 2: Analyze layout
    print()
    print("🔍 Analyzing layout...")
    analysis = analyze_html(html)
    layout_type = detect_layout_type(html)
    print(f"  ✅ Layout type: {layout_type}")
    print(f"  ✅ Sections: {len(analysis['sections'])}")
    print(f"  ✅ Grid columns: {analysis['grid_cols']}")
    
    # Step 3: Generate decisions
    print()
    print("📋 Generating responsive decisions...")
    decisions = generate_responsive_decisions(analysis, layout_type)
    print(f"  ✅ {len(decisions)} decisions generated")
    
    # Step 4: Take screenshots
    if not args.no_screenshot and api_key:
        print()
        print("📸 Taking screenshots...")
        for name, bp in BREAKPOINTS.items():
            path = output_dir / f"screenshot-{name}.png"
            print(f"  📱 {bp['label']}...", end=" ")
            if screenshot_url(args.url, bp["width"], bp["height"], api_key, path):
                print(f"✅ ({path.name})")
            else:
                print("❌ failed")
    
    # Step 5: Generate code
    print()
    print("💻 Generating code...")
    
    # Always generate spec.md
    spec_md = generate_spec_md(args.url, analysis, layout_type, decisions)
    (output_dir / "spec.md").write_text(spec_md)
    print(f"  ✅ spec.md")
    
    # Generate based on format
    if args.format in ["tailwind", "all"]:
        tailwind = generate_tailwind_code(analysis, layout_type)
        (output_dir / "tailwind.md").write_text(tailwind)
        print(f"  ✅ tailwind.md")
    
    if args.format in ["css", "all"]:
        css = generate_css_code(analysis)
        (output_dir / "responsive.css").write_text(css)
        print(f"  ✅ responsive.css")
    
    # Save analysis JSON
    (output_dir / "analysis.json").write_text(json.dumps({
        "url": args.url,
        "layout_type": layout_type,
        "analysis": analysis,
        "decisions": decisions,
        "generated_at": datetime.now().isoformat(),
    }, indent=2))
    print(f"  ✅ analysis.json")
    
    # Step 6: Summary
    print()
    print("═══════════════════════════════════════════")
    print("✅ DONE!")
    print("═══════════════════════════════════════════")
    print(f"📁 Output: {output_dir}/")
    for f in sorted(output_dir.iterdir()):
        size = f.stat().st_size
        print(f"   {f.name} ({size:,} bytes)")
    print()
    print("📋 Responsive Decisions:")
    for d in decisions:
        print(f"   {d['element']}:")
        print(f"      📱 {d['mobile']}")
        print(f"      📟 {d['tablet']}")
        print(f"      💻 {d['desktop']}")

if __name__ == "__main__":
    main()
