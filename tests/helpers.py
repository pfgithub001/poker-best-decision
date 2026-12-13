from poker_coach.cards import parse_cards
from poker_coach.game import Hand


def new_hand(n, hero, hole, sb=0.5, bb=1, stacks=None, types=None, stack=100):
    return Hand.new(n, sb, bb, hero, parse_cards(hole), stacks or {}, types or {}, stack)


def play(hand, script):
    """script: list of (seat label, action[, amount]); 'board XYZ' entries deal the next street."""
    for step in script:
        if step[0] == "board":
            hand.board.extend(parse_cards(step[1]))
            hand.next_street()
            continue
        label, kind, *amount = step
        i = next(j for j, s in enumerate(hand.seats) if s.label == label)
        hand.apply(i, kind, amount[0] if amount else None)
    return hand
