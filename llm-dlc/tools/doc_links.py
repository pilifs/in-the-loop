"""Moved to factory/older/doc_links.py. This file keeps the old name working."""
import sys

from factory.older import doc_links

if __name__ == "__main__":
    sys.exit(doc_links.main())
sys.modules[__name__] = doc_links
