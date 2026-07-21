"""
Shared fixtures.

Every test gets its own throwaway SQLite file and its own throwaway
Chroma persist directory (via tmp_path), so tests never share state or
interfere with each other, and never touch real project data.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import random

import pytest


def fake_embed(text: str) -> list[float]:
    """Deterministic-enough fake embedding, used everywhere in place of
    the real model, which this environment can't download (see
    docs/build-log.md). Real semantic similarity can't be tested here,
    only the pipeline's mechanics, that's the honest scope of these
    tests."""
    rng = random.Random(hash(text) % (2**32))
    return [rng.random() for _ in range(384)]


@pytest.fixture()
def isolated_storage(tmp_path, monkeypatch):
    """Point both storage layers at throwaway locations, then initialize
    them. Returns nothing, tests just import the modules directly after
    requesting this fixture."""
    from app import metadata_store, vector_store

    monkeypatch.setattr(metadata_store, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(vector_store, "PERSIST_DIR", tmp_path / "chroma_test")

    metadata_store.init_db()


@pytest.fixture()
def sample_ticket():
    return {
        "ticket_id": 1,
        "subject": "VPN will not connect",
        "description": "Cannot establish a VPN connection since this morning.",
        "category": "Network",
        "urgency": "High",
        "summary": "VPN client had a stale cached credential.",
        "suggested_response": "Cleared cached credentials and had the user reconnect.",
    }
