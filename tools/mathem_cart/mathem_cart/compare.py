"""Compare the week's plans across stores, with and without order fees (`mathem-cart jämför`).

Reads only saved plans and the stores' rule files: no network, no login, no cart.
"""

from __future__ import annotations

from typing import Sequence

from .plan_model import Plan
from .report import fmt_kr
from .rules import Fees


def render_comparison(week: str, plans: Sequence[tuple[str, Plan, Fees]]) -> str:
    """``plans`` is (store label, plan, fees) per store, at least two."""
    rows = [(label, plan, plan.total_kr, fees.for_total(plan.total_kr)) for label, plan, fees in plans]
    out = [f"Jämförelse {week} (avgifterna är ungefärliga, se <butik>-regler.yaml)", "",
           "| Butik | Varor | Avgifter | Totalt |", "| --- | --- | --- | --- |"]
    out += [f"| {label} | {fmt_kr(goods)} | {fmt_kr(fee)} | {fmt_kr(goods + fee)} |"
            for label, _, goods, fee in rows]
    out += [f"{label}: avgifterna innehåller ca {n} lådor eller påsar à {fmt_kr(fees.packaging_kr_each)}"
            for label, plan, fees in plans if (n := fees.packaging_count(plan.total_kr))]
    out.append("")
    for title, key in (("utan avgifter", lambda r: r[2]), ("med avgifter", lambda r: r[2] + r[3])):
        ranked = sorted(rows, key=key)
        out.append(f"Billigast {title}: {ranked[0][0]} ({fmt_kr(key(ranked[1]) - key(ranked[0]))} mindre "
                   f"än {ranked[1][0]})")
    items = {label: {line.item for line in plan.lines} for label, plan, _, _ in rows}
    for label, plan, _, _ in rows:
        others = set().union(*(v for k, v in items.items() if k != label))
        only = sorted(items[label] - others)
        if only:
            out.append(f"Bara i {label}-planen: {', '.join(only)}")
        if plan.undecided:
            out.append(f"{label}: {len(plan.undecided)} varor är oavgjorda och saknas i summan")
    return "\n".join(out) + "\n"
