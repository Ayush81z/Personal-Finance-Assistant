# Fiscally — Design System

## 1. UI & UX Philosophy

Fiscally must look and behave like an institutional-grade financial SaaS platform suitable for a banking environment—drawing inspiration from **Stripe**, **Mercury**, and **Linear**.

### Core Design Principles
1. **Clarity & Information Hierarchy**: Primary financial figures, obligations, and actionable insights must be scannable at a glance.
2. **Restraint & Precision**: Clean surfaces, subtle borders, deliberate whitespace, and disciplined use of colour.
3. **Financial Readability**: Tabular numerals (`tabular-nums`) for all monetary amounts, percentages, dates, and comparisons; consistent alignment (right-aligned numbers in tables).
4. **Accessibility & Usability**: High-contrast text (WCAG AA+), keyboard-navigable controls, clear focus states, and semantic HTML via Radix UI / shadcn/ui.
5. **Truthful Visualisation**: Charts (Recharts) must accurately represent real or synthetic validated data with clear axes, units, and legends—never decorative or artificial charts.

### Explicit Anti-Patterns (Avoid)
- Generic AI-generated dashboard aesthetics
- Excessive gradients or glowing/neon effects
- Nested cards without clear structural purpose
- Unnecessary status pills or badge clutter
- Oversized decorative headings
- Excessive or distracting animations
- Low-contrast muted text for important values
- Artificial or misleading financial charts

## 2. Visual Tokens & Component Standards

*(To be refined alongside the frontend requirements in the next stage.)*

- **Component Library**: `shadcn/ui` built on `Radix UI` primitives, styled with `Tailwind CSS`.
- **Icons**: `Lucide React` (consistent stroke weight and sizing).
- **Charts**: `Recharts` with restrained, colourblind-safe palettes and crisp tooltips.
- **Currency & Number Formatting**:
  - Support `INR` (₹), `USD` ($), and `EUR` (€) with locale-appropriate formatting.
  - Always display currency context clearly and use tabular figures for alignment.
- **Trust & Provenance Indicators**:
  - Clearly distinguish **Observed / Verified** figures, **Forecasted** values, and **Assumptions / Simulated** outcomes.

## 3. Design Tokens (Stage 1 Light Theme)

Defined in `src/styles/tokens.css` and mapped in `tailwind.config.ts`:
- `--color-bg`: `#F7F8FA`
- `--color-surface`: `#FFFFFF`
- `--color-text-primary`: `#182230`
- `--color-text-secondary`: `#667085`
- `--color-accent`: `#176B5B` (`--color-accent-hover`: `#125648`, `--color-accent-subtle`: `#EAF4F1`)
- `--color-border`: `#E4E7EC`
- Semantic tones: `--color-positive` (`#16803D`), `--color-warning` (`#B45309`), `--color-negative` (`#B42318`)

## 4. Shared Component System (`src/components/shared/`)

| Component | Variants / Purpose |
| :--- | :--- |
| `PageHeader` | Consistent title, description, metadata strip, and right-aligned actions. |
| `FinancialMetricCard` | KPI card with `Observed` / `Simulated` provenance badge, `tabular-nums` value, and delta tone inversion (`invertDeltaTone`). |
| `FinancialValue` | Locale-aware `INR` / `USD` / `EUR` formatter from integer minor units (`paise`/`cents`). |
| `PeriodSelector` | Segmented toggle (`Monthly`, `Quarterly`, `Financial Year`) with `aria-pressed`. |
| `DataTable` | Semantic `<table>` with hidden `<caption>`, `<th scope="col">`, right-aligned numeric cells, and keyboard-scrollable `tabIndex={0}` region. |
| `Pagination` | Page-of-total summary with Previous/Next controls. |
| `SearchField` | Search input with clear button and accessible label. |
| `FilterControl` | Label-associated select dropdown for table/view filtering. |
| `ChartContainer` | Consistent chart card wrapper with title, subtitle, actions, and legend/provenance footer. |
| `FinancialStatusIndicator` | Accessible status pill pairing icon + label (`positive`, `warning`, `negative`, `accent`, `neutral`) plus optional `Sim` provenance tag. |
| `Tooltip`, `Dialog`, `Drawer`, `ConfirmDialog`, `Tabs`, `DropdownMenu` | Radix UI-backed accessible overlays and navigation primitives. |
| `EmptyState`, `ErrorState`, `LoadingSkeleton` | Standardised empty, error-retry, and reduced-motion-safe skeleton states. |
| `ToastProvider` / `useToast` | `aria-live="polite"` toast notifications. |
| `FileUpload`, `DocumentPreview`, `CalculationBreakdown` | Local file staging control, document metadata card, and line-item financial breakdown. |
