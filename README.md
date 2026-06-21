# Ryan House Comparison App

A Streamlit app to score and compare houses in **Westlake Zone, Auckland** — helping you decide which property is the best buy for your priorities.

## Quick start

```bash
cd ryan-house-comparison-app
pip install -r requirements.txt
streamlit run app.py
```

## Features

- **Weighted scoring** across 17 criteria (price, location, land, schools, motorway access, and more)
- **Side-by-side comparison** with rankings, bar charts, and radar charts
- **Customisable weights** in the sidebar to match what matters most to you
- **Import / export** your comparisons as JSON
- **Sample listings** pre-loaded for Westlake / Forrest Hill area

## Scoring criteria

| Criterion | Description |
|-----------|-------------|
| Price | Value relative to your max budget |
| Location | Your 1–10 rating within Westlake Zone |
| Land area | Section size vs your ideal |
| Land type | Freehold, unit title, cross-lease, leasehold |
| School zone | Westlake Boys/Girls in-zone and alternatives |
| Motorway access | Drive time to nearest on-ramp |
| Floor area | Internal living space |
| Bedrooms & bathrooms | Match to household needs |
| Condition | Age and renovation state |
| Council rates | Ongoing cost |
| Body corporate | For units / cross-lease |
| Flood / hazard risk | Self-assessed from LIM / council GIS |
| Sun aspect | North-facing living, outdoor space |
| CBD commute | Peak travel time |
| Public transport | Buses / ferries nearby |
| Amenities | Shops, parks, Milford/Takapuna |
| CV vs price | Asking price relative to council valuation |

Adjust weights in the sidebar — defaults emphasise price, location, schools, and land. All scores use a **0–10** scale.

## Tips for Westlake buyers

- Request a **LIM** and **building inspection** before any offer
- Confirm **school zone** on the Ministry of Education site
- Check **flood overlays** on Auckland Council maps
- Compare **CV to asking price** — under CV can indicate negotiation room
