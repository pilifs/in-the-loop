"""Moved to factory/services/writer_service.py. This file keeps the old name working."""
import sys

from factory.services import writer_service

if __name__ == "__main__":
    sys.exit(writer_service.main())
sys.modules[__name__] = writer_service
