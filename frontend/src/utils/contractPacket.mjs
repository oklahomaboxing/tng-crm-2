export async function contractPacket(bouts, loadPdf) {
  const entries = [];
  const missing = [];
  const ordered = [...bouts].sort((a,b) => a.bout_order - b.bout_order);
  for (const bout of ordered) {
    for (const corner of ['red', 'blue']) {
      const label = 'Bout ' + (bout.bout_order ?? '#' + bout.id) + ' (' + corner + ')';
      const id = bout[corner + '_contract']?.id;
      if (!id) missing.push(label);
      else entries.push({ id, label });
    }
  }
  if (missing.length) throw Error('Generate these contracts first: ' + missing.join(', '));
  if (!entries.length) throw Error('No active bouts.');
  if (new Set(entries.map(x => x.id)).size !== entries.length)
    throw Error('A contract is assigned twice. Check the bout list.');

  const { PDFDocument } = await import('pdf-lib');
  const packet = await PDFDocument.create();
  for (const { id, label } of entries) {
    try {
      const doc = await PDFDocument.load(await loadPdf(id));
      if (!doc.getPageCount()) throw Error('Empty document.');
      const pages = await packet.copyPages(doc, doc.getPageIndices());
      for (const page of pages) packet.addPage(page);
    } catch (error) {
      throw Error(label + ' — ' + error.message);
    }
  }
  return packet.save();
}
