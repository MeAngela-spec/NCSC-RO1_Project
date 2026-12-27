# NCSC-RO1_Project
Document Routing and Tracking System

Python document routing and tracking for NCSC Regional Office I. The starting
source is the `NCSC_RO1.zip` supplied on 24 November 2026. Existing document
flows, NCSC assets, routing-slip template and sample files are retained.

## Experiment — Daily dashboard and Action Center (0.9.0)

The six existing dashboard cards show distinct documents received, registered,
forwarded, acknowledged, updated and completed during the selected activity day
(default: today, Philippine time). Open any card to see the authorized matching
documents, separated by Internal / External and worksheet, 25 per page. A
document may appear in more than one activity card. Registered counts explicit
registration events, not bulk imports. Received requires an explicit Date
Received; an external Hard Copy Routed field alone is not a physical receipt.
Completed uses the newly recorded status transition, never an invented
historical completion date.

Action Center replaces the old unfiltered Work Queue. Action Items show current
classification, routing, acknowledgement and due-date tasks for records
administrators; staff see their own and shared assignments and follow-ups;
viewers have deadline monitoring only. Deadline monitoring uses explicit due
dates through seven days ahead, including overdue records. Recent Activity shows
up to ten relevant events on the selected office date. Existing Year and Date
filters still apply to the register overview; the activity cards independently
use the selected date and the Action Items always represent current tasks.

The dashboard gets aggregate counts and bounded results from a lean, batched
snapshot instead of downloading the full active and deleted registers, including
their attachments and sources. The existing register loads on navigation.
Original branding, login, register/worksheet panels, data, document routing and
print flows are retained. A small desktop-only outer inset aligns the sidebar
and workspace. The Windows installer version is 0.9.0; the Windows workflow
rebuilds it on Experiment pushes. Use the installer artifact only after the
workflow succeeds.

## Experiment — Worksheet controls and complete routing slips (0.8.0)

The sidebar identity stays fixed while its navigation scrolls. Divisions open in
stages: division, Internal / External, then Incoming / Outgoing / Travel Orders
or the original external worksheets. Existing division/filter context and private
recipient access remain in effect. The larger three-line document menu uses the
same neutral item styling for Print slip, Download and Edit document.

Staff and administrator Status dropdowns follow the selected worksheet's original
Excel validation list, including its original capitalization. Other / Specify
retains imported or custom values. New references use a separate, atomic yearly
sequence for each document prefix, for example `RO1-OO-2026-00001`. Existing
references are reserved and retained exactly. CL, CF, MC, OUT and JA are the
approved initial defaults for Communication Letter, Copy Furnished, Memorandum
Circular, Outgoing and Job Application. Worksheets without a reference column do
not gain an invented one; monthly Travel Order numbering remains separate.

Print slip offers Ready to print or Edit slip for one or several documents.
The editor uses calendar dates, hour/minute controls and AM/PM. Leaving a time
blank uses the printing time; explicit times remain unchanged on reprint. Each
printout retains all eleven routing rows from the original template, with blank
rows available for handwriting. Continuations repeat the complete grid and action
legend. DRN contains actual references. Office fields use codes without appended
personnel names or numbered suffixes. Action Taken, with the nine official choices
and Other / Specify, fills Notes / Remarks / Actions instead of per-row subjects.
All slip edits are print-only and retain record version/access checks.

Slip editing renders ten rows per page and supports up to 200 routing entries
per request; unusually long content continues at the existing font size. Requests
over the safe layout limits show an explanatory message. Print preparation loads
selected records in batches and releases the database before file conversion.
The 50-row document paging and existing large-list safeguards remain in place.
Validation uses isolated fictional fixtures, all 23 worksheet profiles, actual
PDF conversion and a 10,000-record workload. The installer is version 0.8.0 and is
rebuilt by the Windows workflow; use its artifact only after the run succeeds.

## Experiment — Guided New Document (0.7.0)

New Document uses the approved Guided Entry layout within the existing sidebar
and wave header. Its title has no duplicate logo/agency block. Import email or
file sits above the rightmost worksheet selector. Choose worksheet, Enter details
and Review are separate steps. Each of the 23 original worksheet definitions owns
its complete field set; no generic fields replace unusual source columns. From,
Requested Actions, recipients, Status, Staff and Type use searchable dropdowns
where applicable. The nine routing actions include Other / Specify; imported
custom values remain editable. Recipients support multiple divisions and named
personnel with the existing private/shared access rules. Source files retain
their original bytes and provenance after registration. Travel Order numbering
is still allocated atomically on the host and resets by month.

Large lists now hydrate records in a request-local SQLite snapshot with batched
queries, rather than querying files, source information, divisions and receipts
for every row. The workspace requests compact list payloads and shares worksheet
metadata. Document, Deleted Documents and imported-source lists render at most
50 entries per page; counts, search, date filters, exports and Select all matching
still cover the full matching set. Dropdown results render up to 150 choices at
a time, with search across every option. No records are deleted or sampled by
these display limits. Combined lists resolve equivalent Internal/External
headings (for example SUBJECT and Subject) into one populated display column
without renaming saved source fields. Supporting SQLite indexes are added during normal startup.

Validation includes every worksheet's exact saved fields, receipt/privacy parity,
source retention/retry, and an isolated 10,000-document workload. These checks
are a tested scale, not a guarantee for unlimited documents or every host PC.
The Windows workflow rebuilds and tests the versioned offline installer on each
push; use the artifact for this commit after its run succeeds. Office data,
accounts and uploads are not bundled with source or installers.

## Experiment — Account Directory (0.6.1)

This version is published only on `Experiment`. The `main` branch is unchanged.
Account Management follows the approved cropped Clean Directory design inside
the existing workspace. Personnel, Divisions and Archive are separate tabs. The
Personnel directory has combined name/username, division, access and status
filters; round initials, alternating pale-blue rows, status pills, horizontal
three-dot actions and working pagination. Add division uses the approved light
blue outlined button; Add personnel uses the approved blue gradient button.
Archive separates personnel and divisions with their existing restore, permanent
delete and confirmation behavior. Totals use live records; no demo personnel or
divisions are added. The global header, sidebar, seal and login remain unchanged.

View/Edit now use the approved Modern Registry page layout inside the existing
workspace: official agency header, compact adaptive fields, grouped recipients,
files/MOVs and acknowledgement history. View actions sit at the upper right below
the banner; Edit actions sit at the upper right. Save/Cancel remain visible.
Subject columns are wider, with justification and a guard against stretched gaps.

Account Management includes Active/Archived divisions, restore and permanent
delete. Affected routes move to **Needs Classification**, retaining documents,
files and source values. Adding/restoring an unambiguous matching division
reclassifies eligible routes automatically. Named routes keep the same personnel
IDs and never become shared; ambiguous/inactive matches stay pending. Archiving
also archives and signs out the division's accounts. Restore returns only accounts
archived with that division to their previous access setting; permanent division
deletion leaves personnel archived.

MOV/file hover cards show Preview; click opens View document. Original PDF/images
are served directly. Office previews use the bundled converter instead of HTML
reconstruction; source page settings and installed fonts determine rendering.
Download always retains original bytes. External/protected links show source
information and open at their service with its internet/sign-in requirements.

It retains the current Internal/External navigation in the original navy Floating
Sections sidebar, with curved outer corners, the supplied centered seal and agency
identity, translucent menu groups and the lower profile card. The top header uses
layered blue waves and a red accent. Existing accented summary cards, pastel folders
and the scrollable Work Queue remain. The header shows name/office only; logout
is in the sidebar, with a red confirmation action. The supplied official NCSC WebP
seal is bundled unchanged. Login geometry is retained; only card shadow/gradient
were refined.

Each Division now contains Internal → Incoming / Outgoing / Travel Orders and
External → all original source worksheets. Page filters and sidebar links retain
the selected division together with Year/Date; global register links clear the
division explicitly. Account Management creation buttons and Select documents /
Done selecting stay directly visible. Other row/list actions retain their menus.
MOV links use compact single-line labels with the full destination on hover and
in the supporting-link preview. Original MOV/MOVS/REPLIED-MOVS headings, stored
URLs and export values are retained.

Incoming and Outgoing are separate Internal views of the original
`INCOMING_OUTGOING` sheet. Direction is stored separately from source cells;
new documents and imports use the selected direction. Existing combined rows
without a direction appear under **Needs classification**. Records officers can
use **Select documents → Set register / direction** to classify a batch or correct
an older misplaced import, without rewriting its cells, files or assignments.
Neither TYPE nor DATE RELEASED is used to guess direction. Divisions offer
Internal and External tabs within the selected division's authorized records.

Imports carry their destination from the open register through preview,
header re-reading and confirmation. Recognized worksheets from the other register
are rejected before importing anything. For an unrecognized file, explicitly
choose its Internal/External worksheet. Source columns and blank values remain.
Document lists, Work Queue and exported matrices use oldest dates first; date
column headings sort that column oldest first. Travel months run January to
December. Original row numbers, references and date text are unchanged.

The register catalog contains definitions only, with zero seeded documents:

- Internal: `INCOMING_OUTGOING` and `TRAVEL ORDER`.
- External: all 21 worksheets of the supplied monitoring workbook, in source order.

Imports from those worksheets retain original column order, separate AFS/OPS
Action Taken fields, original references, dates, types and blank status values.
Legends, right-hand summaries and pre-numbered rows without a Subject are excluded
from document records. Empty worksheets remain available. Unnamed source columns
with content retain their positional labels (`Column 7`, for example); their
values are not silently merged into a differently named field. The source file
remains downloadable by authorized records staff. No source workbooks are bundled.

Travel Orders are grouped by the month in their original order number. Existing
numbers remain unchanged. For a new order, choose its year/month and leave Subject
blank to generate `TRAVEL ORDER NO. YYYY-MM-01`, `02`, etc. Each month resets to 01;
allocation checks imported numbers and runs within the write transaction.
Other fields are left blank until entered. View/Edit and Excel export retain the
source fields; Travel Order Excel exports include month separators.

The Experiment installer uses a distinct application ID, shortcuts, mutex and
`NCSCRO1-Experiment` data/config folder. It does not migrate or clear the stable
installation's workspace automatically. Configure an Experiment host and connect
Experiment clients to that host; use a different port if a stable host is already
running on the same PC. An existing workspace is not automatically copied.

To test this branch from an existing clone:

```powershell
git fetch origin
git switch Experiment
git pull --ff-only origin Experiment
.\.venv\Scripts\python.exe desktop.py
```

The Windows build runs for pushes to Experiment and produces a separately named
Experiment installer. Its presence is confirmed only after the workflow succeeds.
The offline LAN host must remain awake and reachable; no cloud service was added.

## Existing application capabilities

The workspace uses soft NCSC gradients, accented summaries, accessible searchable
choices and calendar pickers. All styles and controls are bundled locally.
The separate login design and official print templates are preserved.
Desktop workspaces keep headings, summaries and filters visible while the lower
record/source/account list scrolls. Back restores the previous workspace view,
including its division and filters. Import remains available in the top toolbar.
New document and Import file stay directly beside Year and Date in the upper-right
toolbar, in that order. Three-dot menus group secondary document, worksheet,
account and list actions. The Date picker filters by Hard Copy Routed (registration date when blank), combines with
Year, and applies to document counts and filtered print/export results.
Context menus include consistent icons and separate destructive actions. The
sidebar uses the approved Floating Sections layout: centered official NCSC
branding, glass navigation groups and a compact profile card above Log out.
Its outer right corners are rounded without changing the approved sidebar design.
Desktop branding spans the full sidebar height; the main title stays above the
workspace. Long navigation lists scroll independently, including on short screens.
Logout confirmation and role-specific navigation remain in place.
Division Summary keeps soft blue, rose and indigo folders with readable dark
labels. Papers stay hidden until hover or keyboard focus, with a gentle lift
and highlight. Reduced-motion settings keep the highlight without movement.
Opening a folder keeps the active filters.
Workspace dialogs use sizes appropriate to confirmations, forms, document
details and wide import previews. Short values no longer occupy tall empty
boxes; text areas grow with content and keep long text scrollable. Secondary
document actions are in a three-line menu, including Download; Save changes
and Cancel edit remain directly available.

- Multiple divisions and personnel per document: add one recipient row per division,
  select several personnel, or leave personnel blank for that division's shared inbox.
  Private recipients remain visible only to the selected people and authorized
  overseeing accounts, even when another division on the document has a shared inbox.
- A single subject with multiple recipients can use independent routing rows on
  the original slip. Review each row's date/time before printing; these edits do
  not overwrite saved records. Existing single-recipient documents remain supported.
- Document menus sit at the upper right below the banner in View and upper right in Edit. Save
  changes and Cancel edit stay outside the menu; the header X closes the dialog.
- Individual staff logins, personal/shared document access and grouped accounts.
- Persistent division registration and permanent archived-login removal that
  preserves audit history and keeps private assignments restricted.
- Separate staff inbox reports: My Assignments, Division Inbox and Inter-Division
  Routing. The latter includes only accessible documents assigned to multiple
  divisions; private assignments remain private.
- Overseeing accounts can review Recipient acknowledgements in View document,
  including each selected person’s pending/acknowledged state and timestamp.
  Shared inboxes retain one acknowledgement to clear the division’s New badge;
  additional members can record their own named receipt on inter-division documents.
  Re-routing resets current acknowledgement progress and preserves activity history.
- Year filters on dashboard/register/deleted documents, with retained review comments and attributed history.
- Drag-and-drop source import and multiple supporting-file uploads.
- Centered 10 pt routing entries, Action Taken remarks, and bounded preview/print caches.
- Division dashboard summaries and six status counters with matching filters.
- Sequential yearly references in the format `RO1-{document prefix}-YYYY-00001`.
- Divisions sidebar folders with document counts; optional staff assignment
  filtered by the selected division and validated by the host.
- Adaptive Excel / CSV and document imports, including saved email intake.
- Document viewing, editing, routing, requested actions, status and MOV files.
- Excel reports keep the official NCSC letterhead above a continuous table. Only
  rows are frozen so horizontal scrolling does not split the merged letterhead.
- Excel / Word / PDF reports, readable print matrices and original-template slips,
  including print-only text editing before printing a shared multi-document slip.
- Bulk source selection/deletion, filtered Select all, batch restoration and
  administrator-only permanent deletion with confirmation and version checks.
- Worksheet Status choices follow their original Excel lists; generic records use
  For routing, Received, Pending, Ongoing, Completed, For Comment, For Signature
  and Other / Specify. Password changes verify the generated
  recovery code and display a replacement code after success.
- SQLite database and supporting files stored together in a local `data` folder.

The current interface opens in a browser served by Python on the host computer.
It works without internet for local records and files. Internet links require
their own service access. Several divisions sharing one workspace need a
reachable office LAN and an awake host; installing separate database copies
does not automatically synchronize them.

## Windows installer

The chosen setup is a shared workspace over the office LAN. `desktop.py` adds
host/client connection settings, a persistent data directory, host controls,
safe existing-data import and consistent backup. The Windows build bundles
Python, application dependencies and a private print converter. Office users
do not install Python or run pip themselves.

The Actions workflow builds on Windows and verifies both the frozen executable
and the installed application before uploading an installer artifact. Download
only a successful build's **NCSC-RO1-Windows-Installer** artifact. A source
commit alone is not evidence of a completed installer. See [DESKTOP-GUIDE.md](DESKTOP-GUIDE.md)
for setup, migration, office networking and updates.

For source development, exact-template PDF conversion can use locally installed
Word or LibreOffice. The full Windows installer includes its own converter.
The program retains the existing browser-based document interface.

## Developer setup on Windows

Install Git and Python 3.12 64-bit on the development PC. In PowerShell:

```powershell
git clone https://github.com/MeAngela-spec/NCSC-RO1_Project.git
cd NCSC-RO1_Project
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --open-browser
```

Open `http://127.0.0.1:8765` and create the first administrator locally.
To run the desktop connection launcher from source, use `python desktop.py`.
See `START-HERE.txt` for the existing application's workflows. Legacy batch
launchers expect the offline wheels supplied in the previous ZIP distribution;
those third-party packages are not committed here. The commands above install
dependencies for development. They are not the planned end-user installation.

## Update a local checkout

Run inside the cloned `NCSC-RO1_Project` folder:

```powershell
git status
git pull --ff-only origin main
```

Stop the running application before updating its source. Back up the entire
local `data` folder before an application or database upgrade. Git updates
source files; it does not replace or synchronize office records.

## Repository workflow

Requested changes are edited and checked, committed and pushed to `main`
without an additional confirmation when repository policy allows it. Each
completed update reports its commit and the pull command above. This happens
during project work; it is not a background watcher of the developer's laptop.

Office databases, accounts, recovery codes, uploads, `.venv`, build output and
installers are excluded from Git. Test and release artifacts should be provided
through the release/build process, never by committing live records.

## Source check

```powershell
py -3.12 -m compileall -q app.py intake.py matrix_print.py print_jobs.py reports.py routing.py
```

Windows installation, office networking and physical printer output must be
verified on the target computers before office rollout.
