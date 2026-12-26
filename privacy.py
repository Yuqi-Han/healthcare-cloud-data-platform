"""Rules for a closed, synthetic input domain. Do not use for real identifiers."""

import re, io, zipfile, hashlib
from pathlib import Path
from collections import Counter


def contract(r):
    if (
        not re.fullmatch("C[0-9]{6}", str(r.get("claim", "")))
        or type(r.get("claim")) is not str
    ):
        raise ValueError("Claim domain")
    for k in ("paid_cents", "allowed_cents"):
        if type(r.get(k)) is not int or abs(r[k]) >= 2**62:
            raise ValueError("Integer cents required")
    if not all(
        isinstance(v, str)
        for k, v in r.items()
        if k not in ("paid_cents", "allowed_cents")
    ):
        raise ValueError("Text domain")
    if r.get("member") and not re.fullmatch("SYNTH-[0-9]{5}", r["member"]):
        raise ValueError("Member domain")


def findings(r, providers, services, seen):
    return [
        label
        for label, hit in [
            ("Duplicate", r["claim"] in seen),
            ("Unexpected text", bool(r["note"])),
            ("Missing member", not r["member"]),
            ("Unknown provider", r["provider"] not in providers),
            (
                "Region conflict",
                r["provider"] in providers and providers[r["provider"]] != r["region"],
            ),
            ("Unknown service", r["service"] not in services),
            ("Invalid balance", not 0 <= r["paid_cents"] <= r["allowed_cents"]),
        ]
        if hit
    ]


def mask(r):
    return dict(
        token=hashlib.sha256(("demo-only/" + r["member"]).encode()).hexdigest()[:24],
        age_band=f"{r['age']//10*10}s",
        area=r["area"][:2],
    )


def detect(text):
    return bool(
        re.search(
            r"@|SYNTH-|\b[0-9]{3}[-. ][0-9]{3}[-. ][0-9]{4}\b|\bMRN[0-9]+", text, re.I
        )
    )


def scan(payload):
    if payload.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            for name in z.namelist():
                scan(name.encode())
                scan(z.read(name))
    else:
        text = payload.decode("utf8", errors="replace").replace("\x00", "")
        if re.search(
            r"CANARY@|SYNTH-[0-9]|example\.invalid|202-555-01[0-9]{2}|MRN[0-9]{5}",
            text,
            re.I,
        ):
            raise ValueError("Canary in public artifact")


def evaluation():
    cases = [
        ("Email", "a@example.invalid", 1),
        ("Phone", "202-555-0100", 1),
        ("Token", "SYNTH-00122", 1),
        ("Record", "MRN12345", 1),
        ("Spelled email", "user at demo dot invalid", 1),
        ("Benign label", "queue @ noon", 0),
        ("Ordinary", "approved", 0),
        ("Balance", "Amount 250", 0),
    ]
    return [
        dict(
            label=k,
            expected=y,
            flag=int(detect(v)),
            outcome=("T" if bool(y) == detect(v) else "F")
            + ("P" if detect(v) else "N"),
        )
        for k, v, y in cases
    ]


def changes(current, candidate):
    before = current["required"]
    after = candidate["required"]
    return {
        k: (
            "Removed"
            if k not in after
            else (
                "Sensitive addition"
                if k not in before and k in candidate["restricted"]
                else (
                    "Added"
                    if k not in before
                    else (
                        "Reclassified"
                        if (k in current["restricted"])
                        != (k in candidate["restricted"])
                        else "Retyped"
                    )
                )
            )
        )
        for k in sorted(set(before) | set(after))
        if before.get(k) != after.get(k)
        or (k in current["restricted"]) != (k in candidate["restricted"])
    }
