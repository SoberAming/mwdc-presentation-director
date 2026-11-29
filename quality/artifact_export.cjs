// Local optional renderer supplied by the host. The input remains on this computer.
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
async function run() {
  const [deckFile, folder, width, only] = process.argv.slice(2);
  const library = await import(pathToFileURL(require.resolve('@oai/artifact-tool')).href);
  const deck = await library.PresentationFile.importPptx(await library.FileBlob.load(deckFile));
  const requested = only ? new Set(only.split(',').map(Number)) : null;
  for (const [index, slide] of deck.slides.items.entries()) {
    if (requested && !requested.has(index+1)) continue;
    const baseline = await deck.export({slide, format:'png', scale:1});
    const bytes = Buffer.from(await baseline.arrayBuffer());
    const nativeWidth = bytes.readUInt32BE(16);
    const output = nativeWidth === Number(width) ? bytes
      : Buffer.from(await (await deck.export({slide, format:'png', scale:Number(width)/nativeWidth})).arrayBuffer());
    await fs.writeFile(path.join(folder, (index+1)+'.png'), output);
  }
}
run().catch(error => { console.error(error.message); process.exitCode=1; });
