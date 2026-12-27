"""A shared prefix with independent per-request decisions. No archive material."""
from factory.services import session_store_parity

WATCH = [session_store_parity]


def history():
    return iter(())  # Keep actual object names and bytes within their separate custody.


def answer(given):
    return [session_store_parity.logical_result(state, keys, given["results"]) for state, keys in given["cuts"]]
