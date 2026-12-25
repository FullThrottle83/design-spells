# Design Spells — Visual Design Specification

This document is the authoritative visual specification for the **Design Spells** web catalogue and documentation shells (`/`, `/classic/`, and `/spells/ds-N/`). Its machine-readable CSS contract lives in `public/tokens.css`.

---

## 1. Visual Identity & Tone — Native Web Laboratory

Design Spells uses a **Swiss Editorial Drafting Table** aesthetic: calm, legible, high-craft technical publishing built exclusively with native HTML and CSS.

- **Warm chalk paper (`--paper`)** in light mode and **deep neutral slate** in dark mode — never pure `#fff` or `#000` canvas backgrounds.
- **Deep carbon ink (`--ink`)** on the cool side of neutral for primary headings, labels, and body copy.
- **One signal accent (`--accent`)**: international-orange terracotta, reserved for active states, interactive emphasis, focus indicators, and key accents.
- **Hairline stone rules (`--line`, `--line-strong`)**: `1px` borders carry hierarchy, grouping, and rhythm.
- **Drafting-table geometry**: sharp `2px` (`--r-1`) and `4px` (`--r-2`) corners, strict alignment, and tabular numerals.
- **Explicit non-goals**: no decorative gradients, no glassmorphism (`backdrop-filter` frosted surfaces), no neon/ambient glow, no pill soup, and no ornamental chrome. Typography, spacing, and hairline alignment carry the interface.

---

## 2. Color Contract & WCAG 2.2 AA Pairs

All color tokens are defined in `public/tokens.css` using `color-scheme: light dark` and `light-dark(oklch(...), oklch(...))`. Explicit theme switching on `:root[data-theme="light"]` and `:root[data-theme="dark"]` changes `color-scheme` without duplicating token declarations.

### Contrast Requirements
- **Body, secondary, and accent text**: minimum **4.5:1** contrast ratio (WCAG 2.2 AA normal text).
- **UI controls, borders indicating state, and focus rings**: minimum **3.0:1** contrast ratio (WCAG 2.2 AA non-text contrast).
- **Print media**: `@media print` rules in shell stylesheets may retain explicit high-contrast black-on-white (`#000` on `#fff`) overrides for paper legibility.

### Verified Canonical Pairs (Computed from OKLCH)

| Foreground Token | Background Token | Light Contrast | Dark Contrast | WCAG 2.2 AA Target |
| :--- | :--- | ---: | ---: | :--- |
| `--ink` | `--paper` | 18.01:1 | 17.72:1 | >= 4.5:1 (Text) |
| `--ink-2` | `--paper` | 8.82:1 | 9.95:1 | >= 4.5:1 (Text) |
| `--ink-3` | `--paper` | 5.75:1 | 6.91:1 | >= 4.5:1 (Muted text) |
| `--ink` | `--surface` | 18.54:1 | 16.74:1 | >= 4.5:1 (Card text) |
| `--ink-2` | `--surface` | 9.08:1 | 9.40:1 | >= 4.5:1 (Card secondary) |
| `--accent` | `--paper` | 5.07:1 | 7.51:1 | >= 4.5:1 (Accent text / focus) |
| `--accent` | `--surface` | 5.22:1 | 7.10:1 | >= 4.5:1 (Accent on surface) |
| `--accent-press` | `--paper` | 6.80:1 | 9.11:1 | >= 4.5:1 (Hover/active link) |
| `--accent-ink` | `--accent` | 5.14:1 | 7.51:1 | >= 4.5:1 (Filled accent CTA) |
| `--ink-inverse` | `--ink` | 18.27:1 | 17.72:1 | >= 4.5:1 (Primary CTA / skip link) |
| `--ok` | `--paper` | 6.39:1 | 9.11:1 | >= 4.5:1 (Baseline status) |
| `--warn` | `--paper` | 5.85:1 | 9.11:1 | >= 4.5:1 (Partial / newer status) |
| `--no` | `--paper` | 6.24:1 | 6.92:1 | >= 4.5:1 (Unsupported status) |

---

## 3. Typography Contract

- **Zero external web fonts**: use native system font stacks only (`--font-sans` and `--font-mono`, mirrored to `--ds-sans` and `--ds-mono` for preview inheritance). Zero `@font-face` network requests and zero third-party font CDNs.
- **Fluid `rem` scale**: size text relative to the root `rem` (`16px` default) using `--text-xs` (`0.75rem`) through `--text-display` (`clamp(2.5rem, 6vw, 5.5rem)`). Never set `html { font-size }` below the user's browser default.
- **Tabular numerals**: apply `font-variant-numeric: tabular-nums` and `--font-mono` for spell IDs (`ds-1`, `DS-001`), counts, and index columns so vertical columns align cleanly.
- **Line-height tokens**: use `--lh-tight` (`1.18`) for display/headings, `--lh-snug` (`1.35`) for compact labels and metadata, and `--lh-body` (`1.55`) for prose and descriptions.

---

## 4. Layout, Spacing, and Shape Contract

- **Strict 4px (`0.25rem`) spacing grid**: all margins, padding, and gaps draw from `--s-1` (`0.25rem`) through `--s-16` (`4rem`).
- **Sharp drafting-table radii**: use `--r-1` (`2px`) for micro controls, badges, and code tags, and `--r-2` (`4px`) for cards, panels, and inputs. Avoid large rounded pills except for explicit circular status indicators (`border-radius: 50%`).
- **Hairline `1px` borders**: separate sections, rows, and cards with `1px solid var(--line)` (or `var(--line-strong)` for emphasized dividers). Elevation shadows (`--shadow-1`, `--shadow-2`, `--shadow-drawer`) are reserved for floating popovers, drawers, and elevated stage frames.

---

## 5. Motion & Zero-JS Rules

- **CSS-only motion tokens**: use `--ease` (`cubic-bezier(0.2, 0.7, 0.2, 1)`) with `--dur-1` (`90ms`) for micro hover/press feedback, `--dur-2` (`160ms`) for UI state transitions, and `--dur-3` (`240ms`) for drawers and disclosures.
- **Mandatory reduced motion**: every shell and every spell demo must respect `@media (prefers-reduced-motion: reduce)` by disabling smooth scrolling, decorative transforms, and non-essential animations.
- **Strict Zero-JS preservation**:
  - Zero client-side JavaScript may be added for theming, typography, or layout.
  - All spells and isolated demos remain strictly `"0 JS"` or `"Markup"`.
  - Existing optional scripts (`public/search.js`, `public/catalogue.js`, `public/spell-copy.js`) remain progressive enhancements; every shell must stay fully readable and navigable with JavaScript disabled.

---

## 6. Shell Governance

- **Shared token contract**: all three web shells — `/` (`public/catalogue.css`), `/classic/` (`public/styles.css`), and `/spells/ds-N/` (`public/spell-pages.css`) — must load `<link rel="stylesheet" href="/tokens.css">` **before** their shell stylesheet.
- **Cascade layering**: `public/tokens.css` declares `@layer tokens, base, components, utilities;` and defines all tokens inside `@layer tokens`, ensuring shell stylesheets never fight token specificity.
- **No ad-hoc palettes or hardcoded hex**: shell stylesheets must never declare `:root` color palettes, duplicated dark-mode token blocks (`@media (prefers-color-scheme: dark)` / `:root[data-theme="dark"]` token lists), or hardcoded hex colors outside `@media print`.
- **Self-contained exports and demos**: standalone spell downloads (`/download/ds-N.html`), integration bundles (`/bundle/ds-N.txt`), and isolated demos (`/play/ds-N/`) **must not** link `/tokens.css` or any site shell stylesheet. They remain fully self-contained documents.

---

## 7. Complete Token Reference (`public/tokens.css`)

### Canvas & Surfaces
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--paper` | `oklch(0.985 0.002 90)` | `oklch(0.14 0.005 260)` | Primary page canvas background |
| `--surface` | `oklch(0.995 0.001 90)` | `oklch(0.18 0.006 260)` | Elevated cards, inputs, panels, iframes |
| `--surface-hover` | `oklch(0.972 0.003 90)` | `oklch(0.21 0.007 260)` | Subtle interactive row/surface hover |
| `--surface-sunken` | `oklch(0.962 0.004 90)` | `oklch(0.115 0.004 260)` | Recessed wells and inset containers |

### Hairline Rules
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--line` | `oklch(0.92 0.005 90)` | `oklch(0.24 0.008 260)` | Standard `1px` structural hairline |
| `--line-strong` | `oklch(0.855 0.008 90)` | `oklch(0.33 0.01 260)` | Emphasized border and control outline |

### Ink Hierarchy
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--ink` | `oklch(0.18 0.01 260)` | `oklch(0.96 0.002 90)` | Primary headings and high-emphasis text |
| `--ink-2` | `oklch(0.40 0.012 260)` | `oklch(0.78 0.006 90)` | Secondary body copy, descriptions, nav |
| `--ink-3` | `oklch(0.50 0.012 260)` | `oklch(0.68 0.008 90)` | Tertiary captions, counts, metadata |
| `--ink-inverse` | `oklch(0.99 0.002 90)` | `oklch(0.14 0.005 260)` | Text on inverted `--ink` surfaces |

### Signal Accent
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--accent` | `oklch(0.55 0.19 38)` | `oklch(0.72 0.17 38)` | Primary signal accent, focus rings, active states |
| `--accent-press` | `oklch(0.48 0.18 38)` | `oklch(0.78 0.15 38)` | Hover/pressed accent and high-contrast accent text |
| `--accent-ink` | `oklch(0.99 0.002 90)` | `oklch(0.14 0.005 260)` | Foreground text/icon on `--accent` background |
| `--accent-wash` | `oklch(0.55 0.19 38 / 0.09)` | `oklch(0.72 0.17 38 / 0.14)` | Subtle tinted accent wash for selected states |

### Support Semantics
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--ok` | `oklch(0.46 0.12 155)` | `oklch(0.74 0.13 155)` | Baseline / supported / live indicator |
| `--warn` | `oklch(0.50 0.12 75)` | `oklch(0.76 0.13 75)` | Newer / partial support indicator |
| `--no` | `oklch(0.50 0.16 27)` | `oklch(0.70 0.17 27)` | Unsupported / caveat indicator |
| `--ok-wash` | `oklch(0.46 0.12 155 / 0.12)` | `oklch(0.74 0.13 155 / 0.14)` | Subtle wash behind `--ok` indicators |
| `--warn-wash` | `oklch(0.50 0.12 75 / 0.14)` | `oklch(0.76 0.13 75 / 0.14)` | Subtle wash behind `--warn` indicators |
| `--no-wash` | `oklch(0.50 0.16 27 / 0.12)` | `oklch(0.70 0.17 27 / 0.14)` | Subtle wash behind `--no` indicators |

### Code & Syntax Highlighting
| Token | Light Value | Dark Value | Purpose |
| :--- | :--- | :--- | :--- |
| `--code-bg` | `oklch(0.962 0.004 90)` | `oklch(0.115 0.004 260)` | Code block background |
| `--code-line` | `oklch(0.92 0.005 90)` | `oklch(0.24 0.008 260)` | Code block hairline border |
| `--code-ink` | `oklch(0.40 0.012 260)` | `oklch(0.82 0.006 90)` | Default code foreground |
| `--tok-tag` | `oklch(0.46 0.12 300)` | `oklch(0.76 0.10 300)` | HTML tags / CSS selectors |
| `--tok-attr` | `oklch(0.45 0.10 250)` | `oklch(0.76 0.08 250)` | HTML attributes |
| `--tok-str` | `oklch(0.44 0.10 150)` | `oklch(0.78 0.09 150)` | String literals |
| `--tok-kw` | `oklch(0.46 0.13 330)` | `oklch(0.76 0.11 330)` | CSS at-rules / keywords |
| `--tok-prop` | `oklch(0.43 0.09 230)` | `oklch(0.76 0.08 230)` | CSS properties |
| `--tok-num` | `oklch(0.47 0.10 60)` | `oklch(0.79 0.10 60)` | Numeric values & units |
| `--tok-com` | `oklch(0.52 0.008 260)` | `oklch(0.62 0.008 260)` | Code comments |
| `--tok-punct` | `oklch(0.48 0.008 260)` | `oklch(0.66 0.008 260)` | Braces, colons, punctuation |

### Elevation & Scrim
| Token | Value | Purpose |
| :--- | :--- | :--- |
| `--scrim` | `light-dark(oklch(0.18 0.01 260 / 0.44), oklch(0.08 0.004 260 / 0.6))` | Modal/drawer backdrop scrim |
| `--shadow-1` | `0 1px 2px light-dark(oklch(0.18 0.01 260 / 0.06), oklch(0 0 0 / 0.35))` | Subtle hairline elevation |
| `--shadow-2` | `0 1px 2px …, 0 12px 28px -18px …` | Popover and floating panel elevation |
| `--shadow-drawer` | `-20px 0 48px -28px …` | Side-drawer edge elevation |

### Typography, Spacing, Shape & Motion
| Token | Value | Purpose |
| :--- | :--- | :--- |
| `--font-sans` / `--ds-sans` | `ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", "Helvetica Neue", Arial, sans-serif` | Primary UI & editorial sans stack |
| `--font-mono` / `--ds-mono` | `ui-monospace, "SF Mono", "SFMono-Regular", "JetBrains Mono", "Cascadia Mono", "Roboto Mono", Menlo, Consolas, "Liberation Mono", monospace` | Code, spell IDs, technical metadata |
| `--text-xs` | `0.75rem` | Micro labels, captions, badges |
| `--text-sm` | `0.875rem` | Secondary UI copy, nav, controls |
| `--text-base` | `1rem` | Standard body text |
| `--text-lg` | `1.125rem` | Lead paragraphs |
| `--text-xl` | `1.35rem` | Section subheadings |
| `--text-2xl` | `clamp(1.75rem, 3vw, 2.5rem)` | Page section titles |
| `--text-display` | `clamp(2.5rem, 6vw, 5.5rem)` | Hero display headline |
| `--lh-tight` / `--lh-snug` / `--lh-body` | `1.18` / `1.35` / `1.55` | Heading, compact, and prose line heights |
| `--s-1` .. `--s-16` | `0.25rem`, `0.5rem`, `0.75rem`, `1rem`, `1.25rem`, `1.5rem`, `2rem`, `2.5rem`, `3rem`, `4rem` | Strict 4px (`0.25rem`) spacing scale |
| `--r-1` / `--r-2` | `2px` / `4px` | Sharp drafting-table corner radii |
| `--ease` | `cubic-bezier(0.2, 0.7, 0.2, 1)` | Standard crisp easing curve |
| `--dur-1` / `--dur-2` / `--dur-3` | `90ms` / `160ms` / `240ms` | Micro, standard, and panel transition durations |
