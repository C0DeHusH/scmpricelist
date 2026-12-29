# MUTI SCM Motorcycle Price Manager — V9 Cloud / Vercel Edition
Read START_HERE.txt first for V7 and V8 upgrades, batch editing and backups.

## What is included

This is a complete Python FastAPI project upgraded from the supplied V7 ZIP.
It has the required Vercel entrypoint `app.py`, root route `/`, dependency
manifest, Python version and FastAPI project configuration. The original 14
regional brand lists (143 Mindanao models and 108 Luzon models), source LP
codes, editable inputs/formulas, logos, highlights, per-brand effective dates,
remarks/promo columns, page limits, Factorial sheet and landscape 13 × 8.5 in
PDF preview/download/printing are preserved.

**Important:** Do not upload this as a static Vercel Drop site. It needs a
Python backend and a real PostgreSQL database. Keep the repository PRIVATE:
it contains internal price calculations and source pricing. The original
V6 ZIP is unchanged.

## Deploy to the existing Vercel project

1. Extract the ZIP. The folder that contains `app.py`, `vercel.json`,
   `requirements.txt`, `.python-version` and `pricelist/` is the project root.
   Include the complete folder, including hidden configuration files.
2. Open your Vercel dashboard and select the existing **scmpricelist** project.
   Connect a **private** GitHub repository containing the extracted files.
   In **Settings → Build and Deployment**, select FastAPI (the supplied
   config also sets it), correct the Root Directory, and turn off any old
   Build Command, Install Command or Output Directory overrides left over
   from the previous 404 deployment. Do not set an output directory like dist.
3. In Vercel's Marketplace/Storage, connect a private PostgreSQL database
   such as Neon to this project. Choose a plan suitable for company use.
   Copy the pooled, SSL-required PostgreSQL connection string into
   `DATABASE_URL` (some integrations provide `POSTGRES_URL`, also supported).
   The database user must be allowed to create tables and read/write them.
   Use separate databases and secrets for Production and Preview.
4. In **Settings → Environment Variables**, add these for Production.
   If deploying a Preview, configure separate preview values first.

   | Variable | Value |
   | --- | --- |
   | DATABASE_URL | Private PostgreSQL connection URL from the provider; retain SSL options |
   | SCM_ADMIN_PASSWORD | Your own strong administrator password, at least 12 characters |
   | SCM_SESSION_SECRET | A random secret, at least 32 characters |

   Generate a secure random secret locally with:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   Enter the generated value as SCM_SESSION_SECRET in Vercel. Do not commit
   any actual password, database URL or session secret to Git or include them
   in the ZIP. Treat all three as sensitive. No default cloud password exists.
5. Commit/push the complete project to the linked private repository and
   redeploy the latest commit to Production. Open
   https://scmpricelist.vercel.app/ after the deployment reports Ready.
   If your existing project has a different alias, use its assigned URL.
6. The first screen should be Sign in. If a setup-required page appears
   instead of 404, verify the three environment values and redeploy.
   Enter your configured admin password. On first successful database
   access, application tables and the 251 starting models are created.
   Changes are saved in the shared database. Redeploying does not reset it.

### Alternative: deploy with Vercel CLI

On your computer, install Node.js and the Vercel CLI. From the directory
containing app.py:
```powershell
npm install -g vercel
vercel login
vercel link
```
Select your existing scmpricelist project during linking. Configure the
database and environment secrets in its dashboard as above. Then:
```powershell
vercel --prod
```
Confirm the intended project and deployment URL. Avoid committing the
generated .vercel directory or environment files.

## Use the system

- Sign in with the administrator password. All prices, internal inputs,
  source audits, PDF files and model data routes are behind sign-in.
- Select Mindanao or Luzon and a brand; edit a model or add a new one.
  List settings controls date, factor rates, print size/page count, input
  display labels and logo positions. Factorial has its own display decimals.
- Click Preview PDF, Print, or Download. Select paper 13 × 8.5 in,
  landscape, actual size / 100% in your printer driver. Browser PDF printing
  may require choosing Open PDF and then the browser's print command.
- Legacy · Price history lists the versions archived from earlier saves.
  Click Preview PDF to view an immutable prior brand PDF. The original
  three previous-edition PDFs included in V6 are also available there.
  Export current data downloads the current catalog as a private JSON.
- Concurrent edits are checked using a shared revision number. If a save
  fails due to another session, refresh and reapply the intended edit.
  Revisions, old brand PDFs and new prices commit together.
- There is one administrator password shared by authorized users, not
  separate user accounts. Sessions expire after 12 hours.
  Sign out when finished. Rotate the password/secret if compromised.
  This version does not track individual employees' identities or changes.

### Local Windows test (optional)

Install Python 3.12, then from the extracted root run:
```powershell
python -m pip install -r requirements.txt
```
Double-click Start_Local.bat or run `python local_start.py`. Enter a strong
password for the local session and open http://127.0.0.1:8000/. With no
DATABASE_URL, this writes an independent local file local-prices.sqlite3.
This fallback is intentionally disabled on Vercel. A local test does not
change the cloud database unless you deliberately set DATABASE_URL.

### Import data already saved in V6 (optional)

The supplied ZIP contains the 251 starting models and original prior PDFs,
but no user-edited prices.json or per-brand snapshot ZIPs. If you already
have such files on your PC, back them up first. With your intended
PostgreSQL DATABASE_URL set in your local process environment and the
dependencies installed, run this optional one-time import from the new
project root:

```powershell
python import_local.py "C:\path\to\old\price-manager" --confirm
```

The old directory must contain prices.json, with optional Legacy folders.
This imports snapshots inside Legacy/region/brand/*.zip, including their
saved PDFs, and refuses a target database with existing saved changes or
history. It does not reconstruct edits that were never backed up. If the old
installation only has previous.json, preserve it separately. Always back up
the cloud database using your provider's backup/export facility; a JSON
catalog export alone does not include historical PDFs.

## Deployment troubleshooting

| Symptom | Check |
|---|---|
| 404 NOT_FOUND | Confirm Root Directory contains app.py and requirements.txt; remove old frontend build/output overrides; view deployment's build logs and resources. |
| Setup required (503) | Set genuine DATABASE_URL, SCM_ADMIN_PASSWORD and SCM_SESSION_SECRET in the correct Vercel environment and redeploy. |
| Sign in fails with database error | Check PostgreSQL connection, credentials, SSL, allowed network access and creation privileges. |
| Prices changed in another session | Refresh and reapply the intended change; do not overwrite another user's edits. |
| Preview/print blocked | Download PDF or open PDF in the browser's built-in PDF viewer, then print. |

The original V6_Reference.txt is retained for detailed calculation and print
behavior references. Its local V6 startup and local storage instructions
do not apply to the cloud edition.

## Validation and limits

The included API tests exercise sign-in and access control, all 251 imported
LP audit records, PDF formats, model addition and editing, regional dates,
Factorial, logo changes, snapshot archive retrieval, version conflicts,
persistence after reopening the storage connection, and logout.
The tests use SQLite with the same service and transaction interface.
The PostgreSQL production connection and actual Vercel deployment require
your own project and credentials, and were not live-tested here.

A brand can contain up to 500 models. Requests are capped at 3 MB for
resource control. Very large lists or unusually high PDF page counts can
hit Vercel function response/time limits; export by brand or region.
Use encrypted HTTPS and a private repository/database. The old source
data and previous-edition PDFs are included; do not publish them publicly.
