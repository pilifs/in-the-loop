"""Independent caller and permission equations for repeated offers and takes of the compiled mailbox."""
from typing import NamedTuple

from slot_permission import ACTIONS, State
from slot_refinement import Edge


class Frame(NamedTuple):
    site: str
    word: int = 0


IDLE = Frame("idle")


class Mailbox(NamedTuple):
    cell: int = 0
    left: Frame = IDLE
    right: Frame = IDLE
    chosen: bool = False
    returned: int = 0


def advance(state, actor, frame, **shared):
    return state._replace(**{"left" if actor == 0 else "right": frame}, **shared)


def project(state):
    def pending(frame):
        return frame.word if frame.site in ("store", "load", "reference-return") else 0
    return State(state.cell, pending(state.left), pending(state.right), False, False, state.chosen, state.returned)


def actions(actor, *names):
    return tuple(actor * len(ACTIONS) + ACTIONS.index(name) for name in names)


def expected(state):
    """Either idle actor may invoke again. The proof may mark any single successful installation."""
    moves = {}
    for actor, frame in enumerate((state.left, state.right)):
        site, word = frame
        if site == "idle":
            for choice, entry in (("offer A", Frame("cas", 1)), ("offer B", Frame("cas", 2)),
                                  ("take", Frame("exchange"))):
                moves[actor, choice] = Edge(advance(state, actor, entry), ())
        elif site == "cas":
            pool = "A" if word == 1 else "B"
            success = state.cell == 0
            result = Frame("boolean-return", int(success))
            moves[actor, "step"] = Edge(advance(state, actor, result, cell=word if success else state.cell),
                                        actions(actor, "link " + pool))
            if success and not state.chosen:
                moves[actor, "select"] = Edge(advance(state, actor, result, cell=-word, chosen=True),
                                              actions(actor, "select link " + pool))
        elif site == "exchange":
            moves[actor, "step"] = Edge(advance(state, actor, Frame("store", state.cell), cell=0),
                                        actions(actor, "exchange"))
        elif site in ("store", "load"):
            following = "load" if site == "store" else "reference-return"
            moves[actor, "step"] = Edge(advance(state, actor, Frame(following, word)), ())
        elif site == "reference-return":
            labels = actions(actor, "enter callback", "return") if word else ()
            moves[actor, "step"] = Edge(advance(state, actor, IDLE, returned=state.returned + int(word < 0)), labels)
        elif site == "boolean-return":
            moves[actor, "step"] = Edge(advance(state, actor, IDLE), ())
        else:
            raise ValueError(f"unknown invocation boundary {frame}")
    return moves
