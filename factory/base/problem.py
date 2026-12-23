"""An error that is an answer."""


class Problem(Exception):
    """A no, with its reason in words, for whoever asked. An entry point prints it and stops. Every other exception is a
    fault in the code and keeps its traceback."""
