import asyncio
import json
import math
from asyncio import Queue

from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from grav_eng import Body, System, DT

app = FastAPI()

WORLD_WIDTH = 1000
WORLD_HEIGHT = 800
MAX_BODIES = 100


def create_system() -> System:
    mass = 300000
    radius = 250
    omega = 0.12

    return System([
        Body(500 + radius, 500, 0, omega * radius, mass, 22, (253, 184, 19)),
        Body(
            500 - radius / 2,
            500 + radius * 0.866,
            -omega * radius * 0.866,
            -omega * radius / 2,
            mass,
            22,
            (67, 144, 198),
        ),
        Body(
            500 - radius / 2,
            500 - radius * 0.866,
            omega * radius * 0.866,
            -omega * radius / 2,
            mass,
            22,
            (220, 76, 70),
        ),
    ])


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

    system = create_system()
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
                    system = create_system()
                    paused = False
                elif command.get("type") == "spawn":
                    if len(system.bodies) >= MAX_BODIES:
                        error_message = f"Cannot exceed {MAX_BODIES} bodies."
                    else:
                        x = bounded_number(command.get("x"), 0, WORLD_WIDTH)
                        y = bounded_number(command.get("y"), 0, WORLD_HEIGHT)
                        vx = bounded_number(command.get("vx"), -200, 200)
                        vy = bounded_number(command.get("vy"), -200, 200)
                        mass = bounded_number(command.get("mass"), 1, 100000)
                        if x is None or y is None or vx is None or vy is None or mass is None:
                            error_message = "Spawn values are missing or outside allowed limits."
                        else:
                            system.bodies.append(
                                Body(x, y, vx, vy, mass, 8, (240, 240, 240))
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

            await websocket.send_json({
                "type": "state",
                "paused": paused,
                "bodies": [
                    {
                        "x": float(body.pos[0]),
                        "y": float(body.pos[1]),
                        "radius": body.radius,
                        "color": list(body.color),
                    }
                    for body in system.bodies
                ]
            })
            await asyncio.sleep(DT)
    except WebSocketDisconnect:
        return
    finally:
        command_task.cancel()
        try:
            await command_task
        except asyncio.CancelledError:
            pass
