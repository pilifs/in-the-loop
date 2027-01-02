"""Moved to build/commands/doc_links.py. This file keeps the old name working."""
import sys

from build.commands import doc_links

sys.modules[__name__] = doc_links
