import asyncio
import json
import math
from asyncio import Queue

from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from grav_eng import (
    AU,
    EARTH_MASS,
    G,
    METERS_PER_PIXEL,
    SOLAR_MASS,
    STEPS_PER_SECOND,
    TIME_SCALE,
    Body,
    System,
    calculate_accelerations,
)

app = FastAPI()

WORLD_MIN_X = -3000
WORLD_MAX_X = 4000
WORLD_MIN_Y = -3000
WORLD_MAX_Y = 4000
MAX_BODIES = 100
MIN_SPAWN_MASS = 1e24  # kg
MAX_SPAWN_MASS = 2e30  # kg

# The browser works in pixels and real seconds; the engine works in SI units.
VELOCITY_SCALE = METERS_PER_PIXEL / TIME_SCALE  # m/s per pixel/s
ACCELERATION_SCALE = VELOCITY_SCALE / TIME_SCALE  # m/s^2 per pixel/s^2
PRESETS = {
    "triangle": "Three-body triangle",
    "binary": "Binary stars",
    "planet": "Star and planet",
}


def body_at(
    x: float,
    y: float,
    vx: float,
    vy: float,
    mass: float,
    radius: float,
    color: tuple,
) -> Body:
    """Create a body from a pixel position and radius, m/s velocity, and kg mass."""
    return Body(
        x * METERS_PER_PIXEL,
        y * METERS_PER_PIXEL,
        vx,
        vy,
        mass,
        radius * METERS_PER_PIXEL,
        color,
    )


def create_system(preset: str = "triangle") -> System:
    if preset == "triangle":
        mass = 3 * SOLAR_MASS
        radius = 250
        # 0.12 radians per real second, converted to m/s at this radius
        speed = 0.12 / TIME_SCALE * radius * METERS_PER_PIXEL
        return System([
            body_at(500 + radius, 500, 0, speed, mass, 22, (253, 184, 19)),
            body_at(
                500 - radius / 2,
                500 + radius * 0.866,
                -speed * 0.866,
                -speed / 2,
                mass,
                22,
                (67, 144, 198),
            ),
            body_at(
                500 - radius / 2,
                500 - radius * 0.866,
                speed * 0.866,
                -speed / 2,
                mass,
                22,
                (220, 76, 70),
            ),
        ])

    if preset == "binary":
        mass = SOLAR_MASS
        orbit_radius = 120
        speed = math.sqrt(G * mass / (4 * orbit_radius * METERS_PER_PIXEL))
        return System([
            body_at(500 - orbit_radius, 400, 0, -speed, mass, 20, (253, 184, 19)),
            body_at(500 + orbit_radius, 400, 0, speed, mass, 20, (67, 144, 198)),
        ])

    if preset == "planet":
        # The Sun and Earth, 1 AU apart
        star_mass = SOLAR_MASS
        planet_mass = EARTH_MASS
        separation = AU / METERS_PER_PIXEL
        total_mass = star_mass + planet_mass
        relative_speed = math.sqrt(G * total_mass / AU)
        star_offset = separation * planet_mass / total_mass
        planet_offset = separation * star_mass / total_mass
        return System([
            body_at(
                500 - star_offset,
                400,
                0,
                -relative_speed * planet_mass / total_mass,
                star_mass,
                22,
                (253, 184, 19),
            ),
            body_at(
                500 + planet_offset,
                400,
                0,
                relative_speed * star_mass / total_mass,
                planet_mass,
                8,
                (67, 144, 198),
            ),
        ])

    raise ValueError(f"Unknown preset: {preset}")


def bounded_number(value: object, minimum: float, maximum: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        return None
    return number


async def receive_commands(websocket: WebSocket, commands: Queue[str]) -> None:
    try:
        while True:
            await commands.put(await websocket.receive_text())
    except WebSocketDisconnect:
        return

@app.get("/")
async def index():
    return FileResponse(Path(__file__).with_name("index.html"))

@app.websocket("/ws")
async def simulation_socket(websocket: WebSocket):
    await websocket.accept()

    preset = "triangle"
    system = create_system(preset)
    paused = False
    commands: Queue[str] = Queue(maxsize=32)
    command_task = asyncio.create_task(receive_commands(websocket, commands))

    try:
        while not command_task.done():
            while not commands.empty():
                raw_command = commands.get_nowait()
                try:
                    command = json.loads(raw_command)
                except json.JSONDecodeError:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Command must be valid JSON.",
                    })
                    continue

                error_message = ""
                if not isinstance(command, dict):
                    error_message = "Command must be a JSON object."
                elif command.get("type") == "pause":
                    value = command.get("value")
                    if not isinstance(value, bool):
                        error_message = "Pause value must be true or false."
                    else:
                        paused = value
                elif command.get("type") == "reset":
                    system = create_system(preset)
                    paused = False
                elif command.get("type") == "preset":
                    selected_preset = command.get("name")
                    if isinstance(selected_preset, str) and selected_preset in PRESETS:
                        preset = selected_preset
                        system = create_system(preset)
                        paused = False
                    else:
                        error_message = "Unknown simulation preset."
                elif command.get("type") == "spawn":
                    if len(system.bodies) >= MAX_BODIES:
                        error_message = f"Cannot exceed {MAX_BODIES} bodies."
                    else:
                        x = bounded_number(
                            command.get("x"), WORLD_MIN_X, WORLD_MAX_X
                        )
                        y = bounded_number(
                            command.get("y"), WORLD_MIN_Y, WORLD_MAX_Y
                        )
                        vx = bounded_number(command.get("vx"), -200, 200)
                        vy = bounded_number(command.get("vy"), -200, 200)
                        mass = bounded_number(
                            command.get("mass"), MIN_SPAWN_MASS, MAX_SPAWN_MASS
                        )
                        if x is None or y is None or vx is None or vy is None or mass is None:
                            error_message = "Spawn values are missing or outside allowed limits."
                        else:
                            system.bodies.append(
                                body_at(
                                    x,
                                    y,
                                    vx * VELOCITY_SCALE,
                                    vy * VELOCITY_SCALE,
                                    mass,
                                    8,
                                    (240, 240, 240),
                                )
                            )
                else:
                    error_message = "Unknown command."

                if error_message:
                    await websocket.send_json({
                        "type": "error",
                        "message": error_message,
                    })

            if not paused:
                system.step()

            accelerations = calculate_accelerations(system.bodies)
            await websocket.send_json({
                "type": "state",
                "paused": paused,
                "preset": preset,
                "bodies": [
                    {
                        "x": float(body.pos[0] / METERS_PER_PIXEL),
                        "y": float(body.pos[1] / METERS_PER_PIXEL),
                        "radius": body.radius / METERS_PER_PIXEL,
                        "color": list(body.color),
                        "velocity": [
                            float(component / VELOCITY_SCALE)
                            for component in body.vel
                        ],
                        "acceleration": [
                            float(component / ACCELERATION_SCALE)
                            for component in acceleration
                        ],
                    }
                    for body, acceleration in zip(system.bodies, accelerations)
                ]
            })
            await asyncio.sleep(1 / STEPS_PER_SECOND)
    except WebSocketDisconnect:
        return
    finally:
        command_task.cancel()
        try:
            await command_task
        except asyncio.CancelledError:
            pass
