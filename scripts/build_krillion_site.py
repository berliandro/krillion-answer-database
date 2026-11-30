#!/usr/bin/env python3
"""Thin alias: build the all-krillion site (see scripts/emit.py).

Run: python scripts/build_krillion_site.py
"""
from emit import build_krillion_site
from build_search_index import compress_snapshots

if __name__ == "__main__":
    build_krillion_site()
    compress_snapshots()
