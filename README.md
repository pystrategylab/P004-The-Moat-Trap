# P004: The Moat Trap — Static Fortifications vs. Dynamic Bypass

[![PHSL Series](https://img.shields.io/badge/PHSL_Series-P004-1f4e5f.svg)](https://www.pystrategylab.com/freehistorysimulator)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Framework](https://img.shields.io/badge/Mesa_2.2.1_%7C_Streamlit_%7C_PyDeck-FF4B4B.svg)](requirements.txt)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

**An Agent-Based Modeling (ABM) and 3D GIS sandbox modeling the 1940 Maginot Line breakthrough—demonstrating why resource fluidity and organizational agility outperform sunk-cost static moats under disruptive competition.**

> *"We prepared for the last war, and lost the next one."*

**Lab Portal:** [PHSL Free Historical Strategy Simulators](https://www.pystrategylab.com/freehistorysimulator)

---

## Overview

In May 1940, France fielded one of the world's largest armies behind the Maginot Line—a concrete fortress network engineered to make frontal invasion impossible. Yet the decisive strike did not assault the wall; it bypassed it through the supposedly impassable Ardennes Forest.

**P004: The Moat Trap** turns that historical shock into a white-box strategic experiment built with **Mesa**, **Streamlit**, **Matplotlib**, and **PyDeck**. Under a fixed defense budget, allocating capital to static fortifications (`moat_investment`) directly starves mobile reserves (`1 - moat_investment`). Combining organizational latency (`reaction_speed`), technical entry friction (`forest_density`), and an antifragility breach limit (`collapse_threshold`), the simulator makes **The Innovator's Dilemma** observable step by step.

---

## Model Mechanics

```
        West (Red Spawn)       Center Meridian (x = 10)          East (Rear HQ)
      ┌───────────────────┬───────────────────────────────┬──────────────────────┐
      │                   │ ████  Maginot Fortifications  │                      │
      │   10 Red Panzers  │ ████  (Static Sunk Budget)    │   Blue Mobile        │
      │   • Frontal  ────▶│ ████  Blocks direct assault   │   Reserves           │
      │   • Blitzkrieg ──┐│ ████                          │   • Act w/ prob =    │
      │                  │├───────────────────────────────┤     reaction_speed   │
      │                  └┼──▶ 🌲 Ardennes Gap (y < 5) ──▶│   • Global rally &   │
      │                   │    Delay prob = forest_density│     intercept (d≤1.5)│
      └───────────────────┴───────────────────────────────┴──────────────────────┘
                            Defeat Condition: Red Escapes ≥ collapse_threshold
```

### Core White-Box Rules (`maginot.py`)

- **Fixed-Budget Trade-Off (`MaginotModel`)**: On a `20×20` Mesa `MultiGrid`, Blue's total budget (`total_units`) is split strictly between immutable walls and agile defenders:
  $$\text{FortBudget} = \lfloor \text{total\_units} \cdot \text{moat\_investment} \rfloor, \qquad \text{MobileReserves} = \text{total\_units} - \text{FortBudget}$$
- **Two Attacker Doctrines (10 Red Units)**:
  - **Frontal (WWI Logic)**: Advances directly into the central fortifications—high-moat static defenses hold cleanly, illustrating why undifferentiated "me-too" competition fails against entrenched incumbents.
  - **Blitzkrieg (Disruptive Bypass)**: Avoids `FortAgent` cells and steers toward the 5-cell **Ardennes Gap** (`y < 5`), incurring stochastic movement resistance (`random() < forest_density`) while traversing forest tiles.
- **Organizational Latency & Dynamic Rally (`MobileUnit`)**: Each turn, Blue reserves act with probability `reaction_speed` (modeling command latency / OODA friction). Active reserves pursue and mutually neutralize the nearest Red unit (`distance <= 1.5`) or pre-position at the gap exit `(width - 5, 2)` without getting blocked by non-obstacle terrain.
- **Gray-Zone Antifragility (`collapse_threshold`)**: Red units reaching `x >= width - 2` infiltrate the rear market (`red_escape_count += 1`). Blue only collapses if escapes reach `collapse_threshold`, illustrating why tolerating bounded leakage beats bankrupting ROI in pursuit of "zero risk."
- **3D GIS Command View (`render_real_map`)**: Includes an interactive PyDeck 3D view (`CARTO_ROAD`, no API token required) projecting actual Maginot sectors (Fort Hackenberg, Fort Hochwald, Strasbourg, Colmar), the Ardennes HexagonLayer, and the historic Blitzkrieg path.

---

## Historical × MBA Strategy Mapping

| Military Concept | Corporate Strategy Equivalent | Real-World Case |
| :--- | :--- | :--- |
| **Maginot Line (`FortAgent`)** | Legacy Patents, Licenses & Offline Channels | Nokia hardware durability & retail distribution |
| **Ardennes Gap (`Forest`)** | Overlooked Technology / Business Model Shift | iPhone capacitive touch & mobile OS ecosystem |
| **Forest Density** | Maturity / Entry Barrier of Disruptive Tech | Early AI/cloud technical hurdles before inflection |
| **Reaction Speed** | Organizational Agility & OODA Loop Speed | Cross-silo reallocation vs. bureaucratic inertia |
| **Gray-Zone Survival (`collapse_threshold`)** | Antifragile Strategic Pivot | Microsoft conceding mobile (Windows Phone) and rallying reserves into Azure Cloud |

---

## Parameters & Suggested Experiments

| Sidebar Control | Range (Default) | Strategic Meaning |
| :--- | :---: | :--- |
| **Moat Investment** (`moat_investment`) | `0.0 – 1.0` (`0.9`) | Share of total budget locked into static fortifications |
| **Total Blue Units** (`blue_total_units`) | `10 – 100` (`40`) | Total capital / engineering headcount budget |
| **Ardennes Forest Density** (`forest_density`) | `0.0 – 0.9` (`0.3`) | Probability a Red unit stalls per turn inside the forest gap |
| **Reserve Reaction Speed** (`reaction_speed`) | `0.1 – 1.0` (`0.5`) | Probability a Blue reserve executes a move per turn |
| **Collapse Threshold** (`collapse_threshold`) | `1 – 10` (`3`) | Maximum market breaches tolerated before systemic collapse |
| **Red Attack Mode** (`strategy_mode`) | `Frontal` / `Blitzkrieg` | Symmetrical assault vs. asymmetric flank bypass |

**Recommended Counterfactual Runs:**
1. **May 1940 Collapse (`Moat = 0.9, Units = 40, Forest = 0.3, Reaction = 0.5, Blitzkrieg`)**: Heavy static investment leaves too few sluggish reserves; Red pours through the Ardennes gap and breaches Paris.
2. **Dynamic Capabilities Defense (`Moat = 0.3, Units = 40, Forest = 0.3, Reaction = 0.9, Blitzkrieg`)**: Shift budget from concrete walls to agile, high-speed reserves; Blue seals the gap dynamically before Red hits the collapse threshold.
3. **The Me-Too Meat Grinder (`Moat = 0.9, Frontal`)**: Switch Red to `Frontal` to verify why static moats remain devastatingly effective when competitors fight on your legacy dimensions.

---

## Quick Start

### Prerequisites
- Python `3.10+` *(tested through Python 3.13)*

### Installation & Run
```bash
git clone https://github.com/pystrategylab/P004-The-Moat-Trap.git
cd P004-The-Moat-Trap
pip install -r requirements.txt
streamlit run maginot.py
```

### Zero-Cold-Start Web Edition (`web/` — Cloudflare Pages Ready)
A pure client-side HTML/CSS/JS edition with 1:1 algorithmic parity to the Python source code is included under `web/` (zero backend, zero cold start):
```bash
python3 -m http.server 8080 --directory web
```
Deploy directly to **Cloudflare Pages** by connecting this repository and setting **Build output directory** to `web` (leave Build command empty), or launch via the unified [PHSL Simulators Portal](https://github.com/pystrategylab/phsl-simulators).

### Project Structure
```text
P004-The-Moat-Trap/
├── maginot.py          # Mesa ABM engine, Matplotlib 2D sandbox, PyDeck 3D GIS map & Streamlit UI
├── requirements.txt    # Python dependencies (streamlit, mesa==2.2.1, pydeck, pandas, numpy, matplotlib)
├── web/                # Zero-cold-start static HTML/CSS/JS edition (Cloudflare Pages)
└── README.md           # Documentation
```

---

## PHSL Open-Source Series

Part of the **Python Historical Strategy Lab (PHSL)** computational strategy collection (*"Code is Inference. Bleed in the code, to survive in reality."*):

| Project | Repository | Historical Prototype | Strategic Theme |
| :--- | :--- | :--- | :--- |
| **P002** | [**seapower**](https://github.com/pystrategylab/seapower) | 1914 Anglo-German Naval Rivalry | Command of the Sea, Blockade & Overhead Drag |
| **P003** | [**landpower**](https://github.com/pystrategylab/landpower) | 1904 Trans-Siberian Railway | Heavy-Asset J-Curve & Interior Lines |
| **P004** | [**P004-The-Moat-Trap**](https://github.com/pystrategylab/P004-The-Moat-Trap) *(this repo)* | 1940 Maginot Line & Ardennes | Static Moat Trap & Dynamic Capabilities |
| **P005** | [**Fabianism**](https://github.com/pystrategylab/Fabianism) | Second Punic War (Fabius vs. Hannibal) | Asymmetric Attrition & Disruptive Innovation |
| **P006** | [**Gentactix**](https://github.com/pystrategylab/Gentactix) | Battle of Changping & Real GIS Maps | Multi-Model AI Wargame & Geometry Adjudication |
| **P008** | [**P008-Ming-Silver-Crisis**](https://github.com/pystrategylab/P008-Ming-Silver-Crisis) | 1627–1644 Late Ming Silver Crisis | Deflation Death Spiral & Liquidity Crunch |

---

## License

MIT License.  
Built by **Python Historical Strategy Lab (PHSL)** — [pystrategylab.com](https://www.pystrategylab.com) · [research@pystrategylab.com](mailto:research@pystrategylab.com)