#!/usr/bin/env python3
"""Thin alias: build the static search site (see scripts/emit.py).

Run: python scripts/build_static.py
"""
from emit import build_static_site
from build_search_index import compress_snapshots

if __name__ == "__main__":
    build_static_site()
    compress_snapshots()
