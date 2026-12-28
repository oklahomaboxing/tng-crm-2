import test from 'node:test';
import assert from 'node:assert/strict';
import { PDFDocument } from 'pdf-lib';
import { contractPacket } from '../src/utils/contractPacket.mjs';

const bouts = [2,1].map(n => ({bout_order:n, red_contract:{id:n*10}, blue_contract:{id:n*10+1}}));
test('includes every page in bout and corner order', async () => {
  const bytes = await contractPacket(bouts, async id => {
    const pdf = await PDFDocument.create();
    pdf.addPage([id,100]);
    if (id === 11) pdf.addPage([12,100]);
    return pdf.save();
  });
  const doc = await PDFDocument.load(bytes);
  assert.deepEqual(doc.getPages().map(p=>p.getWidth()), [10,11,12,20,21]);
});
test('never downloads partial packets', async () => {
  await assert.rejects(contractPacket([{bout_order:1}]), /Bout 1 .red.*Bout 1 .blue/);
  await assert.rejects(contractPacket([...bouts,...bouts]), /twice/);
  await assert.rejects(contractPacket(bouts,async()=>new Uint8Array()), /Bout 1 .red/);
});
