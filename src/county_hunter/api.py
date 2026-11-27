'''
CountyHunterApi: the pywebview API for the County Hunter add-on.

Front end calls look like window.pywebview.api.county_hunter.get_needed()
'''

import datetime
import json
import logging as L
import os
import platform
import time

import webview

from county_hunter import needed
from county_hunter.export import build_export
from county_hunter.sources import Resolver
from fs.data_file import DataFile

log = L.getLogger(__name__)

SETTINGS_FILE = 'county_hunter_settings.json'
DEFAULT_DIR = r'C:\RoadRunner Logger Data\Needed Counties Files' \
    if platform.system() == 'Windows' else ''


def _response(success: bool, message: str, **kwargs) -> str:
    return json.dumps({'success': success, 'message': message, **kwargs})


class CountyHunterApi:
    def __init__(self, db):
        # underscore names so pywebview does not expose them to javascript
        self._db = db
        self._settings_file = DataFile(SETTINGS_FILE)
        self._resolver = Resolver()
        self._resolver.use_local = self._settings()['use_own_county_files']
        try:
            os.makedirs(self._resolver.local.folder, exist_ok=True)
        except OSError:
            log.warning('county_hunter: cannot create local county folder')

    # ---- settings ----------------------------------------------------------

    def _settings(self) -> dict:
        s = {'needed_dir': DEFAULT_DIR, 'use_own_county_files': True}
        try:
            text = self._settings_file.read()
            if text:
                s.update(json.loads(text))
        except Exception as ex:
            log.warning('county_hunter: bad settings file', exc_info=ex)
        return s

    def _save_settings(self, s: dict):
        if not self._settings_file.exists:
            self._settings_file.create()
        self._settings_file.write(json.dumps(s, indent=2))

    # ---- javascript API ----------------------------------------------------

    def get_needed(self) -> str:
        '''Needed-county lists: newest file of each award in the folder.'''
        folder = self._settings()['needed_dir']
        try:
            awards = needed.load_newest(folder)
        except Exception as ex:
            log.exception('county_hunter: error loading needed files')
            return _response(False, 'Error reading needed county files',
                             ext=str(ex), transient=True)

        local = self._resolver.local
        local.reload_if_changed()
        return _response(
            True, '', folder=folder,
            folder_ok=bool(folder) and os.path.isdir(folder),
            awards=[a.to_json() for a in awards],
            use_own_files=self._resolver.use_local,
            own_files_dir=local.folder,
            own_files=local.files)

    def lookup_counties(self, refs: list) -> str:
        '''
        County for each spot reference, from the county sources (your own
        files first, then Hunterlog's). {ref: "ST, County"}; unknown refs
        are left out so the front end uses the county Hunterlog sent.
        '''
        out = {}
        for ref in refs or []:
            c = self._resolver.lookup(ref)
            if c:
                out[ref] = f"{c[0]}, {c[1]}"
        return _response(True, '', counties=out)

    def set_use_own_files(self, use: bool) -> str:
        s = self._settings()
        s['use_own_county_files'] = bool(use)
        self._save_settings(s)
        self._resolver.use_local = bool(use)
        return self.get_needed()

    def open_own_files_dir(self) -> str:
        try:
            os.startfile(self._resolver.local.folder)  # Windows only
            return _response(True, '')
        except Exception as ex:
            log.warning('county_hunter: cannot open folder', exc_info=ex)
            return _response(False, 'Cannot open folder', transient=True)

    def choose_needed_dir(self) -> str:
        result = webview.windows[0].create_file_dialog(
            webview.FOLDER_DIALOG,
            directory=self._settings()['needed_dir'] or '')
        if not result:
            return _response(True, '')

        s = self._settings()
        s['needed_dir'] = result[0]
        self._save_settings(s)
        log.info(f"county_hunter: needed dir set to {result[0]}")
        return self.get_needed()

    def export_county_qsos(self, award_name: str = '', since: str = '',
                           include_imported: bool = False) -> str:
        '''
        Save an ADIF file of QSOs that have a US county.

        :param award_name: if given, only QSOs in counties still needed for
            that award
        :param since: YYYY-MM-DD, only QSOs on or after this date
        :param include_imported: also QSOs imported into Hunterlog from ADIF
        '''
        try:
            only_keys = None
            if award_name:
                folder = self._settings()['needed_dir']
                match = [a for a in needed.load_newest(folder)
                         if a.name == award_name]
                if not match:
                    return _response(False, f'Award "{award_name}" not found',
                                     transient=True)
                only_keys = set(match[0].keys)

            since_date = None
            if since:
                since_date = datetime.date.fromisoformat(since)

            if include_imported:
                from db.models.qsos import Qso
                qsos = self._db.session.query(Qso).all()
            else:
                qsos = self._db.qsos.get_qsos_from_app()

            my_call = self._db.config.get_value('my_call')
            my_grid = self._db.config.get_value('my_grid6')
            text, n, no_county = build_export(
                qsos, my_call, my_grid, self._resolver, only_keys, since_date)

            if n == 0:
                return _response(False, 'No QSOs with a county matched',
                                 transient=True)

            fn = f"{time.strftime('%Y%m%d-%H%M%S')}_county_qsos.adi"
            path = webview.windows[0].create_file_dialog(
                webview.SAVE_DIALOG, save_filename=fn,
                file_types=('ADIF files (*.adi;*.adif)',))
            if not path:
                return _response(True, '')
            if isinstance(path, (list, tuple)):
                path = path[0]

            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)

            log.info(f"county_hunter: exported {n} QSOs to {path}")
            return _response(
                True, f'Exported {n} county QSOs '
                      f'({no_county} QSOs without a county left out)')
        except Exception as ex:
            log.exception('county_hunter: export failed')
            return _response(False, 'Error exporting county QSOs',
                             ext=str(ex))
