# Data Revenue De-Identifier

**Browser version (main path for clients):** `web/` + `deid/web.py`. The same Python engine
runs in the browser via Pyodide in a Web Worker; X-ray text detection runs with ONNX Runtime
Web (`web/ocr.js`, same PP-OCRv4 detection model). Files never leave the browser. Build with
`python tools/build_web.py` (output `web/dist`, a static site); `.github/workflows/pages.yml`
publishes it to GitHub Pages on push to main. Sample mode only (max 200 images).

**Inside the client portal:** `web/engine.html` + `web/engine.js` are the same engine with no
screen. A Data Revenue page (the client portal, in its own look) loads engine.html in a hidden
frame and sends it the same scan / start / package calls by message; only `datarevenue.io`
pages and a developer's own machine are answered. The files are still processed in the
client's tab, and the portal gets back only the finished zip, the summary and the private key.

**Formats (v1.3):** spreadsheets (CSV, XLSX, XLS), documents and emails (`deid/documents.py`:
.msg with attachments, .eml, PDF text layer, DOCX/DOC/ODT/PPTX/RTF/HTML; output is a cleaned
.txt per document), images (DICOM, JPG, PNG, TIFF, BMP), and zips (opened safely, 3 levels).
People in documents become consistent labels (`deid/people.py`). The client picks
**business** data (business dates kept, birth dates cut, business IDs like "PO Number" kept)
or **health** data (Safe Harbor, every date cut to the year). Test files: `tools/make_doc_fixtures.py`.

**Inventory mode (v1.4, desktop only):** `deid/inventory.py` + `deid/inventory_report.py`.
"Inventory a whole drive" on the first screen counts everything on a drive or folders (built
for multi-terabyte drives) for a quote, copying and changing nothing: files and size by type,
extension, year and folder; records in spreadsheets (CSV/XLSX/XLS) and SQLite databases;
kinds of personal data judged from COLUMN NAMES only; zip contents from the zip index (never
unpacked); likely duplicates (same size + head/middle/tail fingerprint, files of 1 MB+);
largest files. OneDrive/Dropbox online-only files are counted but never opened (opening
downloads them). Output: `DataRevenue_Inventory_<Company>_<date>.zip` (HTML report, JSON with
the buyer answers, CSVs). Folder/file names are hidden (Folder 1, Spreadsheet 3) unless the
client ticks "Show folder and file names". The full file list with names goes only to the
private folder. Headless: `app --inventory <drive or folder> <out>`. Live server databases
are measured with the DRC scanner instead.

**Desktop version:** the same engine packaged for Windows/macOS (below).

Free desktop app (Windows + macOS) that Data Revenue clients download to make a safe data
sample in minutes. Runs fully offline: drag in spreadsheets (CSV, XLSX) and images (DICOM,
JPG, PNG, TIFF, BMP), it removes identifiers under HIPAA Safe Harbor, asks the 15 Data
Snapshot questions while it works, and produces one zip to send us:

- a random sample of de-identified rows and images (or everything, if chosen)
- `data_summary.html` / `.json`: a profile of the WHOLE data set (fill rates, ranges, common
  values with small-cell suppression) plus the client's answers (Snapshot keys)
- `DEIDENTIFICATION_REPORT.txt` with the owner attestation

The study-code key stays on the client's computer in `Documents/Data Revenue/Private - keep
on this computer`.

## Code

- `deid/rules.py`: column classification (header + values) and Safe Harbor transforms
- `deid/tables.py`: two-pass spreadsheet processing, sampling, profiling
- `deid/images.py`: DICOM allowlist header rebuild, metadata strip, OCR text redaction
- `deid/profile.py`: whole-table column profile on de-identified values
- `deid/package.py`: summary page + zip; questions in `deid/ui/buyer_questions.json` (what
  AI and data buyers ask first; keys shared with the Data Snapshot use its option keys)
- `deid/pipeline.py`: scan files/folders, run sample or full
- `deid/ui/index.html` + `app.py`: the window (pywebview: Edge WebView2 / macOS WebKit)

## Develop

```powershell
.\.venv\Scripts\python -m pytest -q tests
```

```powershell
.\.venv\Scripts\python app.py
```

`tools/ui_smoke.py <input> <shots>` clicks through the real window and saves screenshots.
`tools/make_samples.py` makes FAKE test data. `app --cli <in> <out>` runs headless.

## Release

Push a tag like `v1.1.0` to GitHub: `.github/workflows/build.yml` tests, builds the Windows
installer (Inno Setup, per-user, no admin) and two Mac disk images (Apple chip, Intel),
smoke-tests each packaged app on fake data, and attaches them to a GitHub Release with
stable names (`DataRevenue-DeIdentifier-Setup.exe`, `DataRevenue-DeIdentifier-mac-*.dmg`)
so the website links never change. Signing runs only when these repo secrets exist:
Windows `WIN_CERT_PFX`, `WIN_CERT_PASSWORD`; Mac `MAC_CERT_P12`, `MAC_CERT_PASSWORD`,
`MAC_SIGN_IDENTITY`, `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_APP_PASSWORD`.

Website page: `LOVABLE_DEIDENTIFIER_DOWNLOAD_PAGE.md` (paste into the datarevenue.io project).

Known limits: unsigned builds warn on first open; face photos are not blurred; names in free
text are caught when they appear in a name column, after a title, after a label such as "POC:" or
"Attn:", under "BILL TO", or start with a listed first name, so an unusual name in the middle of a
sentence can still be missed; first launch on
Windows takes several seconds while the system web engine starts.
