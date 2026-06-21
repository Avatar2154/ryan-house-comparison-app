"""Ryan House Comparison App — compare homes in Westlake Zone, Auckland."""

from __future__ import annotations

import json
from copy import deepcopy

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from scoring import (
    CRITERION_LABELS,
    DEFAULT_WEIGHTS,
    IMPORTANCE_MAX,
    LAND_TYPE_SCORES,
    SAMPLE_PROPERTIES,
    SCHOOL_ZONE_OPTIONS,
    Property,
    ScoringPreferences,
    compute_overall_score,
    effective_weight_percentages,
    migrate_weights,
    rank_properties,
)

st.set_page_config(
    page_title="Ryan House Comparison App",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

SESSION_KEY = "properties"
PREFS_KEY = "preferences"


def init_session() -> None:
    if SESSION_KEY not in st.session_state:
        st.session_state[SESSION_KEY] = [p.to_dict() for p in SAMPLE_PROPERTIES]
    if PREFS_KEY not in st.session_state:
        st.session_state[PREFS_KEY] = ScoringPreferences().to_dict() if hasattr(ScoringPreferences(), "to_dict") else {
            "max_budget": 2_500_000.0,
            "ideal_land_area": 600.0,
            "min_land_area": 400.0,
            "ideal_floor_area": 180.0,
            "ideal_bedrooms": 4.0,
            "ideal_bathrooms": 2.0,
            "max_motorway_mins": 12.0,
            "max_cbd_commute_mins": 35.0,
            "max_annual_rates": 6_500.0,
            "max_body_corporate": 4_000.0,
            "weights": deepcopy(DEFAULT_WEIGHTS),
        }
    prefs_data = st.session_state[PREFS_KEY]
    prefs_data["weights"] = migrate_weights(prefs_data.get("weights", {}))


def get_properties() -> list[Property]:
    return [Property.from_dict(d) for d in st.session_state[SESSION_KEY]]


def get_preferences() -> ScoringPreferences:
    data = st.session_state[PREFS_KEY]
    return ScoringPreferences(
        max_budget=data["max_budget"],
        ideal_land_area=data["ideal_land_area"],
        min_land_area=data["min_land_area"],
        ideal_floor_area=data["ideal_floor_area"],
        ideal_bedrooms=data["ideal_bedrooms"],
        ideal_bathrooms=data["ideal_bathrooms"],
        max_motorway_mins=data["max_motorway_mins"],
        max_cbd_commute_mins=data["max_cbd_commute_mins"],
        max_annual_rates=data["max_annual_rates"],
        max_body_corporate=data["max_body_corporate"],
        weights=data["weights"],
    )


def save_property(index: int, prop: Property) -> None:
    st.session_state[SESSION_KEY][index] = prop.to_dict()


def add_property() -> None:
    n = len(st.session_state[SESSION_KEY]) + 1
    st.session_state[SESSION_KEY].append(Property(name=f"Property {n}").to_dict())


def delete_property(index: int) -> None:
    if len(st.session_state[SESSION_KEY]) > 1:
        st.session_state[SESSION_KEY].pop(index)


def render_sidebar_prefs() -> None:
    st.sidebar.header("Your buying criteria")
    prefs_data = st.session_state[PREFS_KEY]

    prefs_data["max_budget"] = st.sidebar.number_input(
        "Max budget (NZD)",
        min_value=500_000,
        max_value=10_000_000,
        value=int(prefs_data["max_budget"]),
        step=50_000,
        help="Properties under budget score higher on price.",
    )
    prefs_data["ideal_land_area"] = st.sidebar.number_input(
        "Ideal land area (m²)",
        min_value=200,
        max_value=2000,
        value=int(prefs_data["ideal_land_area"]),
        step=10,
    )
    prefs_data["min_land_area"] = st.sidebar.number_input(
        "Minimum acceptable land (m²)",
        min_value=100,
        max_value=1500,
        value=int(prefs_data["min_land_area"]),
        step=10,
    )
    prefs_data["ideal_floor_area"] = st.sidebar.number_input(
        "Ideal floor area (m²)",
        min_value=80,
        max_value=400,
        value=int(prefs_data["ideal_floor_area"]),
        step=5,
    )
    prefs_data["ideal_bedrooms"] = st.sidebar.slider("Ideal bedrooms", 2, 6, int(prefs_data["ideal_bedrooms"]))
    prefs_data["ideal_bathrooms"] = st.sidebar.slider(
        "Ideal bathrooms", 1, 4, int(prefs_data["ideal_bathrooms"])
    )
    prefs_data["max_motorway_mins"] = st.sidebar.slider(
        "Max acceptable drive to motorway (mins)",
        3,
        25,
        int(prefs_data["max_motorway_mins"]),
    )
    prefs_data["max_cbd_commute_mins"] = st.sidebar.slider(
        "Max CBD commute (mins)",
        15,
        60,
        int(prefs_data["max_cbd_commute_mins"]),
    )
    prefs_data["max_annual_rates"] = st.sidebar.number_input(
        "Max annual council rates (NZD)",
        min_value=2_000,
        max_value=15_000,
        value=int(prefs_data["max_annual_rates"]),
        step=100,
    )

    st.sidebar.divider()
    st.sidebar.subheader("Criterion importance")
    st.sidebar.caption(
        "Rate each factor **0–10** (0 = ignore). Ratios matter: price **10** and land **5** "
        "means price counts twice as much. Percentages below update automatically."
    )

    weights = prefs_data["weights"]
    for key, label in CRITERION_LABELS.items():
        weights[key] = st.sidebar.slider(
            label,
            min_value=0,
            max_value=IMPORTANCE_MAX,
            value=int(weights.get(key, DEFAULT_WEIGHTS[key])),
            key=f"weight_{key}",
            help=f"How much {label.lower()} should influence the overall score.",
        )

    effective = effective_weight_percentages(weights)
    if effective:
        top = sorted(effective.items(), key=lambda item: item[1], reverse=True)[:3]
        top_summary = ", ".join(
            f"{CRITERION_LABELS[k]} ({pct:.0f}%)" for k, pct in top
        )
        st.sidebar.info(f"**Top drivers:** {top_summary}")

    with st.sidebar.expander("All effective weights (sum to 100%)"):
        for key, pct in sorted(effective.items(), key=lambda item: item[1], reverse=True):
            bar = "█" * max(1, round(pct / 5))
            st.markdown(f"**{CRITERION_LABELS[key]}** — {pct:.0f}%  \n{bar}")

    preset_col1, preset_col2 = st.sidebar.columns(2)
    if preset_col1.button("Price focus", use_container_width=True):
        prefs_data["weights"] = {k: 0 for k in DEFAULT_WEIGHTS}
        prefs_data["weights"].update(
            {"price": 10, "cv_ratio": 7, "land_area": 3, "location": 4, "school": 3}
        )
        st.rerun()
    if preset_col2.button("Balanced", use_container_width=True):
        prefs_data["weights"] = deepcopy(DEFAULT_WEIGHTS)
        st.rerun()

    if st.sidebar.button("Reset importance to defaults", use_container_width=True):
        prefs_data["weights"] = deepcopy(DEFAULT_WEIGHTS)
        st.rerun()

    st.sidebar.divider()
    st.sidebar.subheader("Import / export")
    export_payload = {
        "properties": st.session_state[SESSION_KEY],
        "preferences": prefs_data,
    }
    st.sidebar.download_button(
        "Download comparison (JSON)",
        data=json.dumps(export_payload, indent=2),
        file_name="ryan_house_comparison.json",
        mime="application/json",
        use_container_width=True,
    )
    uploaded = st.sidebar.file_uploader("Load comparison (JSON)", type=["json"])
    if uploaded is not None:
        try:
            payload = json.load(uploaded)
            st.session_state[SESSION_KEY] = payload["properties"]
            loaded_prefs = payload["preferences"]
            if "weights" in loaded_prefs:
                loaded_prefs["weights"] = migrate_weights(loaded_prefs["weights"])
            st.session_state[PREFS_KEY] = loaded_prefs
            st.sidebar.success("Loaded successfully.")
            st.rerun()
        except (json.JSONDecodeError, KeyError) as exc:
            st.sidebar.error(f"Could not load file: {exc}")


def property_form(index: int, prop: Property) -> Property:
    col1, col2, col3 = st.columns(3)

    with col1:
        prop.name = st.text_input("Listing name", prop.name, key=f"name_{index}")
        prop.address = st.text_input("Address", prop.address, key=f"addr_{index}")
        prop.price = float(
            st.number_input(
                "Asking price (NZD)",
                min_value=300_000,
                max_value=10_000_000,
                value=int(prop.price),
                step=10_000,
                key=f"price_{index}",
            )
        )
        prop.cv = float(
            st.number_input(
                "Council valuation (CV, NZD)",
                min_value=300_000,
                max_value=10_000_000,
                value=int(prop.cv),
                step=10_000,
                key=f"cv_{index}",
            )
        )
        prop.land_type = st.selectbox(
            "Land type",
            list(LAND_TYPE_SCORES.keys()),
            index=list(LAND_TYPE_SCORES.keys()).index(prop.land_type)
            if prop.land_type in LAND_TYPE_SCORES
            else 0,
            key=f"landtype_{index}",
        )
        prop.school_zone = st.selectbox(
            "School zone",
            list(SCHOOL_ZONE_OPTIONS.keys()),
            index=list(SCHOOL_ZONE_OPTIONS.keys()).index(prop.school_zone)
            if prop.school_zone in SCHOOL_ZONE_OPTIONS
            else 0,
            key=f"school_{index}",
        )

    with col2:
        prop.location_score = st.slider(
            "Location within Westlake Zone (1–10)",
            1.0,
            10.0,
            float(prop.location_score),
            0.5,
            key=f"loc_{index}",
            help="Rate street, neighbourhood feel, proximity to lake/parks, noise, etc.",
        )
        prop.land_area_sqm = float(
            st.number_input(
                "Land area (m²)",
                min_value=100,
                max_value=3000,
                value=int(prop.land_area_sqm),
                step=10,
                key=f"land_{index}",
            )
        )
        prop.floor_area_sqm = float(
            st.number_input(
                "Floor area (m²)",
                min_value=50,
                max_value=500,
                value=int(prop.floor_area_sqm),
                step=5,
                key=f"floor_{index}",
            )
        )
        prop.bedrooms = st.number_input(
            "Bedrooms", min_value=1, max_value=8, value=int(prop.bedrooms), key=f"bed_{index}"
        )
        prop.bathrooms = st.number_input(
            "Bathrooms", min_value=1, max_value=6, value=int(prop.bathrooms), key=f"bath_{index}"
        )
        prop.condition_score = st.slider(
            "Age & condition (1–10)",
            1.0,
            10.0,
            float(prop.condition_score),
            0.5,
            key=f"cond_{index}",
        )

    with col3:
        prop.motorway_mins = st.slider(
            "Drive to nearest motorway on-ramp (mins)",
            2.0,
            25.0,
            float(prop.motorway_mins),
            0.5,
            key=f"mway_{index}",
            help="Typically SH1 or Northwestern Motorway access from Westlake.",
        )
        prop.cbd_commute_mins = st.slider(
            "Peak CBD commute (mins)",
            10.0,
            60.0,
            float(prop.cbd_commute_mins),
            1.0,
            key=f"cbd_{index}",
        )
        prop.annual_rates = float(
            st.number_input(
                "Annual council rates (NZD)",
                min_value=0,
                max_value=20_000,
                value=int(prop.annual_rates),
                step=100,
                key=f"rates_{index}",
            )
        )
        prop.body_corporate_annual = float(
            st.number_input(
                "Body corporate (annual, NZD)",
                min_value=0,
                max_value=20_000,
                value=int(prop.body_corporate_annual),
                step=100,
                key=f"bc_{index}",
            )
        )
        prop.flood_risk_score = st.slider(
            "Flood / hazard risk (10 = low risk)",
            1.0,
            10.0,
            float(prop.flood_risk_score),
            0.5,
            key=f"flood_{index}",
        )
        prop.sun_aspect_score = st.slider(
            "Sun aspect & outdoor living (1–10)",
            1.0,
            10.0,
            float(prop.sun_aspect_score),
            0.5,
            key=f"sun_{index}",
        )
        prop.public_transport_score = st.slider(
            "Public transport (1–10)",
            1.0,
            10.0,
            float(prop.public_transport_score),
            0.5,
            key=f"pt_{index}",
        )
        prop.amenities_score = st.slider(
            "Shops & amenities (1–10)",
            1.0,
            10.0,
            float(prop.amenities_score),
            0.5,
            key=f"amen_{index}",
        )

    prop.notes = st.text_area("Notes", prop.notes, key=f"notes_{index}", height=68)
    return prop


def score_colour(score: float) -> str:
    if score >= 8:
        return "#1a7f4b"
    if score >= 6:
        return "#b8860b"
    return "#c0392b"


def render_rankings(ranked: list[dict]) -> None:
    st.subheader("Overall rankings")

    if not ranked:
        st.info("Add at least one property to compare.")
        return

    winner = ranked[0]
    st.success(
        f"**Top pick: {winner['property'].name}** — "
        f"overall score **{winner['overall']}/10** "
        f"({winner['property'].address or 'no address'})"
    )

    summary_rows = []
    for i, row in enumerate(ranked, start=1):
        p = row["property"]
        summary_rows.append(
            {
                "Rank": i,
                "Property": p.name,
                "Address": p.address,
                "Price": f"${p.price:,.0f}",
                "CV": f"${p.cv:,.0f}",
                "Land (m²)": p.land_area_sqm,
                "Overall score": row["overall"],
            }
        )
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)


def render_charts(ranked: list[dict], prefs: ScoringPreferences) -> None:
    if len(ranked) < 1:
        return

    st.subheader("Visual comparison")
    chart_col1, chart_col2 = st.columns(2)

    active_keys = [k for k, w in prefs.weights.items() if w > 0 and k in CRITERION_LABELS]

    with chart_col1:
        fig_bar = go.Figure()
        names = [r["property"].name for r in ranked]
        scores = [r["overall"] for r in ranked]
        colours = [score_colour(s) for s in scores]
        fig_bar.add_trace(
            go.Bar(
                x=names,
                y=scores,
                marker_color=colours,
                text=[f"{s}" for s in scores],
                textposition="outside",
            )
        )
        fig_bar.update_layout(
            title="Overall scores",
            yaxis_title="Score (0–10)",
            yaxis_range=[0, 10.5],
            height=400,
            margin=dict(t=50, b=40),
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with chart_col2:
        if len(ranked) >= 2 and active_keys:
            fig_radar = go.Figure()
            theta = [CRITERION_LABELS[k] for k in active_keys]
            for row in ranked[:4]:
                values = [row["scores"][k] for k in active_keys]
                values_closed = values + [values[0]]
                theta_closed = theta + [theta[0]]
                fig_radar.add_trace(
                    go.Scatterpolar(
                        r=values_closed,
                        theta=theta_closed,
                        fill="toself",
                        name=row["property"].name,
                        opacity=0.65,
                    )
                )
            fig_radar.update_layout(
                polar=dict(radialaxis=dict(visible=True, range=[0, 10])),
                title="Criterion breakdown (top 4)",
                height=400,
                margin=dict(t=50, b=40),
                showlegend=True,
            )
            st.plotly_chart(fig_radar, use_container_width=True)
        else:
            st.caption("Add a second property to see a radar chart comparison.")

    st.subheader("Detailed score breakdown")
    breakdown: dict[str, list] = {"Criterion": [CRITERION_LABELS[k] for k in active_keys]}
    for row in ranked:
        name = row["property"].name
        breakdown[name] = [round(row["scores"][k], 1) for k in active_keys]
    st.dataframe(pd.DataFrame(breakdown), use_container_width=True, hide_index=True)


def main() -> None:
    init_session()
    render_sidebar_prefs()

    st.title("Ryan House Comparison App")
    st.markdown(
        "Compare properties in **Westlake Zone, Auckland** across price, location, land, "
        "schools, motorway access, and more. All scores are **0–10**. Set criterion **importance** "
        "in the sidebar — e.g. price **10** and land **5** makes price twice as influential."
    )

    with st.expander("Suggested factors & Westlake tips", expanded=False):
        st.markdown(
            """
            **Built-in scoring criteria**

            | Factor | Why it matters |
            |--------|----------------|
            | Price & CV ratio | Value for money vs council valuation |
            | Location within Westlake | Street quality, lake access, noise, outlook |
            | Land area & type | Section size; freehold vs cross-lease etc. |
            | School zone | Westlake Boys/Girls in-zone is a major draw |
            | Motorway access | SH1 / Northwestern connectivity for commutes |
            | Floor area & bedrooms | Living space for your household |
            | Condition | Renovation cost vs move-in ready |
            | Rates & body corporate | Ongoing ownership costs |
            | Flood / hazard risk | Check Auckland Council GIS & LIM |
            | Sun aspect | North-facing living areas, outdoor entertaining |
            | CBD commute & public transport | Daily travel practicality |
            | Amenities | Shops, parks, Milford/Takapuna access |

            **Other things to check before you buy**

            - **LIM report** — earthworks, consents, stormwater
            - **Building inspection** — weathertightness, cladding era (pre-2000)
            - **Title & easements** — shared driveways common in the area
            - **Overlay zones** — heritage, volcanic view shafts
            - **Insurance** — coastal/flood premiums rising on the Shore
            - **Future development** — neighbouring rebuild potential (light/window impact)
            - **Zoning** — mixed housing suburban vs single house
            """
        )

    prefs = get_preferences()
    properties = get_properties()
    ranked = rank_properties(properties, prefs)

    render_rankings(ranked)
    render_charts(ranked, prefs)

    st.divider()
    st.subheader("Properties")

    tabs = st.tabs([p.name for p in properties] + ["+ Add property"])

    for index, tab in enumerate(tabs[:-1]):
        with tab:
            prop = Property.from_dict(st.session_state[SESSION_KEY][index])
            updated = property_form(index, prop)
            save_property(index, updated)

            overall, scores = compute_overall_score(updated, prefs)

            metric_cols = st.columns(4)
            metric_cols[0].metric("Overall score", f"{overall}/10")
            metric_cols[1].metric("Price score", f"{scores['price']:.1f}")
            metric_cols[2].metric("Location score", f"{scores['location']:.1f}")
            metric_cols[3].metric("School score", f"{scores['school']:.1f}")

            if st.button("Delete this property", key=f"del_{index}", type="secondary"):
                delete_property(index)
                st.rerun()

    with tabs[-1]:
        st.markdown("Add another listing to compare side by side.")
        if st.button("Add property", type="primary"):
            add_property()
            st.rerun()


if __name__ == "__main__":
    main()
