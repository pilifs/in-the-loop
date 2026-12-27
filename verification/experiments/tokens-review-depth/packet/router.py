"""Price one three-leg shipment under the depot's service agreement."""


def quote(legs, credit, cap, minutes):
    states = [("", "", 0, 0, "")]
    for index, services in enumerate(legs):
        offers = []
        for first, last, ready, cost, path in states:
            for label, (line, depart, arrive, fee) in zip("ABCD", services, strict=True):
                change = minutes if last and line != last else 0
                if ready + change <= depart:
                    offers.append((first or line, line, arrive, cost + fee, path + label))
        if index == 2:
            return min(
                (min(cap, cost - credit * (first == last)), arrive, path)
                for first, last, arrive, cost, path in offers
            )
        preferred = {}
        for offer in sorted(offers, key=lambda item: (item[3], item[2], item[4])):
            preferred.setdefault(offer[1], offer)
        states = preferred.values()
