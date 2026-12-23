#!/usr/bin/env python3
"""Moved to factory/clients/agent_client.py. This file keeps the old name working."""
import sys

from factory.clients import agent_client

if __name__ == "__main__":
    sys.exit(agent_client.main())
sys.modules[__name__] = agent_client
