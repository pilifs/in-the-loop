"""The eight submitted print cards. One dot per press."""
# Name -> (starting corner, operations in switch order, card in binary index order)
CARDS = {
    "A": (2, "TRH", "23011032"),
    "B": (3, "VSL", "31021010"),
    "C": (1, "RTH", "10233202"),
    "D": (0, "SHL", "021*3123"),
    "E": (3, "TSV", "310*3102"),
    "F": (0, "VLS", "03222230"),
    "G": (2, "HTR", "20133132"),
    "H": (1, "RSV", "13133102"),
}


def press(card, switches):
    """Return the dot count and its corner. * routes to a separate insert."""
    cell = CARDS[card][2][int(switches, 2)]
    return 1, None if cell == "*" else int(cell)
