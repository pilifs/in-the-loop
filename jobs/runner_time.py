"""The runner's time decisions by purpose. Only the caller can dispatch work or read a clock."""


def budget(rules, purpose, estimate, explicit, ceiling):
    resources = {} if explicit is None else {"timeout": explicit}
    return rules.job_limit(estimate, resources, ceiling)


def warning(rules, purpose, ratio):
    return rules.warn(ratio)
