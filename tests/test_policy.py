#!/usr/bin/env python3
"""Policy guards: only bank-authoritative records may demote a 100-point answer."""
from __future__ import annotations

import json
import re
import sqlite3
import tempfile
from pathlib import Path

from _common import add_scripts_to_path, require

add_scripts_to_path()

import config as cfg  # noqa: E402  (scripts/ is on sys.path by design)
import derive  # noqa: E402
import ingest  # noqa: E402
from audit_paraphrase import norm  # noqa: E402


def test_policy_constants_and_pure_guard() -> str:
    require(
        cfg.DEMOTION_AUTHORITATIVE_MODES == cfg.BANK_AUTHORITATIVE_MODES | cfg.PLAY_AUTHORITATIVE_MODES,
        "DEMOTION_AUTHORITATIVE_MODES must include bank and play modes since 2026-11-30",
    )
    require(cfg.REMOVAL_ACTIONS == frozenset({"remove", "demote"}), "unexpected REMOVAL_ACTIONS")

    accepted = 0
    for mode in cfg.BANK_AUTHORITATIVE_MODES:
        for action in cfg.REMOVAL_ACTIONS:
            require(
                derive.is_bank_authoritative({"action": action, "mode": mode}),
                f"bank-authoritative record rejected: mode={mode!r} action={action!r}",
            )
            accepted += 1
    rejected = 0
    for mode in cfg.PLAY_AUTHORITATIVE_MODES:
        require(
            derive.is_bank_authoritative({"action": "remove", "mode": mode}),
            f"play mode rejected after the 2026-11-30 policy change: {mode!r}",
        )
        accepted += 1
    for action in ("add", "keep", "note", "evidence"):
        require(
            not derive.is_bank_authoritative({"action": action, "mode": "bank"}),
            f"non-removal action accepted: {action!r}",
        )
        rejected += 1
    require(
        derive.is_bank_authoritative({"action": " REMOVE ", "mode": " Dive-End "}),
        "guard does not normalise case/whitespace",
    )

    # The real corrections log (if any) may contain only authoritative records.
    real = derive.read_jsonl(cfg.CORRECTIONS)
    bad = [r for r in real if not derive.is_bank_authoritative(r)]
    require(not bad, f"{len(bad)} non-authoritative records in {cfg.CORRECTIONS}")

    return (
        f"{len(cfg.DEMOTION_AUTHORITATIVE_MODES)} demotion modes accepted ({accepted} combos), "
        f"{rejected} non-removal records rejected, {len(real)} real corrections clean "
        f"(play demotions allowed since 2026-11-30)"
    )


def test_log_derived_rewrites() -> str:
    """The two rules derived from the paraphrase log are mirrored and useful.

    Only exact banks take precedence: these rewrites apply after an exact
    match fails, so a genuine stored wording is never changed.
    """
    root = Path(__file__).resolve().parent.parent
    rules = [
        (r"^name an example of an ", "name an "),
        (r"^name an example of a ", "name a "),
    ]
    bridge_src = (root / "injection" / "bridge.py").read_text(encoding="utf-8")
    for pattern, replacement in rules:
        require((pattern, replacement) in cfg.REWRITES,
                f"config.py missing log-derived rule {pattern!r}")
        require(pattern in bridge_src and f'"{replacement}"' in bridge_src,
                f"injection/bridge.py missing mirrored rule {pattern!r}")

    aliases = derive.read_jsonl(root / "injection" / "data" / "aliases.jsonl")
    alias_file = root / "data" / "alias_rewrites.json"
    norm_to_bank = json.loads(alias_file.read_text(encoding="utf-8"))["norm_to_bank"]
    with sqlite3.connect(f"file:{root / 'data' / 'krillion_full.db'}?mode=ro", uri=True) as con:
        banks = {norm(q) for (q,) in con.execute("SELECT DISTINCT question FROM answers")}

    variants = sorted({str(r.get("variant", "")).strip() for r in aliases
                       if str(r.get("variant", "")).strip()})

    def resolves(key: str) -> bool:
        return key in banks or (key in norm_to_bank and norm(norm_to_bank[key]) in banks)

    def rewritten(key: str) -> str:
        for pattern, replacement in rules:
            changed = re.sub(pattern, replacement, key)
            if changed != key:
                return changed
        return key

    before = sum(1 for v in variants if resolves(norm(v)))
    gained = [v for v in variants
              if not resolves(norm(v)) and resolves(rewritten(norm(v)))]
    require(len(gained) >= 800,
            f"log-derived rules resolved only {len(gained)} variants (expected >= 800)")
    # An exact bank wording must never be rewritten into a different bank.
    for v in variants[:200]:
        if norm(v) in banks:
            require(rewritten(norm(v)) == norm(v) or resolves(rewritten(norm(v))),
                    f"rewrite would break exact bank {v!r}")
    return (
        f"{len(rules)} rules mirrored in bridge.py + config.py; "
        f"{before} -> {before + len(gained)}/{len(variants)} logged variants resolve"
    )


def test_policy_demotion_probe() -> str:
    with tempfile.TemporaryDirectory(prefix="krillion-policy-") as td:
        probe = Path(td) / "corrections.jsonl"
        probe.write_text(
            json.dumps({"question": "Q", "answer": "A", "action": "remove", "mode": "play"})
            + "\n"
            + json.dumps({"question": "Q", "answer": "B", "action": "remove", "mode": "bank"})
            + "\n",
            encoding="utf-8",
        )
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE answers(question TEXT, answer TEXT, is_krillion INTEGER)")
            c.execute("INSERT INTO answers VALUES('Q', 'A', 1)")
            c.execute("INSERT INTO answers VALUES('Q', 'B', 1)")
            demoted = ingest.apply_bank_demotions(c, probe)
            tiers = dict(c.execute("SELECT answer, is_krillion FROM answers").fetchall())
    require(demoted == 2, f"expected play + bank demotions (2), got {demoted}")
    require(tiers == {"A": 0, "B": 0}, f"both play and bank answers should be demoted: {tiers}")
    return "play and bank records both demote (in-memory DB probe)"
