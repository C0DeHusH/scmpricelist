# MUTI Motorcycle Pricing Management System | January 2027

## Cloud setup

Use the extracted directory containing app.py as the project root in the
private Vercel FastAPI project. Replace the application tree to remove
obsolete modules and reference PDFs. Keep private environment settings
and the existing database outside the source tree. Deploy the Python app
with the included vercel.json and requirements.txt. Leave static output
and custom build overrides unset.

| Variable | Value |
| --- | --- |
| DATABASE_URL | Private PostgreSQL connection string with SSL and table creation and read/write privileges. POSTGRES_URL is also accepted. |
| SCM_ADMIN_PASSWORD | Administrator password of 12 to 1,024 characters |
| SCM_SESSION_SECRET | Random secret of at least 32 characters |

Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Use separate preview and production databases and secrets. Keep the repository
private because the bundled catalogs contain internal prices and formulas.
Do not publish the folder as a static site.

## Automatic January replacement

On first database initialization this release replaces both regional catalogs
with the January workbooks. An existing, different catalog is saved in Archive
before replacement. The import also records price changes in Price history.
All 247 models start with January comparison values. Accounts, existing
archives, logo placement and Factorial display preferences are retained.
Page limits return to automatic. The import marker is kept in the database
separately from price snapshots. Restarts and redeployments preserve edits.

Sign in and check Honda in Luzon for 35 active models and Mindanao for 47.
The first BEAT FI (STD) PLAYFUL has LP 76,150 in both regions. Its first
downpayment is 1,000 in Luzon and 5,000 in Mindanao.
Local SQLite and cloud PostgreSQL databases are separate.

## Permissions

Viewers can see all internal fields and print price lists. Editors can also
edit both regions, manage settings, download private data and use saved copies.
Only admin can manage staff, replace lists, restore a snapshot or clear the
archive. The admin password is managed through SCM_ADMIN_PASSWORD.
A staff access change invalidates that account's sessions. Passwords for
named staff are stored as salted hashes separately from price snapshots.
Concurrent catalog updates use a version check. Refresh after a conflict.

## Workbook reconciliation

The January workbook without a regional suffix supplies Mindanao. The Luzon
workbook supplies Luzon. Visible models on the active price sheets were used.
Hidden rows, old branch worksheets and superseded revisions are excluded.

| List | Mindanao | Luzon |
| --- | ---: | ---: |
| Honda | 47 | 35 |
| Kawasaki | 16 | 10 |
| Suzuki | 24 | 26 |
| Skygo | 6 | 6 |
| Yamaha | 29 | 25 |
| Yamaha Push Model | 4 | — |
| Suzuki Push Model | 9 | — |
| Bajaj | 6 | 4 |
| Total | 141 | 106 |

Mindanao Honda retains 16 December 2026 and Suzuki retains 1 December 2026.
The other Mindanao lists and Factorial show 2 January 2027. Luzon Honda
and Yamaha retain 16 December 2026. Its other lists and Factorial retain
1 December 2026. Review dates before issuing a new edition.

The initial LP amounts and codes, card prices, COD, LCP, both downpayments
and seven installment terms were checked against the saved workbook results.
Three cash-only rows have no downpayment. Luzon Honda CBR150R uses a numeric
185,000 from text in A66. Luzon Kawasaki KLX150 MY27 uses the 1,500 LTO
charge referenced in D30 by F32 as its own editable input. Changes to the
other motorcycle will therefore leave this charge unchanged.

Selecting a new DP amount replaces only that option's formula with the new
whole-peso amount. The price engine applies the row's rounding rule and
the brand's full-precision monthly factors. For formula-driven pricing open
Edit. Existing fixed charges remain fixed. Check the live preview after
changing input amounts.

PDFs use 13 by 8.5 inch landscape pages. Print at actual size. Model
exclusions and inactive status affect the PDF. Search filters the screen.
Use Archive to save or restore both regions together. A JSON download contains
private pricing information. Clearing the archive cannot be undone.

## Tests

Install the runtime dependencies and httpx, then run
`python -m unittest discover -s tests`. Tests use temporary SQLite databases.
They cover login, permissions, session invalidation, catalog counts, LP codes,
PDFs, price editing, archive clearing, restore, concurrent saves and persistence.

## Price history

Open Price history from the top bar. Search by model, code or user and filter
by region, brand, price, downpayment or monthly installments. Expand the
installment rows to see both plans by term. Increases and decreases show
signed amounts. The time shown is Philippine time.

All signed-in staff can read the log. The database records monetary changes
from this release onward, including bulk saves and restores. The initial
workbooks are the starting values. Existing archive snapshots are not
backfilled. Replacement lists match by model and code, with unmatched rows
shown as additions or removals. Clearing the Archive leaves this log intact.
Use individual staff logins for attribution. Changes under a shared admin
login appear as admin.
