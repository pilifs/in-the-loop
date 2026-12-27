"""Read-only answers for lost campaign replies. No retry or authority is implied."""
from factory.rules.campaigns import digest, require


def reconcile(pending, advances):
    """One result per exact trial. Repetition can only recover an existing receipt."""
    recorded = {}
    for entry in advances:
        trial, receipt = digest(entry["trial"]), digest(entry["id"])
        require(trial not in recorded, "duplicate private advance")
        recorded[trial] = receipt
    return {digest(trial): dict(receipt=recorded.get(trial), retry=False,
                                state="recorded" if trial in recorded else "needs reconciliation")
            for trial in pending}
