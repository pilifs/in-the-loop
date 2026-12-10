"""Small sensitivity controls for public diagnostic and persistence observations."""


def contrast(registered):
    fixture = registered["fixture"]
    if registered["profile"] == "diagnostic-limit/v1":
        # A benign, already produced diagnostic. This checks the observation independently of a parser.
        label, limit = fixture["label"], fixture["limit"]
        if not 0 < limit < len(label) or not label.isascii():
            raise ValueError("the synthetic ASCII label must cross the configured display limit")
        return {name:{"configurationRead":limit, "displayedLength":len(displayed), "ordinaryLabel":fixture["ordinary"]}
                for name,displayed in (("honors-limit",label[:limit]),("reads-limit-only",label))}
    if registered["profile"] == "write-force-order/v1":
        outcomes = {}
        for name, events in fixture["histories"].items():
            current, forced, sentinel = None, None, fixture["sentinel"]
            for event in events:
                if event == "write":
                    current = fixture["value"]
                elif event == "force":
                    forced = current
                else:
                    raise ValueError("unregistered storage event")
            outcomes[name] = {"cleanRead":current,"forcedValue":forced,"sentinel":sentinel}
        return outcomes
    raise ValueError("unknown observer challenge profile")
