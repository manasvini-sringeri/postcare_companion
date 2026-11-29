"""Loads docs/safety_rules.csv and evaluates rules against a check-in context."""
import csv

LEVEL_ORDER = {"green": 0, "amber": 1, "red": 2}
OPERATORS = {"eq", "gte", "lt", "is_null", "in_plan_red_flags",
             "strictly_increasing", "rising", "falling", "lt_for_days", "default"}


def load_rules(path="docs/safety_rules.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get(ctx, dotted):
    cur = ctx
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _norm(v):
    return str(v).strip().lower() if v is not None else None


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _check(metric, op, threshold, ctx, rule, plan):
    val = get(ctx, metric) if metric else None
    n = int(rule["consecutive_days"] or 0)
    if op == "eq":
        return _norm(val) == _norm(threshold)
    if op == "gte":
        return _num(val) is not None and _num(val) >= float(threshold)
    if op == "lt":
        return _num(val) is not None and _num(val) < float(threshold)
    if op == "is_null":
        return val is None
    if op == "in_plan_red_flags":
        flags = {f["symptom"] for f in plan.get("red_flags", []) if f["urgency"] == threshold}
        negative = {None, "", "no", "none", "false", "0"}
        return any(_norm(val.get(s)) not in negative for s in flags) if isinstance(val, dict) else False
    if op == "strictly_increasing":
        s = val or []
        return len(s) >= n and all(a < b for a, b in zip(s[-n:], s[-n:][1:]))
    if op == "rising":
        s = val or []
        return len(s) >= 2 and s[-1] > s[0]
    if op == "falling":
        s = val or []
        return len(s) >= 2 and s[-1] < s[0]
    if op == "lt_for_days":
        s = val or []
        return len(s) >= n and all(x < float(threshold) for x in s[-n:])
    raise ValueError(f"unknown operator {op}")


def _and_ok(expr, ctx, rule, plan):
    if not expr:
        return True
    metric, op, *rest = expr.split()
    return _check(metric, op, rest[0] if rest else "", ctx, rule, plan)


def evaluate(rules, ctx, plan=None, profile=("all",)):
    """Return (final_level, fired_rule_ids)."""
    plan = plan or {}
    fired = []
    for r in rules:
        if r["operator"] == "default":
            continue
        scope = set(r["condition_scope"].split(";"))
        if "all" not in scope and not scope & set(profile):
            continue
        if _check(r["metric"], r["operator"], r["threshold"], ctx, r, plan) and _and_ok(r["and_condition"], ctx, r, plan):
            fired.append(r["rule_id"])
    fired = [i for i in fired if not any(
        u in fired for u in next(x for x in rules if x["rule_id"] == i)["unless_rule_ids"].split(";") if u)]
    by_id = {r["rule_id"]: r for r in rules}
    level = max((by_id[i]["level"] for i in fired), key=LEVEL_ORDER.get, default="green")
    return level, fired