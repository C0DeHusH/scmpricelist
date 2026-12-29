MUTI MOTORCYCLE PRICE MANAGER | VERSION 6
Local single-user Python app | Long bond paper, landscape 13 x 8.5 inches

QUICK START
1. Extract the entire ZIP into a writable folder such as Documents.
2. Use Python 3.10 or newer and a current Edge, Chrome or Firefox browser.
   On Windows, double-click Start.bat. If Python is missing, install Python
   from https://www.python.org/downloads/ and enable Add Python to PATH.
   Alternate command: python main.py (macOS/Linux: python3 main.py).
   No pip installs are needed.
3. Keep the terminal open. If the browser does not open, copy the entire
   address shown there into the browser. Run one copy at a time.
4. To exit, close the browser tab and press Ctrl+C in the terminal.

LOGOS AND HIGHLIGHTS
In a regional brand tab, open Logos by brand. Expand any brand to set
both logos on every page, the first page only, or none. For finer control,
choose a corner or Hide separately for each logo and brand page.
Use default follows the brand-wide setting. Factorial is independent.
New installations follow the price sheets with MUTI on all brand pages
and HONDASOC on Mindanao Honda pages. Saved logo settings take priority.

Automatic highlighting compares SRP, LP, card prices, COD, LCP, both down
payments and installment amounts against the imported prices. A changed
amount adds a yellow PRICE CHANGE label. Added or copied entries get a
green NEW MODEL label. For older entries without a source match, the
existing saved amounts are the starting point. Edit lets you choose a
manual label or No highlight. Show highlighted only filters the screen.
Start new comparison clears all labels for this regional brand and uses
its current prices as the new reference. It preserves the original LP audit.

PREVIEW AND DIRECT PRINTING
Choose a brand or Factorial, then use Print selection to choose the current
list, the region, or both regions. Preview PDF shows the saved document.
Print opens the browser print dialog for that same PDF. In browsers that
block embedded PDFs or printing, use Open PDF and the viewer's Print
command. Select long bond paper, landscape, 13 x 8.5 in and actual size.
The compact table heading shows the brand. Every printed page includes
the effective date. Factorial uses its own original effective date.

EFFECTIVE DATE AND LEGACY FILES
Select the region and brand. Choose Brand effective date and Apply date,
or set the date while editing a model to save prices and date together.
Dates apply to the selected regional list only, including all its pages.
Dates are labels. Saving replaces current prices immediately, even when
the effective date is in the future. No automatic scheduling occurs.

Legacy · Price history opens the previous versions for the selected list.
Each change to a brand saves its previous data and printable PDF in a
timestamped ZIP in Legacy/<region>/<brand>. The list shows the time,
effective date, printable model count and reason. Preview to print or save
a PDF. If all rows were hidden, only the data snapshot is available.
The archive is local. Back up the entire Legacy folder and prices.json.
Keep brand.json private because it includes internal pricing and formulas.
Version 5 sample PDFs are provided in the Legacy folder. A previous.json
backup from an earlier installation is imported if available on upgrade.
Earlier user edits without a saved backup cannot be reconstructed.

In List settings, choose a maximum page count per regional brand. Zero is
automatic. Larger limits do not create blank pages. A tight limit shrinks
the rows, so check the preview for readability before printing.
Choose each logo's default corner or Hide. Set overrides for individual
brand pages below the defaults. Page 1 refers to that brand's first page.
Factorial has its own logo controls. Save settings before previewing.

REGIONS, MODEL EDITING AND PRINTING
Choose Mindanao or Luzon, then a brand list. Search by model, code, remark,
or promo period. Edit opens that model and its rules. Add model creates
a new entry. Review generic starting formulas before saving. Copy saved
model as new duplicates a model's last saved values and rules.
Exclude from PDF retains the record for future use. Search only filters
the screen. Promo Period is separately editable and printable. Periods
were separated from source code/remark text when explicitly stated; dates
that were absent or ambiguous in the workbook were not invented.

In List settings, update the effective date, header notes, payment factors,
internal input display names, and maximum page count for a regional brand
list. Zero uses automatic pagination. Setting a smaller maximum combines
source page groups as needed and scales the body text to retain every
printable model. The preview warns about small text; use a higher page
limit if readability matters. The table headings and logos remain full size.
Download list PDF exports just the selected brand. The region PDF exports
the active region's price lists and Factorial. Both regions PDF exports
all lists with both Factorial pages. For printing, use long bond landscape
13 x 8.5 inches (330.2 x 215.9 mm), Actual size / 100%. Page numbers are
continuous within each export; internal amounts and columns A–F remain
excluded from price list PDFs.

FACTORIAL
Select the Factorial tab under a region. Choose 0–9 decimal places and
Save display settings. This changes Factorial screen and PDF display
precision only. Payment calculations use full-precision rates.
The NEW row shows the original source factors. Modified regional brand
factors appear on separate labeled rows. Download Factorial PDF exports
the Factorial alone. The original terms in columns A/E may optionally be
included by checking the box and saving. They are excluded by default.

LP CODE AUDIT
Select LP code audit in either region. Source LP, source code, current LP,
current code and the audit status appear for each model. A changed LP is
marked LP updated; newly added models have no workbook baseline. The LP
audit is private and is never added to price list PDFs.
ADMIT WRONG assigns 1=A, 2=D, 3=M, 4=I, 5=T, 6=W, 7=R, 8=O, 9=N, 0=G.
For 5- and 6-digit amounts, the workbook inserts C before the last three
digits. A final GG is suppressed. All 251 imported source codes match.

FORMULAS
Enter numbers without currency symbols or thousands separators. Optional
leading =. Use + - * / and parentheses. SUM, MIN, MAX, ROUND, ROUNDUP and
ROUNDDOWN are supported. Fixed aliases SRP, SUPPORT, C, D, E identify the
five input fields. Customize their display names per region and brand in
List settings or in Edit > Customize internal input names for this brand.
Names do not change formula aliases. SUPPORT holds column B (promo/support).
The other inputs follow the source worksheet or may be renamed.
Order of calculation: LP, DEBIT, CREDIT, COD, LCP, DP, DP2.
Reference only earlier results. Card prices can contain cents; other
output amounts use whole pesos. Review the live preview before saving.

Examples
LP           SRP+C+D-SUPPORT
Debit card   ROUNDUP(LP*1.02,0)
Credit card  ROUNDUP(LP*1.03,0)
COD          SRP+C+D+1000
LCP          COD+2600
DP 1         5000-SUPPORT
DP 2         10000

Change both DP options individually with a number or formula. No installment
offer suppresses LCP, both DPs and monthly payments. If enabling installment
on a cash-only model, review the example financing defaults before saving.
Monthly payments are (LCP - DP) times the term factor rounded up. Skygo
KING 150 option 2 uses nearest-peso rounding. Only referenced inputs
affect results. Some source rules use fixed amounts; review them after
changing SRP or support.

DATA AND BACKUP
The supplied Mindanao and Luzon workbooks were imported once. There is no
ongoing Excel connection. Mindanao contains 143 visible entries in eight
price lists; Luzon contains 108 in six. Hidden models and historical sheets
are omitted. M.BRANCHES2 is labeled Honda. Source effective dates are
December 2026; they have been retained and are editable.
Luzon KLX150 MY27 referenced the previous model's LTO amount; its value is
now an editable local input. The fractional Luzon Bajaj MAXIMA CARGO
credit-card price (264800.64) is kept. All imported saved calculation
values and LP codes were compared with the underlying workbook and match.

The original.json and luzon.json files hold the starting catalogs; the
program automatically adds the Luzon list if upgrading an older saved
Mindanao catalog. The original embedded MUTI and Hondasoc logos are used.
Changes to either region and regional settings are stored in prices.json
alongside the program. Back up this file after important changes.
previous.json holds the prior saved version. To restore, stop the app,
move prices.json to a safe backup folder and copy the chosen backup into
the program folder as prices.json. Without prices.json the starting
catalogs are used. Keep all program and data files private.

UPGRADING FROM AN EARLIER VERSION
Stop the old app and back up prices.json if present. Extract the new ZIP
into the app folder, replacing the supplied program files but keeping
prices.json and previous.json. All previous saved model and pricing changes
remain. Promo periods are separated on first load and Luzon is added.
