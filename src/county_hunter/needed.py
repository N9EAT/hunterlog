'''
Reads "needed counties" text files (RoadRunner Logger format) from a folder.

File names look like:
    Needed Counties for N9EAT - USA - CA Award 2026-11-20.txt
    Needed Counties for N9EAT - 20 Meters Award 2026-08-16.txt

The folder usually holds many dated copies of each award. Only the newest
file for each award is used.

File contents:
    <title line>
    <blank>
    Alabama:
    Autauga, Barbour, Bibb, ...
    Walker, Winston
    <blank>
    Arkansas:
    ...
'''

import datetime
import logging as L
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from county_hunter.counties import STATES, alias_keys_for, key

log = L.getLogger(__name__)

FILE_RE = re.compile(
    r'^Needed Counties for (?P<call>\S+) - (?P<award>.+?) Award '
    r'(?P<date>\d{4}-\d{2}-\d{2})\.txt$', re.IGNORECASE)

# band award name -> (low kHz, high kHz, label)
BANDS = {
    '160': (1800.0, 2000.0, '160m'),
    '80': (3500.0, 4000.0, '80m'),
    '60': (5330.0, 5410.0, '60m'),
    '40': (7000.0, 7300.0, '40m'),
    '30': (10100.0, 10150.0, '30m'),
    '20': (14000.0, 14350.0, '20m'),
    '17': (18068.0, 18168.0, '17m'),
    '15': (21000.0, 21450.0, '15m'),
    '12': (24890.0, 24990.0, '12m'),
    '10': (28000.0, 29700.0, '10m'),
    '6': (50000.0, 54000.0, '6m'),
    '2': (144000.0, 148000.0, '2m'),
}

MODE_GROUPS = {
    'SSB': ['SSB', 'USB', 'LSB', 'AM', 'FM', 'PHONE', 'DV'],
    'PHONE': ['SSB', 'USB', 'LSB', 'AM', 'FM', 'PHONE', 'DV'],
    'CW': ['CW'],
    'DIGITAL': ['FT8', 'FT4', 'RTTY', 'PSK', 'PSK31', 'DATA', 'DIGI',
                'DIGITAL', 'JS8', 'MFSK', 'OLIVIA', 'JT65', 'JT9', 'Q65',
                'MSK144', 'FSK441', 'VARA', 'SSTV'],
}


@dataclass
class Award:
    name: str            # e.g. "USA - CA", "20 Meters"
    file: str
    date: str            # YYYY-MM-DD
    kind: str            # 'all' | 'band' | 'mode' | 'other'
    label: str           # short tag for the UI: CNTY, 20m, SSB, ...
    band: Optional[List[float]] = None   # [low kHz, high kHz]
    modes: Optional[List[str]] = None
    keys: List[str] = field(default_factory=list)   # "ST|normname"
    count: int = 0       # needed counties in the file
    unknown_states: List[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return self.__dict__.copy()


def classify(award_name: str) -> dict:
    up = award_name.upper()
    m = re.match(r'^\s*(\d+)\s*METERS?\b', up)
    if m and m.group(1) in BANDS:
        lo, hi, label = BANDS[m.group(1)]
        return {'kind': 'band', 'band': [lo, hi], 'label': label}
    for word, modes in MODE_GROUPS.items():
        if re.search(rf'\b{word}\b', up):
            label = {'PHONE': 'SSB', 'DIGITAL': 'Digital'}.get(word, word)
            return {'kind': 'mode', 'modes': modes, 'label': label}
    if re.search(r'\bCA\b', up) or 'MIXED' in up:
        return {'kind': 'all', 'label': 'CNTY'}
    return {'kind': 'other', 'label': award_name}


def parse_file(path: str) -> Optional[Award]:
    fn = os.path.basename(path)
    m = FILE_RE.match(fn)
    if m:
        award_name, date = m.group('award').strip(), m.group('date')
    else:
        award_name = os.path.splitext(fn)[0]
        date = datetime.date.fromtimestamp(
            os.path.getmtime(path)).isoformat()

    text = _read_text(path)
    if text is None:
        return None

    keys: List[str] = []
    unknown: List[str] = []
    count = 0
    state = None
    # first line is the title
    for raw in text.splitlines()[1:]:
        line = raw.replace('\xa0', ' ').strip()
        if not line:
            continue
        if line.endswith(':'):
            name = line[:-1].strip()
            state = STATES.get(name)
            if state is None:
                unknown.append(name)
            continue
        if state is None:
            continue
        for county in line.split(','):
            county = county.strip()
            if not county:
                continue
            count += 1
            keys.append(key(state, county))
            keys.extend(alias_keys_for(state, county))

    if count == 0:
        log.info(f"county_hunter: no counties found in {fn}, skipping")
        return None

    return Award(name=award_name, file=fn, date=date, keys=keys,
                 count=count, unknown_states=unknown, **classify(award_name))


def _read_text(path: str) -> Optional[str]:
    for enc in ('utf-8', 'cp1252'):
        try:
            with open(path, 'r', encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except OSError as ex:
            log.error(f"county_hunter: cannot read {path}", exc_info=ex)
            return None
    return None


def load_newest(folder: str) -> List[Award]:
    '''Parse the newest file of each award in the folder (not subfolders).'''
    if not folder or not os.path.isdir(folder):
        return []

    newest: Dict[str, tuple] = {}
    for fn in os.listdir(folder):
        path = os.path.join(folder, fn)
        if not fn.lower().endswith('.txt') or not os.path.isfile(path):
            continue
        m = FILE_RE.match(fn)
        award = m.group('award').strip().upper() if m else fn.upper()
        sort_key = (m.group('date') if m else '', os.path.getmtime(path))
        if award not in newest or sort_key > newest[award][0]:
            newest[award] = (sort_key, path)

    awards = []
    for _, path in newest.values():
        a = parse_file(path)
        if a:
            awards.append(a)

    order = {'all': 0, 'band': 1, 'mode': 2, 'other': 3}
    awards.sort(key=lambda a: (order[a.kind], a.band[0] if a.band else 0,
                               a.name))
    return awards
