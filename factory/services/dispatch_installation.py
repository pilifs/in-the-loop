"""The independent switch is closed until the operator installs the dispatcher."""


def enabled(verifier):
    from factory.base.problem import Problem
    raise Problem("live dispatch is off")
