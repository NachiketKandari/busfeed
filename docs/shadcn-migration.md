# shadcn migration — Phase 0 foundation

Worktree: `D:\BusFeed-shadcn`
Branch: `shadcn/foundation`
Base commit: `a64bffb` (`ui-fixes`)

Phase 0 establishes shadcn/Tailwind and proves one vertical slice before the shell or
the data screens are touched.

## What is in place

- Tailwind CSS v4 through `@tailwindcss/postcss`, with explicit `@source` paths for
  `app` and `components` only.
- shadcn CLI 4.23.1 with the **Base UI** registry (`base-nova` preset). Radix is not
  mixed into this project.
- shadcn theme tokens mapped to the existing BusFeed palette instead of the generated
  neutral theme:
  - background `--paper`, foreground `--ink`, card `--surface`, primary `--forest`
  - accent `--orange-soft`, destructive `--red`, ring `--orange-deep`
  - sidebar tokens are forest/cream
  - shadcn radius is 4px; the legacy 18px radius is now `--app-radius`
- The two colliding legacy tokens were renamed before initialization:
  - `--muted` → `--text-muted` (body text)
  - `--radius` → `--app-radius` (legacy panel radius)
- Global `a` and form-font resets moved into `@layer base` so shadcn utilities can
  win without breaking legacy link-button colours.
- Removed the generated Geist font. BusFeed keeps its Aptos/Iowan stacks.
- Added and used `Button` (variants), `Badge`, `Card`, and `Skeleton`.
- Added `Panel`, a BusFeed-branded wrapper around shadcn `Card`.

## Vertical slice

- `/feedback` list and `/feedback/[id]` now use shadcn `Card` surfaces, shadcn badge
  styling, shadcn button variants for navigation actions, and shadcn `Skeleton`.
- The badge wrapper (`components/Badge.tsx`) now renders through shadcn `Badge`, so
  all domain badges across the app share the same shape and tokens.
- Feedback rows remain the custom responsive grid with row-level links. shadcn
  `Table` is not used because `<Link>` cannot wrap a `<tr>`; that is reserved for a
  dedicated data-list primitive.
- Filter chips remain custom because they are URL navigation with pending state, not
  local tabs.

## Verification

- `npx tsc --noEmit` — pass.
- `npm run build` — pass (13 routes).
- axe-core: 0 violations on Home, Feedback, Feedback detail, Issues, Trips, Settings
  and Conductor at 1440px.
- axe-core: 0 violations on the same routes at 390px and 360px.
- No document-level horizontal overflow at 360 or 390px.
- Feedback list: 0 horizontal overflow, shadcn card radius 4px, badge height 20px,
  link-button height 28px.
- No Base UI console warnings after switching link actions to `buttonVariants`.
- Link actions render as real `<a>` elements, not `role="button"`.

## Windows / npm note

The shadcn CLI's dependency step on this machine looked for a local
`node_modules/npm/bin/npm-cli.js`. A temporary `npm` devDependency satisfied it and was
removed after scaffolding. If `shadcn add` fails the same way later, reinstall it
temporarily, add the components, then remove it again.

## Phase 1 progress

- Added `ButtonLink`, a single shadcn `buttonVariants` wrapper for navigation actions.
  All page-header actions on Home, Feedback, Issues, Trips, Settings and the 404 page
  now use it.
- `StatCard` is now a compact shadcn `Card` (112px on Settings instead of the old
  154px decorative cards). The Settings grid uses Tailwind instead of `.stat-grid`.
- `Avatar` is used for feedback rider initials; `Progress` replaces the custom trip
  bars on Home and Trips, with an accessible name per trip.
- Settings runtime/connection sections now use the branded `Panel`.
- `EmptyState`, `PageHeader` and the KPI strip remain intentionally custom; they carry
  product-specific layout rather than generic primitive behavior.

Verification after Phase 1: 0 axe violations on Home, Settings, Trips, Feedback and
Issues at 1440px; 0 on Home and Feedback at 390px; no horizontal overflow.

## Phase 2 progress

- Topbar breadcrumb now uses shadcn `Breadcrumb` / `BreadcrumbLink` / `BreadcrumbPage`
  while keeping the existing 12px compact styling.
- The topbar Conductor action uses the shared `ButtonLink`.
- The skip link is wrapped in a labelled navigation landmark so axe's region rule
  stays clean.
- The custom sidebar is intentionally retained: its cookie-backed 72px rail, mobile
  drawer, focus restore and dark-surface states are already verified and more
  specific than shadcn's `Sidebar` defaults. shadcn primitives are used inside it.

## Phase 3 progress

- The Trips board now filters by service date as well as status. Date and status are
  preserved together in the URL, and "Today" is a one-click shortcut.
- The trip manifest has client-side search, destination, language and live-tester
  filters, natural seat sorting and an explicit "N of M" count.
- Call coverage has client-side search, status and stop filters, with a no-match state.
- Filter controls share `.tableFilters` at 30px height and 10-11px labels instead of
  one-off 9px rows.
- Consistency batch: Panel padding on Issues and trip detail, mobile breadcrumb,
  conductor sheet errors inside the dialog, safe-area viewport, contrast fixes and a
  labelled, focusable manifest scroll region.

Verification: `npx tsc --noEmit` and `npm run build` pass. axe reports 0 violations on
Trips and trip detail at 1440px and 390px, with no document-level horizontal overflow.

## Design language pass

- Removed every `serif-italic` page-title fragment and moved the page header, panel
  titles, trip heroes, KPI values and rating numbers to the sans stack. The serif face
  remains only on the BusFeed wordmark.
- Replaced sentence-style panel titles ("Who is on the bus.", "Every attempt, every
  retry.") with noun labels ("Passenger manifest", "Call coverage", "Alerts").
- Flattened the paper and forest surfaces: removed radial glows from the shell, sidebar,
  pilot strip, urgent panel, trip/detail heroes and the conductor, and replaced gradient
  buttons/progress fills with solid brand colours.
- Collapsed radii to a 4/6/8/10px scale, removed the Settings icon tiles, and raised the
  filter chips and labels from 9px to 10.5px.
- Darkened `--text-muted` and `--muted-2` and the low-opacity sidebar/hero labels so the
  flattened backgrounds still meet 4.5:1.
- Migrated `IssueResolution`, `AlertActions`, `PilotStrip` and `ConductorUnavailable`
  controls to shadcn `Input`, `Textarea`, `Label`, `Button` and `ButtonLink`.
- Labelled the Feedback, Issues and Trips list caps and their home-preview limits so a
  filtered view no longer reads as a total. Settings fact grids now use `<dl>`.

## Server filter depth

- Feedback accepts `q`, `max_rating` and IST date bounds; the UI exposes a debounced
  search, a `≤3★` triage filter and an "average in view" label.
- Issues accepts `q`, `owner`, `unassigned` and IST date bounds; the UI exposes search
  plus All / Unassigned / Mine owner chips.
- Trips accepts `q` across route, service, bus and conductor; search, status and service
  date now preserve each other in the URL.
- `FilterSearch` debounces 350ms, uses `router.replace` and rebuilds the URL from the
  active filter params so search never drops a chip selection.

## Next

Phase 4 remaining detail/forms polish and Phase 5 conductor controls.
