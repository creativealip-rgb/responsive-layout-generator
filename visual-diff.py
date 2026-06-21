#!/usr/bin/env python3
"""
responsive-visual-diff.py — Compare before/after screenshots at multiple viewports
Usage: python3 responsive-visual-diff.py <url> [--before <screenshot>] [--output ./output]

Takes screenshots at mobile (375px), tablet (768px), desktop (1440px) viewports
and generates a comparison report.

Examples:
  python3 responsive-visual-diff.py https://example.com
  python3 responsive-visual-diff.py https://example.com --output ./comparison
"""

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime

VIEWPORTS = {
    "mobile": {"width": 375, "height": 812, "label": "Mobile (375px)"},
    "tablet": {"width": 768, "height": 1024, "label": "Tablet (768px)"},
    "desktop": {"width": 1440, "height": 900, "label": "Desktop (1440px)"},
}

def get_api_key():
    """Get Browserless API key."""
    key = os.environ.get("BROWSERLESS_API_KEY")
    if key:
        return key

    config_paths = [
        Path.home() / ".hermes" / "credentials" / "browserless.json",
    ]

    for path in config_paths:
        if path.exists():
            try:
                with open(path) as f:
                    data = json.load(f)
                    return data.get("api_key")
            except:
                continue
    return None

def take_screenshot(url, width, height, api_key, output_path):
    """Take screenshot via Browserless."""
    data = json.dumps({
        "url": url,
        "options": {
            "viewport": {"width": width, "height": height},
            "fullPage": True,
            "type": "png",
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
        print(f"  ❌ HTTP {e.code}: {e.read().decode()[:100]}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"  ❌ Error: {e}", file=sys.stderr)
        return False

def generate_html_report(url, screenshots, output_dir):
    """Generate HTML comparison report."""
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Responsive Visual Diff — {url}</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; padding: 2rem; }}
    h1 {{ font-size: 1.5rem; margin-bottom: 0.5rem; }}
    .meta {{ color: #94a3b8; font-size: 0.875rem; margin-bottom: 2rem; }}
    .viewport {{ margin-bottom: 2rem; }}
    .viewport h2 {{ font-size: 1.125rem; margin-bottom: 0.5rem; display: flex; align-items: center; gap: 0.5rem; }}
    .viewport h2 .badge {{ background: #1e293b; padding: 2px 8px; border-radius: 4px; font-size: 0.75rem; }}
    .viewport img {{ max-width: 100%; border: 1px solid #334155; border-radius: 8px; }}
    .side-by-side {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem; }}
    @media (max-width: 768px) {{ .side-by-side {{ grid-template-columns: 1fr; }} }}
    .checklist {{ background: #1e293b; border-radius: 8px; padding: 1.5rem; margin-top: 2rem; }}
    .checklist h3 {{ margin-bottom: 1rem; }}
    .checklist li {{ list-style: none; padding: 0.5rem 0; border-bottom: 1px solid #334155; }}
    .checklist li:last-child {{ border-bottom: none; }}
    .check .yes {{ color: #22c55e; }}
    .check .no {{ color: #ef4444; }}
  </style>
</head>
<body>
  <h1>📱 Responsive Visual Diff</h1>
  <div class="meta">
    URL: {url}<br>
    Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}
  </div>

  <div class="side-by-side">
"""

    for name, info in VIEWPORTS.items():
        screenshot_path = screenshots.get(name)
        if screenshot_path and os.path.exists(screenshot_path):
            html += f"""
    <div class="viewport">
      <h2>{info['label']} <span class="badge">{info['width']}px</span></h2>
      <img src="{os.path.basename(screenshot_path)}" alt="{info['label']} screenshot">
    </div>
"""
        else:
            html += f"""
    <div class="viewport">
      <h2>{info['label']} <span class="badge">{info['width']}px</span></h2>
      <p style="color: #ef4444;">❌ Screenshot failed</p>
    </div>
"""

    html += """
  </div>

  <div class="checklist">
    <h3>📋 Responsive Checklist</h3>
    <ul>
      <li>🔍 Check: No horizontal scroll on mobile</li>
      <li>🔍 Check: Content readable without zoom</li>
      <li>🔍 Check: Touch targets ≥ 44px</li>
      <li>🔍 Check: Navigation accessible on all sizes</li>
      <li>🔍 Check: Images don't overflow</li>
      <li>🔍 Check: Forms usable on mobile</li>
      <li>🔍 Check: Tables have scroll or card view</li>
    </ul>
  </div>
</body>
</html>
"""

    report_path = os.path.join(output_dir, "visual-diff.html")
    with open(report_path, "w") as f:
        f.write(html)

    return report_path

def main():
    parser = argparse.ArgumentParser(description="Visual diff across viewports")
    parser.add_argument("url", help="URL to screenshot")
    parser.add_argument("--output", "-o", default="./visual-diff", help="Output directory")

    args = parser.parse_args()

    api_key = get_api_key()
    if not api_key:
        print("Error: No Browserless API key found", file=sys.stderr)
        print("Set BROWSERLESS_API_KEY or configure ~/.hermes/credentials/browserless.json", file=sys.stderr)
        sys.exit(1)

    os.makedirs(args.output, exist_ok=True)

    print(f"📱 Visual Diff: {args.url}")
    print(f"📁 Output: {args.output}\n")

    screenshots = {}

    for name, info in VIEWPORTS.items():
        output_path = os.path.join(args.output, f"{name}.png")
        print(f"  📸 {info['label']} ({info['width']}x{info['height']})...", end=" ", flush=True)

        if take_screenshot(args.url, info["width"], info["height"], api_key, output_path):
            screenshots[name] = output_path
            print("✅")
        else:
            print("❌")

    # Generate HTML report
    report_path = generate_html_report(args.url, screenshots, args.output)
    print(f"\n📄 Report: {report_path}")

    # Summary
    success = len(screenshots)
    total = len(VIEWPORTS)
    print(f"\n{'✅' if success == total else '⚠️'} {success}/{total} screenshots captured")

if __name__ == "__main__":
    main()
