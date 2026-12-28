import asyncio

from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from grav_eng import Body, System, DT

app = FastAPI()

# Lagrange triangle configuration
M = 300000
R = 250  # distance from center
omega = 0.12  # angular velocity tuned for your mass scale

# Star positions (equilateral triangle)
A = Body(500 + R, 500,         0,  omega*R, M, 22, (253, 184, 19))
B = Body(500 - R/2, 500 + R*0.866,  -omega*(R*0.866), -omega*(R/2), M, 22, (67,  144, 198))
C = Body(500 - R/2, 500 - R*0.866,   omega*(R*0.866), -omega*(R/2), M, 22, (220, 76,  70))

system = System([A, B, C])

@app.get("/")
async def index():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.websocket("/ws")
async def simulation_socket(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            system.step()
            await websocket.send_json({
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
            await asyncio.sleep(1 / 60)
    except WebSocketDisconnect:
        pass
