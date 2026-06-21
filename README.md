# Responsive Layout Generator

Generate responsive layouts (mobile/tablet/desktop) from any website URL. Scans the page, analyzes layout patterns, and outputs Tailwind CSS code + responsive decisions.

## Features

- 🔍 **Auto-scan** — analyzes any URL via Browserless.io
- 📱 **3 breakpoints** — mobile (375px), tablet (768px), desktop (1440px)
- 🎯 **Layout detection** — detects nav, sidebar, hero, grid, footer
- 💻 **Tailwind code** — copy-pasteable responsive classes
- 🎨 **CSS output** — pure CSS media queries
- 📋 **Spec document** — full responsive decisions table

## Quick Start

```bash
# 1. Clone
git clone https://github.com/creativealip-rgb/responsive-layout-generator.git
cd responsive-layout-generator

# 2. No dependencies needed! (Python stdlib only)

# 3. Set API key
export BROWSERLESS_API_KEY="your-key-here"

# 4. Generate
python3 responsive-gen.py https://example.com
```

## Usage

```bash
# Basic — generate all formats
python3 responsive-gen.py https://example.com

# Custom output directory
python3 responsive-gen.py https://example.com --output ./my-project

# Tailwind only
python3 responsive-gen.py https://example.com --format tailwind

# CSS only
python3 responsive-gen.py https://example.com --format css

# Skip screenshots (faster, HTML analysis only)
python3 responsive-gen.py https://example.com --no-screenshot

# API key via flag
python3 responsive-gen.py https://example.com --api-key "your-key"
```

## Output

```
output/example-com/
├── spec.md              ← Responsive decisions table
├── tailwind.md          ← Tailwind HTML code
├── responsive.css       ← Pure CSS media queries
├── analysis.json        ← Machine-readable analysis
├── screenshot-mobile.png
├── screenshot-tablet.png
└── screenshot-desktop.png
```

## API Key

This tool uses [Browserless.io](https://www.browserless.io) to render pages. Free plan: 1,000 units/month.

### Where to put the key

1. **Environment variable:**
   ```bash
   export BROWSERLESS_API_KEY="your-key"
   ```

2. **Config file:**
   ```bash
   mkdir -p ~/.config/responsive-gen
   cp .env.example ~/.config/responsive-gen/browserless.json
   # Edit browserless.json with your key
   ```

3. **Command line:**
   ```bash
   python3 responsive-gen.py https://example.com --api-key "your-key"
   ```

4. **Hermes credentials (if using Hermes agent):**
   ```
   /root/.hermes/credentials/browserless.json
   ```

## Examples

### Dashboard Layout
```bash
python3 responsive-gen.py https://app.example.com/dashboard
```
Output:
- Sidebar → hamburger on mobile, icon rail on tablet
- Stats grid → 1-col → 2-col → 4-col
- Charts → full width on mobile

### E-commerce
```bash
python3 responsive-gen.py https://shop.example.com
```
Output:
- Product grid → 2-col → 3-col → 5-col
- Nav → hamburger on mobile
- Footer → stacked → 2-col → 3-col

### Landing Page
```bash
python3 responsive-gen.py https://example.com
```
Output:
- Hero → stacked → side-by-side
- Features → 1-col → 2-col → 3-col
- CTA → full-width → inline

## Layout Types Detected

| Type | Patterns |
|---|---|
| `dashboard` | sidebar, stats, charts |
| `ecommerce` | products, cart, prices |
| `blog` | articles, posts, comments |
| `landing` | hero, CTA, features, pricing |
| `form` | inputs, labels, submit |
| `settings` | tabs, profile, account |
| `generic` | fallback for other pages |

## How It Works

```
URL → Browserless HTML fetch → Layout analysis → Decision generation → Code output
```

1. **Fetch** — Browserless renders the page (handles SPAs, anti-bot)
2. **Analyze** — Regex patterns detect layout structure
3. **Decide** — Maps patterns to responsive behaviors
4. **Generate** — Outputs Tailwind + CSS + spec document

## Dependencies

**None!** Uses Python 3.11+ stdlib only:
- `urllib` — HTTP requests
- `json` — data parsing
- `re` — pattern matching
- `argparse` — CLI
- `pathlib` — file handling

## License

MIT
