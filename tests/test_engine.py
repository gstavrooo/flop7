"""Test-first specification of the pure Flop7 rules engine (spec section 2)."""

from __future__ import annotations

import copy

import pytest

from app import engine


class FixedRng:
    """Deterministic rng: keeps shuffle order (optionally reverses it)."""

    def __init__(self, *, reverse: bool = False) -> None:
        self.reverse = reverse

    def shuffle(self, seq: list) -> None:
        if self.reverse:
            seq.reverse()


RNG = FixedRng()
BAD_PLAYERS = "a game needs 2 to 6 players including the optional bot"


def make_state(names=("A", "B"), *, bot: bool = False, deck=(), bot_difficulty: str = "normal"):
    """Build a game and override the deck. `deck` is given in draw order."""
    state = engine.new_game(list(names), bot=bot, bot_difficulty=bot_difficulty, rng=FixedRng())
    if deck:
        state["deck"] = list(reversed(deck))
        state["discard"] = []
    return state


def assert_error(fn, message: str) -> None:
    with pytest.raises(engine.IllegalMove) as exc:
        fn()
    assert str(exc.value) == message


def end_round(state):
    """Force a round end without playing it out (for turn/round tests)."""
    state = copy.deepcopy(state)
    for player in state["players"]:
        if player["status"] == "active":
            player["round_score"] = engine.round_score(player)
            player["status"] = "stayed"
    state["round_over"] = True
    return state


# --- 2.1 Deck ----------------------------------------------------------------


def test_deck_composition_explicit_enumeration():
    deck = engine.build_deck(FixedRng())
    numbers = [card for card in deck if isinstance(card, int)]
    expected = {0: 1, 1: 1, **{value: value for value in range(2, 13)}}
    for value, count in expected.items():
        assert numbers.count(value) == count, value
    assert len(numbers) == 79
    for mod in ("+2", "+4", "+6", "+8", "+10", "x2"):
        assert deck.count(mod) == 1, mod
    for action in ("freeze", "flip3", "second"):
        assert deck.count(action) == 3, action
    assert len(deck) == 94


def test_deck_reshuffles_discard_when_empty():
    state = make_state()
    state["deck"] = []
    state["discard"] = [9, 8, 7]
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["numbers"] == [7]
    assert any(event["type"] == "reshuffle" for event in new["events"])
    assert new["discard"] == []
    assert len(new["deck"]) == 2


def test_no_cards_left():
    state = make_state()
    state["deck"] = []
    state["discard"] = []
    assert_error(lambda: engine.hit(state, 0, RNG), "no cards left")


# --- 2.2 Turn flow -----------------------------------------------------------


def test_duplicate_number_busts_and_passes_turn():
    state = make_state(deck=[5, 5, 5])
    first = engine.hit(state, 0, RNG)
    assert first["players"][0]["numbers"] == [5]
    assert first["turn"] == 1  # one card per turn: the draw already passes the turn
    second = engine.hit(first, 1, RNG)
    assert second["players"][1]["numbers"] == [5]
    assert second["turn"] == 0
    busted = engine.hit(second, 0, RNG)
    assert busted["players"][0]["status"] == "bust"
    assert busted["players"][0]["round_score"] == 0
    assert 5 in busted["discard"]
    assert busted["turn"] == 1
    assert any(event["type"] == "bust" for event in busted["events"])


def test_hit_alternates_players_card_by_card():
    """A hit is one card; the turn passes to the next active player (spec 2.2)."""
    state = make_state(names=("A", "B", "C"), deck=[1, 2, 3, 4])
    one = engine.hit(state, 0, RNG)
    assert one["turn"] == 1
    two = engine.hit(one, 1, RNG)
    assert two["turn"] == 2
    three = engine.hit(two, 2, RNG)
    assert three["turn"] == 0
    stayed = engine.stay(three, 0)
    assert stayed["turn"] == 1


def test_second_consumed_exactly_once_then_discarded():
    state = make_state(deck=[5, 5, 5])
    state["players"][0]["second"] = True
    held = engine.hit(state, 0, RNG)
    assert held["players"][0]["numbers"] == [5]
    assert held["turn"] == 1
    passed = engine.stay(held, 1)  # seat 1 sits out; turn returns to seat 0
    protected = engine.hit(passed, 0, RNG)
    assert protected["players"][0]["second"] is False
    assert protected["players"][0]["status"] == "active"
    assert 5 in protected["discard"]
    assert sum(e["type"] == "second" and e.get("used") for e in protected["events"]) == 1
    # Official FAQ case 3: a saved duplicate still ends that card's turn.
    assert protected["turn"] == 0  # only seat 0 remains active
    busted = engine.hit(protected, 0, RNG)
    assert busted["players"][0]["status"] == "bust"


def test_second_granted_on_draw():
    state = make_state(deck=["second"])
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["second"] is True
    assert sum(e["type"] == "second" for e in new["events"]) == 1


def test_modifier_order_numbers_doubled_then_bonus():
    state = make_state()
    player = state["players"][0]
    player["numbers"] = [5, 6]
    player["mods"] = ["x2", "+2"]
    assert engine.round_score(player) == 24
    player["mods"] = ["+2", "x2"]
    assert engine.round_score(player) == 24
    assert engine.public_view(state)["players"][0]["score"] == 24


def test_flop7_bonus_ends_round_for_everyone():
    state = make_state(deck=[7])
    state["players"][0]["numbers"] = [0, 1, 2, 3, 4, 5]
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["round_flop7"] is True
    assert new["players"][0]["round_score"] == 37  # (15+7)*1 + 15
    assert new["players"][0]["total"] == 37
    assert new["players"][1]["status"] == "stayed"
    assert new["round_over"] is True
    assert new["last_round"][0]["flop7"] is True
    assert any(event["type"] == "flop7" for event in new["events"])


def test_stay_banks_and_advances_the_turn():
    state = make_state(deck=[4])
    state["players"][0]["numbers"] = [4]  # a hit already passed the turn on
    second = engine.stay(state, 0)
    assert second["players"][0]["status"] == "stayed"
    assert second["players"][0]["round_score"] == 4
    assert second["turn"] == 1
    assert any(event["type"] == "stays" for event in second["events"])


def test_round_summary_survives_hand_reset_and_start_seat_rotates():
    state = make_state(names=("A", "B", "C"), deck=[4])
    first = engine.hit(state, 0, RNG)  # turn 0 -> 1
    first = engine.stay(first, 1)  # -> 2
    first = engine.stay(first, 2)  # -> 0
    first = engine.stay(first, 0)  # last active seat banks, round ends
    assert first["round_over"] is True
    assert len(first["last_round"]) == 3
    summary = copy.deepcopy(first["last_round"])
    second = engine.next_round(first)
    assert second["round"] == 2
    assert second["turn"] == 1
    assert all(p["numbers"] == [] and p["mods"] == [] and p["second"] is False for p in second["players"])
    assert second["last_round"] == summary
    third = engine.next_round(end_round(second))
    assert third["round"] == 3
    assert third["turn"] == 2


def test_win_at_200_sole_leader():
    state = make_state(deck=[10])
    state["players"][0]["total"] = 195
    first = engine.hit(state, 0, RNG)  # turn 0 -> 1
    first = engine.stay(first, 1)  # -> 0
    done = engine.stay(first, 0)  # banks 10, reaches 205
    assert done["winner"] == 0
    assert done["players"][0]["total"] == 205
    assert any(event["type"] == "win" for event in done["events"])


def test_tie_at_200_plays_another_round():
    state = make_state(deck=[5, 5])
    state["players"][0]["total"] = 195
    state["players"][1]["total"] = 195
    first = engine.hit(state, 0, RNG)  # turn 0 -> 1
    first = engine.hit(first, 1, RNG)  # -> 0
    first = engine.stay(first, 0)  # 195 + 5 = 200
    done = engine.stay(first, 1)  # 195 + 5 = 200: tie
    assert done["winner"] is None
    assert done["round_over"] is True
    assert any(event["type"] == "tie" for event in done["events"])
    assert engine.next_round(done)["round"] == 2


# --- 2.3 Action cards --------------------------------------------------------


def test_freeze_self_when_only_active_player():
    state = make_state(deck=["freeze"])
    state["players"][1]["status"] = "stayed"
    state["players"][1]["round_score"] = 4
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["status"] == "stayed"
    assert new["round_over"] is True
    assert any(e["type"] == "freezes" and e["target"] == 0 for e in new["events"])


def test_freeze_opponent_via_target():
    state = make_state(names=("A", "B", "C"), deck=["freeze"])
    state["players"][0]["numbers"] = [8]
    pending = engine.hit(state, 0, RNG)
    assert pending["pending"] and pending["pending"][0]["kind"] == "freeze"
    resolved = engine.target(pending, 0, 2, RNG)
    assert resolved["players"][2]["status"] == "stayed"
    assert resolved["players"][2]["round_score"] == 0
    assert resolved["pending"] == []
    assert any(e["type"] == "freezes" and e["target"] == 2 for e in resolved["events"])


def test_flip3_on_opponent_busts_midway():
    state = make_state(deck=["flip3", 5, 5])
    pending = engine.hit(state, 0, RNG)
    new = engine.target(pending, 0, 1, RNG)
    assert new["players"][1]["status"] == "bust"
    assert new["players"][1]["numbers"] == [5]
    assert any(event["type"] == "flip3" for event in new["events"])


def test_flip3_action_cards_queued_and_played_by_target():
    state = make_state(deck=["flip3", "second", 3, 9])
    pending = engine.hit(state, 0, RNG)
    new = engine.target(pending, 0, 1, RNG)
    assert new["players"][1]["numbers"] == [3, 9]
    assert new["players"][1]["second"] is True
    assert new["pending"] == []
    assert new["discard"].count("second") == 1  # discarded once when it resolves


def test_flip3_queued_action_lost_on_bust():
    state = make_state(deck=["flip3", "second", 3, 3, 11])
    pending = engine.hit(state, 0, RNG)
    new = engine.target(pending, 0, 1, RNG)
    assert new["players"][1]["status"] == "bust"
    assert new["players"][1]["second"] is False
    assert new["pending"] == []
    assert new["discard"].count("second") == 1  # deferred card still reaches the discard


def test_flip3_queued_action_lost_on_round_end():
    state = make_state(deck=["flip3", "second", 7])
    state["players"][1]["numbers"] = [0, 1, 2, 3, 4, 5]
    pending = engine.hit(state, 0, RNG)
    new = engine.target(pending, 0, 1, RNG)
    assert new["players"][1]["round_flop7"] is True
    assert new["round_over"] is True
    assert new["players"][1]["second"] is False
    assert new["pending"] == []
    assert new["discard"].count("second") == 1  # deferred card still reaches the discard


def test_flip3_self_when_only_active_player():
    state = make_state(deck=["flip3", 2, 4, 6])
    state["players"][1]["status"] = "stayed"
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["numbers"] == [2, 4, 6]
    assert any(e["type"] == "flip3" and e.get("target") == 0 for e in new["events"])


def test_hit_and_stay_are_blocked_while_a_decision_is_pending():
    state = make_state(names=("A", "B", "C"), deck=["freeze"])
    pending = engine.hit(state, 0, RNG)
    assert_error(lambda: engine.hit(pending, 0, RNG), "choose a target first")
    assert_error(lambda: engine.stay(pending, 0), "choose a target first")


def test_second_given_away_with_one_target_auto_resolves():
    state = make_state(deck=["second"])
    state["players"][0]["second"] = True
    new = engine.hit(state, 0, RNG)
    assert new["players"][0]["second"] is True
    assert new["players"][1]["second"] is True
    assert new["pending"] == []
    assert sum(e["type"] == "gives" for e in new["events"]) == 1


def test_second_given_away_with_no_target_is_discarded():
    state = make_state(deck=["second"])
    state["players"][0]["second"] = True
    state["players"][1]["second"] = True
    new = engine.hit(state, 0, RNG)
    assert new["pending"] == []
    assert new["players"][0]["second"] is True
    assert new["players"][1]["second"] is True
    assert not any(e["type"] == "gives" for e in new["events"])


def test_second_given_away_with_two_targets_needs_choice():
    state = make_state(names=("A", "B", "C"), deck=["second"])
    state["players"][0]["second"] = True
    pending = engine.hit(state, 0, RNG)
    assert pending["pending"] and pending["pending"][0]["kind"] == "give"
    resolved = engine.target(pending, 0, 2, RNG)
    assert resolved["players"][2]["second"] is True
    assert resolved["players"][1]["second"] is False
    assert resolved["pending"] == []


def test_pending_of_inactive_owner_is_discarded():
    state = make_state(names=("A", "B", "C"))
    state["pending"] = [{"kind": "freeze", "by": 0, "target": None, "source": "hit"}]
    state["players"][0]["status"] = "stayed"
    assert engine.resolve_pending(state, RNG)["pending"] == []


def test_automatic_move_guard():
    state = make_state()
    state["pending"] = [{"kind": "freeze", "by": 0, "target": None, "source": "hit"}]
    assert_error(lambda: engine.resolve_pending(state, RNG, max_steps=0), "too many automatic moves")


# --- Errors (verbatim strings from 2.2) --------------------------------------


def test_error_strings_are_verbatim():
    expected = {
        "GAME_OVER": "game is over",
        "START_NEXT_ROUND": "start the next round first",
        "ROUND_RUNNING": "round is still running",
        "NOT_YOUR_TURN": "not your turn",
        "CHOOSE_TARGET": "choose a target first",
        "NOTHING_TO_TARGET": "nothing to target",
        "NOT_YOUR_DECISION": "not your decision",
        "INVALID_TARGET": "invalid target",
        "NO_CARDS_LEFT": "no cards left",
        "TOO_MANY_AUTOMATIC": "too many automatic moves",
        "BAD_PLAYER_COUNT": BAD_PLAYERS,
        "BAD_BOT_DIFFICULTY": "unknown bot difficulty",
        "REMATCH_UNAVAILABLE": "rematch is only available after a win",
    }
    for name, text in expected.items():
        assert getattr(engine, name) == text


def test_wrong_turn_and_round_errors():
    state = make_state(deck=[5])
    assert_error(lambda: engine.hit(state, 1, RNG), "not your turn")
    assert_error(lambda: engine.next_round(state), "round is still running")
    assert_error(lambda: engine.target(state, 0, 1, RNG), "nothing to target")
    over = copy.deepcopy(state)
    over["round_over"] = True
    assert_error(lambda: engine.hit(over, 0, RNG), "start the next round first")
    won = copy.deepcopy(state)
    won["winner"] = 0
    assert_error(lambda: engine.hit(won, 0, RNG), "game is over")
    assert_error(lambda: engine.next_round(won), "game is over")


def test_target_errors():
    state = make_state(names=("A", "B", "C"), deck=["freeze"])
    pending = engine.hit(state, 0, RNG)
    assert_error(lambda: engine.target(pending, 1, 2, RNG), "not your decision")
    assert_error(lambda: engine.target(pending, 0, 99, RNG), "invalid target")


def test_new_game_player_count_validation():
    assert_error(lambda: engine.new_game(["A"], rng=RNG), BAD_PLAYERS)
    assert_error(lambda: engine.new_game([f"P{i}" for i in range(7)], rng=RNG), BAD_PLAYERS)
    solo = engine.new_game(["A"], bot=True, rng=RNG)
    assert len(solo["players"]) == 2
    assert solo["players"][1]["name"] == "Bot"
    assert solo["players"][1]["bot"] is True


def test_new_game_bot_difficulty_validation_and_storage():
    assert engine.new_game(["A", "B"], rng=RNG)["bot_difficulty"] == "normal"
    assert engine.new_game(["A", "B"], bot_difficulty="cautious", rng=RNG)["bot_difficulty"] == "cautious"
    assert engine.new_game(["A", "B"], bot_difficulty="greedy", rng=RNG)["bot_difficulty"] == "greedy"
    assert_error(
        lambda: engine.new_game(["A", "B"], bot_difficulty="brutal", rng=RNG),
        engine.BAD_BOT_DIFFICULTY,
    )


# --- 2.4 Bot -----------------------------------------------------------------


def bot_state(numbers, *, second: bool = False, bot_difficulty: str = "normal"):
    state = make_state(names=("A",), bot=True, bot_difficulty=bot_difficulty)
    state["turn"] = 1
    state["players"][1]["numbers"] = list(numbers)
    state["players"][1]["second"] = second
    return state


def test_bot_banks_at_18_points_or_four_numbers_unless_protected():
    assert engine.bot_action(bot_state([12, 6]))["action"] == "stay"
    assert engine.bot_action(bot_state([1, 2, 3, 4]))["action"] == "stay"
    assert engine.bot_action(bot_state([1, 2, 3]))["action"] == "hit"
    assert engine.bot_action(bot_state([12, 6], second=True))["action"] == "hit"
    assert engine.bot_action(bot_state([1, 2, 3, 4], second=True))["action"] == "hit"


def test_bot_difficulty_threshold_boundaries():
    # Cautious: stay at 12 points or 3 numbers.
    assert engine.bot_action(bot_state([11], bot_difficulty="cautious"))["action"] == "hit"
    assert engine.bot_action(bot_state([12], bot_difficulty="cautious"))["action"] == "stay"
    assert engine.bot_action(bot_state([0, 1, 2], bot_difficulty="cautious"))["action"] == "stay"
    assert engine.bot_action(bot_state([0, 1], bot_difficulty="cautious"))["action"] == "hit"
    assert engine.bot_action(bot_state([12], bot_difficulty="cautious", second=True))["action"] == "hit"
    # Normal: stay at 18 points or 4 numbers (17 / 3 numbers still hits).
    assert engine.bot_action(bot_state([12, 5]))["action"] == "hit"
    assert engine.bot_action(bot_state([12, 6]))["action"] == "stay"
    assert engine.bot_action(bot_state([0, 1, 2]))["action"] == "hit"
    assert engine.bot_action(bot_state([0, 1, 2, 3]))["action"] == "stay"
    # Greedy: stay at 26 points or 5 numbers.
    assert engine.bot_action(bot_state([12, 11, 2], bot_difficulty="greedy"))["action"] == "hit"
    assert engine.bot_action(bot_state([12, 11, 3], bot_difficulty="greedy"))["action"] == "stay"
    assert engine.bot_action(bot_state([1, 2, 3, 4], bot_difficulty="greedy"))["action"] == "hit"
    assert engine.bot_action(bot_state([1, 2, 3, 4, 5], bot_difficulty="greedy"))["action"] == "stay"
    assert engine.bot_action(bot_state([12, 11, 3], bot_difficulty="greedy", second=True))["action"] == "hit"


def test_bot_action_defaults_to_normal_without_stored_difficulty():
    state = bot_state([12, 6])
    del state["bot_difficulty"]  # backcompat for games created before the field existed
    assert engine.bot_action(state)["action"] == "stay"
    state = bot_state([0, 1, 2])
    del state["bot_difficulty"]
    assert engine.bot_action(state)["action"] == "hit"


def test_bot_targets_strongest_opponent():
    state = make_state(names=("A", "B"), bot=True)
    state["players"][0]["numbers"] = [2, 3]
    state["players"][1]["numbers"] = [12]
    state["pending"] = [{"kind": "freeze", "by": 2, "target": None, "source": "hit"}]
    assert engine.bot_action(state) == {"action": "target", "target": 1}


def test_bot_waits_at_round_break_and_when_game_over():
    state = make_state(names=("A", "Bot"), bot=True)
    state["round_over"] = True
    assert engine.bot_action(state)["action"] == "wait"
    state["round_over"] = False
    state["winner"] = 1
    assert engine.bot_action(state)["action"] == "wait"


def test_bot_and_human_alternate_one_card_per_turn():
    """The reported bug: all the human's hits, then all the bot's, must interleave."""
    state = make_state(names=("A",), bot=True, deck=[5, 6, 7, 8, 9, 10])
    assert state["turn"] == 0
    actors = []
    for _ in range(6):
        turn = state["turn"]
        actors.append(turn)
        if turn == 1:
            action = engine.bot_action(state)["action"]
            assert action == "hit"  # below the bot's stay threshold for this deck
            state = engine.hit(state, 1, RNG)
        else:
            state = engine.hit(state, 0, RNG)
        assert state["turn"] != turn  # every single card hands over
    assert actors == [0, 1, 0, 1, 0, 1]
    assert state["players"][0]["numbers"] == [5, 7, 9]
    assert state["players"][1]["numbers"] == [6, 8, 10]


def test_pending_decision_keeps_turn_until_resolved_then_passes():
    state = make_state(names=("A", "B", "C"), deck=["freeze", 4])
    pending = engine.hit(state, 0, RNG)
    assert pending["turn"] == 0  # the drawer still owns the unfinished card
    resolved = engine.target(pending, 0, 2, RNG)
    assert resolved["turn"] == 1  # once the choice is made, the card is done


def test_bot_move_applies_the_decision():
    state = bot_state([1, 2, 3])
    state["deck"] = [12]
    state["discard"] = []
    new = engine.bot_move(state, RNG)
    assert new["players"][1]["numbers"] == [1, 2, 3, new["players"][1]["numbers"][-1]]
    banked = engine.bot_move(bot_state([12, 6]), RNG)
    assert banked["players"][1]["status"] == "stayed"


# --- Same-room rematch -------------------------------------------------------


def test_rematch_before_a_win_is_rejected():
    state = make_state(deck=[5])
    assert_error(lambda: engine.rematch(state, RNG), engine.REMATCH_UNAVAILABLE)
    tied = copy.deepcopy(state)
    tied["round_over"] = True
    tied["winner"] = None
    assert_error(lambda: engine.rematch(tied, RNG), engine.REMATCH_UNAVAILABLE)


def test_rematch_resets_totals_deck_and_round_and_deals():
    state = make_state(names=("A",), bot=True, bot_difficulty="greedy")
    state["winner"] = 0
    state["round"] = 5
    state["turn"] = 1
    state["round_over"] = True
    state["pending"] = [{"kind": "freeze", "by": 0, "target": None, "source": "hit"}]
    state["last_round"] = [{"seat": 0, "points": 10, "status": "stayed", "flop7": False}]
    state["events"] = [{"id": 99, "type": "win", "seat": 0}]
    state["next_event_id"] = 100
    state["discard"] = [9, 8]
    state["deck"] = [1]
    state["deal_index"] = 1
    state["deal_starter"] = 1
    state["players"][0].update(
        total=210,
        numbers=[5, 6],
        mods=["+2"],
        second=True,
        frozen=True,
        status="bust",
        round_score=7,
        round_flop7=True,
    )
    state["players"][1].update(total=150, numbers=[3], mods=[], status="stayed", round_score=3)
    before = copy.deepcopy(state)

    new = engine.rematch(state, FixedRng(reverse=True))

    assert state == before  # rematch is pure like every other engine function
    assert new["winner"] is None
    assert new["round"] == 1 and new["turn"] == 0 and new["round_over"] is False
    assert new["pending"] == [] and new["last_round"] is None
    assert new["discard"] == []
    assert new["bot_difficulty"] == "greedy"
    assert "deal_index" not in new and "deal_starter" not in new
    assert [(p["name"], p["bot"]) for p in new["players"]] == [("A", False), ("Bot", True)]
    assert [p["total"] for p in new["players"]] == [0, 0]
    # The opening deal dealt one fresh card per player from a full 94-card deck.
    assert [p["numbers"] for p in new["players"]] == [[0], [1]]
    assert len(new["deck"]) == 92
    assert all(
        p["mods"] == []
        and p["second"] is False
        and p["frozen"] is False
        and p["status"] == "active"
        and p["round_score"] == 0
        and p["round_flop7"] is False
        for p in new["players"]
    )
    assert [event["id"] for event in new["events"]] == [1, 2]
    assert new["next_event_id"] == 3


# --- 2.5 / 4.3 Public view & events ------------------------------------------


def test_public_view_hides_deck_and_derives_fields():
    state = make_state(deck=[5], bot_difficulty="greedy")
    state["bot_due_at"] = 123.0
    state["deal_index"] = 1
    state["deal_starter"] = 0
    view = engine.public_view(state)
    assert "deck" not in view
    assert "bot_due_at" not in view
    assert "deal_index" not in view and "deal_starter" not in view
    assert set(view) == {
        "players",
        "discard",
        "round",
        "turn",
        "round_over",
        "winner",
        "pending",
        "last_round",
        "events",
        "next_event_id",
        "bot_difficulty",
        "deck_count",
        "scores",
        "targets",
    }
    assert view["bot_difficulty"] == "greedy"
    assert view["deck_count"] == len(state["deck"])
    assert view["players"][0]["score"] == 0
    assert view["scores"] == [0, 0]
    assert view["targets"] == []
    view["players"][0]["name"] = "changed"
    assert state["players"][0]["name"] == "A"
    # Games created before bot_difficulty existed default to "normal" in the view.
    legacy = copy.deepcopy(state)
    del legacy["bot_difficulty"]
    assert engine.public_view(legacy)["bot_difficulty"] == "normal"


def test_events_have_unique_monotonic_ids_and_are_capped_at_twelve():
    state = make_state(deck=["+2"] * 15)
    new = state
    for turn in range(15):
        new = engine.hit(new, turn % 2, RNG)  # turns alternate card by card
    ids = [event["id"] for event in new["events"]]
    assert len(ids) == 12
    assert len(set(ids)) == 12
    assert ids == sorted(ids)
    assert ids[-1] == 15


# --- Purity ------------------------------------------------------------------


def test_functions_do_not_mutate_their_input():
    state = make_state(deck=[5, "freeze"])
    before = copy.deepcopy(state)
    engine.hit(state, 0, RNG)
    assert state == before


# --- Official-rule alignment (opening deal, Second Chance, self-targeting) -----


def test_opening_deal_gives_every_active_player_one_card():
    state = make_state(names=("A", "B"), deck=[3, 7])
    dealt = engine.start_round(state, RNG)
    assert [p["numbers"] for p in dealt["players"]] == [[3], [7]]
    assert dealt["deck"] == [] and "deal_index" not in dealt


def test_opening_deal_pauses_for_a_choice_and_resumes_on_target():
    state = make_state(names=("A", "B", "C"), deck=["freeze", 4, 5, 6])
    paused = engine.start_round(state, RNG)
    assert paused["pending"][0]["kind"] == "freeze" and paused["deal_index"] == 1
    resumed = engine.target(paused, 0, 1, RNG)
    assert resumed["players"][1]["status"] == "stayed"  # frozen before their card
    assert resumed["players"][2]["numbers"] == [4]  # the remaining player still gets one
    assert "deal_index" not in resumed and len(resumed["deck"]) == 2


def test_opening_deal_keeps_its_order_after_a_self_freeze():
    state = make_state(names=("A", "B", "C"), deck=["freeze", 3, 4])
    paused = engine.start_round(state, RNG)
    assert paused["pending"][0]["kind"] == "freeze" and paused["deal_index"] == 1
    resumed = engine.target(paused, 0, 0, RNG)  # A freezes themselves
    assert resumed["players"][0]["status"] == "stayed"
    assert resumed["players"][1]["numbers"] == [3]  # B was next in the original order
    assert resumed["players"][2]["numbers"] == [4]
    assert "deal_index" not in resumed and "deal_starter" not in resumed


def test_opening_deal_keeps_its_order_for_a_rotated_starter():
    state = make_state(names=("A", "B", "C"), deck=["freeze", 3, 4])
    state["turn"] = 2
    paused = engine.start_round(state, RNG)  # C starts the deal
    assert paused["pending"][0]["by"] == 2 and paused["deal_index"] == 1
    resumed = engine.target(paused, 2, 2, RNG)  # C freezes themselves
    assert resumed["players"][2]["status"] == "stayed"
    assert resumed["players"][0]["numbers"] == [3]  # A follows C in the original order
    assert resumed["players"][1]["numbers"] == [4]
    assert "deal_index" not in resumed and "deal_starter" not in resumed


def test_self_targeting_is_allowed_with_other_active_players():
    freeze = engine.hit(make_state(deck=["freeze"]), 0, RNG)
    assert 0 in engine.public_view(freeze)["targets"]
    frozen = engine.target(freeze, 0, 0, RNG)
    assert frozen["players"][0]["status"] == "stayed"

    flip = engine.hit(make_state(deck=["flip3", 2, 4, 8]), 0, RNG)
    flipped = engine.target(flip, 0, 0, RNG)
    assert flipped["players"][0]["numbers"] == [2, 4, 8]
    assert any(e["type"] == "flip3" and e.get("target") == 0 for e in flipped["events"])


def test_second_chance_keeps_flip3_going():
    state = make_state(deck=["flip3", 5, 5, 9])
    state["players"][1]["second"] = True
    pending = engine.hit(state, 0, RNG)
    new = engine.target(pending, 0, 1, RNG)
    assert new["players"][1]["numbers"] == [5, 9]  # flip continues after the save
    assert new["players"][1]["second"] is False
    # The Flip Three cards belong to the drawer's single card turn: once the
    # queued decisions are resolved, the turn passes on like any other hit.
    assert new["turn"] == 1
