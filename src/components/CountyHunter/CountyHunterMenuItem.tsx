import * as React from 'react';
import { Button, Tooltip } from '@mui/material';
import CountyHunterModal from './CountyHunterModal';

export default function CountyHunterMenuItem() {
    const [modalOpen, setModalOpen] = React.useState(false);

    return (
        <>
            <Tooltip title="Needed county files and county QSO export">
                <Button onClick={() => { setModalOpen(true); }}>
                    County Hunter
                </Button>
            </Tooltip>
            <CountyHunterModal isOpen={modalOpen} onClose={() => setModalOpen(false)} />
        </>
    );
}
