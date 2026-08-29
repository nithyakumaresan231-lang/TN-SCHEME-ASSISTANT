import sys, os, json
# tests/ -> backend/ (so `app.*` imports resolve)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.structured_engine.matcher import check_all_schemes

def show(title, user):
    print("=" * 70)
    print(title)
    print("User attributes:", user)
    print("-" * 70)
    result = check_all_schemes(user)

    print(f"\n✅ ELIGIBLE ({len(result['eligible'])}):")
    for s in result["eligible"]:
        print(f"   - {s['scheme_id']}: {s['name_en']}")

    print(f"\n⚠️  NEAR MISS ({len(result['near_miss'])}):")
    for s in result["near_miss"][:5]:
        print(f"   - {s['scheme_id']}: {s['name_en']}")
        for u in s["unmatched"]:
            print(f"       ✗ failed: {u['condition']} (user has: {u['user_value']})")

    print(f"\n❔ INSUFFICIENT INFO ({len(result['insufficient_info'])}) [showing 3]:")
    for s in result["insufficient_info"][:3]:
        missing_attrs = [m["attribute"] for m in s["missing"]]
        print(f"   - {s['scheme_id']}: {s['name_en']}  (need: {missing_attrs})")
    print()


# Test 1: elderly BPL widow -> should hit IGNOAPS, IGN-WPS, and Destitute Widow Pension
show(
    "TEST 1: 62-year-old widow, BPL household",
    {
        "age": 62,
        "bpl_status": "yes",
        "marital_status": "widow",
        "asset_value": 20000,
        "adult_son_support": "no",
    },
)

# Test 2: near-miss on age (59, one year short of IGNOAPS) -> gap analysis
show(
    "TEST 2: 59-year-old, BPL, otherwise qualifies for old-age pension (near miss)",
    {
        "age": 59,
        "bpl_status": "yes",
        "asset_value": 10000,
    },
)

# Test 3: OR-logic test -> CMCHIS via ration card OR income (has ration card, income unknown)
show(
    "TEST 3: Has TNPDS ration card (tests OR logic_group on CMCHIS)",
    {
        "tnpds_ration_card": "yes",
    },
)

# Test 4: universal scheme test -> Cradle Baby Scheme should always show as eligible
show(
    "TEST 4: No attributes given at all (tests universal/no-rule scheme)",
    {},
)

# Test 5: registered farmer
show(
    "TEST 5: Registered farmer with landholding",
    {
        "occupation": "farmer",
        "registered_farmer": "yes",
        "landholding_status": "yes",
        "notified_crop": "yes",
    },
)
