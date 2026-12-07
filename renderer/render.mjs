import {mkdtemp, readFile, realpath, rm} from 'node:fs/promises';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';

const [planPath, outputLocation] = process.argv.slice(2);
const inputProps = {plan: JSON.parse(await readFile(planPath, 'utf8'))};
const browserExecutable = process.env.STUDIO_BROWSER || undefined;
const outputFolder = await realpath(dirname(outputLocation));
const bundleFolder = await mkdtemp(join(outputFolder, 'remotion-'));

try {
  const serveUrl = await bundle({
    entryPoint: fileURLToPath(new URL('./entry.jsx', import.meta.url)),
    outDir: bundleFolder,
    publicPath: '/',
  });
  const composition = await selectComposition({serveUrl, id: 'Stickman', inputProps, browserExecutable});
  await renderMedia({
    composition, serveUrl, inputProps, outputLocation, browserExecutable,
    codec: 'h264', pixelFormat: 'yuv420p', concurrency: 1, muted: true,
  });
} finally {
  const resolvedBundle = await realpath(bundleFolder);
  if (dirname(resolvedBundle) === outputFolder) {
    await rm(resolvedBundle, {recursive: true, force: true});
  }
}
