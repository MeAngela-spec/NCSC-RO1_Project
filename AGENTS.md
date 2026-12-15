# Project working agreement

- Use Python for the application. The delivery target is an offline Windows
  installer with the required runtime and dependencies bundled.
- Preserve the supplied NCSC branding, original routing-slip template, current
  document flows and existing data during upgrades.
- A shared offline workspace needs a reachable office network and an awake host.
  Independent installations must not be described as automatically synchronized.
- Never commit an office database, accounts, password/recovery material, uploads,
  environment files, virtual environments, dependency wheels or build output.
  Use fictional data and isolated temporary directories for testing.
- Repository: https://github.com/MeAngela-spec/NCSC-RO1_Project.git.
- This branch is Experiment. The owner requires these changes to be pushed ONLY
  to Experiment; never update main for this work. Respect branch protections. Fetch before publishing,
  preserve intervening changes and never force-push to bypass another update.
- When the Git CLI lacks credentials, use the connected GitHub integration for
  authorized repository writes. Do not request passwords or tokens in chat.
- Report the resulting commit, checks and any material limitations. Always supply
  `git switch Experiment` and `git pull --ff-only origin Experiment` for the owner's existing local clone.
- Never claim an installer exists until its Windows build has succeeded and a
  downloadable artifact is available. Keep source-only and installer instructions
  clearly distinguished until then.

## Protected login presentation

- The owner froze the login design on 27 November 2026. Future document, printing,
  account-management or dashboard updates MUST NOT change its presentation unless
  the owner explicitly requests a login design change.
- Keep login styles isolated in `assets/login.css`, loaded after `assets/style.css`.
  Preserve the login DOM in `login()` in `assets/app.js`, its official logo and
  geometric background. Nonvisual authentication fixes must preserve these visuals.
- Desktop branding stays together at the upper left: 84 px horizontal / 32 px top
  inset, 72 px seal, 14 px republic text, 19 px agency text, 18 px regional-office text.
  The form is capped at 440 px wide, system title at 48 px, and welcome title at
  32 px. Keep these sizes independent of viewport width. Preserve the blue/white
  panel gradient and responsive narrow-screen rules; never disable browser zoom.
- Before a future change to shared styles, review the login at 1366x768 and a
  narrow viewport to ensure no shared selector changes its size or placement.

## Workspace presentation and controls

- Workspace styling is isolated in `assets/workspace.css` and scoped to
  `body[data-workspace]`; it must not affect the protected login or printed pages.
- `assets/ui.js` enhances native select/date/file fields. Preserve the underlying
  fields, names, values, validation and change/input events used by the application.
  New controls must work with keyboard navigation and reduced-motion preferences.
- Keep all UI assets local so the office LAN workspace needs no internet or CDN.
- Keep the desktop workspace frame within the viewport. Scroll lower record,
  source and account lists independently; retain an accessible small-screen and
  high-zoom fallback. Workspace Back buttons restore department and filter context.
- Keep Select documents/Done selecting and the Account Management Add new division
  and Add personnel account buttons visible outside action menus. Keep remaining
  table/list actions in keyboard-accessible three-dot menus. Document actions
  use a three-line menu: upper right below the blue banner in View, upper right in Edit. Preserve every
  underlying action and permission check; keep form submission/cancellation clear.
- Date filtering uses the server's normalized routed_date, with registration date
  as the fallback only when Hard Copy Routed is blank; combine it with Year.

- Multi-recipient assignments are grouped by division. Selected personnel receive
  private access; only groups with no personnel are shared with that division.
  Preserve legacy single assignments and validate all recipients on the host.
- Multiple recipient rows for one subject use the original slip and allow
  print-only date/time edits. Validate row keys and record versions; never write
  printing overrides back into document records.

## Approved Account Management presentation

- Use the owner's cropped Clean Directory reference for the content only. Retain
  the existing global sidebar, top wave header, official seal and frozen login.
- Keep Personnel / Divisions / Archive tabs, the compact filter toolbar, alternating
  pale-blue table rows, round initials, status pills, horizontal three-dot menus
  and bottom pagination. Counts come from actual data; never seed preview names.
- Add division uses the light-blue outlined folder-plus button; Add personnel
  uses the blue gradient plus button. Both stay directly visible in the heading.
- Archive separates personnel and divisions, preserving their existing confirmations,
  access checks and document history. Scope directory styles to its own surface.

## Approved New Document and scalable lists

- New Document follows Guided Entry: title only, source import above the rightmost
  selector, exact worksheet fields, and a review step. Preserve source values and
  original files, grouped/private recipients, custom dropdown entries, and atomic
  monthly Travel Order allocation. Do not introduce invented source columns.
- Keep list rendering bounded (50 entries per page) and query hydration batched
  within one request snapshot. Preserve full matching counts, selection, export,
  chronological order and all access/acknowledgement checks across pages. Never
  describe display pagination as deleting, dropping or sampling stored records.
