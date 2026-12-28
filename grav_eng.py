import numpy as np
from typing import List

# All physics is in SI units: kilograms, metres, seconds.
G = 6.67430e-11  # m^3 kg^-1 s^-2
AU = 1.495978707e11  # m
YEAR = 365.25 * 24 * 60 * 60  # s
SOLAR_MASS = 1.98847e30  # kg
EARTH_MASS = 5.9722e24  # kg

# Display scale: 220 pixels span 1 AU, and 65 real seconds span one year.
STEPS_PER_SECOND = 60
METERS_PER_PIXEL = AU / 220
TIME_SCALE = YEAR / 65  # simulated seconds per real second
DT = TIME_SCALE / STEPS_PER_SECOND  # simulated seconds per step

SOFTENING = 2 * METERS_PER_PIXEL
MIN_FORCE_DISTANCE = 5 * METERS_PER_PIXEL

class Body:
    '''Celestial object (position and radius in m, velocity in m/s, mass in kg)'''

    def __init__(self, 
                 x: float = 0, 
                 y: float = 0, 
                 vx: float = 0, 
                 vy: float = 0, 
                 mass: float = 10.0, 
                 radius: float = 6, 
                 color: tuple = (240, 240, 240)
                 ) -> None:
        self.pos: np.ndarray = np.array([x, y], dtype=float)
        self.vel: np.ndarray = np.array([vx, vy], dtype=float)
        self.mass: float = mass
        self.radius: float = radius
        self.color: tuple = color

def calculate_accelerations(bodies: List[Body]) -> List[np.ndarray]:
    forces = [np.zeros(2) for _ in bodies]
    n = len(bodies)

    for i in range(n):
        for j in range(i + 1, n):
            delta = bodies[j].pos - bodies[i].pos
            dist = float(np.linalg.norm(delta))

            if dist < MIN_FORCE_DISTANCE:
                continue

            magnitude = G * bodies[i].mass * bodies[j].mass / (
                dist**2 + SOFTENING**2
            )
            force = magnitude * delta / dist
            
            forces[i] += force
            forces[j] -= force

    return [force / body.mass for force, body in zip(forces, bodies)]

def update(bodies: List[Body]):
    '''Finds the net force vector on each body'''
    half_dt = DT / 2

    accs = calculate_accelerations(bodies)
    for body, a in zip(bodies, accs):
        body.vel += a * half_dt
        body.pos += body.vel * DT


    accs = calculate_accelerations(bodies)
    for body, a in zip(bodies, accs):
        body.vel += a * half_dt


def handle_collisions(bodies: List[Body]) -> List[Body]:
    intact = [True] * len(bodies)

    for i in range(len(bodies)):
        if not intact[i]:
            continue
        for j in range(i+1, len(bodies)):
            if not intact[j]:
                continue

            pi = bodies[i].pos
            pj = bodies[j].pos
            ri = bodies[i].radius
            rj = bodies[j].radius

            dist = np.linalg.norm(pj-pi)

            if dist < (ri + rj):
                # then merge
                m1, m2 = bodies[i].mass, bodies[j].mass
                v1, v2 = bodies[i].vel, bodies[j].vel

                new_mass = m1 + m2
                new_vel = (m1 * v1 + m2 * v2) / new_mass
                new_pos = (m1 * pi + m2 * pj) / new_mass

                new_col = bodies[i].color if m1 >= m2 else bodies[j].color

                bodies[i].mass = new_mass
                bodies[i].vel = new_vel
                bodies[i].pos = new_pos
                bodies[i].radius = float(np.cbrt(bodies[i].radius**3 + bodies[j].radius**3))
                bodies[i].color = new_col
                intact[j] = False

    return [bodies[i] for i in range(len(bodies)) if intact[i]]

class System:
    '''System of bodies interacting (only) gravitationally'''

    def __init__(self, bodies: List[Body] | None = None) -> None:
        self.bodies = list(bodies) if bodies is not None else []

    def step(self) -> None:
        if self.bodies:
            update(self.bodies)
            self.bodies = handle_collisions(self.bodies)

