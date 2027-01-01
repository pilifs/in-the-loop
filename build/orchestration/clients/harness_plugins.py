"""The provider that a client name of the queue stands for. Only this build knows the names, the resolver has no list.

Reads declarations and starts nothing. No caller chooses a client through this yet. `agent_client.py` decides without the catalog.
"""
from __future__ import annotations

from pathlib import Path

from engine.python import itl_plugins

ROOT = Path(__file__).resolve().parents[3]
PLAN = "harness-plan/v1"


def provider(client: str) -> str:
    return f"harness.{client}"


def named(client: str, interface: str = PLAN, root: Path = ROOT) -> dict:
    """What the catalog says about CLIENT, or PluginError. The name is exact: no project binding stands in for it."""
    return itl_plugins.load(root).resolve(provider(client), interface=interface)
