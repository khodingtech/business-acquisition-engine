from typing import Annotated

from pydantic import BaseModel, Field, model_validator

GROUPS = {
    "Website functionality": ["available", "links", "images"],
    "Mobile experience": ["viewport", "overflow"],
    "SEO readiness": [
        "title",
        "description",
        "headings",
        "canonical",
        "sitemap",
        "structured",
    ],
    "Digital presence": ["available", "social", "catalogue", "hours", "profile"],
    "Customer accessibility": ["alt", "language", "contact", "enquiry", "labels"],
}
RULES = {
    "links": (
        "Website maintenance",
        "Visitors may encounter dead ends",
        "Repair sampled links and retest",
        "2–4 hours",
    ),
    "images": (
        "Website maintenance",
        "Missing visuals can obscure information",
        "Restore image files and verify references",
        "1–3 hours",
    ),
    "title": (
        "Search engine optimisation",
        "A title helps identify the page",
        "Draft a descriptive title and verify markup",
        "1–2 hours",
    ),
    "description": (
        "Search engine optimisation",
        "A summary can clarify page purpose",
        "Write and validate a page summary",
        "1–2 hours",
    ),
    "viewport": (
        "Website development",
        "Mobile scaling may be affected",
        "Set viewport and test device widths",
        "2–4 hours",
    ),
    "overflow": (
        "Responsive design review",
        "Content may extend outside small screens",
        "Reproduce on a real device before adjusting layout",
        "2–6 hours",
    ),
    "alt": (
        "Accessibility review",
        "Image purpose may be unclear to screen reader users",
        "Review image purpose and supply appropriate alt attributes",
        "2–4 hours",
    ),
    "labels": (
        "Accessibility review",
        "Form controls may be hard to identify",
        "Inspect labels and test accessible names",
        "2–4 hours",
    ),
    "headings": (
        "Content structure review",
        "Headings support page navigation",
        "Review and correct heading order",
        "1–3 hours",
    ),
}
WEIGHTS = {k: 1 for codes in GROUPS.values() for k in codes}


class Settings(BaseModel):
    delay: float = Field(1, ge=1, le=10)
    samples: int = Field(2, ge=0, le=3)
    retries: int = Field(0, ge=0, le=2)
    weights: dict[str, Annotated[int, Field(strict=True, ge=1, le=10)]] = Field(
        default_factory=lambda: WEIGHTS.copy()
    )
    prices: dict[str, Annotated[int, Field(strict=True, ge=0, le=100000000)]] = Field(
        default_factory=dict
    )

    @model_validator(mode="after")
    def validate_keys(self):
        if set(self.weights) != set(WEIGHTS) or not set(self.prices) <= set(RULES):
            raise ValueError("Invalid config")
        return self


def scores(findings, config):
    indexed = {f["code"]: f for f in findings}
    result = {}
    for group, codes in GROUPS.items():
        possible = [
            k for k in codes if indexed.get(k, {}).get("state") != "Not applicable"
        ]
        known = [
            k
            for k in possible
            if k in indexed
            and indexed[k]["state"] in ("Verified", "Estimated")
            and indexed[k]["passed"] is not None
        ]
        weight = sum(config.weights[k] for k in known)
        result[group] = dict(
            score=round(
                100
                * sum(config.weights[k] for k in known if indexed[k]["passed"])
                / weight
            )
            if weight
            else None,
            coverage=round(100 * len(known) / len(possible)) if possible else None,
            confidence=round(sum(indexed[k]["confidence"] for k in known) / len(known))
            if known
            else None,
            factors={
                k: [indexed[k]["passed"] if k in known else None, config.weights[k]]
                for k in possible
            },
        )
    return result


def offer(f, settings):
    k = f["code"]
    if k not in RULES or f["state"] != "Verified" or f["passed"] is not False:
        return None
    service, reason, deliverables, effort = RULES[k]
    return dict(
        service=service,
        relevance=reason,
        deliverables=deliverables,
        effort=effort,
        confidence=f["confidence"],
        priority="High" if k in ("links", "images", "overflow") else "Medium",
        cents=settings.prices.get(k),
    )
