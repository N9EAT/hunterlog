'''
Where counties come from: reference (park / summit) -> (state, county).

Two sources, tried in order:

1. LocalFiles - JSON lookup files you drop into the county_hunter folder in
   Hunterlog's data directory. Stop-gap until Hunterlog ships the same data:
     - kff_single_county_*.json  [{kff_id, pota_id, state, county, ...}]
     - sota_lookup*.json         [{sota_ref, state, county, ...}]
     - hl_county_file.json style [{POTA-ID, WWFF-ID, LOCATION, COUNTIES}]
   The format is detected from the fields, so file names don't matter.
   Newer files win when two files have the same reference.

2. Hunterlog - Hunterlog's own lookup (utils/county.py). Today this covers
   POTA and KFF only.

SWITCHING OVER when Hunterlog ships the newer KFF data or SOTA counties:
turn off "Use my own county files" in Extras > County Hunter (or delete the
files). If Hunterlog adds SOTA under a new function, add it to
HunterlogSource.lookup() below - nothing else needs to change.
'''

import json
import logging as L
import os
from typing import Dict, Optional, Tuple

from county_hunter.counties import parse_hl_county, parse_state_county
from fs.glob import hl_data_dir

log = L.getLogger(__name__)

County = Tuple[str, str]
LOCAL_DIR = hl_data_dir / 'county_hunter'

AMBIGUOUS = ('', '')   # a reference listed with more than one county


class LocalFiles:
    def __init__(self, folder=LOCAL_DIR):
        self.folder = str(folder)
        self.refs: Dict[str, County] = {}
        self.files = []   # [{file, kind, rows, date}] for the UI
        self._stamp = None

    def _scan_stamp(self):
        try:
            return tuple(sorted(
                (f, os.path.getmtime(os.path.join(self.folder, f)))
                for f in os.listdir(self.folder) if f.lower().endswith('.json')))
        except OSError:
            return ()

    def reload_if_changed(self):
        stamp = self._scan_stamp()
        if stamp == self._stamp:
            return
        self._stamp = stamp
        self.refs, self.files = {}, []
        # oldest first so newer files overwrite
        for fn, mtime in sorted(stamp, key=lambda x: x[1]):
            self._load(os.path.join(self.folder, fn), fn, mtime)
        log.info(f"county_hunter: {len(self.refs)} refs from local files")

    def _load(self, path, fn, mtime):
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                rows = json.load(f)
        except Exception as ex:
            log.warning(f"county_hunter: cannot read {fn}", exc_info=ex)
            return
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            return

        found: Dict[str, set] = {}

        def add(ref, county):
            if ref and county:
                found.setdefault(ref.strip().upper(), set()).add(county)

        sample = rows[0]
        if 'sota_ref' in sample:
            kind = 'SOTA'
            for r in rows:
                add(r.get('sota_ref'), parse_state_county(r.get('state'), r.get('county')))  # NOQA E501
        elif 'pota_id' in sample or 'kff_id' in sample:
            kind = 'POTA/WWFF'
            for r in rows:
                c = parse_state_county(r.get('state'), r.get('county'))
                add(r.get('pota_id'), c)
                add(r.get('kff_id'), c)
        elif 'POTA-ID' in sample:
            kind = 'POTA/WWFF'
            for r in rows:
                c = parse_hl_county(f"{r.get('LOCATION', '')[3:]}, {r.get('COUNTIES', '')}")  # NOQA E501
                add(r.get('POTA-ID'), c)
                add(r.get('WWFF-ID'), c)
        else:
            log.info(f"county_hunter: {fn} is not a county lookup file")
            return

        for ref, counties in found.items():
            self.refs[ref] = counties.pop() if len(counties) == 1 else AMBIGUOUS
        self.files.append({'file': fn, 'kind': kind, 'refs': len(found),
                           'date': mtime})

    def lookup(self, ref: str) -> Optional[County]:
        return self.refs.get(ref)


class HunterlogSource:
    '''Hunterlog's built-in lookup. Add new upstream lookups here.'''

    def __init__(self):
        self._county = None
        try:
            from utils.county import County as HlCounty
            self._county = HlCounty()
        except Exception as ex:
            log.warning('county_hunter: Hunterlog county file unavailable',
                        exc_info=ex)

    def lookup(self, ref: str) -> Optional[County]:
        if self._county is None:
            return None
        # POTA (US-) and WWFF (KFF-) only, as of Hunterlog 0.0.12
        return parse_hl_county(self._county.get_county_str(ref))


class Resolver:
    def __init__(self):
        self.local = LocalFiles()
        self.hunterlog = HunterlogSource()
        self.use_local = True

    def lookup(self, ref: str) -> Optional[County]:
        '''(state, county) for one reference, or None if unknown/multi.'''
        ref = (ref or '').strip().upper()
        if not ref:
            return None
        if self.use_local:
            self.local.reload_if_changed()
            c = self.local.lookup(ref)
            if c is not None:
                return None if c == AMBIGUOUS else c
        return self.hunterlog.lookup(ref)

    def lookup_many(self, refs) -> Optional[County]:
        '''County shared by every reference (for 2-fers), else None.'''
        found = {self.lookup(r) for r in refs if r}
        if len(found) == 1:
            return found.pop()
        return None
