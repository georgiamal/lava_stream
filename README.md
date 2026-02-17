# LavaStream

A prototype desktop application for near real-time Particle Image Velocimetry (PIV) analysis of drone-captured lava flow footage. Developed as a final project at Reykjavik University.

> 📄 [Full report and user guide available on Skemman](https://skemman.is/handle/1946/52019)

---

## Overview

LavaStream allows scientists to analyze lava flow imagery captured by drones directly in the field, without needing to transfer footage back to a lab first. The system processes video frame-by-frame using PIV techniques to estimate flow velocity and renders the results as vector field overlays in near real time.

Key capabilities:
- **Interactive video playback** with frame-by-frame analysis controls
- **Region of interest (ROI) selection** to focus analysis on specific areas of the footage, improving vector quality and reducing computational load
- **Configurable PIV parameters** with visible impact on vector resolution, noise, and performance
- **Live velocity readouts** including average lava flow velocity estimates overlaid on video

---

## Screenshots

![Example Analysis Output](video_analysis.png)
![Example Analysis Output with ROI selected](video_analysis_w_roi_selected.png)

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Backend / analysis pipeline | Python, OpenPIV, OpenCV |
| GUI | PySide6 |
| Version control | Git / GitLab |

---

## Prerequisites

- Python 3.12
- Windows (primary supported OS) or Linux (see below)
- Drone-captured lava flow video file

---

## Installation

**Clone the repository:**
```bash
git clone https://github.com/yourusername/lava_stream.git
cd lava_stream
```

**Create and activate a virtual environment:**

*Windows (Command Prompt):*
```bash
py -3.12 -m venv .venv
.\.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

*Linux:*
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Usage

```bash
python -m magmaStreamGui.main
```

Load a video file, optionally draw a region of interest over the lava flow area, configure PIV parameters, and start the analysis. Vector overlays and velocity estimates will update in near real time as the video plays.

For a full walkthrough of the interface and controls, see the **user guide** linked on Skemman above.

---

## Notes

Ground-truth velocity measurements were unavailable during development, so accuracy could not be quantitatively validated. The system is a research prototype intended to demonstrate feasibility. PIV parameter tuning has a significant effect on output quality — the report covers this in detail.

---

## Authors

Developed by Georgia Maltsaki and Guðrún Elín Guðmundsdóttir as a final project at Reykjavik University, Fall 2025.