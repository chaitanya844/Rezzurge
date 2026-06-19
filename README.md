<p align="center">
  <img src="logo.ico" width="80" alt="Rezzurge Logo"/>
</p>

<h1 align="center">Rezzurge</h1>
<p align="center">
  <b>A lightweight desktop utility that monitors your PC's performance in real‑time and recommends story‑driven games tailored to your hardware.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.9+-blue?style=flat-square&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/UI-PySide6-41cd52?style=flat-square&logo=qt&logoColor=white" alt="PySide6"/>
  <img src="https://img.shields.io/badge/platform-Windows-0078d4?style=flat-square&logo=windows&logoColor=white" alt="Windows"/>
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT License"/>
</p>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Live Hardware Stats** | Real‑time CPU, GPU, RAM, Disk, Network, and Battery monitoring with color‑coded progress bars |
| **GPU Detection** | Supports NVIDIA (`nvidia-smi`) with automatic fallback to DirectX performance counters |
| **Smart PC Analysis** | Classifies any system into **Low‑End**, **Mid‑Range**, or **High‑End** tiers based on cores, RAM, and GPU |
| **50 Curated Games** | Hand‑picked story‑driven titles — each tagged with a compatibility score for your hardware |
| **Steam Cover Art** | Fetches high‑quality cover images from Steam's CDN, cached locally for instant subsequent loads |
| **Search & Filter** | Quickly find games by title with the built‑in search bar |
| **Portable .exe** | Build a single‑file executable with PyInstaller — no Python required on target machines |

---

## 📸 Screenshots

<p align="center">
  <img src="screenshots/monitor.png" width="380" alt="System Monitor"/>
  &nbsp;&nbsp;&nbsp;
  <img src="screenshots/recommendations.png" width="380" alt="Game Recommendations"/>
</p>

<p align="center">
  <sub><b>Left:</b> Real‑time system monitoring dashboard &nbsp;·&nbsp; <b>Right:</b> Game recommendations with Steam cover art and compatibility badges</sub>
</p>

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+** — [Download](https://www.python.org/downloads/)
- **Windows 10/11** (uses WMI and PowerShell for hardware queries)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/Rezzurge.git
cd Rezzurge

# Create a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install PySide6 psutil
```

### Run

```bash
python monitor.py
```

Click the green **"🔍 Analyze PC & Recommend Games"** button to open the recommendation panel. Cover art loads in the background on first launch, and is cached in `.cover_cache/` for instant access afterwards.

---

## 📦 Build Executable

```powershell
pip install pyinstaller

pyinstaller --onefile --windowed --icon=logo.ico --name Rezzurge monitor.py
```

The standalone `Rezzurge.exe` will appear in `dist/`. Distribute it freely — no Python installation needed on the target machine.

---

## 🏗️ Project Structure

```
Rezzurge/
├── monitor.py           # Main application (UI + logic)
├── logo.ico             # App icon for the executable
├── README.md            # This file
├── screenshots/         # UI screenshots for the README
│   ├── monitor.png
│   └── recommendations.png
└── .cover_cache/        # Auto-generated — cached Steam cover art
```

---

## 🎮 How Game Matching Works

Rezzurge classifies your PC into one of three tiers:

| Tier | Label | Criteria |
|------|-------|----------|
| 3 | **High‑End Gaming** | ≥16 GB RAM, ≥6 cores, dedicated RTX/RX GPU |
| 2 | **Mid‑Range** | ≥8 GB RAM, ≥4 cores |
| 1 | **Low‑End** | Everything else |

Each game in the database has a required tier. The app then assigns one of three badges:

- 🟢 **Perfect Match** — Your PC meets or exceeds the game's requirements
- 🔵 **Playable (Med Settings)** — One tier below; should run on medium settings
- 🔴 **Upgrade Suggested** — Two or more tiers below the requirement

Games are automatically sorted so the best matches appear first.

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.9+ |
| UI Framework | PySide6 (Qt 6) |
| System Stats | `psutil`, Windows WMI (`wmic`), `nvidia-smi` |
| Cover Art | Steam CDN (`cdn.cloudflare.steamstatic.com`) |
| Packaging | PyInstaller |

---

## 🤝 Contributing

Contributions are welcome! Here are some ideas:

- **Add more games** — Expand the curated list beyond 50 titles
- **Cross‑platform support** — Adapt GPU detection for Linux/macOS
- **Richer analysis** — Add CPU temperature, per‑core usage, or VRAM stats
- **Custom themes** — Let users pick color schemes

To contribute:

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m "Add my feature"`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

---

## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  <b>🎮 Discover games your rig was built to play.</b>
</p>
