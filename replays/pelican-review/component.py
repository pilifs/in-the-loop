"""Exercise the rehearsal's completeness check without reading a checkout."""
from factory.services import rehearse_review

WATCH = [rehearse_review]


def history():
    return iter(())


def answer(given):
    check = rehearse_review.complete_comparison
    reply, inputs = given["reply"], given["inputs"]
    return dict(pair=check(reply, inputs),
                partial=check(dict(reply, comparison={"complete": False}), inputs),
                reversed=check(dict(reply, left=reply["right"], right=reply["left"]), inputs),
                missing=check(reply, dict(inputs, **{next(iter(inputs)): None})),
                moved=check(reply, {name.replace("loops/", "projects/"): value for name, value in inputs.items()}))
