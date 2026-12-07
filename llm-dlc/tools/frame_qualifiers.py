"""The entry profiles recognized in registered concurrency questions."""
from project_callback_entry import QUALIFIER as CALLBACK
from project_exchange_entry import QUALIFIER as EXCHANGE
from qualifier_registry import registry

ENTRIES = registry(CALLBACK, EXCHANGE)
