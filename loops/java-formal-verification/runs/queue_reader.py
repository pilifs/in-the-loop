"""What an application hands to the Java adapter so that a review can say who queued and ran a report.

The factory's own reader brings its tools and policy files. A portable copy can leave them out."""


def history(root, inventory, notes):
    """The admitted entries by name, or None where the factory reader is not installed. Imports it only when asked."""
    try:
        import phase_history
    except (ModuleNotFoundError, FileNotFoundError):
        return None
    return phase_history.history(root, inventory, notes)
