"""Register the ordinary commands and retain the old adapter attributes."""
from build.commands.catalog import ADAPTERS

for _adapter in ADAPTERS:
    globals()[_adapter.__name__.rsplit(".", 1)[-1]] = _adapter
