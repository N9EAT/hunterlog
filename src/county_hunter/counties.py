'''
County name helpers: state names, name normalization and known spelling
corrections for Hunterlog's county mapping file.
'''

import re
import unicodedata
from typing import Optional, Tuple

STATES = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT",
    "Delaware": "DE", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI",
    "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME",
    "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI",
    "Minnesota": "MN", "Mississippi": "MS", "Missouri": "MO",
    "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
    "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND",
    "Ohio": "OH", "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA",
    "Rhode Island": "RI", "South Carolina": "SC", "South Dakota": "SD",
    "Tennessee": "TN", "Texas": "TX", "Utah": "UT", "Vermont": "VT",
    "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
    "Wisconsin": "WI", "Wyoming": "WY",
}

# Misspellings found in county lookup data, keyed by
# (state, normalized wrong name) -> correct display name.
HL_FILE_CORRECTIONS = {
    # hl_county_file.json as of 2026-11-20
    ("GA", "dooley"): "Dooly",
    ("KY", "elliot"): "Elliott",
    ("MO", "rynolds"): "Reynolds",
    ("NM", "hildago"): "Hidalgo",
    ("PA", "northhampton"): "Northampton",
    # kff_single_county_20261028_2046.json
    ("FL", "highland"): "Highlands",      # KFF-7544
    ("NM", "doaana"): "Dona Ana",         # KFF-7582, garbled "Doña"
}

# RoadRunner abbreviations in needed-county files, keyed by
# (state, normalized RoadRunner name) -> full name used by lookup data.
RR_ABBREVIATIONS = {
    ("LA", "stjohnthebts"): "St. John the Baptist",
}


def norm(name: str) -> str:
    '''
    Normalize a county name for comparison: no accents, lower case,
    "Saint" == "St.", and only letters kept (so "De Kalb" == "DeKalb").

    NOTE: src/components/CountyHunter/countyStore.ts has the same function.
    Keep them identical.
    '''
    s = unicodedata.normalize('NFKD', name)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace('saint', 'st')
    return re.sub(r'[^a-z]', '', s)


def clean_display(name: str) -> str:
    '''Remove junk characters (bad encoding, non-breaking spaces).'''
    s = unicodedata.normalize('NFKD', name)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    s = s.encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'\s+', ' ', s).strip()


def key(state: str, name: str) -> str:
    return f"{state.upper()}|{norm(name)}"


def parse_hl_county(county_str: Optional[str]) -> Optional[Tuple[str, str]]:
    '''
    Parse Hunterlog's "ST, County" string into (state, corrected name).
    Returns None if it is empty or not a valid US state.
    '''
    if not county_str or ',' not in county_str:
        return None
    st, name = county_str.split(',', 1)
    st = clean_display(st).upper()
    name = clean_display(name)
    if st not in STATES.values() or not name:
        return None
    name = HL_FILE_CORRECTIONS.get((st, norm(name)), name)
    return st, name


def parse_state_county(state: str, county: str) -> Optional[Tuple[str, str]]:
    '''Same as parse_hl_county() for data that has separate fields.'''
    if not state or not county:
        return None
    return parse_hl_county(f"{state}, {county}")


def alias_keys_for(state: str, rr_name: str) -> list:
    '''
    Extra keys for a county from a needed file: misspellings that Hunterlog
    spots may carry, and the full name for RoadRunner abbreviations. The
    front end only normalizes, so needed lists include these too.
    '''
    target = norm(rr_name)
    full = RR_ABBREVIATIONS.get((state, target))
    extra = [key(state, full)] if full else []
    if full:
        target = norm(full)
    return extra + [f"{st}|{wrong}" for (st, wrong), right in
                    HL_FILE_CORRECTIONS.items()
                    if st == state and norm(right) == target]
