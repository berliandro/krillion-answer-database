#!/usr/bin/env python3
"""Replay logged Krillocity races through the shipped userscript (Node)."""
from __future__ import annotations
import shutil, subprocess
from _common import REPO_ROOT, require

def test_replay_harness() -> str:
    node = shutil.which('node')
    require(node is not None, 'node is required for the replay harness')
    script = REPO_ROOT / 'tests' / 'replay.js'
    proc = subprocess.run([node, str(script)], cwd=REPO_ROOT, capture_output=True,
                          text=True, timeout=180)
    out = (proc.stdout or '') + (proc.stderr or '')
    require(proc.returncode == 0, f'replay harness failed rc={proc.returncode}: {out[-800:]}')
    passes = [line for line in out.splitlines() if line.startswith('PASS ')]
    require(len(passes) >= 2, f'expected >=2 replay fixtures, got {len(passes)}: {out[-800:]}')
    require(all('descending=true' in line for line in passes),
            f'a replay fixture was not descending: {passes}')
    return f'{len(passes)} replay fixtures: ' + '; '.join(passes)