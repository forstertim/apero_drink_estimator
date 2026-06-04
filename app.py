import streamlit as st
import numpy as np
import pandas as pd
import json
import math
import plotly.graph_objects as go
from scipy.stats import beta

# --- Configuration & Defaults ---
st.set_page_config(page_title="Drinks Calculator", layout="wide")

DEFAULT_PARAMS = {
    "num_people": 30,
    "duration_hrs": 3.0,
    "peak_arrival_hrs": 0.5,
    "arrival_concentration": 15,
    "pct_no_alcohol": 30,
    "pct_mixed": 10,
    "pct_beer": 50,  # 50% beer, 50% wine
    "pct_white_wine": 85,  # 85% white, 15% red
    # Weights for non-alcoholic drink allocation (only used if multiple non-alcoholic groups are active)
    "weight_af_beer": 40,
    "weight_coke": 35,
    "weight_orange_juice": 25,
    # Consumption physics
    "drinks_first_hour": 1.5,
    "decay_rate": 0.7,
    "buffer_pct": 15,
    # Drink type activation switches
    "beer_active": True,
    "white_wine_active": True,
    "red_wine_active": True,
    "af_beer_active": True,
    "coke_active": True,
    "orange_juice_active": True,
}

# --- Session State Initialization ---
for key, val in DEFAULT_PARAMS.items():
    if key not in st.session_state:
        st.session_state[key] = val


# --- Callbacks ---
def apply_scenario():
    scenario = st.session_state.scenario_selector
    if scenario == "Standard":
        for k, v in DEFAULT_PARAMS.items():
            st.session_state[k] = v
    elif scenario == "Beer Loving Crowd":
        st.session_state.pct_beer = 80
        st.session_state.pct_no_alcohol = 20
        st.session_state.pct_mixed = 10
    elif scenario == "Wine Lovers":
        st.session_state.pct_beer = 15
        st.session_state.pct_white_wine = 70
        st.session_state.pct_no_alcohol = 20
    elif scenario == "Heavy Drinkers":
        st.session_state.drinks_first_hour = 2.5
        st.session_state.decay_rate = 0.85
        st.session_state.buffer_pct = 25


def handle_json_upload():
    uploaded_file = st.session_state.json_upload
    if uploaded_file is not None:
        try:
            data = json.load(uploaded_file)
            for key in DEFAULT_PARAMS.keys():
                if key in data:
                    st.session_state[key] = data[key]
            st.toast("Settings loaded successfully!", icon="✅")
        except Exception as e:
            st.error(f"Error loading JSON: {e}")


def normalize_two_way(total, left_active, right_active, left_weight, right_weight):
    """Split total between two groups, ignoring inactive groups.

    If only one side is active, that side receives 100%.
    If both are active, use the provided weights.
    If both active weights are zero, split evenly.
    """
    if not left_active and not right_active:
        return 0.0, 0.0

    if left_active and not right_active:
        return total, 0.0

    if right_active and not left_active:
        return 0.0, total

    left_weight = max(0, left_weight)
    right_weight = max(0, right_weight)
    weight_sum = left_weight + right_weight

    if weight_sum == 0:
        return total / 2, total / 2

    return (
        total * left_weight / weight_sum,
        total * right_weight / weight_sum,
    )


def allocate_by_active_weights(total, drink_config):
    """Allocate total across active drink types using preference weights.

    drink_config example:
    {
        "af_beer": {"active": True, "weight": 40},
        "coke": {"active": True, "weight": 35},
        "orange_juice": {"active": False, "weight": 25},
    }

    Inactive drinks receive zero.
    Active drinks are normalized to receive 100% of the total.
    If all active weights are zero, demand is split evenly across active drinks.
    """
    active_weights = {
        name: max(0, cfg["weight"])
        for name, cfg in drink_config.items()
        if cfg["active"]
    }

    if not active_weights:
        return {name: 0.0 for name in drink_config}

    total_weight = sum(active_weights.values())

    if total_weight == 0:
        active_names = list(active_weights.keys())
        even_share = total / len(active_names)
        return {
            name: even_share if name in active_names else 0.0 for name in drink_config
        }

    return {
        name: total * active_weights.get(name, 0) / total_weight
        for name in drink_config
    }


def allocate_total_demand_to_active_drink_types(total_drinks):
    """Allocate total event demand across active drinker groups.

    Logic:
    - First split total demand between alcoholic and non-alcoholic categories.
    - If one category has no active drink types, the other active category receives all demand.
    - Within alcohol, beer-vs-wine only matters if both beer and wine are active.
    - Within wine, white-vs-red only matters if both white and red wine are active.
    - Within non-alcoholic drinks, demand is split evenly across active soft-drink groups.
    """

    # --- Active category flags ---
    wine_active = st.session_state.white_wine_active or st.session_state.red_wine_active

    alcohol_active = st.session_state.beer_active or wine_active

    non_alcohol_active = (
        st.session_state.af_beer_active
        or st.session_state.coke_active
        or st.session_state.orange_juice_active
    )

    # --- Base alcohol vs non-alcohol preference weights ---
    pct_alc = max(
        0,
        100 - st.session_state.pct_no_alcohol - st.session_state.pct_mixed,
    )

    pct_mixed = st.session_state.pct_mixed

    alcohol_weight = pct_alc + (pct_mixed / 2)
    non_alcohol_weight = st.session_state.pct_no_alcohol + (pct_mixed / 2)

    # First split total demand between alcohol and non-alcohol.
    # If non-alcohol is inactive, all demand goes to alcohol.
    # If alcohol is inactive, all demand goes to non-alcohol.
    total_alc_drinks, total_nalc_drinks = normalize_two_way(
        total=total_drinks,
        left_active=alcohol_active,
        right_active=non_alcohol_active,
        left_weight=alcohol_weight,
        right_weight=non_alcohol_weight,
    )

    # --- Alcoholic allocation ---
    # Beer-vs-wine slider only matters if beer and wine are both active.
    beer_drinks, wine_drinks = normalize_two_way(
        total=total_alc_drinks,
        left_active=st.session_state.beer_active,
        right_active=wine_active,
        left_weight=st.session_state.pct_beer,
        right_weight=100 - st.session_state.pct_beer,
    )

    # White-vs-red slider only matters if white and red are both active.
    white_wine_drinks, red_wine_drinks = normalize_two_way(
        total=wine_drinks,
        left_active=st.session_state.white_wine_active,
        right_active=st.session_state.red_wine_active,
        left_weight=st.session_state.pct_white_wine,
        right_weight=100 - st.session_state.pct_white_wine,
    )

    # --- Non-alcoholic allocation ---
    non_alc_allocations = allocate_by_active_weights(
        total_nalc_drinks,
        {
            "af_beer": {
                "active": st.session_state.af_beer_active,
                "weight": st.session_state.weight_af_beer,
            },
            "coke": {
                "active": st.session_state.coke_active,
                "weight": st.session_state.weight_coke,
            },
            "orange_juice": {
                "active": st.session_state.orange_juice_active,
                "weight": st.session_state.weight_orange_juice,
            },
        },
    )

    return {
        "white_wine": white_wine_drinks,
        "red_wine": red_wine_drinks,
        "beer": beer_drinks,
        "af_beer": non_alc_allocations["af_beer"],
        "coke": non_alc_allocations["coke"],
        "orange_juice": non_alc_allocations["orange_juice"],
    }


def create_arrival_figure(arrivals):
    """Create a compact Plotly histogram showing when guests arrive."""
    if len(arrivals) == 0:
        return go.Figure()

    bin_size = 0.25
    xbins = dict(start=0, end=st.session_state.duration_hrs, size=bin_size)

    fig = go.Figure()
    fig.add_trace(
        go.Histogram(
            x=arrivals,
            xbins=xbins,
            marker_line_width=1,
            name="Arrivals",
            # hoverinfo="skip",
        )
    )
    fig.update_layout(
        title="Arrival-time distribution",
        xaxis_title="Hours after event start",
        yaxis_title="Number of guests",
        height=260,
        margin=dict(l=20, r=20, t=50, b=20),
        showlegend=False,
        bargap=0.05,
        xaxis=dict(range=[0, st.session_state.duration_hrs]),
        yaxis=dict(
            showticklabels=False,
        ),
    )
    return fig


def create_decay_figure():
    """Create a compact Plotly line chart showing the hourly consumption decay."""
    duration = st.session_state.duration_hrs
    time_points = np.linspace(0, duration, 100)
    hourly_rate = st.session_state.drinks_first_hour * (
        st.session_state.decay_rate**time_points
    )

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=time_points,
            y=hourly_rate,
            mode="lines",
            name="Consumption rate",
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        title="Drink consumption decay",
        xaxis_title="Hours after arrival",
        yaxis_title="Drinks per hour",
        height=260,
        margin=dict(l=20, r=20, t=50, b=20),
        showlegend=False,
    )
    return fig


# --- UI & Inputs ---
st.title("🥂 Drinks Calculator")
st.markdown(
    "Estimate drink requirements based on arrival times, consumption decay, and attendee preferences."
)

with st.expander("ℹ️ How to use this calculator", expanded=False):
    st.markdown("""
        1. **Enter the event details**: number of guests, event duration, expected peak arrival time, and buffer.
        2. **Set attendee preferences**: estimate the initial preference split. These sliders are used as weights.
        3. **Activate or deactivate drinker groups**: untick a drink type if that group should not exist for the event. The calculator then redistributes all guest demand across the remaining active groups.
        4. **Tune consumption physics**: adjust how many drinks people typically consume in the first hour and how quickly consumption slows down.
        5. **Read the shopping list**: the table shows the estimated drinks needed and the number of units to buy including your buffer.

        **Example:** If only beer is active, all guest demand is allocated to beer. If only beer and white wine are active, all guest demand is split between beer and white wine based on the preference sliders; soft drinks receive no demand unless their checkboxes are active.
        """)


with st.sidebar:
    st.header("💾 Save & Load Settings")

    # Export JSON
    export_data = {k: st.session_state[k] for k in DEFAULT_PARAMS.keys()}
    json_bytes = json.dumps(export_data, indent=4).encode("utf-8")
    st.download_button(
        label="Download Settings (JSON)",
        data=json_bytes,
        file_name="apero_settings.json",
        mime="application/json",
    )

    # Import JSON
    st.file_uploader(
        "Upload Settings (JSON)",
        type=["json"],
        key="json_upload",
        on_change=handle_json_upload,
    )

    st.divider()

    st.header("🎭 Predefined Scenarios")
    st.selectbox(
        "Choose a crowd type to auto-fill assumptions:",
        ["Custom", "Standard", "Beer Loving Crowd", "Wine Lovers", "Heavy Drinkers"],
        key="scenario_selector",
        on_change=apply_scenario,
    )

st.markdown("**Active drinker groups**")
active_col1, active_col2, active_col3 = st.columns(3)
with active_col1:
    st.checkbox("Beer drinkers active", key="beer_active")
    st.checkbox("Alcohol-free beer drinkers active", key="af_beer_active")
with active_col2:
    st.checkbox("White wine drinkers active", key="white_wine_active")
    st.checkbox("Red wine drinkers active", key="red_wine_active")
with active_col3:
    st.checkbox("Coke drinkers active", key="coke_active")
    st.checkbox("Orange juice drinkers active", key="orange_juice_active")

at_least_one_alcohol_active = (
    st.session_state.beer_active
    or st.session_state.white_wine_active
    or st.session_state.red_wine_active
)
at_least_one_non_alcohol_active = (
    st.session_state.af_beer_active
    or st.session_state.coke_active
    or st.session_state.orange_juice_active
)

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("Event Details")
    st.number_input("Total People", min_value=1, max_value=500, key="num_people")
    st.number_input(
        "Duration (Hours)", min_value=1.0, max_value=12.0, step=0.5, key="duration_hrs"
    )
    st.slider(
        "Peak Arrival Time (Hours)",
        min_value=0.0,
        max_value=st.session_state.duration_hrs,
        step=0.25,
        key="peak_arrival_hrs",
    )
    st.slider(
        "Arrival Concentration",
        value=8,
        min_value=2,
        max_value=25,
        step=1,
        key="arrival_concentration",
        help="Higher value = more guests arrive around the peak time.",
    )
    st.slider(
        "Buffer Percentage (%)", min_value=0, max_value=100, step=5, key="buffer_pct"
    )

with col2:
    st.subheader("Attendee Preferences")
    st.slider("% Strictly Non-Alcoholic", 0, 99, key="pct_no_alcohol")
    st.slider(
        "% Mixed Drinkers",
        0,
        100 - st.session_state.pct_no_alcohol,
        key="pct_mixed",
        disabled=not (at_least_one_alcohol_active and at_least_one_non_alcohol_active),
        help="Mixed drinkers are guests who may drink both alcoholic and non-alcoholic beverages. "
        "Their expected demand is split 50/50 between alcoholic and non-alcoholic drink groups. "
        "This slider only affects the result if at least one alcoholic and one non-alcoholic drinker "
        "group are active.",
    )
    st.slider(
        "Alcohol: % Beer vs Wine (0=All Wine, 100=All Beer)",
        0,
        100,
        key="pct_beer",
        disabled=not (
            st.session_state.beer_active
            and (st.session_state.white_wine_active or st.session_state.red_wine_active)
        ),
    )
    st.slider(
        "Wine: % White vs Red (0=All Red, 100=All White)",
        0,
        100,
        key="pct_white_wine",
        disabled=not (
            st.session_state.white_wine_active and st.session_state.red_wine_active
        ),
    )

    st.markdown("**Non-alcoholic beverage split**")
    st.slider(
        "Alcohol-free beer preference weight",
        0,
        100,
        key="weight_af_beer",
        disabled=not st.session_state.af_beer_active,
        help="Relative preference weight for alcohol-free beer. The active non-alcoholic beverage weights are normalized automatically.",
    )

    st.slider(
        "Coke preference weight",
        0,
        100,
        key="weight_coke",
        disabled=not st.session_state.coke_active,
        help="Relative preference weight for Coke. The active non-alcoholic beverage weights are normalized automatically.",
    )

    st.slider(
        "Orange juice preference weight",
        0,
        100,
        key="weight_orange_juice",
        disabled=not st.session_state.orange_juice_active,
        help="Relative preference weight for orange juice. The active non-alcoholic beverage weights are normalized automatically.",
    )

with col3:
    st.subheader("Consumption Physics")
    st.number_input(
        "Drinks in 1st Hour",
        min_value=0.5,
        max_value=5.0,
        step=0.5,
        key="drinks_first_hour",
    )
    st.slider(
        "Decay Rate per Hour",
        min_value=0.1,
        max_value=1.0,
        step=0.05,
        key="decay_rate",
        help="1.0 = Constant drinking rate. 0.5 = Drink rate halves every hour.",
    )


# --- Simulation & Math Engine ---
# 1. Generate deterministic arrival times from a fixed beta distribution
#
# The output "arrivals" still has exactly st.session_state.num_people entries,
# but no random sampling is used.
#
# peak_arrival_hrs controls where the distribution has its highest density.
# arrival_concentration controls how tightly people arrive around the peak:
# - larger value = tighter arrival window
# - smaller value = more spread out arrivals

# arrival_concentration = 8 --> replaced by slider in UI

duration = st.session_state.duration_hrs
num_people = st.session_state.num_people

# Convert peak arrival time from hours to a 0-1 position within the event.
peak_frac = st.session_state.peak_arrival_hrs / duration
peak_frac = np.clip(peak_frac, 0.0, 1.0)

# Convert desired peak position into beta-distribution shape parameters.
# For alpha > 1 and beta > 1, the beta mode is:
# mode = (alpha - 1) / (alpha + beta - 2)
#
# Boundary cases are handled explicitly:
# - peak at 0  -> distribution highest at event start
# - peak at 1  -> distribution highest at event end
if peak_frac <= 0:
    alpha = 1
    beta_param = st.session_state.arrival_concentration
elif peak_frac >= 1:
    alpha = st.session_state.arrival_concentration
    beta_param = 1
else:
    alpha = 1 + peak_frac * (st.session_state.arrival_concentration - 2)
    beta_param = 1 + (1 - peak_frac) * (st.session_state.arrival_concentration - 2)

# Deterministic quantiles instead of random samples.
# This creates exactly one arrival time per person.
quantiles = (np.arange(num_people) + 0.5) / num_people

# Convert beta quantiles from [0, 1] to event hours [0, duration].
arrivals = beta.ppf(quantiles, alpha, beta_param) * duration

# Numerical safety only; beta.ppf should already be within the event range.
arrivals = np.clip(arrivals, 0, duration)

# 2. Calculate Total Drinks per Person
total_drinks_consumed = 0
for arrival in arrivals:
    time_spent = st.session_state.duration_hrs - arrival
    person_drinks = 0

    # Simulate drinks hour by hour using geometric decay
    for h in range(int(math.ceil(time_spent))):
        # If they only spend a fraction of the last hour, prorate it
        fraction = min(1.0, time_spent - h)
        person_drinks += (
            st.session_state.drinks_first_hour
            * (st.session_state.decay_rate**h)
            * fraction
        )

    total_drinks_consumed += person_drinks

# 3. Allocate Drinks
# New logic: the active drinker groups define where total guest demand goes.
# Inactive groups are removed and all remaining active groups are normalized to receive 100% of total demand.
drink_allocations = allocate_total_demand_to_active_drink_types(total_drinks_consumed)

white_wine_drinks = drink_allocations["white_wine"]
red_wine_drinks = drink_allocations["red_wine"]
beer_drinks = drink_allocations["beer"]
af_beer_drinks = drink_allocations["af_beer"]
coke_drinks = drink_allocations["coke"]
oj_drinks = drink_allocations["orange_juice"]

# 4. Convert to Packaged Goods with Buffer
buffer = 1 + (st.session_state.buffer_pct / 100)


def to_units(drinks, servings_per_unit):
    return math.ceil((drinks / servings_per_unit) * buffer)


shopping_list = {
    "Item": [
        "White Wine (0.75L)",
        "Red Wine (0.75L)",
        "Lager Beer (0.33L)",
        "Alcohol-Free Beer (0.33L)",
        "Coke (1.5L)",
        "Orange Juice (1.0L)",
    ],
    "Active": [
        st.session_state.white_wine_active,
        st.session_state.red_wine_active,
        st.session_state.beer_active,
        st.session_state.af_beer_active,
        st.session_state.coke_active,
        st.session_state.orange_juice_active,
    ],
    "Servings per unit": [
        "6 glasses",
        "6 glasses",
        "1 bottle",
        "1 bottle",
        "6 glasses (~0.25L)",
        "4 glasses (~0.25L)",
    ],
    "Estimated Drinks Needed": [
        white_wine_drinks,
        red_wine_drinks,
        beer_drinks,
        af_beer_drinks,
        coke_drinks,
        oj_drinks,
    ],
    "Units to Buy (Inc. Buffer)": [
        to_units(white_wine_drinks, 6),
        to_units(red_wine_drinks, 6),
        to_units(beer_drinks, 1),
        to_units(af_beer_drinks, 1),
        to_units(coke_drinks, 6),
        to_units(oj_drinks, 4),
    ],
}

df_shopping = pd.DataFrame(shopping_list)
df_shopping["Estimated Drinks Needed"] = df_shopping["Estimated Drinks Needed"].round(1)

# --- Display Model Visuals ---
st.divider()
st.header("📈 Model Preview")
plot_col1, plot_col2 = st.columns(2)
with plot_col1:
    st.plotly_chart(create_arrival_figure(arrivals), width="stretch")
with plot_col2:
    st.plotly_chart(create_decay_figure(), width="stretch")

# --- Display Results ---
st.divider()
st.header("🛒 Your Shopping List")

col_metrics1, col_metrics2 = st.columns(2)
col_metrics1.metric(
    "Total Drinks Demanded (Unbuffered)", round(total_drinks_consumed, 1)
)
col_metrics2.metric("Total Attendees Arriving", st.session_state.num_people)

if not any(
    [
        st.session_state.beer_active,
        st.session_state.white_wine_active,
        st.session_state.red_wine_active,
        st.session_state.af_beer_active,
        st.session_state.coke_active,
        st.session_state.orange_juice_active,
    ]
):
    st.warning(
        "All drinker groups are inactive. Demand is therefore not assigned to any shopping-list item."
    )

if not (
    st.session_state.af_beer_active
    or st.session_state.coke_active
    or st.session_state.orange_juice_active
):
    st.info(
        "All soft-drink groups are inactive. Total guest demand is allocated only across the active alcoholic drinker groups."
    )

st.dataframe(df_shopping, width="stretch", hide_index=True)

st.info(
    "💡 **Tip:** Standard non-alcoholic servings are calculated at 0.25L (2.5 dl) per drink. "
    "Wine is calculated at 1.25 dl per glass. Don't forget to buy 4-6 liters of sparkling and still water!"
)
