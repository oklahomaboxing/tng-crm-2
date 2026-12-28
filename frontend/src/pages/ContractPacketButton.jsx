import React, { useState } from 'react';
import { Alert, Button, Stack, Typography } from '@mui/material';
import { fetchContractPdf } from '../utils/contractFiles';
import { contractPacket } from '../utils/contractPacket.mjs';

export default function ContractPacketButton({ eventId, bouts }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function download() {
    setBusy(true);
    setError('');
    try {
      const bytes = await contractPacket(bouts, async id => (await fetchContractPdf(id)).arrayBuffer());
      const link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }));
      link.download = 'event-' + eventId + '-all-contracts.pdf';
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  return <Stack spacing={1} sx={{ mb: 2, alignItems: 'flex-start' }}>
    <Button variant="contained" disabled={busy || !bouts.length} onClick={download}>
      {busy ? 'Preparing PDF…' : 'Download all contracts PDF'}
    </Button>
    <Typography variant="caption">Current paper contracts in bout order, red then blue. Signed files stay separate.</Typography>
    {error && <Alert severity="warning" onClose={() => setError('')}>{error}</Alert>}
  </Stack>;
}
