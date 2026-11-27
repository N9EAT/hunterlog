import * as React from 'react';
import { Chip, Tooltip } from '@mui/material';
import { SpotRow } from '../../@types/Spots';
import { neededAwardsFor, spotCounty, useNeededState } from './countyStore';

interface Props {
    row: SpotRow;
}

/**
 * Small tag in the spot grid when the spot's county is still needed.
 *  - filled "NEW CNTY": needed for the overall (USA-CA) award
 *  - outlined "NEW 20m" / "NEW SSB": only needed for a band or mode award
 */
export default function NeededCountyChip({ row }: Props) {
    useNeededState(); // re-render when needed lists or counties load

    const county = spotCounty(row.reference, row.county);
    const freq = parseFloat(row.frequency);
    const awards = neededAwardsFor(county, isNaN(freq) ? 0 : freq, row.mode);
    if (awards.length == 0)
        return null;

    const overall = awards.find((a) => a.kind == 'all');
    const label = overall ? 'NEW CNTY' : 'NEW ' + awards.map((a) => a.label).join(' ');
    const title = `${county} needed for: ${awards.map((a) => a.name).join(', ')}`;

    return (
        <Tooltip title={title}>
            <Chip
                label={label}
                size="small"
                color="error"
                variant={overall ? 'filled' : 'outlined'}
                sx={{ ml: 1, height: 20, fontSize: '0.7rem', fontWeight: 'bold' }}
            />
        </Tooltip>
    );
}
