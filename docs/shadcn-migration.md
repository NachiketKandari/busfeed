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

## Next

Phase 1 — shared primitives: PageHeader, EmptyState, StatCard/KPI wrappers, Avatar,
Breadcrumb, Progress, Tooltip, and the remaining panel headers. Migrate the rest of
Home, Issues, Trips and Settings. Keep the conductor flow until Phase 5.
