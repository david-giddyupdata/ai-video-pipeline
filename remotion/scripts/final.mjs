// The Remotion-only final's renderer (pipeline/edit/final_remotion.py runs it, R277): one bundle of src/index.ts,
// then the Final composition in parts of a few thousand frames, each its own renderMedia call (H.264, BT.709 limited
// range as Premiere writes it, no sound), joined after by ffmpeg's concat without re-encoding.
//
//   node scripts/final.mjs <props.json> <public dir> <parts.json>      (run from remotion/)
//
// parts.json: {"parts": [{"a", "b", "out"}], "crf", "concurrency", "locks": [paths], "stills"?: [{"frame", "out"}],
// "composition"?: id (default Final), "muted"?: false for the sound, "imageFormat"?: "png" (default) or "jpeg",
// "jpegQuality"?: 1 to 100 (default 95; jpeg only)}
// (stills: single PNG frames first, for a quick look). A part whose file is there
// already is skipped (the Python side checks its frame count and deletes a short one). Before each part, while any
// of the lock files exists (the main session recording a take, or a Premiere job), it waits, checking every 60 s.
// One JSON line per part on stdout: {"part", "ok", "seconds"?, "error"?}.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {bundle} from '@remotion/bundler';
import {renderMedia, renderStill, selectComposition} from '@remotion/renderer';

const [propsPath, publicDir, partsPath] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, 'utf8'));
const {parts, crf, concurrency, locks, stills, composition: compId = 'Final', muted = true, imageFormat = 'png',
  jpegQuality = 95} =
  JSON.parse(fs.readFileSync(partsPath, 'utf8'));   // R289: tools/bare_video.py renders EditPass with its sound
// Remotion leaves temp copies of every input (remotion-v*-assets*), its bundle and Chrome profiles in the temp
// folder (215 GB of C: on 2026-10-16): this run works in a temp folder of its own, removed when it ends.
const myTmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aidv-render-'));
process.env.TEMP = process.env.TMP = process.env.TMPDIR = myTmp;
console.log(JSON.stringify({tmp: myTmp}));    // the caller removes it if a file still held at exit kept it here
const removeTmp = () => {
  try {
    fs.rmSync(myTmp, {recursive: true, force: true, maxRetries: 10, retryDelay: 200});
  } catch (e) {
    console.error(`could not remove ${myTmp}: ${e.message}`);
  }
};
process.on('exit', removeTmp);
process.on('SIGINT', () => process.exit(130));
process.on('SIGTERM', () => process.exit(143));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const waitForLocks = async () => {
  for (;;) {
    const held = (locks || []).filter((p) => fs.existsSync(p));
    if (!held.length) return;
    console.error(`waiting: ${held.join(', ')} exists`);
    await sleep(60000);
  }
};

await waitForLocks();
const serveUrl = await bundle({entryPoint: path.resolve('src/index.ts'), publicDir: path.resolve(publicDir)});
const composition = await selectComposition({serveUrl, id: compId, inputProps});
for (const st of stills || []) {
  try {
    fs.mkdirSync(path.dirname(st.out), {recursive: true});
    await renderStill({composition, serveUrl, inputProps, frame: st.frame, output: st.out, imageFormat: 'png',
      timeoutInMilliseconds: 120000});
    console.log(JSON.stringify({still: st.out, ok: true}));
  } catch (e) {
    console.log(JSON.stringify({still: st.out, ok: false, error: String(e && e.message ? e.message : e).slice(0, 2000)}));
  }
}
for (const p of parts || []) {
  if (fs.existsSync(p.out)) {
    console.log(JSON.stringify({part: p.out, ok: true, skipped: true}));
    continue;
  }
  await waitForLocks();
  const t0 = Date.now();
  const tmpOut = `${p.out}.part.mp4`;
  try {
    fs.mkdirSync(path.dirname(p.out), {recursive: true});
    await renderMedia({composition, serveUrl, inputProps, codec: 'h264', crf, colorSpace: 'bt709',
      pixelFormat: 'yuv420p', imageFormat, ...(imageFormat === 'jpeg' ? {jpegQuality} : {}), muted,
      frameRange: [p.a, p.b], outputLocation: tmpOut,
      overwrite: true, concurrency, timeoutInMilliseconds: 120000});
    fs.renameSync(tmpOut, p.out);
    console.log(JSON.stringify({part: p.out, ok: true, seconds: Math.round((Date.now() - t0) / 1000)}));
  } catch (e) {
    console.log(JSON.stringify({part: p.out, ok: false, error: String(e && e.message ? e.message : e).slice(0, 2000)}));
  }
}
fs.rmSync(serveUrl, {recursive: true, force: true, maxRetries: 10, retryDelay: 200});
