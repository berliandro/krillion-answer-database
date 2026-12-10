#!/usr/bin/env node
// Scheduled harvest cycle: discover live races -> harvest -> import -> rebuild.
// Append-only and idempotent; other-player answers stay in the Krillocity archive.
const { spawnSync } = require('child_process');
const path = require('path');
const ROOT = path.resolve(__dirname, '..');
// The Windows Store python.exe alias can sit on PATH without a real Python
// behind it, so probe candidates and use the first one that actually runs.
function pythonCmd() {
  for (const cmd of ['py', 'python', 'python3']) {
    const r = spawnSync(cmd, ['-c', 'import sys; print(sys.version.split()[0])'], { encoding: 'utf8' });
    if (r.status === 0) return cmd;
  }
  console.log('[python] no working Python interpreter found');
  return null;
}
function run(cmd, args) {
  const r = spawnSync(cmd, args, { cwd: ROOT, encoding: 'utf8', timeout: 15 * 60 * 1000 });
  const out = ((r.stdout || '') + (r.stderr || '')).trim();
  console.log('[' + cmd + ' ' + args.join(' ') + '] rc=' + r.status);
  if (out) console.log(out.slice(-2000));
  return r.status === 0;
}
function main() {
  // Pacing from the measured cooldown profile, with conservative fallbacks.
  let batch = 12, pause = 0;
  try {
    const prof = JSON.parse(require('fs').readFileSync(path.join(ROOT, 'data', 'cooldown_samples.json'), 'utf8'));
    batch = Math.max(4, Math.min(16, Math.round((prof.recommended_batch || 12) / 3)));
    pause = Math.max(0, Math.min(500, prof.recommended_pause_ms || 0));
  } catch (e) {}
  console.log('[pacing] concurrency=' + batch + ' pause_ms=' + pause);
  const harvest = spawnSync('node', [path.join(ROOT, 'scripts', 'harvest_krillocity_others.js'),
    '--discover', '--rooms', '1000', '--concurrency', String(batch), '--pause', String(pause)],
    { cwd: ROOT, encoding: 'utf8', timeout: 15 * 60 * 1000 });
  const hout = ((harvest.stdout || '') + (harvest.stderr || '')).trim();
  console.log('[harvest] rc=' + harvest.status);
  if (hout) console.log(hout.slice(-3000));
  if (harvest.status !== 0) return 1;
  // The [discover] line also contains a JSON shift object; use the last block.
  const start = hout.lastIndexOf('\n{') > -1 ? hout.lastIndexOf('\n{') + 1 : hout.indexOf('{');
  let posted = 0, races = [], shift = { s: 0, k: 'Is6n8Pek-bT1XoO_w1QCv7' };
  try {
    if (start > -1) {
      const summary = JSON.parse(hout.slice(start));
      posted = summary.answersPosted || 0;
      races = summary.races || [];
      shift = summary.shift || shift;
    }
  } catch (e) {}
  console.log('[summary] answersPosted=' + posted + ' races=' + JSON.stringify(races));
  // Wording harvest: capture new on-screen wordings from the same live races.
  if (races.length) {
    const env = Object.assign({}, process.env, {
      KRILLO_SHIFT_S: String(shift.s), KRILLO_SHIFT_K: String(shift.k),
      KRILLO_PASSES: '1', KRILLO_CONCURRENCY: '12',
    });
    const phr = spawnSync('node', [path.join(ROOT, 'scripts', 'harvest_krillocity_prompts.js'),
      '--race', String(races[0]), '--max-room', '1000'],
      { cwd: ROOT, encoding: 'utf8', timeout: 15 * 60 * 1000, env });
    const pout = ((phr.stdout || '') + (phr.stderr || '')).trim();
    console.log('[wording-harvest] rc=' + phr.status);
    if (pout) console.log(pout.slice(-1200));
  }
  if (!posted) { console.log('[summary] no other-player answers; continuing with import/rebuild'); }
  const PY = pythonCmd();
  if (!PY) return 1;
  if (!run(PY, ['scripts/krillion_db.py', 'import'])) return 1;
  if (!run(PY, ['scripts/build_static.py'])) return 1;
  if (!run(PY, ['scripts/build_krillion_site.py'])) return 1;
  // Refresh manifest + tier snapshot AFTER the site JSONs exist so their
  // hashes are recorded accurately, then verify and publish the result.
  if (!run(PY, ['scripts/build.py', 'emit'])) return 1;
  if (!run(PY, ['scripts/build.py', 'verify'])) return 1;
  if (!run(PY, ['scripts/build.py', 'publish'])) return 1;
  console.log('[summary] cycle complete');
  return 0;
}
process.exit(main());