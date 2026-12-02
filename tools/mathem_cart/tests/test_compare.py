from datetime import datetime, timezone

import pytest

from mathem_cart.compare import render_comparison
from mathem_cart.plan_model import Need, Plan, PlanLine
from mathem_cart.rules import Fees, RulesError, load_rules, parse_rules
from mathem_cart.stores import STORES

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def plan(items_costs):
    lines = [PlanLine(item, Need(1, "st"), "Övrigt", i, item, "1 st", 1, cost, None, None, 0.0, "pin", [])
             for i, (item, cost) in enumerate(items_costs)]
    return Plan("2026-11-30", NOW, lines, [], [], [], [], round(sum(c for _, c in items_costs), 2))


def test_fees_drop_delivery_from_free_limit():
    fees = Fees(picking_kr=10, delivery_kr=59, small_basket_kr=95, free_delivery_from_kr=800)
    assert fees.for_total(799.99) == 164 and fees.for_total(800) == 10
    assert Fees(59, 99).for_total(5000) == 158


def test_packaging_counts_one_per_goods_step_with_a_minimum():
    boxes = Fees(packaging_kr_each=7, packaging_goods_kr_each=650, packaging_min=2)
    assert boxes.packaging_count(100) == 2 and boxes.packaging_count(1300) == 2
    assert boxes.packaging_count(1300.01) == 3 and boxes.for_total(2000) == 28
    assert Fees(packaging_kr_each=2.5).packaging_count(5000) == 0   # no step, no minimum
    assert Fees(packaging_goods_kr_each=300).packaging_count(5000) == 0   # free bags


def test_committed_fees_match_receipts():
    mathem, willys = (load_rules(STORES[s].rules_file).fees for s in ("mathem", "willys"))
    assert mathem.for_total(1376.67) == 21       # free delivery, 3 boxes
    assert willys.for_total(1024.66) == 158 + 5 * 2.5   # the receipt had 4 bags; 250 kr/bag is the average


def test_small_basket_fee_can_stop_below_the_free_limit():
    fees = Fees(delivery_kr=59, small_basket_kr=95, free_delivery_from_kr=800, small_basket_under_kr=400)
    assert fees.for_total(399) == 154 and fees.for_total(700) == 59 and fees.for_total(800) == 0
    parsed = parse_rules({"avgifter": {"liten_varukorg_kr": 95, "liten_varukorg_under_kr": 400}}).fees
    assert parsed.for_total(399) == 95 and parsed.for_total(400) == 0


def test_packaging_minimum_must_be_a_whole_number():
    for bad in (1.5, -1, float("nan"), float("inf")):
        with pytest.raises(RulesError, match="minst"):
            parse_rules({"avgifter": {"förpackning": {"minst": bad}}})


def test_unknown_fee_keys_warn():
    rules = parse_rules({"avgifter": {"leverans": 49, "förpackning": {"styk_kr": 3, "minst": 1}}})
    assert any("avgifter.leverans " in w for w in rules.warnings)
    assert any("avgifter.förpackning.styk_kr" in w for w in rules.warnings)
    for store in STORES.values():   # the committed files have no unknown keys
        assert not [w for w in load_rules(store.rules_file).warnings if "okänd nyckel" in w]


def test_fees_parse_and_default_to_zero():
    assert parse_rules({}).fees.for_total(100) == 0
    assert parse_rules({"avgifter": {"leverans_kr": 49, "fri_leverans_från_kr": 500}}).fees.for_total(499) == 49
    packed = parse_rules({"avgifter": {"förpackning": {"styck_kr": "2,5", "varor_kr_per_styck": 300, "minst": 1}}})
    assert packed.fees.for_total(0) == 2.5 and packed.fees.for_total(1000) == 10
    for store in STORES.values():   # the committed rule files load
        assert load_rules(store.rules_file).fees.for_total(0) >= 0


def test_comparison_ranks_with_and_without_fees_and_lists_differences():
    text = render_comparison("2026-11-30", [
        ("Mathem", plan([("lök", 964.06)]), Fees(delivery_kr=59, free_delivery_from_kr=800)),
        ("Willys", plan([("lök", 800.0), ("lime", 29.55)]), Fees(59, 99))])
    assert "| Willys | 829,55 kr | 158,00 kr | 987,55 kr |" in text
    assert "Billigast utan avgifter: Willys (134,51 kr mindre än Mathem)" in text
    assert "Billigast med avgifter: Mathem (23,49 kr mindre än Willys)" in text
    assert "Bara i Willys-planen: lime" in text and "Bara i Mathem-planen" not in text


def test_comparison_names_the_packaging_in_the_fees():
    text = render_comparison("2026-11-30", [
        ("Mathem", plan([("lök", 1300.0)]), Fees(packaging_kr_each=7, packaging_goods_kr_each=650, packaging_min=2)),
        ("Willys", plan([("lök", 1000.0)]), Fees(59, 99))])
    assert "Mathem: avgifterna innehåller ca 2 lådor eller påsar à 7,00 kr" in text
    assert "Willys: avgifterna" not in text
