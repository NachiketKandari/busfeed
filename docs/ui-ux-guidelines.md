# BusFeed UI/UX guidelines

This app is a working surface, not a marketing site. A conductor should be able to
act one-handed between stops; an ops lead should be able to scan what needs
attention without reading a paragraph first. Decoration is allowed, but data wins.

## 1. Data first

- Put the number, status, owner or next action in the first line of a card. Explanatory
  copy is secondary and should be one short sentence at most.
- Keep page subtitles to one line. The page title, meta row and the data itself should
  carry the context.
- Empty states should be compact. Hide a section entirely when it has no data and the
  absence is not actionable; use one quiet line when reassurance matters.
- On mobile, wide tables become stacked cards. Never make operation rows require
  horizontal scrolling.
- Prefer "Next: Wakad", "2 open", "2.8 / 5 average" over descriptions of the same facts.

## 2. Visual language

- Use the sans stack for all UI. The serif face is reserved for the BusFeed wordmark;
  page titles, panel titles, hero routes and numbers stay sans.
- Radius scale: 4px for panels and inputs, 6-8px for rows and cards, 10px for sheets.
  Pills are only for chips, badges and avatars, not for cards or buttons.
- Surfaces are flat: paper, surface and forest fills, with borders doing the separation.
  Do not add radial glows or gradient washes to panels, heroes or the shell.
- Panel headers use a short kicker, a noun title ("Passenger manifest", "Call coverage")
  and at most one subtitle line. Avoid sentence-style headings such as "Who is on the
  bus.".
- Type floor: 10.5px for meta labels and filter chips, 11.5px for subtitles, 16px for
  panel titles, 26-32px for page titles. Numbers use tabular figures.
- Icon tiles are not decoration. Show a bare icon beside its label or number instead of
  wrapping every icon in a bordered square.

## 3. Motion system

Tokens live in `apps/web/app/globals.css`:

| Token | Value | Use |
| --- | --- | --- |
| `--motion-fast` | 120ms | colour, border, pressed feedback |
| `--motion-base` | 180ms | hover lift, focus, most transitions |
| `--motion-slow` | 260ms | drawers, dialogs, route content entrance |
| `--ease-standard` | `cubic-bezier(.2, 0, 0, 1)` | state changes |
| `--ease-out` | `cubic-bezier(.16, 1, .3, 1)` | entrances and movement |

Rules:

- Animate `background-color`, `border-color`, `color`, `opacity`, `transform` and
  `box-shadow`. Do not animate `width`, `height` or `all`.
- Hover lift is only for fine pointers:
  `@media (hover: hover) and (pointer: fine)`. Touch devices get a pressed state instead.
- Every interactive control has a visible `:active` response. The response should darken
  or press the control, never turn it into a light surface with light text.
- `prefers-reduced-motion: reduce` removes entrance movement, smooth scrolling and
  stagger delays. Do not rely on CSS alone for JS smooth scroll; use
  `prefersReducedMotion()` from `lib/motion.ts`.
- Page content uses one short settle-in animation (`page-enter`). Do not animate every
  row; it slows scanning and makes the table feel unstable.

## 4. Interaction states

- Hover only changes one thing at a time. A hover state must never override a selected
  state (`.active`, `.filterChipActive`, dark-surface skins).
- Dark surfaces get their own hover and pressed rules. A generic light hover inside a
  forest panel is a bug, not a variant.
- Icon-only controls are at least 32×32px and have an `aria-label`.
- Use `type="button"` on every non-submit button. Submit buttons stay `type="submit"`.
- Filter links navigate with `scroll={false}` through `components/FilterLink.tsx`; the
  active filter sets `aria-current="page"` and shows a pending state.
- Search filters debounce through `components/FilterSearch.tsx`, replace the URL instead
  of pushing history, and preserve every other active filter parameter.
- After a dialog closes, restore focus to the trigger. After an alert resolves, announce
  the result with `role="status"` or `role="alert"`.

## 5. Focus and keyboard

- Global `:focus-visible` is a 2px orange outline with 2px offset.
- Inputs that remove the native outline must provide a visible ring or border change.
- The mobile drawer and the conductor sheet close on Escape, trap Tab, lock background
  scroll and make the background inert.
- The mobile drawer is `visibility: hidden` when closed so links are not tabbable.
- Include a skip link to `#main-content`.

## 6. Mobile conductor surface

- The primary action is a large, saturated button with at least a 52px height.
- The secondary actions ("Add exception", "Add alert") live in a fixed bottom bar with
  safe-area padding. The page reserves bottom padding for it.
- Empty alerts/exceptions collapse into one line instead of two large cards.
- Touch targets are at least 44px where the action matters. Use padding rather than tiny
  icons.
- The bottom sheet is a real dialog: initial focus, Escape, Tab trap, scroll lock and
  focus restoration.

## 7. React and Next.js practices

- Do not copy props into state inside `useEffect`. Initialise once, key the component by
  the entity id, and update from mutation responses.
- Effects are for external systems: timers, listeners, subscriptions, DOM scrolling,
  speech synthesis. They are not for deriving state or handling click consequences.
- Wrap `router.refresh()` in `useTransition` and keep the action disabled until pending
  work settles. Prefer local optimistic status for the clicked control.
- Use `loading.tsx` for dynamic routes; a filter or sidebar click must produce an
  immediate visual response.
- Keep client components small. The conductor page should eventually split static trip
  content into server components and keep only action islands client-side.
- Never use `window.location.reload()` for in-app mutations. Use `router.refresh()`.

## 8. Colour and contrast

- Body and small meta text must meet 4.5:1. `--muted` and `--muted-2` are dark enough
  for 9–11px labels; dark surfaces override them explicitly.
- Selection is orange-pale, not white. Active segments use the same orange-pale language
  as filter chips.
- The conductor CTA uses a deeper flat orange so white 17px text stays readable.
- Do not use colour as the only status signal: pair it with a label or icon.

## 9. Review checklist

- [ ] Does the first screen show data, not a wall of copy?
- [ ] Does every control have hover, pressed and focus-visible states?
- [ ] Does any hover rule make a dark-surface control unreadable?
- [ ] Does the page work at 360px without horizontal scrolling?
- [ ] Do filters keep scroll position and show the active filter?
- [ ] Does every dialog close on Escape and return focus?
- [ ] Does reduced motion remove movement and stagger?
- [ ] Does the action stay disabled until `router.refresh()` settles?
- [ ] Are empty states compact and honest?
- [ ] Were axe/Lighthouse contrast checks run on the changed route?

## 10. Fixes shipped in this branch

- Repaired the white-on-white ghost button hover inside the dark urgent strip and the
  sidebar close button.
- Added pressed states across buttons, nav links, rows, chips, trip cards and the
  conductor controls. Hover is now guarded for touch.
- Replaced the legacy white segmented-control selection with the orange-pale selected
  state and a real transition.
- Added the 120/180/260ms motion tokens, reduced-motion handling and page/route
  entrance/skeleton motion.
- Reworked feedback and issue tables into stacked mobile cards at ≤820px.
- Made the conductor action bar fixed with safe-area padding; collapsed empty alert and
  exception cards; added focus trap, Escape, scroll lock and focus restoration to the
  sheet.
- Replaced misleading settings campaign failure with a clean, data-first pilot controls
  page.
- Fixed the issue-resolution prop-sync effect that wiped the action note.
- Added loading feedback for route changes, filter pending state, and async button
  pending/`aria-busy` states.
- Improved contrast on muted text, status chips, conductor CTA and selected options.
