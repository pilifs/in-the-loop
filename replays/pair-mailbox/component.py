"""Finite invented observations. No participant journal or signature in replay storage."""
from factory.rules import pair_mailbox

WATCH = [pair_mailbox]


def history():
    return iter(())  # A mailbox has no store. Never import operational inboxes.


def answer(given):
    owner = pair_mailbox.Recipient("trial", "reader", "conversation", 1)
    cursor, pages = None, []
    for n, observations in enumerate(given["observations"]):
        view = {}
        for lane, items in observations.items():
            view[lane] = pair_mailbox.Source(owner, f"{lane}-{n}", tuple(pair_mailbox.Item(*row) for row in items))
        page = pair_mailbox.page(owner, view, previous=cursor, limit=given["limit"])
        pages.append([[i.identity for i in page.items], page.coverage, page.changed, page.more])
        cursor = page.cursor
    return pages
