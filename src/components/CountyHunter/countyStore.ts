/*
 * County Hunter add-on: holds the needed-county lists loaded from the
 * backend (window.pywebview.api.county_hunter) and answers "is this spot in
 * a needed county?".
 */
import * as React from 'react';

export interface NeededAward {
    name: string;
    file: string;
    date: string;
    kind: 'all' | 'band' | 'mode' | 'other';
    label: string;
    band: [number, number] | null;   // kHz
    modes: string[] | null;
    keys: string[];
    count: number;
    unknown_states: string[];
}

export interface OwnFile {
    file: string;
    kind: string;
    refs: number;
    date: number;   // unix seconds
}

export interface NeededState {
    loaded: boolean;
    folder: string;
    folderOk: boolean;
    awards: NeededAward[];
    useOwnFiles: boolean;
    ownFilesDir: string;
    ownFiles: OwnFile[];
    version: number;   // bumps when spot counties are looked up
}

interface AwardIndex {
    award: NeededAward;
    keys: Set<string>;
}

let state: NeededState = {
    loaded: false, folder: '', folderOk: false, awards: [],
    useOwnFiles: true, ownFilesDir: '', ownFiles: [], version: 0
};
let index: AwardIndex[] = [];
const listeners = new Set<() => void>();

function emit() {
    listeners.forEach((l) => l());
}

interface NeededJson {
    folder: string;
    folder_ok: boolean;
    awards: NeededAward[];
    use_own_files: boolean;
    own_files_dir: string;
    own_files: OwnFile[];
}

export function setNeeded(json: NeededJson) {
    // county sources may have changed: look spot references up again
    refCounty.clear();
    state = {
        loaded: true, folder: json.folder, folderOk: json.folder_ok, awards: json.awards,
        useOwnFiles: json.use_own_files, ownFilesDir: json.own_files_dir,
        ownFiles: json.own_files || [], version: state.version + 1
    };
    index = json.awards.map((a) => ({ award: a, keys: new Set(a.keys) }));
    emit();
}

// ---- spot reference -> county, from the backend county sources ----------
// (your own lookup files first, then Hunterlog's). null = backend has none,
// so the county Hunterlog put on the spot is used.
const refCounty = new Map<string, string | null>();
const pending = new Set<string>();
let flushTimer: ReturnType<typeof setTimeout> | null = null;

function flushLookups() {
    flushTimer = null;
    const refs = Array.from(pending);
    pending.clear();
    if (refs.length == 0 || !window.pywebview?.api?.county_hunter)
        return;
    window.pywebview.api.county_hunter.lookup_counties(refs).then((r: string) => {
        const j = JSON.parse(r);
        const found: Record<string, string> = j.counties || {};
        refs.forEach((ref) => refCounty.set(ref, found[ref] ?? null));
        state = { ...state, version: state.version + 1 };
        emit();
    });
}

/** County for a spot: from the county sources, else the spot's own. */
export function spotCounty(reference: string, spotCounty: string | undefined | null): string | null {
    if (!reference)
        return spotCounty || null;
    if (!refCounty.has(reference)) {
        if (!pending.has(reference)) {
            pending.add(reference);
            if (flushTimer === null)
                flushTimer = setTimeout(flushLookups, 50);
        }
        return spotCounty || null;
    }
    return refCounty.get(reference) || spotCounty || null;
}

/** Ask the backend for the needed lists again (re-reads the folder). */
export function reloadNeeded(): Promise<string> | undefined {
    if (!window.pywebview?.api?.county_hunter)
        return undefined;
    const p: Promise<string> = window.pywebview.api.county_hunter.get_needed();
    p.then((r: string) => {
        const j = JSON.parse(r);
        if (j.success)
            setNeeded(j);
    });
    return p;
}

let started = false;
function ensureLoaded() {
    if (started)
        return;
    started = true;
    if (window.pywebview?.api?.county_hunter)
        reloadNeeded();
    else
        window.addEventListener('pywebviewready', () => reloadNeeded());
}

export function useNeededState(): NeededState {
    ensureLoaded();
    return React.useSyncExternalStore(
        (l) => { listeners.add(l); return () => listeners.delete(l); },
        () => state);
}

/** Same as county_hunter/counties.py norm(). Keep them identical. */
export function normCounty(name: string): string {
    return name.normalize('NFKD')
        .replace(/[̀-ͯ]/g, '')
        .toLowerCase()
        .replace(/saint/g, 'st')
        .replace(/[^a-z]/g, '');
}

/** "ME, Hancock" -> "ME|hancock" */
export function countyKey(county: string | undefined | null): string | null {
    if (!county)
        return null;
    const i = county.indexOf(',');
    if (i < 0)
        return null;
    const st = county.substring(0, i).replace(/[^A-Za-z]/g, '').toUpperCase();
    const name = normCounty(county.substring(i + 1));
    if (st.length != 2 || name == '')
        return null;
    return `${st}|${name}`;
}

/**
 * Awards that still need this county, for this frequency (kHz) and mode.
 * The overall award always applies; band and mode awards only when the spot
 * is on that band / mode. Other awards (e.g. Satellite) never match a spot.
 */
export function neededAwardsFor(county: string | undefined | null, freqKhz: number, mode: string): NeededAward[] {
    const k = countyKey(county);
    if (!k)
        return [];
    const m = (mode || '').toUpperCase();
    const res: NeededAward[] = [];
    for (const { award, keys } of index) {
        if (!keys.has(k))
            continue;
        if (award.kind == 'all')
            res.push(award);
        else if (award.kind == 'band' && award.band && freqKhz >= award.band[0] && freqKhz <= award.band[1])
            res.push(award);
        else if (award.kind == 'mode' && award.modes && award.modes.includes(m))
            res.push(award);
    }
    return res;
}
