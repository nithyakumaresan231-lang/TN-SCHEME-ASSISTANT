"""
app/structured_engine/matcher.py

Core rule-based eligibility engine.

Logic: rules sharing the same (scheme_id, logic_group) are OR'd together
(any one satisfies that group). Different logic_group numbers for the same
scheme are AND'd together (every group must be satisfied).

A scheme with zero rules is treated as universally eligible (e.g. TN014,
the Cradle Baby Scheme).
"""
import sys
import os
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from app.core.db import get_connection


def evaluate(user_val, operator: str, rule_val: str) -> bool:
    """Evaluate a single condition. Returns False (not True) if the user
    didn't provide the attribute at all — caller distinguishes 'missing'
    from 'failed' by checking user_val is None beforehand."""
    try:
        if operator == ">=":
            return float(user_val) >= float(rule_val)
        if operator == "<=":
            return float(user_val) <= float(rule_val)
        if operator == "=":
            return str(user_val).strip().lower() == str(rule_val).strip().lower()
        if operator == "IN":
            options = [v.strip().lower() for v in rule_val.split(",")]
            return str(user_val).strip().lower() in options
    except (ValueError, TypeError):
        return False
    return False


def get_rules_for_scheme(cur, scheme_id: str):
    cur.execute("SELECT * FROM eligibility_rules WHERE scheme_id = ?", (scheme_id,))
    return cur.fetchall()


def check_eligibility(user_attrs: dict, scheme_id: str, cur=None) -> dict:
    """Check one scheme against a user's attributes.
    Returns {eligible, matched, unmatched, missing, scheme_id}."""
    own_conn = False
    if cur is None:
        conn = get_connection()
        cur = conn.cursor()
        own_conn = True

    rules = get_rules_for_scheme(cur, scheme_id)

    if own_conn:
        conn.close()

    if not rules:
        # No rules defined -> universally eligible (e.g. Cradle Baby Scheme)
        return {"scheme_id": scheme_id, "eligible": True, "matched": [], "unmatched": [], "missing": []}

    groups = defaultdict(list)
    for r in rules:
        groups[r["logic_group"]].append(r)

    matched, unmatched, missing = [], [], []
    all_groups_satisfied = True

    for group_id, group_rules in groups.items():
        group_satisfied = False
        for r in group_rules:
            user_val = user_attrs.get(r["attribute"])
            label = f"{r['attribute']} {r['operator']} {r['value']}"
            if user_val is None:
                missing.append({"attribute": r["attribute"], "condition": label})
                continue
            if evaluate(user_val, r["operator"], r["value"]):
                matched.append({"attribute": r["attribute"], "condition": label, "user_value": user_val})
                group_satisfied = True
            else:
                unmatched.append({"attribute": r["attribute"], "condition": label, "user_value": user_val})
        if not group_satisfied:
            all_groups_satisfied = False

    return {
        "scheme_id": scheme_id,
        "eligible": all_groups_satisfied,
        "matched": matched,
        "unmatched": unmatched,
        "missing": missing,
    }


def check_all_schemes(user_attrs: dict) -> dict:
    """Run eligibility check against every scheme in the database.
    Returns {eligible: [...], near_miss: [...], insufficient_info: [...]}
    sorted so the closest near-misses come first."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT scheme_id, name_en, department FROM schemes")
    all_schemes = cur.fetchall()

    eligible, near_miss, insufficient_info = [], [], []

    for s in all_schemes:
        result = check_eligibility(user_attrs, s["scheme_id"], cur=cur)
        result["name_en"] = s["name_en"]
        result["department"] = s["department"]

        if result["eligible"]:
            eligible.append(result)
        elif result["unmatched"]:
            # genuinely failed at least one condition -> near miss / not eligible
            near_miss.append(result)
        elif result["missing"]:
            # nothing failed, but we don't have enough info to say yes
            insufficient_info.append(result)

    conn.close()

    # sort near-misses by fewest unmatched conditions first (closest to eligible)
    near_miss.sort(key=lambda r: len(r["unmatched"]))

    return {
        "eligible": eligible,
        "near_miss": near_miss,
        "insufficient_info": insufficient_info,
    }
