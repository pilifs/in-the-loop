"""Rehearse an editorial change using the standalone itl client."""
from argparse import ArgumentParser
from hashlib import sha256
import json

from itl import Choice, Claim, History, Node, Output


def storyboard(*, retitle=False, binary="itl"):
    """A cover and twelve spreads. Scripted drafts stand in for locked files."""
    nodes = [Node("assignment", basis="bicycle pilot 0.1")]
    candidates = {"bell": ("Ring Twice, Pip", "brass bell"),
                  "moon": ("Goodnight, Pip" if retitle else "Ring Twice, Pip", "crescent moon")}
    files = {"title": {}, "cover": {}}
    for agent, (title, motif) in candidates.items():
        nodes.append(Node(agent, ["assignment"], kind="draft", basis="scripted artist"))
        for field, text in (("title", title), ("cover", title + " / " + motif)):
            key = f"{agent}/{field}"
            nodes.append(Node(key, [agent], kind="artifact", basis="UTF-8 draft",
                              sha256=sha256(text.encode()).hexdigest()))
            files[field][agent] = key
    choice = Choice("editor", [("bell", 1), ("moon", 2)], basis="scripted editorial preference")
    outputs = [Output(field, choice.id, sources) for field, sources in files.items()]
    claims = [Claim("cover", ["cover"])]
    for screen in range(1, 13):
        # The opening and closing spreads echo the title. The rest use only the assignment.
        key = f"spread-{screen:02}"
        nodes.append(Node(key, ["assignment", "title"] if screen in (1, 12) else ["assignment"]))
        claims.append(Claim(key, [key]))
    claims.append(Claim("book", [row.id for row in claims]))
    return History(nodes, claims, revision="pelican/bicycle/storyboard/v1", choices=[choice],
                   outputs=outputs, binary=binary)


def rehearse(**options):
    with storyboard(**options) as history:
        review = history.reselect(ranks={"editor": {"moon": 0}})
        history.check(review.receipt())
        decision = review.decisions["editor"]
        return dict(original=decision.previous, alternate=decision.proposed,
                    reuse=review.impact.reusable("book"),
                    reconsider=[k for k in history.claims if review.impact.status(k) == "reopened"],
                    history=history.pin, receipt=sha256(review.receipt()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--retitle", action="store_true", help="give the alternate cover a different title")
    print(json.dumps(rehearse(retitle=parser.parse_args().retitle), indent=2))
