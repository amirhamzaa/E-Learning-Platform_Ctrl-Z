---
name: Warm Editorial Modern
colors:
  surface: '#faf9f6'
  surface-dim: '#dbdad7'
  surface-bright: '#faf9f6'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f4f3f1'
  surface-container: '#efeeeb'
  surface-container-high: '#e9e8e5'
  surface-container-highest: '#e3e2e0'
  on-surface: '#1a1c1a'
  on-surface-variant: '#51443d'
  inverse-surface: '#2f312f'
  inverse-on-surface: '#f2f1ee'
  outline: '#83746c'
  outline-variant: '#d5c3b9'
  surface-tint: '#805437'
  primary: '#502c12'
  on-primary: '#ffffff'
  primary-container: '#6b4226'
  on-primary-container: '#e9b08c'
  inverse-primary: '#f4ba96'
  secondary: '#805533'
  on-secondary: '#ffffff'
  secondary-container: '#fdc39a'
  on-secondary-container: '#794e2e'
  tertiary: '#223b22'
  on-tertiary: '#ffffff'
  tertiary-container: '#385238'
  on-tertiary-container: '#a6c4a3'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#ffdbc7'
  primary-fixed-dim: '#f4ba96'
  on-primary-fixed: '#311300'
  on-primary-fixed-variant: '#653d22'
  secondary-fixed: '#ffdcc5'
  secondary-fixed-dim: '#f4bb92'
  on-secondary-fixed: '#301400'
  on-secondary-fixed-variant: '#653d1e'
  tertiary-fixed: '#ccebc7'
  tertiary-fixed-dim: '#b0cfad'
  on-tertiary-fixed: '#07200b'
  on-tertiary-fixed-variant: '#334d33'
  background: '#faf9f6'
  on-background: '#1a1c1a'
  surface-variant: '#e3e2e0'
typography:
  display-hero:
    fontFamily: Plus Jakarta Sans
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  display-hero-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  title-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.02em
  caption:
    fontFamily: Plus Jakarta Sans
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.03em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1.5rem
  gutter-mobile: 1rem
  margin: 2.5rem
  margin-mobile: 1rem
  margin-tablet: 1.75rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

## Brand & Style

This design system embodies an enlightened, calm, and grounded educational environment. Moving away from the hyper-saturated blues and cold neon accents typical of tech-heavy LMS platforms, the visual language draws inspiration from physical artisanal spaces, warm library paper, and tactile academic studios. It establishes deep trust, patient focus, and refined professionalism.

Targeted toward lifelong learners, university-level aspirants, and industry mentors, the user experience prioritizes cognitive clarity and stress reduction. Visual clutter is stripped away in favor of expansive whitespace, architectural card structures, purposeful content hierarchy, and deliberate micro-interactions. The aesthetic is warm modernism: humanistic, structured, dependable, and quietly luxurious.

## Colors

The palette relies on organic, earth-derived tones paired with crisp, high-legibility contrasts:

- **Primary (`#6B4226`)**: Warm Chocolate Brown. Anchor for primary buttons, prominent active states, core branding elements, and key navigation highlights.
- **Secondary (`#8B5E3C`)**: Coffee Brown. Used for hover tiers, sub-navigation indicators, interactive borders, and secondary accents.
- **Tertiary / Accent (`#8BA888`)**: Soft Sage Green. Applied to progress indicators, success markers, completion rates, active study sessions, and milestone celebrations.
- **Canvas Neutral (`#FAF9F6`)**: Warm Off-White. The base layer for page canvas, preventing eye strain during prolonged screen time.
- **Surfaces (`#FFFFFF`)**: Pure White. Dedicated strictly to floating cards, elevated data tables, form containers, and modal sheets to introduce crisp optical separation.
- **Text & Content**: Primary headings and core reading text use Dark Charcoal (`#292929`), while supporting labels, subtitles, and metadata sit in Muted Taupe (`#6E6B68`). Structural hairpins and dividers use Subtle Warm Gray (`#EBE7E1`).
- **Signature Gradient**: Linear blend from `#6B4226` to `#8BA888` applied exclusively to hero course banners, achievement badges, and premium promotional banners.

## Typography

Plus Jakarta Sans governs the entire typographic hierarchy. Its clean geometric construction combined with soft, humanized apertures mirrors the platform’s balance between academic rigor and accessible warmth.

- **Weight Discipline**: 700 is reserved for display heroes; 600 for module titles, card headings, and data metrics; 500 for interactive labels, tabs, and form indicators; 400 for long-form lesson content and body copy.
- **Readability & Scaling**: Body text maintains a comfortable 1.5 to 1.6 line-height ratio to facilitate sustained reading sessions. Heading scales automatically shift downwards on mobile breakpoints to ensure balanced line wrapping without awkward hyphenation or truncated words.

## Layout & Spacing

The layout utilizes a structured 12-column responsive fluid grid on desktop (`1200px` max content container), scaling to an 8-column layout on tablet devices and a single/double column structure on mobile.

- **Desktop (>= 1024px)**: 12 columns, `1.5rem` (24px) gutters, and `2.5rem` (40px) outer canvas margins. Standard sidebar navigation remains pinned at `260px` or `280px` fixed width with content filling the remaining space.
- **Tablet (768px - 1023px)**: 8 columns, `1.5rem` gutters, and `1.75rem` (28px) canvas margins. Complex tables convert to horizontally scrolling cards or multi-row layouts.
- **Mobile (< 768px)**: 4 columns, `1rem` (16px) gutters, and `1rem` canvas margins. Sidebars tuck into bottom sheets or drawer navigation.
- **Spacing Rhythm**: All margins, paddings, and layout gaps adhere strictly to an 8px base rhythm (with 4px for fine label offsets). Stacked dashboard modules utilize `space-xl` for breathability, while internal card groupings use `space-md`.

## Elevation & Depth

Visual depth is achieved through an ambient, naturalistic layering model that shuns sharp drop shadows in favor of low-opacity, warm-tinted light diffusion:

- **Level 0 (Flat Ground)**: The `#FAF9F6` canvas itself. All inactive surfaces, static dividers, and secondary layout containers reside here.
- **Level 1 (Card & Content Blocks)**: Pure white `#FFFFFF` surfaces paired with a soft warm ambient shadow: `0px 4px 20px -2px rgba(107, 66, 38, 0.04)`. Supported by a 1px border of `#EBE7E1` to retain crisp boundary definition.
- **Level 2 (Hover States & Dropdowns)**: Interactive cards on hover, popover filters, and selector menus elevate with `0px 10px 30px -4px rgba(107, 66, 38, 0.08)`.
- **Level 3 (Modals & Sticky Headers)**: Critical action dialogs, assignment submission panels, and elevated floating taskbars use `0px 20px 40px -8px rgba(41, 41, 41, 0.12)` with subtle backdrop blur (`backdrop-filter: blur(8px)`) when overlaying active study streams.

## Shapes

The design system employs a refined rounded shape language that communicates approachability without sacrificing structural authority:

- **Base Components**: Standard inputs, buttons, and segmented pills use standard rounding (`0.5rem` / 8px).
- **Surface Cards & Data Modules**: Course cards, progress widgets, and assignment overviews adopt `rounded-xl` (`1rem` / 16px) and `rounded-2xl` (`1.5rem` / 24px) for outer wrapper shells.
- **Pill Elements**: Interactive status badges, role identifiers, and course category filters use fully circular boundaries (`rounded-full` / 9999px) for clear interactive affordance.

## Components

### Buttons & Interactive Controls
- **Primary Button**: Solid Warm Chocolate Brown (`#6B4226`) background, Pure White text, medium weight, `0.5rem` border radius, with `0.75rem` vertical and `1.5rem` horizontal padding. On hover, transitions smoothly to `#8B5E3C`.
- **Secondary Button**: Crisp Pure White surface with a 1px `#EBE7E1` border, Dark Charcoal text. Hovers transition to `#FAF9F6` with border tinting to `#8B5E3C`.
- **Tertiary / Sage Action Button**: Soft Sage Green (`#8BA888`) background with Dark Charcoal (`#292929`) text for completion or review actions.

### Role Badges & Chips
- **Role Indicators**: Pill-shaped badges featuring `0.25rem` vertical and `0.75rem` horizontal padding with `label-sm` typography:
  - *Student*: Soft Sage background (`rgba(139, 168, 136, 0.16)`) with Dark Sage text (`#3B5B38`).
  - *Instructor*: Warm Amber-Brown tint (`rgba(139, 94, 60, 0.14)`) with Coffee Brown text (`#6B4226`).
  - *Admin*: Neutral Charcoal tint (`rgba(41, 41, 41, 0.08)`) with Dark Charcoal text (`#292929`).
- **Interactive Filter Chips**: Outlined with `#EBE7E1`, background `#FFFFFF`. Selected state fills with `#6B4226` and switches text to `#FFFFFF`.

### Cards & Metrics
- **Course & Content Cards**: Built with Pure White `#FFFFFF` background, a 1px `#EBE7E1` border, `1rem` corner rounding, and Level 1 ambient elevation. Images and preview video players carry a `0.75rem` nested corner radius.
- **Metric Tiles**: Clean KPI cards displaying large numeric data (`headline-lg`), subtle progress rings using `#8BA888`, and small Muted Taupe (`#6E6B68`) category descriptors.

### Data Tables & Lists
- **Tables**: Uncluttered data rows separated by delicate 1px `#EBE7E1` borders. Column headers utilize `label-sm` uppercase styling in `#6E6B68`. Alternate hover rows highlight with `#FAF9F6`.
- **Lists & Course Modules**: Structured accordion lists featuring collapsible indicators, completion checkboxes, and clear duration tags.

### Inputs & Selection
- **Text Inputs**: Clean `#FFFFFF` fill, 1px `#EBE7E1` border, Dark Charcoal input text, and Muted Taupe placeholder text. Focus state transitions the border to `#6B4226` accompanied by a 3px ambient focus ring (`rgba(107, 66, 38, 0.15)`).
- **Checkboxes & Radios**: Custom rounded controls utilizing `#6B4226` for active states with a white checkmark or center pip; unselected states use `#EBE7E1` borders over white.