# Run with: streamlit run app.py
"""
CS 230 Final Project: Cambridge Airbnb Budget Explorer

Name:      <your name>
Section:   <your section>
Dataset:   Inside Airbnb, Cambridge MA listings (listings.csv)
App URL:   <your Streamlit Cloud URL>
LLM(s):    Claude (Anthropic)
References: Streamlit docs, PyDeck docs (pydeck comes with Streamlit), Pandas docs

Description:
    Helps a visitor on a budget find a Cambridge Airbnb. The user sets a
    nightly budget and how many nights they will stay, then sees which
    listings fit on a map, which neighbourhoods are cheapest, and how
    prices compare across room types.
"""

import os

import pandas as pd
import pydeck as pdk
import streamlit as st

# DEPLOY IDENTIFY & EXPLAIN
# This helps us to find the dataset in the same forlder as the Python file
# This also allowed the application to run on different computers from the cloud
# Basically if app.py is inside a project folder it looks for listings.csv inside that same folder
DATA_FILE = os.path.join(os.path.dirname(__file__), "listings.csv")

# Choices for the sort dropdown: label -> (column, smallest first?)
SORT_OPTIONS = {
    "Lowest nightly price": ("price", True),
    "Lowest total trip cost": ("trip_cost", True),
    "Most reviews": ("number_of_reviews", False),
}

# Original AI code:
# @st.cache_data
# def load_data(path=DATA_FILE):
#     df = pd.read_csv(path)
#     total = len(df)
#     df["price"] = df["price"].astype(str)
#     df["price"] = df["price"].str.strip()
#     df["price"] = df["price"].str.replace("$", "", regex=False)
#     df["price"] = df["price"].str.replace(",", "", regex=False)
#     df["price"] = pd.to_numeric(df["price"], errors="coerce")
#     df["minimum_nights"] = pd.to_numeric(df["minimum_nights"], errors="coerce")
#     df = df.dropna(subset=["price", "minimum_nights", "latitude", "longitude"])
#     df = df[df["price"] > 0]
#     dropped = total - len(df)
#     return df, dropped


# Here I did [AI_REWRITE] for REVISE / REWRITE
# I removed the unncesserary price cleaning becuase the prices were already numbers
# I also combined the dropped listings calculation and the rutrn statement to make them one, to make it easier to understand
@st.cache_data
def load_data(path=DATA_FILE):
    df = pd.read_csv(path)
    total = len(df)
    df["name"] = df["name"].str.strip()
    df["name"] = df["name"].str.replace(r"\s+", " ", regex=True)
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["minimum_nights"] = pd.to_numeric(df["minimum_nights"], errors="coerce")

    # Drop listings we can't use: no price, no minimum stay, or no location
    df = df.dropna(subset=["price", "minimum_nights", "latitude", "longitude"])
    df = df[df["price"] > 0]

    return df, total - len(df)


# [REUSE_FUNC] IDENTIFY & EXPLAIN
# This basically filters listings based on the user's preferences, the same results are used for the map and table and charts, so a 200 budget removes listings that cost 250
def filter_listings(
    df, max_price, nights, room_types, neighbourhoods, only_available=True
):
    result = df[df["price"] <= max_price]
    result = result[result["minimum_nights"] <= nights]
    result = result[result["room_type"].isin(room_types)]
    result = result[result["neighbourhood"].isin(neighbourhoods)]
    if only_available:
        result = result[result["availability_365"] > 0]

    result = result.copy()
    result["trip_cost"] = result["price"] * nights
    return result


def make_map(df):
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position=["longitude", "latitude"],
        get_fill_color=[230, 57, 70],
        get_radius=50,
        pickable=True,
    )
    view = pdk.ViewState(
        latitude=df["latitude"].mean(),
        longitude=df["longitude"].mean(),
        zoom=12,
    )
    tooltip = {
        "text": "{name}\n{room_type} in {neighbourhood}\n${price} per night\nMinimum {minimum_nights} nights"
    }
    return pdk.Deck(
        layers=[layer], initial_view_state=view, tooltip=tooltip, map_style="light"
    )


# ---------------- page ----------------
st.set_page_config(page_title="Cambridge Airbnb Budget Explorer", layout="wide")
st.title("Cambridge Airbnb Budget Explorer")
st.write(
    "Planning a stay in Cambridge, MA on a budget? Set your nightly budget and "
    "how many nights you are staying to see which Airbnb listings fit and where they are."
)

try:
    listings, dropped = load_data()
except FileNotFoundError:
    st.error("Could not find listings.csv. Put it in the same folder as app.py.")
    st.stop()

# ---------------- sidebar ----------------
sort_choice = st.sidebar.selectbox("Sort results by", list(SORT_OPTIONS))

st.sidebar.header("Your trip")
max_price = st.sidebar.slider("Max price per night (USD)", 25, 1000, 200, step=25)
nights = st.sidebar.number_input(
    "Number of nights", min_value=1, max_value=365, value=3
)

all_rooms = sorted([room for room in listings["room_type"].unique() if pd.notna(room)])
room_types = st.sidebar.multiselect("Room type", all_rooms, default=all_rooms)

all_hoods = sorted(listings["neighbourhood"].unique())
neighbourhoods = st.sidebar.multiselect("Neighbourhoods", all_hoods, default=all_hoods)

only_available = st.sidebar.checkbox(
    "Hide listings with no open dates this year", value=True
)

if len(room_types) == 0 or len(neighbourhoods) == 0:
    st.warning("Pick at least one room type and one neighbourhood in the sidebar.")
    st.stop()

matches = filter_listings(
    listings, max_price, nights, room_types, neighbourhoods, only_available
)

st.caption(
    f"{dropped} listings were left out because they had no price or no minimum-night value."
)

if len(matches) == 0:
    st.warning(
        "No listings match. Try a higher budget or more nights "
        "(many Cambridge listings require 30+ nights)."
    )
    st.stop()

tab_map, tab_more = st.tabs(["Map and listings", "Neighbourhoods and prices"])

# ---------------- main tab: which listings fit my trip? ----------------
with tab_map:
    st.subheader(
        f"{len(matches)} listings under ${max_price} a night allow a {nights}-night stay"
    )
    st.pydeck_chart(make_map(matches))

    sort_column = SORT_OPTIONS[sort_choice][0]
    smallest_first = SORT_OPTIONS[sort_choice][1]
    table = matches.sort_values(sort_column, ascending=smallest_first)
    table = table[
        ["name", "neighbourhood", "room_type", "price", "minimum_nights", "trip_cost"]
    ]

    # Give the columns readable names for the user
    table = table.rename(
        columns={
            "name": "Listing",
            "neighbourhood": "Neighbourhood",
            "room_type": "Room type",
            "price": "Price per night",
            "minimum_nights": "Minimum nights",
            "trip_cost": "Total trip cost",
        }
    )

    # Show money columns with a $ sign and no decimals
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "Price per night": st.column_config.NumberColumn(format="$%d"),
            "Minimum nights": st.column_config.NumberColumn(format="%d"),
            "Total trip cost": st.column_config.NumberColumn(format="$%d"),
        },
    )

    st.info(
        "Trip cost is price x nights only. Airbnb also adds cleaning and service fees."
    )

# ---------------- side tab: where to look and what the budget buys ----------------
with tab_more:
    st.subheader("Which neighbourhoods are cheapest for your trip?")
    by_hood = matches.groupby("neighbourhood")["price"].agg(["count", "median"])
    by_hood = by_hood.sort_values("median").reset_index()
    by_hood.columns = ["Neighbourhood", "Listings", "Median price"]

    st.bar_chart(
        by_hood,
        x="Neighbourhood",
        y="Median price",
        x_label="Neighbourhood",
        y_label="Median price per night (USD)",
        color="#e63946",
        horizontal=True,
        sort="Median price",
    )
    st.dataframe(
        by_hood,
        hide_index=True,
        column_config={"Median price": st.column_config.NumberColumn(format="$%d")},
    )
    st.caption(
        "Neighbourhoods with only one or two listings can have misleading medians."
    )

    st.divider()
    st.subheader("What does your budget buy by room type?")
    by_room = matches.groupby("room_type")["price"].mean().round(0).reset_index()
    by_room.columns = ["Room type", "Average price"]

    st.bar_chart(
        by_room,
        x="Room type",
        y="Average price",
        x_label="Room type",
        y_label="Average price per night (USD)",
        color="#1d78c8",
    )
    st.caption("A few very expensive listings can pull an average up.")
