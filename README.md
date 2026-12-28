# Gravity Simulator

A 2D N-body gravity simulator that runs in the browser. Pick a starting
system, launch new bodies into it, and watch them orbit, collide, and merge.

The physics runs in Python on a FastAPI server, which streams the state of
every body to an HTML canvas over a WebSocket.

## Features

- Three presets: three-body triangle, binary stars, and star and planet
- Click-and-drag launching of new bodies with adjustable mass
- Collisions that merge bodies
- Velocity and acceleration vector overlays
- Pan, zoom, pause, and reset

## Getting started

You need Python 3.12 or later and, ideally, [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/ardc034/gravity.git
cd gravity
uv sync
uv run uvicorn web.app:app --reload
```

Then open <http://127.0.0.1:8000>.

<details>
<summary>Using pip instead of uv</summary>

From the project root, in PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install "fastapi[standard]" numpy
python -m uvicorn web.app:app --reload
```

On macOS or Linux, create the environment with `python3 -m venv .venv` and
activate it with `source .venv/bin/activate`.

</details>

## Controls

| Control | What it does |
| --- | --- |
| **Preset** | Switches to a different starting system |
| **Pause / Resume** | Stops or continues the simulation |
| **Reset** | Restarts the current preset |
| **Launch mass** | Sets the mass of the next body you add (10²⁴ to 2 × 10³⁰ kg, roughly a sixth of Earth's mass to the Sun's) |
| **Add body** | Lets you place one body: press where it should start, drag in the launch direction, and release. A longer drag launches it faster. `Escape` cancels. |
| **Show vectors** | Draws velocity (blue) and acceleration (orange) arrows |
| **Drag the canvas** | Pans the view |
| **+ / −** | Zooms between 50% and 400% |

A system can hold up to 100 bodies.

## How it works

Each browser connection gets its own simulation, so separate tabs don't
affect each other. On every step, the server:

1. **Computes gravity** between every pair of bodies, using a softened form of
   Newton's law, `F = G·m₁·m₂ / (d² + ε²)`, with `G = 6.6743 × 10⁻¹¹ m³ kg⁻¹ s⁻²`.
   Softening, along with ignoring the force at very short range, avoids
   extreme accelerations when bodies get very close.
2. **Advances positions and velocities** by about 2.2 simulated hours with leapfrog
   integration, which keeps orbits more stable than basic Euler integration.
3. **Merges overlapping bodies**, conserving total mass and momentum.
4. **Sends the new state** to the browser, which draws it.

Checking every pair makes each step O(n²) in the number of bodies.

### Units and scale

The physics uses SI units: kilograms, metres, and seconds. For display, 220
pixels at 100% zoom represent 1 AU, and one simulated year takes about 65
seconds at 60 steps per second.

| Preset | Masses |
| --- | --- |
| Three-body triangle | Three stars of 5.97 × 10³⁰ kg (3 solar masses) |
| Binary stars | Two stars of 1.99 × 10³⁰ kg (1 solar mass) |
| Star and planet | The Sun (1.99 × 10³⁰ kg) and Earth (5.97 × 10²⁴ kg), 1 AU apart |

Bodies are drawn far larger than their true size so that they are visible,
and collisions use the drawn size.

## Project structure

| Path | Contents |
| --- | --- |
| `grav_eng.py` | Physics engine: bodies, forces, integration, and collisions |
| `web/app.py` | FastAPI server, presets, and WebSocket endpoint (`/ws`) |
| `web/index.html` | Browser interface and canvas rendering |

## Deployment

`pyproject.toml` sets `web.app:app` as the entry point for deploying to
Vercel.
