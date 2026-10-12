# 🚏 Rennes Métropole: Point-to-Point Transit Range Explorer

An interactive, responsive full-height spatial data dashboard built with Python to analyze and visualize public transit travel times across the STAR network of Rennes Métropole.

This application drills down past broad town boundaries to map individual bus stops and streets, rendering a dynamic color-coded time-of-day gradient canvas radiating from your selected source to your destination target.

[![Live Demo](https://img.shields.io/badge/demo-live%20app-success?style=for-the-badge&logo=streamlit)](http://rennesmetro.quakelive.fr/)

## ✨ Features

* **Three View Modes** (switch at the top of the page, settings in the ⚙️ panel):
  * **Route:** Inspect individual bus stops and localized street-level durations to your target destination.
  * **Towns:** Analyze the entire metropolis at a macro scale. Renders three strategic boundary pins per town: **Closest Stop (Fastest)**, **Center Hub**, and **Farthest Stop (Slowest)**, connected by an accessibility trace line.
  * **All stops:** Every stop of every town at once, colored by travel time from your origin.
* **Physics-Based Velocity Routing:** Eliminates arbitrary penalties by calculating effective bus line velocities based on raw Open Data coordinates (`coordonnees`), mapping realistic travel ranges along actual routes.
* **Strict Color Brackets:** Leverages explicit time thresholds (Green <= 10m, Light Green <= 15m, Yellow <= 20m, Orange <= 30m, Dark Orange <= 45m, Red <= 60m, Maroon > 60m) mapped to a clear segmented legend.
* **Full-Height Responsive Canvas:** Employs custom CSS injections paired with direct container height constraints to force the mapping viewport to fill the screen, with a shorter map on phones so the page stays scrollable.

## 🚀 Getting Started

### Prerequisites

Ensure you have pyenv and poetry configured locally on your machine.

### Installation

1. Clone the repository:
```bash
git clone git@github.com:YOUR_USERNAME/rennes-transit-map.git
cd rennes-transit-map
```

2. Set up the Python Environment:
```bash
pyenv local 3.14.2
poetry env use $(pyenv which python)
```

3. Install Dependencies:
```bash
poetry install
```

4. Add your CARTO Basemaps API key (free, request it at https://carto.com/basemaps/apikey/):
```bash
mkdir -p .streamlit
echo 'CARTO_KEY = "YOUR_KEY"' > .streamlit/secrets.toml
```
`.streamlit/secrets.toml` is git-ignored; never commit it.

### 🏃 Running the Application

Launch the localized interactive web server locally inside your poetry environment context shell:

```bash
poetry run streamlit run app.py
```

Open your web browser and go to http://localhost:8501.

---
*Data Source: Rennes Métropole Open Data Portal*

