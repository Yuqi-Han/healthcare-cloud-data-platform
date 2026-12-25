"""Evaluate a synthetic batch summary. No object access or publication rights."""


def handler(event, context):
    keys = "received accepted held source_cents paid_cents held_cents".split()
    if not isinstance(event, dict) or any(type(event.get(k)) is not int for k in keys):
        return {"approved": False}
    n, a, h, src, paid, held = (event[k] for k in keys)
    return {
        "approved": n == a + h
        and a > 0
        and 0 <= 100 * h < 6 * n
        and paid >= 0
        and src == paid + held
        and event.get("privacy_pass") is True
    }
