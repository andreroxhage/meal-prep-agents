from datetime import datetime, timezone

from mathem_cart.compare import render_comparison
from mathem_cart.plan_model import Need, Plan, PlanLine
from mathem_cart.rules import Fees, load_rules, parse_rules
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


def test_fees_parse_and_default_to_zero():
    assert parse_rules({}).fees.for_total(100) == 0
    assert parse_rules({"avgifter": {"leverans_kr": 49, "fri_leverans_från_kr": 500}}).fees.for_total(499) == 49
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
