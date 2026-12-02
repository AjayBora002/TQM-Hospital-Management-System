# Apex HMS — Clinical Editorial UI Design System

> **TQM Course Project (Q07 Improve Data Accuracy / Q12 Usability & Offline Reliability)**
> Purpose-built clinical interface for multi-role hospital workflows. Zero CDN dependencies, zero utility-framework bloat, zero decorative gradients, and deterministic print output.

---

## 1. Visual Direction: "Clinical Editorial"

Hospital software should read like a structured medical chart or accredited lab report—calm, scannable, dense, and unambiguous:

- **Hierarchy through hairlines & spacing**, not soft shadows, glassmorphism, or decorative purple/blue gradients.
- **Status by shape + label**: Semantic status badges and KPI indicators always pair a colored status dot and explicit text label (`ok`, `warn`, `critical`, `info`), never relying on color alone.
- **No emoji icons in UI chrome**: Navigation and alerts use a bundled inline `1.5px`-stroke SVG sprite in `src/templates/index.html`.
- **RBAC Layout Integrity**: Hidden `.form-card` containers use HTML `[hidden]` and JS `.module-layout--single` state synchronization so `.table-card` expands across `1 / -1` rather than leaving an empty right-hand grid column.

---

## 2. Color Tokens (`src/static/css/tokens.css`)

Both palettes maintain WCAG AA contrast ($\ge 4.5:1$ normal text) across all interactive controls, table cells, and semantic states.

### Light Theme — **Paper** (Default)
| Token | Hex | Purpose |
| :--- | :--- | :--- |
| `--color-bg-base` | `#F5F3EE` | Warm archival paper canvas |
| `--color-bg-surface` | `#FFFFFF` | Cards, panels, sticky table headers, sidebar |
| `--color-bg-muted` | `#D9D5CB` | `1px` hairline borders and dividers |
| `--color-text-main` | `#16201F` | Primary ink |
| `--color-text-muted` | `#5B6663` | Muted metadata, labels, breadcrumbs |
| `--color-primary` | `#0E4A47` | Deep clinical teal (primary actions, active bar, links) |
| `--color-primary-hover` | `#0A3835` | Primary hover state |
| `--color-danger` | `#B3261E` | Clinical alert / destructive actions only |
| `--color-success` | `#1F6E4A` | OK / Verified / Completed state |
| `--color-warning` | `#9A5B13` | Pending / Attention state |
| `--color-info` | `#1D5A73` | Informational / Scheduled state |

### Dark Theme — **Ink** (`[data-theme="dark"]` or `prefers-color-scheme: dark`)
| Token | Hex | Purpose |
| :--- | :--- | :--- |
| `--color-bg-base` | `#121615` | Warm charcoal base (no cool navy cast) |
| `--color-bg-surface` | `#1A201F` | Elevated surface |
| `--color-bg-muted` | `#2B3231` | Subtle hairline borders |
| `--color-text-main` | `#E7E4DC` | Primary off-white ink |
| `--color-text-muted` | `#A2ABA8` | Muted metadata |
| `--color-primary` | `#5FB3AB` | Accessible seafoam teal highlight |
| `--color-danger` | `#E57368` | Accessible clinical alert accent |

---

## 3. Typography & Offline Font Bundle (`src/static/fonts/`)

All fonts are **self-hosted `.woff2`** (total size **~202.4 KB**, strictly under the 400 KB offline budget) with `font-display: swap` and system fallback stacks:

| Role | Family | Weights | CSS Variable |
| :--- | :--- | :--- | :--- |
| **Headings & Display** | `Newsreader` | `500`, `600` | `--font-heading` |
| **Body & UI Controls** | `Instrument Sans` | `400`, `500`, `600` | `--font-sans` |
| **Clinical IDs & Data** | `IBM Plex Mono` | `400`, `500`, `600` | `--font-mono` |

Tabular numerals (`font-variant-numeric: tabular-nums`) are enforced on `.mono-num`, table figures, UHIDs, OPD tokens, timestamps, and currency columns so figures align vertically down every ledger and queue.

### Type Scale
`12px` (`--font-size-xs`) / `13px` (`--font-size-sm`) / `14px` (`--font-size-base`) / `16px` (`--font-size-md`) / `20px` (`--font-size-lg`) / `28px` (`--font-size-xl`).

---

## 4. Spacing, Radii & Motion

- **Spacing Scale (`4px` grid)**: `--space-1` (`4px`) through `--space-8` (`32px`). Content column capped at `1240px`.
- **Border Radii**: `--radius-sm: 2px`, `--radius-md: 3px`, `--radius-lg: 4px`. No large pill radii or heavy drop shadows (`--shadow-card: none`).
- **Motion & Accessibility**:
  - `2px` `--color-primary` `:focus-visible` ring on all buttons, links, and form fields.
  - Required fields receive automatic accessible `*` markers (`aria-label="required"`) via `markRequiredAsterisks()`.
  - `@media (prefers-reduced-motion: reduce)` suppresses transitions and animations.
  - Print sheets (`src/utils/report_generator.py` and `@media print`) lock to light Paper styling (`#FFFFFF` / `#16201F`) regardless of active dark theme so A4 discharge summaries and itemized bills remain ink-clean.

---

## 5. Key Patterns & Screens

1. **App Shell (`layout.css`, `index.html`)**: Thin `DEMO MODE` top banner, `224px` light flat sidebar (`2px` primary active left indicator), breadcrumb topbar, global search input, plain initials + role chip, theme switcher, and explicit **Switch Role** link.
2. **Components (`components.css`)**:
   - **Buttons**: `3px` rectangular geometry; solid teal primary, `1px` outlined secondary, `1px` outlined red danger, inline CSS loading spinner via `.btn.is-loading`.
   - **Tables**: Sticky `1px` bordered headers, zero zebra striping, hairline bottom rules, automatic `.mobile-card-table` card stacking at `<= 767px`.
   - **Modals & Toasts**: Flat `4px` modals with explicit `1px` header/footer rules; compact bottom-right toast stack.
3. **Login Workspace (`src/templates/login.html`)**: Split two-pane editorial layout—deep teal brand panel paired with a dense grouped **Demo Access** directory (live filter + group tabs) and separate **External Patient Portal** login.
4. **Public OPD Waiting Board (`src/templates/display.html`)**: High-contrast Ink wall-board display with serif department title and oversized `IBM Plex Mono` token numerals.

---

## 6. Usability & Ergonomics Architecture (Phases 2–7)

- **Role-Focused Navigation**: Pinned **"My tasks"** 3-action list per role, inactive sidebar groups collapsed by default (capped at 7 visible items/group), plain-language labels with technical terminology preserved on hover tooltips, and a **Recent (Last 5)** patient list inside `/` Global Search.
- **Stepwise Progressive Forms**: Multi-step progress pills, collapsed `"More details"` optional drawers, smart defaults (`form input[type="date"]` defaulting to today excluding table filters, autofocus, `Enter` -> next control, `Ctrl+Enter` -> submit), live plain-language inline validation, sticky Save footer, and one-click next-step banners (`Book an appointment?`, `Print receipt?`).
- **Actionable Scannable Tables**: Default `<= 6` data/action columns with per-table `"Columns"` toggle menu persisted in `localStorage`, sticky `.table-filter-bar` (search + status + date + `Clear filters` + record count), urgent-first ordering, row-click Slide-Over Detail Drawer (`#recordDetailDrawer`), friendly empty states with CTAs, and confirmed bulk actions on appointments/billing/lab.
- **Dashboards & Safe Feedback**: Dashboards capped at `<= 4` KPI cards above the fold (`More operational metrics` disclosure for secondary KPIs), flattened sub-tabbed Nursing/OPD workspaces, dismissible role first-run hints, `?` 5-step Page Help drawer (`#pageHelpDrawer`), record-named delete/cancel confirmations with 8-second Undo (`#toastUndoBtn`), skeleton loading placeholders, HTML 403/404/500 error recovery (`src/templates/error.html` + `#tab-access-denied`), and `>= 44px` touch targets at `<= 767px`.
