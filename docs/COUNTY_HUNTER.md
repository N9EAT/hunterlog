# County Hunter fork

County hunting add-on for Hunterlog, kept separate from upstream
(`cwhelchel/hunterlog`, branch `dev12`) so upstream updates merge cleanly.

Features:

- **NEW county tags** in the spot grid for spots in a county you still need,
  read from RoadRunner Logger "Needed Counties" files.
- **County QSO export**: ADIF of only the QSOs that have a US county.
- **County lookup files**: your own POTA/KFF and SOTA county lists, used until
  Hunterlog ships the same data.

All new code is in two folders. Upstream files have 9 added lines, nothing
removed.

## 1. Changes to upstream files (9 lines)

Search for `county hunter` to find them. After an upstream merge, these are
the only places that can conflict: keep upstream's version and add these
lines back.

### `src/api.py` (2 lines)

| Where | Line |
|---|---|
| imports, after `from api_imports import ImportApi` | `from county_hunter import CountyHunterApi  # county hunter fork` |
| `JsApi.__init__`, after `self.extras = ExtrasApi(self.db, self.programs)` | `self.county_hunter = CountyHunterApi(self.db)  # county hunter fork` |

Makes `window.pywebview.api.county_hunter.*` available to the front end.

### `src/components/AppMenu/MenuItems/Extras/ExtrasDropdownMenu.tsx` (5 lines)

| Where | Lines |
|---|---|
| imports, after `import DebugToolsMenuItem ...` | `import CountyHunterMenuItem from '../../../CountyHunter/CountyHunterMenuItem'; // county hunter fork` |
| first items inside `<Menu ...>`, before the `MigrateMenuItem` item | `<MenuItem onKeyDown={avoidBubblingUp}>` containing `<CountyHunterMenuItem />`, then `<Divider />` |

### `src/components/SpotViewer/SpotViewer.tsx` (2 lines)

| Where | Line |
|---|---|
| imports, after `import { checkApiResponse2 } from '../Utilities/util';` | `import NeededCountyChip from '../CountyHunter/NeededCountyChip'; // county hunter fork` |
| `reference` column `renderCell`, right after `<span id="parkName">...</span>`, inside `<Badge>` | `<NeededCountyChip row={x.row} />` |

## 2. New files

### Backend: `src/county_hunter/`

| File | Purpose |
|---|---|
| `__init__.py` | Exports `CountyHunterApi`. |
| `api.py` | `CountyHunterApi`: `get_needed()`, `choose_needed_dir()`, `lookup_counties(refs)`, `set_use_own_files(use)`, `open_own_files_dir()`, `export_county_qsos(award, since, include_imported)`. Settings in `<hunterlog data>/county_hunter_settings.json`: `needed_dir` (default `C:\RoadRunner Logger Data\Needed Counties Files`), `use_own_county_files` (default true). |
| `counties.py` | State names, name matching (`norm()`: ignores case, accents, spaces, punctuation; "Saint" = "St."), spelling fixes for lookup data (`HL_FILE_CORRECTIONS`), RoadRunner abbreviations (`RR_ABBREVIATIONS`). |
| `needed.py` | Reads RoadRunner needed-county `.txt` files, newest file per award. Award types: overall (USA-CA), band, mode (SSB, Digital, CW), other (Satellite, never matched to spots). |
| `sources.py` | Reference to county lookup order: your own JSON files, then Hunterlog's lookup. **Swap-over point**, see section 4. |
| `export.py` | Own ADIF writer: `CNTY` as `ST,County`, correct band names (including 2m), DXCC/COUNTRY for Alaska and Hawaii, `SOTA_REF`. |

### Front end: `src/components/CountyHunter/`

| File | Purpose |
|---|---|
| `countyStore.ts` | Loads needed lists, looks up spot counties through the backend (batched, cached), decides which awards a spot is needed for by band and mode. `normCounty()` must stay identical to `norm()` in `counties.py`. |
| `NeededCountyChip.tsx` | Filled **NEW CNTY** (needed for USA-CA) or outlined **NEW 20m** / **NEW SSB** (band or mode award only) tag, with the award list on hover. |
| `CountyHunterMenuItem.tsx` | "County Hunter" button in the Extras menu. |
| `CountyHunterModal.tsx` | County Hunter window: needed-files folder and award list, county lookup files, export options. |

### Docs

`docs/COUNTY_HUNTER.md`: this file.

## 3. Upstream code the add-on relies on

Not changed, but check these first if an upstream update breaks the add-on:

- County data: the `county` field on spots and QSOs (`"ST, County"`),
  `utils/county.py` `County().get_county_str(ref, program)` (program is
  `POTA`, `WWFF` or `SOTA`; it was `get_county_str(ref)` before dev12 of
  2026-11-30, and `sources.py` handles both), the downloaded files
  `hl_county_file.json` and `hl_county_sota_file.json`.
- Database and settings: `db.qsos.get_qsos_from_app()`, `db.session`,
  `db.config.get_value('my_call')` and `'my_grid6'`; `Qso` columns `call, freq,
  mode, qso_date, time_on, rst_sent, rst_recv, name, gridsquare, sig, sig_info,
  pota_ref, sota_ref, wwff_ref, tx_pwr, comment, county, from_app`.
- App plumbing: `fs/data_file.DataFile`, `fs/glob.hl_data_dir`,
  `version.__version__`, pywebview file and folder dialogs.
- Front end: `HlModal2`, `checkApiResponse2`, `showSuccessToast`,
  `useMessageQueue`, `SpotRow` fields `reference`, `frequency`, `mode`,
  `county`, and the `reference` column in `SpotViewer.tsx`.

## 4. County lookup files and switching to Hunterlog's data

Lookup order for every spot and QSO:

1. JSON files in `<hunterlog data>/county_hunter/`
   (`C:\Users\<you>\AppData\Local\hunterlog\data\county_hunter\`). Format is
   detected from the fields; newer files win:
   - `[{kff_id, pota_id, state, county}]` (kff_single_county_*.json)
   - `[{sota_ref, state, county}]` (sota_lookup.json)
   - Hunterlog's own `[{POTA-ID, WWFF-ID, LOCATION, COUNTIES}]`
   A reference listed with more than one county (e.g. KFF-0680, Gateway) gets
   no county.
2. Hunterlog's lookup (`utils/county.py`): POTA, WWFF and SOTA. The program
   is picked from the reference format in `HunterlogSource.program_for()`:
   `US-` POTA, `KFF-` WWFF, anything with `/` SOTA.
3. The county Hunterlog saved on the spot or QSO.

Status as of 2026-12-12:

| Data | On hunterlog.us | Own file still needed? |
|---|---|---|
| SOTA (`sota_lookup.json`) | yes, `hl_county_sota_file.json`, identical (29,220 summits) | no, can be deleted |
| KFF/POTA (`kff_single_county_20261028_2046.json`) | no, still the 2026-11-10 file (missing 267 parks, 55 differ) | yes |

When hunterlog.us has the newer KFF data, untick **Use my own county files**
in Extras > County Hunter, or delete the files from the folder. If Hunterlog
changes how lookups are called again, `HunterlogSource.lookup()` in
`src/county_hunter/sources.py` is the only place to update.

Known data problems handled in `counties.py`:

| Data | Problem | Fix |
|---|---|---|
| hl_county_file.json (2026-11-20) | Dooley, Elliot, Rynolds, Hildago, Northhampton | corrected spellings |
| kff_single_county_20261028_2046.json | KFF-7582 `Do?a Ana` (bad encoding) | Dona Ana |
| kff_single_county_20261028_2046.json | KFF-7544 `Highland`, FL | Highlands |
| RoadRunner needed files | `St. John the Bts` | matches St. John the Baptist |

## 5. Upstream bugs noticed (not changed here)

- `bands.py`: `bandNames` is missing `'2m'`, so Hunterlog writes 2m QSOs as
  `1.25m` in ADIF (and every band above is shifted). The county export uses
  its own band table.
- `hl_county_file.json`: rows for US-3037 and US-10218 have shifted columns
  (comma in park name); some Michigan names have bad encoding.
- Running from source with an empty data folder crashes in spot updates
  (`'Continents' object has no attribute 'pota'`) until `continents.json`
  and `wwff_continents.json` are copied from `data/` into the user data folder.

## 6. Merge history

| Date | Upstream | Result |
|---|---|---|
| 2026-11-27 | dev12 at 753a744 (2 commits) | clean |
| 2026-12-12 | dev12 at 0e19a6e (30 commits: WHOTA, QRZ lookup, SOTA counties, themes, spot grid rework) | conflict in `SpotViewer.tsx` imports only (upstream removed 3 imports); `sources.py` updated for `get_county_str(ref, program)`; new Python packages, run `pip install -r requirements.txt` |

## 7. Taking upstream updates

Run these in the project folder (`C:\Users\marti\Documents\hunterlog_county`):

```powershell
git fetch upstream
git merge upstream/dev12
.\.venv\Scripts\python -m pip install -r requirements.txt
npm install
npm run build
git push
```

`npm run build` rebuilds `dist\hunterlog.exe`; close Hunterlog first.

Local setup (not in git): `.venv` (Python 3.9; install `greenlet` as a
prebuilt wheel first: `pip install --only-binary=greenlet "greenlet>=3.1.0"`),
`node_modules`, `gui/` build output.
