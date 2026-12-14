"""Admission policies. Policy keys are based only on visible utterances and earlier estimates."""
from dataclasses import replace

from admission import assess, selected, REVIEW_GUIDE
from controller import H_TIME, answer_prompt
from scoped import scoped_prompt, SOFT_DATE


def open_set(ev, review):
    """A list of examples cannot reliably certify an exhaustive count."""
    return (ev.route == "count" and review is not None and not review["invalid"]
            and review["status"] in ("enumerated", "partial")
            and review["gap"] == "scope" and review["strength"] <= 2 and ev.sufficiency < .5)


def source_view(ev):
    """Return the same view used for the base fact instructions."""
    return replace(ev, rules=ev.rules.replace(SOFT_DATE, H_TIME))


def restricted(ev, review):
    if ev.route in ("recall", "aggregate", "calculate"):
        return selected(ev, review)
    if ev.route == "advice":
        return replace(ev, rules=REVIEW_GUIDE if review is None or review["strength"] < 2 else ev.rules)
    if ev.route == "fact":
        return source_view(ev)
    return ev


def stage(name, ev, api):
    if name == "no_admission":
        from control import neutral
        return neutral(ev)
    if name in ("base", "no_matrix"):
        return answer_prompt(ev, matrix=name == "base"), {"route": ev.route}
    if name == "scoped":
        return scoped_prompt(ev), {"route": ev.route}
    if name == "focus":
        from admission import strategy
        return strategy(name, ev, api)
    if name in ("bridge", "synthesis", "calibrated") and ev.route in ("fact", "infer", "polar"):
        from license import license_view, render
        review = assess(ev, api) if name == "calibrated" and ev.route == "fact" else None
        view = license_view(ev, review, name)
        return render(view), {"route": ev.route, "review": review, "risk": ev.risk,
                              "sufficiency": ev.sufficiency, "seen": len(ev.units),
                              "admitted": len(view.units), "priority": len(view.focus)}
    if name not in ("joint", "bounded", "original_template", "light", "bridge", "synthesis", "calibrated"):
        raise ValueError("Unknown pre-answer policy " + name)
    review = None if ev.route in ("fact", "infer", "polar", "history") else assess(ev, api)
    view = restricted(ev, review)
    info = {"route": ev.route, "review": review, "risk": ev.risk, "sufficiency": ev.sufficiency,
            "seen": len(ev.units), "admitted": len(view.units), "priority": len(view.focus)}
    if name != "joint" and open_set(ev, review):
        sessions = {i.split("t")[0] for i in review["ids"]}
        if name in ("bounded", "original_template") or len(sessions) < 3:
            info["reason"] = "unbounded_enumeration"
            return None, info
    if name == "original_template":
        from frozen import common
        context = (f"<records>\n{view.text()}\n</records>\n\n{view.markers()}\n"
                   f"Evidence use conditions:\n{view.rules}\n"
                   "For an unsupported fact state that the information is insufficient.")
        return common.build_answer_prompt(context, view.question), info
    if ev.route == "fact":
        return answer_prompt(view), info
    return scoped_prompt(view), info
