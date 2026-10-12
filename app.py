import streamlit as st
import requests
import folium
from streamlit_folium import st_folium
import branca.colormap as cm
import math
import os
import json
import time

# 1. Page Configuration (Keep layout wide)
st.set_page_config(page_title="Rennes Métropole Master Transit Dashboard", layout="wide")

TILES = f"https://basemaps.cartocdn.com/rastertiles/light_all/{{z}}/{{x}}/{{y}}.png?key={st.secrets['CARTO_KEY']}"
TILES_ATTR = "© OpenStreetMap contributors, © CARTO"

# Aggressive CSS for full-screen map execution
st.markdown(
    """
    <style>
    iframe {
        height: 80vh !important;
        border-radius: 8px;
    }
    /* Phones: leave room to scroll the page around the map */
    @media (max-width: 640px) {
        iframe { height: 60vh !important; }
        h1 { font-size: 1.5rem !important; }
    }
    .main .block-container {
        padding-top: 1rem !important;
        padding-bottom: 0rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 100% !important;
    }
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {display: none !important;}
    </style>
    """,
    unsafe_allow_html=True
)

st.title("🚏 Rennes Transit Explorer")

# 2. Smart Self-Refreshing Bus Stops Cache (24-Hour TTL)
@st.cache_data
def fetch_star_bus_stops():
    LOCAL_FILE = "bus_stops.json"
    SECONDS_IN_24_HOURS = 86400
    url = "https://data.rennesmetropole.fr/api/explore/v2.1/catalog/datasets/topologie-des-points-darret-de-bus-du-reseau-star/exports/json"

    file_exists = os.path.exists(LOCAL_FILE)
    is_fresh = False

    if file_exists:
        file_age_seconds = time.time() - os.path.getmtime(LOCAL_FILE)
        if file_age_seconds < SECONDS_IN_24_HOURS:
            is_fresh = True

    if file_exists and is_fresh:
        with open(LOCAL_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        data = response.json()
        try:
            with open(LOCAL_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
        except Exception:
            pass
        return data
    except Exception as api_error:
        if file_exists:
            with open(LOCAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        st.error(f"Failed to fetch bus stops from Rennes Open Data: {api_error}")
        return []

raw_stops = fetch_star_bus_stops()
if not raw_stops:
    st.stop()

# Rennes Hyper-Center Hub Reference Coordinates
RENNES_CENTER_COORDS = (48.1102, -1.6778)

# 3. Base Transit Reference Matrix (Minutes to Rennes Center Hub)
BASE_TRANSIT_TO_CENTER = {
    "Rennes": 0,
    "Brécé": 38,
    "Saint-Jacques-de-la-Lande": 10,
    "Cesson-Sévigné": 13,
    "Chantepie": 15,
    "Saint-Grégoire": 15,
    "Vezin-le-Coquet": 20,
    "Vern-sur-Seiche": 20,
    "Betton": 22,
    "Chartres-de-Bretagne": 25,
    "Noyal-Châtillon-sur-Seiche": 25,
    "Pacé": 25,
    "Bruz": 28,
    "Thorigné-Fouillard": 28,
    "Acigné": 30,
    "Le Rheu": 32,
    "Mordelles": 35,
    "La Chapelle-des-Fougeretz": 35,
    "Chevaigné": 35
}

lowercase_lookup_map = {k.lower(): k for k in BASE_TRANSIT_TO_CENTER.keys()}

def get_distance_km(coord1, coord2):
    R = 6371.0
    lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
    lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    return R * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))

# 4. Process and Group Geographic Datasets
stops_by_commune = {}
town_centers = {}

for record in raw_stops:
    commune_raw = record.get("nomcommune")
    stop_name = record.get("nom")
    geo_point = record.get("coordonnees")

    if not commune_raw or not stop_name or not geo_point:
        continue

    commune_cleaned = commune_raw.strip().lower()

    if commune_cleaned in lowercase_lookup_map:
        official_name = lowercase_lookup_map[commune_cleaned]

        if isinstance(geo_point, dict):
            lat, lon = geo_point.get("lat"), geo_point.get("lon")
        elif isinstance(geo_point, list) and len(geo_point) >= 2:
            lat, lon = geo_point[0], geo_point[1]
        else:
            continue

        if official_name not in stops_by_commune:
            stops_by_commune[official_name] = []

        stops_by_commune[official_name].append({"name": stop_name, "lat": lat, "lon": lon})

# Map default centers
for town, stops in stops_by_commune.items():
    center_stop = next((s for s in stops if any(k in s["name"].lower() for k in ["centre", "bourg", "mairie"])), stops[0])
    town_centers[town] = (center_stop["lat"], center_stop["lon"])

# 5. Inline controls (no sidebar: it is hidden by default on phones)
view_mode = st.segmented_control(
    "Map view",
    ["Route", "Towns", "All stops"],
    default="Route",
    label_visibility="collapsed",
    help="Route: street stops between two points. Towns: closest/center/farthest stop per town. All stops: every stop of every town."
) or "Route"

available_communes = sorted(list(stops_by_commune.keys()))

with st.expander("⚙️ Settings"):
    selected_hour = st.slider("🕒 Departure hour:", min_value=6, max_value=23, value=8, format="%d:00")

    src_col_town, src_col_stop = st.columns(2)
    src_town = src_col_town.selectbox("🟢 Origin town:", available_communes, index=available_communes.index("Brécé"))
    src_stop_options = sorted(list(set([s["name"] for s in stops_by_commune[src_town]])))
    src_stop_name = src_col_stop.selectbox("🟢 Origin stop:", src_stop_options, index=src_stop_options.index("Provence") if "Provence" in src_stop_options else 0)

    if view_mode == "Route":
        dst_col_town, dst_col_stop = st.columns(2)
        dst_town = dst_col_town.selectbox("🔵 Destination town:", available_communes, index=available_communes.index("Rennes"))
        dst_stop_options = sorted(list(set([s["name"] for s in stops_by_commune[dst_town]])))
        dst_stop_name = dst_col_stop.selectbox("🔵 Destination stop:", dst_stop_options, index=dst_stop_options.index("République") if "République" in dst_stop_options else 0)

selected_src_stop = next(s for s in stops_by_commune[src_town] if s["name"] == src_stop_name)

# 6. Physics-Based Velocity Profile Engine
def get_stop_to_hub_duration(commune, stop_lat, stop_lon, hour):
    if commune == "Rennes":
        return 4

    base_center_time = BASE_TRANSIT_TO_CENTER[commune]
    if commune == "Brécé" and hour >= 10:
        base_center_time = 54
    elif commune not in ["Cesson-Sévigné", "Saint-Jacques-de-la-Lande"] and (10 <= hour < 16 or hour >= 20):
        base_center_time += 12

    center_lat, center_lon = town_centers[commune]
    center_distance_to_rennes = get_distance_km((center_lat, center_lon), RENNES_CENTER_COORDS)
    effective_velocity = center_distance_to_rennes / base_center_time

    stop_distance_to_rennes = get_distance_km((stop_lat, stop_lon), RENNES_CENTER_COORDS)
    calculated_time = stop_distance_to_rennes / effective_velocity

    return max(int(calculated_time), 1)

def compute_inter_stop_time(from_town, from_lat, from_lon, to_town, to_lat, to_lon, hour):
    time_src_to_hub = get_stop_to_hub_duration(from_town, from_lat, from_lon, hour)
    time_hub_to_dst = get_stop_to_hub_duration(to_town, to_lat, to_lon, hour)

    if from_town == to_town:
        distance = get_distance_km((from_lat, from_lon), (to_lat, to_lon))
        return max(int(distance * 3), 2)

    return time_src_to_hub + time_hub_to_dst

# 7. Render Chosen Map Frameworks
custom_colors = ['#1a9641', '#a6d96a', '#ffff33', '#fdae61', '#e65c00', '#d7191c', '#7a0177']
custom_bounds = [0, 10, 15, 20, 30, 45, 60, 150]
colormap = cm.StepColormap(colors=custom_colors, index=custom_bounds, vmin=0, vmax=120)
colormap.width = 300  # default 450px overflows phone screens

if view_mode == "Route":
    selected_dst_stop = next(s for s in stops_by_commune[dst_town] if s["name"] == dst_stop_name)

    total_travel_time = compute_inter_stop_time(
        src_town, selected_src_stop["lat"], selected_src_stop["lon"],
        dst_town, selected_dst_stop["lat"], selected_dst_stop["lon"], selected_hour
    )
    st.metric(label=f"⏱️ {src_stop_name} ({src_town}) → {dst_stop_name} ({dst_town}) at {selected_hour}:00", value=f"{total_travel_time} mins")

    visible_stops = stops_by_commune[src_town] + ([] if src_town == dst_town else stops_by_commune[dst_town])
    m = folium.Map(location=[selected_src_stop["lat"], selected_src_stop["lon"]], zoom_start=13, tiles=TILES, attr=TILES_ATTR)
    colormap.caption = f"Street stops transit time from {src_stop_name} ({src_town})"

    for stop in visible_stops:
        t_time = compute_inter_stop_time(src_town, selected_src_stop["lat"], selected_src_stop["lon"], src_town if stop in stops_by_commune[src_town] else dst_town, stop["lat"], stop["lon"], selected_hour)
        is_src = (stop["name"] == src_stop_name and stop["lat"] == selected_src_stop["lat"])
        is_dst = (stop["name"] == dst_stop_name and stop["lat"] == selected_dst_stop["lat"])

        folium.CircleMarker(
            location=[stop["lat"], stop["lon"]], radius=10 if (is_src or is_dst) else 6,
            color="#0044ff" if is_dst else ("#198754" if is_src else colormap(t_time)),
            fill=True, fill_color=colormap(t_time), fill_opacity=0.7,
            popup=f"<b>Stop:</b> {stop['name']}<br><b>Time:</b> {t_time} min"
        ).add_to(m)

    folium.PolyLine(locations=[[selected_src_stop["lat"], selected_src_stop["lon"]], [selected_dst_stop["lat"], selected_dst_stop["lon"]]], color="#0044ff", weight=3, dash_array="6, 6").add_to(m)

elif view_mode == "Towns":
    st.write(f"👉 Visualizing the **commute range spectrum** (Closest stop, Center axis, and Farthest stop) for each town radiating from **{src_stop_name} ({src_town})**.")
    m = folium.Map(location=[48.1102, -1.6778], zoom_start=11, tiles=TILES, attr=TILES_ATTR)
    colormap.caption = f"Transit travel time thresholds from {src_stop_name} (Minutes)"

    for town in available_communes:
        town_stops_computed = []
        for s in stops_by_commune[town]:
            t_time = compute_inter_stop_time(src_town, selected_src_stop["lat"], selected_src_stop["lon"], town, s["lat"], s["lon"], selected_hour)
            s_copy = s.copy()
            s_copy["transit_time"] = t_time
            town_stops_computed.append(s_copy)

        sorted_stops = sorted(town_stops_computed, key=lambda x: x["transit_time"])
        closest_stop = sorted_stops[0]
        farthest_stop = sorted_stops[-1]
        center_stop = next((s for s in sorted_stops if any(k in s["name"].lower() for k in ["centre", "bourg", "mairie"])), sorted_stops[len(sorted_stops)//2])

        is_src_town = (town == src_town)

        folium.PolyLine(
            locations=[[closest_stop["lat"], closest_stop["lon"]], [center_stop["lat"], center_stop["lon"]], [farthest_stop["lat"], farthest_stop["lon"]]],
            color="#6c757d", weight=1.5, dash_array="4, 4", opacity=0.5
        ).add_to(m)

        folium.CircleMarker(
            location=[closest_stop["lat"], closest_stop["lon"]], radius=5,
            color=colormap(closest_stop["transit_time"]), fill=True, fill_opacity=0.9,
            popup=f"<b>{town} - Closest Stop</b><br>🚏 {closest_stop['name']}<br>⏱️ {closest_stop['transit_time']} mins"
        ).add_to(m)

        folium.CircleMarker(
            location=[farthest_stop["lat"], farthest_stop["lon"]], radius=5,
            color=colormap(farthest_stop['transit_time']), fill=True, fill_opacity=0.9,
            popup=f"<b>{town} - Farthest Stop</b><br>🚏 {farthest_stop['name']}<br>⏱️ {farthest_stop['transit_time']} mins"
        ).add_to(m)

        folium.CircleMarker(
            location=[center_coords["lat"], center_coords["lon"]] if isinstance((center_coords := town_centers[town]), dict) else center_coords,
            radius=12 if is_src_town else 9,
            color="#198754" if is_src_town else "#495057", weight=2,
            fill=True, fill_color=colormap(center_stop["transit_time"]), fill_opacity=0.85,
            popup=f"<b>🏢 {town} (Town Center)</b><br>🚏 Stop: {center_stop['name']}<br><hr style='margin:3px 0;'>🟢 Closest Street: {closest_stop['transit_time']} min<br>ℹ️ Center Hub: {center_stop['transit_time']} min<br>🔴 Farthest Street: {farthest_stop['transit_time']} min"
        ).add_to(m)

else:
    # 🌟 NEW MODE: ALL METROPOLIS STOPS GRID SIMULTANEOUSLY 🌟
    st.write(f"🌐 Mapping **every single stop across Rennes Métropole** relative to **{src_stop_name} ({src_town})**.")
    m = folium.Map(location=[48.1102, -1.6778], zoom_start=11, tiles=TILES, attr=TILES_ATTR)
    colormap.caption = f"Metropolis-wide travel time matrix from {src_stop_name} (Minutes)"

    # Iterate through every town and plot every stop
    for town in available_communes:
        for stop in stops_by_commune[town]:
            t_time = compute_inter_stop_time(
                src_town, selected_src_stop["lat"], selected_src_stop["lon"],
                town, stop["lat"], stop["lon"], selected_hour
            )

            is_origin = (stop["name"] == src_stop_name and town == src_town)

            folium.CircleMarker(
                location=[stop["lat"], stop["lon"]],
                radius=12 if is_origin else 4,  # Keep markers small to optimize rendering performance
                color="#198754" if is_origin else colormap(t_time),
                weight=3 if is_origin else 1,
                fill=True,
                fill_color=colormap(t_time),
                fill_opacity=0.9 if is_origin else 0.55,
                popup=f"<b>{town}</b><br>🚏 Stop: {stop['name']}<br>⏱️ Duration: {t_time} mins"
            ).add_to(m)

colormap.add_to(m)

# Direct viewport constraint eliminates any bottom white space layout bug
st_folium(m, width="100%", height=850, returned_objects=[])
