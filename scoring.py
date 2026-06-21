"""Scoring engine for Ryan House Comparison App — Westlake Zone, Auckland."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

MAX_SCORE = 10.0

LAND_TYPE_SCORES: dict[str, float] = {
    "Freehold": 10.0,
    "Unit title": 7.2,
    "Cross-lease": 5.0,
    "Leasehold": 2.8,
}

SCHOOL_ZONE_OPTIONS: dict[str, float] = {
    "In-zone (Westlake Boys & Girls)": 10.0,
    "In-zone (Westlake Boys only)": 9.2,
    "In-zone (Westlake Girls only)": 9.2,
    "Near-zone / short commute to Westlake": 7.5,
    "Other North Shore in-zone schools": 6.0,
    "Outside preferred school zones": 3.5,
}

IMPORTANCE_MAX = 10

# Relative importance (0–10). The engine normalises these to percentages automatically.
DEFAULT_WEIGHTS: dict[str, float] = {
    "price": 10.0,
    "location": 8.0,
    "land_area": 5.0,
    "land_type": 4.0,
    "school": 6.0,
    "motorway": 4.0,
    "floor_area": 3.0,
    "bedrooms": 2.0,
    "condition": 3.0,
    "rates": 2.0,
    "body_corporate": 1.0,
    "flood_risk": 2.0,
    "sun_aspect": 2.0,
    "commute_cbd": 3.0,
    "public_transport": 2.0,
    "amenities": 1.0,
    "cv_ratio": 3.0,
}


def migrate_weights(weights: dict[str, float]) -> dict[str, float]:
    """Convert legacy percent-style weights (>10) to the 0–10 importance scale."""
    if not weights:
        return DEFAULT_WEIGHTS.copy()
    peak = max(weights.values(), default=0)
    if peak <= IMPORTANCE_MAX:
        return {k: weights.get(k, DEFAULT_WEIGHTS.get(k, 0)) for k in DEFAULT_WEIGHTS}
    return {
        k: max(0, min(IMPORTANCE_MAX, round(v / peak * IMPORTANCE_MAX)))
        for k, v in weights.items()
        if k in DEFAULT_WEIGHTS
    }


def effective_weight_percentages(weights: dict[str, float]) -> dict[str, float]:
    active = {k: v for k, v in weights.items() if v > 0}
    total = sum(active.values())
    if total == 0:
        return {}
    return {k: v / total * 100 for k, v in active.items()}

CRITERION_LABELS: dict[str, str] = {
    "price": "Price (value for money)",
    "location": "Location within Westlake Zone",
    "land_area": "Land area",
    "land_type": "Land type (title)",
    "school": "School zone & position",
    "motorway": "Motorway access",
    "floor_area": "Floor area (living space)",
    "bedrooms": "Bedrooms & bathrooms",
    "condition": "Age & condition",
    "rates": "Council rates",
    "body_corporate": "Body corporate fees",
    "flood_risk": "Flood / natural hazard risk",
    "sun_aspect": "Sun aspect & outdoor living",
    "commute_cbd": "CBD commute",
    "public_transport": "Public transport",
    "amenities": "Shops & amenities",
    "cv_ratio": "CV vs asking price",
}


@dataclass
class ScoringPreferences:
    max_budget: float = 2_500_000.0
    ideal_land_area: float = 600.0
    min_land_area: float = 400.0
    ideal_floor_area: float = 180.0
    ideal_bedrooms: float = 4.0
    ideal_bathrooms: float = 2.0
    max_motorway_mins: float = 12.0
    max_cbd_commute_mins: float = 35.0
    max_annual_rates: float = 6_500.0
    max_body_corporate: float = 4_000.0
    weights: dict[str, float] = field(default_factory=lambda: DEFAULT_WEIGHTS.copy())


@dataclass
class Property:
    name: str = "Property 1"
    address: str = ""
    price: float = 2_000_000.0
    cv: float = 2_100_000.0
    location_score: float = 7.0
    land_area_sqm: float = 550.0
    land_type: str = "Freehold"
    school_zone: str = "In-zone (Westlake Boys & Girls)"
    motorway_mins: float = 8.0
    floor_area_sqm: float = 170.0
    bedrooms: int = 4
    bathrooms: int = 2
    condition_score: float = 7.0
    annual_rates: float = 5_200.0
    body_corporate_annual: float = 0.0
    flood_risk_score: float = 8.0
    sun_aspect_score: float = 7.0
    cbd_commute_mins: float = 28.0
    public_transport_score: float = 6.0
    amenities_score: float = 7.0
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Property:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


def _clamp(value: float, low: float = 0.0, high: float = MAX_SCORE) -> float:
    return max(low, min(high, value))


def _linear_scale(value: float, best: float, worst: float, higher_is_better: bool) -> float:
    if best == worst:
        return MAX_SCORE
    if higher_is_better:
        return _clamp(MAX_SCORE * (value - worst) / (best - worst))
    return _clamp(MAX_SCORE * (worst - value) / (worst - best))


def score_price(price: float, prefs: ScoringPreferences) -> float:
    if price <= 0:
        return 0.0
    if price <= prefs.max_budget * 0.85:
        return MAX_SCORE
    if price <= prefs.max_budget:
        ratio = (price - prefs.max_budget * 0.85) / (prefs.max_budget * 0.15)
        return _clamp(MAX_SCORE - ratio * 2.5)
    over = (price - prefs.max_budget) / prefs.max_budget
    return _clamp(7.5 - over * 12.0)


def score_land_area(sqm: float, prefs: ScoringPreferences) -> float:
    if sqm >= prefs.ideal_land_area:
        bonus = min(1.0, (sqm - prefs.ideal_land_area) / 50.0)
        return _clamp(9.5 + bonus)
    if sqm >= prefs.min_land_area:
        ratio = (sqm - prefs.min_land_area) / (prefs.ideal_land_area - prefs.min_land_area)
        return _clamp(6.0 + ratio * 3.5)
    return _clamp(6.0 * sqm / prefs.min_land_area)


def score_cv_ratio(price: float, cv: float) -> float:
    if cv <= 0:
        return 5.0
    ratio = price / cv
    if ratio <= 0.90:
        return MAX_SCORE
    if ratio <= 1.0:
        return _clamp(MAX_SCORE - (ratio - 0.90) / 0.10 * 3.0)
    if ratio <= 1.15:
        return _clamp(7.0 - (ratio - 1.0) / 0.15 * 5.0)
    return _clamp(2.0 - (ratio - 1.15) * 10.0)


def score_bedrooms_bathrooms(bedrooms: int, bathrooms: int, prefs: ScoringPreferences) -> float:
    bed = _linear_scale(float(bedrooms), prefs.ideal_bedrooms + 1, prefs.ideal_bedrooms - 2, True)
    bath = _linear_scale(float(bathrooms), prefs.ideal_bathrooms + 1, 1.0, True)
    return _clamp(bed * 0.6 + bath * 0.4)


def score_body_corporate(annual: float, land_type: str, prefs: ScoringPreferences) -> float:
    if land_type == "Freehold" and annual <= 0:
        return MAX_SCORE
    if annual <= 0:
        return 9.0
    return _linear_scale(annual, 0.0, prefs.max_body_corporate * 1.5, False)


def compute_criterion_scores(
    prop: Property, prefs: ScoringPreferences
) -> dict[str, float]:
    return {
        "price": score_price(prop.price, prefs),
        "location": _clamp(prop.location_score),
        "land_area": score_land_area(prop.land_area_sqm, prefs),
        "land_type": LAND_TYPE_SCORES.get(prop.land_type, 5.0),
        "school": SCHOOL_ZONE_OPTIONS.get(prop.school_zone, 5.0),
        "motorway": _linear_scale(
            prop.motorway_mins, 3.0, prefs.max_motorway_mins * 1.5, False
        ),
        "floor_area": _linear_scale(
            prop.floor_area_sqm, prefs.ideal_floor_area + 40, 90.0, True
        ),
        "bedrooms": score_bedrooms_bathrooms(prop.bedrooms, prop.bathrooms, prefs),
        "condition": _clamp(prop.condition_score),
        "rates": _linear_scale(prop.annual_rates, 0.0, prefs.max_annual_rates * 1.3, False),
        "body_corporate": score_body_corporate(
            prop.body_corporate_annual, prop.land_type, prefs
        ),
        "flood_risk": _clamp(prop.flood_risk_score),
        "sun_aspect": _clamp(prop.sun_aspect_score),
        "commute_cbd": _linear_scale(
            prop.cbd_commute_mins, 15.0, prefs.max_cbd_commute_mins * 1.4, False
        ),
        "public_transport": _clamp(prop.public_transport_score),
        "amenities": _clamp(prop.amenities_score),
        "cv_ratio": score_cv_ratio(prop.price, prop.cv),
    }


def compute_overall_score(
    prop: Property, prefs: ScoringPreferences
) -> tuple[float, dict[str, float]]:
    scores = compute_criterion_scores(prop, prefs)
    weights = prefs.weights
    active = {k: v for k, v in weights.items() if v > 0 and k in scores}
    total_weight = sum(active.values())
    if total_weight == 0:
        return 0.0, scores
    overall = sum(scores[k] * active[k] for k in active) / total_weight
    return round(overall, 1), scores


def rank_properties(
    properties: list[Property], prefs: ScoringPreferences
) -> list[dict[str, Any]]:
    ranked = []
    for prop in properties:
        overall, scores = compute_overall_score(prop, prefs)
        ranked.append(
            {
                "property": prop,
                "overall": overall,
                "scores": scores,
            }
        )
    ranked.sort(key=lambda x: x["overall"], reverse=True)
    return ranked


SAMPLE_PROPERTIES: list[Property] = [
    Property(
        name="Forrest Hill — Wainui Road",
        address="12 Wainui Road, Forrest Hill",
        price=1_895_000,
        cv=2_050_000,
        location_score=8.5,
        land_area_sqm=612,
        land_type="Freehold",
        school_zone="In-zone (Westlake Boys & Girls)",
        motorway_mins=7,
        floor_area_sqm=185,
        bedrooms=4,
        bathrooms=2,
        condition_score=7.5,
        annual_rates=5_400,
        flood_risk_score=8.5,
        sun_aspect_score=8.0,
        cbd_commute_mins=26,
        public_transport_score=6.5,
        amenities_score=8.0,
        notes="Walk to Westlake schools. Flat section, north-facing living.",
    ),
    Property(
        name="Westlake — Hampstead Road",
        address="45 Hampstead Road, Westlake",
        price=2_350_000,
        cv=2_280_000,
        location_score=9.0,
        land_area_sqm=480,
        land_type="Freehold",
        school_zone="In-zone (Westlake Boys & Girls)",
        motorway_mins=6,
        floor_area_sqm=210,
        bedrooms=5,
        bathrooms=3,
        condition_score=8.5,
        annual_rates=6_100,
        flood_risk_score=9.0,
        sun_aspect_score=7.5,
        cbd_commute_mins=24,
        public_transport_score=7.0,
        amenities_score=7.5,
        notes="Renovated kitchen. Premium street, smaller section.",
    ),
    Property(
        name="Castor Bay fringe — East Coast Road",
        address="88 East Coast Road (Castor Bay side)",
        price=1_650_000,
        cv=1_780_000,
        location_score=6.5,
        land_area_sqm=520,
        land_type="Freehold",
        school_zone="Near-zone / short commute to Westlake",
        motorway_mins=10,
        floor_area_sqm=155,
        bedrooms=3,
        bathrooms=2,
        condition_score=6.0,
        annual_rates=4_800,
        flood_risk_score=6.5,
        sun_aspect_score=6.5,
        cbd_commute_mins=30,
        public_transport_score=5.5,
        amenities_score=7.0,
        notes="Further from motorway. Needs cosmetic refresh.",
    ),
]
