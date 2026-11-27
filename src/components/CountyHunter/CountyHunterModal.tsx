import * as React from 'react';
import {
    Box, Button, Checkbox, Divider, FormControlLabel, LinearProgress, MenuItem,
    Select, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography
} from '@mui/material';
import HlModal2 from '../Common/HlModal';
import { checkApiResponse2, showSuccessToast } from '../Utilities/util';
import { useMessageQueue } from '../MessageContext';
import { reloadNeeded, setNeeded, useNeededState } from './countyStore';

interface Props {
    isOpen: boolean;
    onClose: () => void;
}

const kindText = {
    all: 'Overall - shown as NEW CNTY',
    band: 'Band - shown when the spot is on this band',
    mode: 'Mode - shown when the spot uses this mode',
    other: 'Not matched to spots',
};

export default function CountyHunterModal({ isOpen, onClose }: Props) {
    const { addMessage } = useMessageQueue();
    const needed = useNeededState();
    const [isWorking, setIsWorking] = React.useState(false);
    const [award, setAward] = React.useState('');
    const [since, setSince] = React.useState('');
    const [includeImported, setIncludeImported] = React.useState(false);

    function handleChooseFolder() {
        window.pywebview.api.county_hunter.choose_needed_dir().then((r: string) => {
            const j = checkApiResponse2(r, addMessage);
            if (j?.success && j.awards)
                setNeeded(j);
        });
    }

    function handleReload() {
        reloadNeeded()?.then((r: string) => {
            const j = checkApiResponse2(r, addMessage);
            if (j?.success)
                showSuccessToast(`Loaded ${j.awards.length} needed county lists`, addMessage);
        });
    }

    function handleUseOwnFiles(use: boolean) {
        window.pywebview.api.county_hunter.set_use_own_files(use).then((r: string) => {
            const j = checkApiResponse2(r, addMessage);
            if (j?.success && j.awards)
                setNeeded(j);
        });
    }

    function handleOpenOwnDir() {
        window.pywebview.api.county_hunter.open_own_files_dir().then((r: string) => {
            checkApiResponse2(r, addMessage);
        });
    }

    function handleExport() {
        setIsWorking(true);
        window.pywebview.api.county_hunter.export_county_qsos(award, since, includeImported)
            .then((r: string) => {
                checkApiResponse2(r, addMessage);
                setIsWorking(false);
            });
    }

    return (
        <HlModal2
            isOpen={isOpen}
            onClose={onClose}
            title='County Hunter'
            id='county-hunter-modal'
            contentStyle={{ width: 800 }}>

            <Divider>Needed county files</Divider>
            <Typography variant="body2">
                The newest file of each award in this folder is used. Spots in a needed
                county get a NEW tag in the Reference column. Only parks that are
                entirely in one county have a county.
            </Typography>
            <Typography variant="body2" sx={{ fontFamily: 'monospace', wordBreak: 'break-all' }}>
                {needed.folder || '(no folder set)'}
                {needed.loaded && !needed.folderOk && ' - folder not found'}
            </Typography>
            <Stack direction={'row'} spacing={1}>
                <Button fullWidth variant='outlined' onClick={handleChooseFolder}>Change Folder</Button>
                <Button fullWidth variant='outlined' onClick={handleReload}>Reload Files</Button>
            </Stack>

            {needed.awards.length > 0 && (
                <Table size="small">
                    <TableHead>
                        <TableRow>
                            <TableCell>Award</TableCell>
                            <TableCell>File date</TableCell>
                            <TableCell align="right">Needed</TableCell>
                            <TableCell>Used for</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {needed.awards.map((a) => (
                            <TableRow key={a.name}>
                                <TableCell>{a.name}</TableCell>
                                <TableCell>{a.date}</TableCell>
                                <TableCell align="right">{a.count}</TableCell>
                                <TableCell>{kindText[a.kind]}</TableCell>
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            )}

            <Divider>County lookup files</Divider>
            <Typography variant="body2">
                JSON files in this folder (KFF/POTA single-county list, SOTA summit list) are
                used before Hunterlog&apos;s own county data. Turn this off once Hunterlog
                includes the same data.
            </Typography>
            <Typography variant="body2" sx={{ fontFamily: 'monospace', wordBreak: 'break-all' }}>
                {needed.ownFilesDir}
            </Typography>
            <Stack direction={'row'} spacing={1} alignItems="center">
                <FormControlLabel
                    control={<Checkbox checked={needed.useOwnFiles} onChange={(e) => handleUseOwnFiles(e.target.checked)} />}
                    label="Use my own county files" />
                <Button variant='outlined' onClick={handleOpenOwnDir}>Open Folder</Button>
            </Stack>
            {needed.ownFiles.length == 0 ? (
                <Typography variant="caption">No lookup files in the folder. Only Hunterlog&apos;s county data is used.</Typography>
            ) : (
                <Table size="small">
                    <TableHead>
                        <TableRow>
                            <TableCell>File</TableCell>
                            <TableCell>For</TableCell>
                            <TableCell align="right">References</TableCell>
                            <TableCell>Modified</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {needed.ownFiles.map((f) => (
                            <TableRow key={f.file}>
                                <TableCell>{f.file}</TableCell>
                                <TableCell>{f.kind}</TableCell>
                                <TableCell align="right">{f.refs}</TableCell>
                                <TableCell>{new Date(f.date * 1000).toLocaleDateString()}</TableCell>
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            )}

            <Divider>Export county QSOs to ADIF</Divider>
            <Typography variant="body2">
                Saves only QSOs that have a US county (CNTY written as ST,County). QSOs
                logged before Hunterlog stored counties are filled in from the park reference.
            </Typography>
            <Stack direction={'row'} spacing={1} alignItems="center">
                <Select size="small" value={award} displayEmpty sx={{ minWidth: 280 }}
                    onChange={(e) => setAward(e.target.value as string)}>
                    <MenuItem value=''>All QSOs with a county</MenuItem>
                    {needed.awards.map((a) => (
                        <MenuItem key={a.name} value={a.name}>Only counties still needed for {a.name}</MenuItem>
                    ))}
                </Select>
                <TextField size="small" type="date" label="On or after" value={since}
                    InputLabelProps={{ shrink: true }}
                    onChange={(e) => setSince(e.target.value)} />
            </Stack>
            <FormControlLabel
                control={<Checkbox checked={includeImported} onChange={(e) => setIncludeImported(e.target.checked)} />}
                label="Include QSOs imported into Hunterlog (not just ones logged here)" />
            <Button fullWidth variant='outlined' onClick={handleExport} disabled={isWorking}>Export</Button>

            {isWorking && (
                <Box sx={{ width: '100%' }}>
                    <LinearProgress />
                </Box>
            )}

            <Button fullWidth variant='contained' onClick={onClose}>Close</Button>
        </HlModal2>
    );
}
