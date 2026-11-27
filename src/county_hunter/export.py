'''
ADIF export of QSOs that have a US county.

This uses its own small ADIF writer (instead of Hunterlog's) so the county
export format stays the same whatever upstream changes, and so we can write
CNTY as "ST,County" (ADIF style, no space) and use correct band names.
'''

import datetime
import logging as L
from typing import List, Optional, Set, Tuple

from county_hunter.counties import key, parse_hl_county
from county_hunter.needed import BANDS
from county_hunter.sources import Resolver
from db.models.qsos import Qso
from version import __version__

log = L.getLogger(__name__)

# Alaska and Hawaii are separate DXCC entities
DXCC = {
    'US': ('United States', '291'),
    'AK': ('Alaska', '6'),
    'HI': ('Hawaii', '110'),
}


def qso_refs(qso: Qso) -> list:
    refs = []
    for field in (qso.sig_info, qso.pota_ref, qso.wwff_ref, qso.sota_ref):
        for ref in (field or '').split(','):
            ref = ref.strip().upper()
            if ref and ref not in refs:
                refs.append(ref)
    return refs


def resolve_county(qso: Qso, resolver: Resolver) -> Optional[Tuple[str, str]]:
    '''
    The QSO's county as (state, name), from its park/summit reference(s).
    Falls back to the county Hunterlog stored with the QSO. A multi-park QSO
    only counts if every reference is in the same county.
    '''
    refs = qso_refs(qso)
    if refs:
        found = resolver.lookup_many(refs)
        if found:
            return found
    return parse_hl_county(qso.county)


def band_name(freq_khz: float) -> str:
    for lo, hi, label in BANDS.values():
        if lo <= freq_khz <= hi:
            return label
    return ''


def _f(name: str, value) -> str:
    if value is None:
        return ''
    value = str(value)
    if value == '':
        return ''
    return f"<{name}:{len(value)}>{value} "


def qso_adif(q: Qso, state: str, county: str, my_call: str,
             my_grid: str) -> str:
    try:
        freq_khz = float(q.freq)
    except (TypeError, ValueError):
        freq_khz = 0.0

    time_on = q.time_on.strftime('%H%M%S') if q.time_on else ''
    qso_date = q.qso_date.strftime('%Y%m%d') if q.qso_date else ''
    pota_ref = q.pota_ref or (q.sig_info if q.sig == 'POTA' else '')
    wwff_ref = q.wwff_ref or (q.sig_info if q.sig == 'WWFF' else '')
    sota_ref = q.sota_ref or (q.sig_info if q.sig == 'SOTA' else '')

    return ''.join([
        _f('CALL', q.call),
        _f('QSO_DATE', qso_date),
        _f('TIME_ON', time_on),
        _f('FREQ', f"{freq_khz / 1000.0:.6f}".rstrip('0').rstrip('.')
           if freq_khz else ''),
        _f('BAND', band_name(freq_khz)),
        _f('MODE', q.mode),
        _f('RST_SENT', q.rst_sent),
        _f('RST_RCVD', q.rst_recv),
        _f('NAME', q.name),
        _f('STATE', state),
        _f('CNTY', f"{state},{county}"),
        _f('COUNTRY', DXCC.get(state, DXCC['US'])[0]),
        _f('DXCC', DXCC.get(state, DXCC['US'])[1]),
        _f('GRIDSQUARE', q.gridsquare),
        _f('SIG', q.sig),
        _f('SIG_INFO', q.sig_info),
        _f('POTA_REF', pota_ref),
        _f('WWFF_REF', wwff_ref),
        _f('SOTA_REF', sota_ref),
        _f('TX_PWR', q.tx_pwr),
        _f('COMMENT', q.comment),
        _f('STATION_CALLSIGN', my_call),
        _f('MY_GRIDSQUARE', my_grid),
        '<EOR>\n',
    ])


def build_export(qsos: List[Qso], my_call: str, my_grid: str,
                 resolver: Resolver,
                 only_keys: Optional[Set[str]] = None,
                 since: Optional[datetime.date] = None) -> Tuple[str, int, int]:
    '''
    Returns (adif text, exported count, skipped-without-county count).
    '''
    lookup = resolver
    records = []
    no_county = 0

    for q in sorted(qsos, key=lambda q: (q.time_on or datetime.datetime.min)):
        if since and q.qso_date and q.qso_date < since:
            continue
        found = resolve_county(q, lookup)
        if not found:
            no_county += 1
            continue
        state, county = found
        if only_keys is not None and key(state, county) not in only_keys:
            continue
        records.append(qso_adif(q, state, county, my_call, my_grid))

    header = (
        f"Hunterlog County Hunter export {datetime.datetime.now():%Y-%m-%d %H:%M}\n"  # NOQA E501
        f"{_f('ADIF_VER', '3.1.4')}{_f('PROGRAMID', 'hunterlog')}"
        f"{_f('PROGRAMVERSION', __version__)}\n<EOH>\n"
    )
    return header + ''.join(records), len(records), no_county
