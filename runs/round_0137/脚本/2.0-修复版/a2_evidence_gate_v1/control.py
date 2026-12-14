"""Counterfactuals use a common response style without decisions based on evidence strength."""
from dataclasses import replace
from license import license_view, render


def neutral(ev, plain=None):
    # Same question-driven response policy. No matrix hint, no adequacy check or veto.
    rules = ev.rules.removesuffix("\nCheck the premise against the evidence before affirming it.")
    view = replace(ev, focus=(), risk=0., sufficiency=0., rules=rules)
    if ev.route in ("fact", "infer"):
        view = license_view(view, None, "synthesis" if ev.route == "infer" else "bridge")
    prompt = render(view, priority=False)
    if plain is not None:
        body = view.text()
        if not body or prompt.count(body) != 1:
            raise ValueError("Cannot unambiguously replace record block")
        prompt = prompt.replace(body, plain)
    return prompt, {"route": ev.route, "raw_context": plain is not None}
