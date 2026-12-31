# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Generate and play Slingshot Moon in display-independent units."""

from math import cos, pi, sin

# Positions are in 1/4096 units. A rule tick is 1/60 s; the elapsed-time
# argument uses 50,000 fractions per tick, exactly three per microsecond.
UNIT = 4096
HEIGHT = 12 * UNIT
TICK = 50000
SECOND = 60 * TICK
MAX_ELAPSED = SECOND // 10
TAIL = 8
GIANT, ROCK, RINGED, OCEAN, LAVA, ICE = range(6)
PLANET_NAMES = ("planet_giant", "planet_rock", "planet_ringed", "planet_ocean", "planet_lava", "planet_ice")
RADII = tuple((n * UNIT + 50) // 100 for n in (170, 95, 110, 120, 80, 100))
RINGS = tuple(UNIT + 8 * radius // 5 for radius in RADII)
COMET_RADIUS = 35 * UNIT // 100
MOON_RADIUS = 41 * UNIT // 100
SPEED = 328
FULL_GLOW = 7 * 60
PLANETS = 10
TUTORIAL = (
    (44 * UNIT // 10, 77 * UNIT // 10, RINGED),
    (111 * UNIT // 10, 44 * UNIT // 10, GIANT),
    (173 * UNIT // 10, 82 * UNIT // 10, ROCK),
)
RING_CLEARANCE = 12 * UNIT // 100
MAX_RING = max(RINGS)
EARLY_RING_BONUS = 2 * UNIT // 5
MIN_GAP = MAX_RING + RING_CLEARANCE
WIDE_MIN_GAP = 48 * UNIT // 10
MAX_GAP = 6 * UNIT
WIDE_MAX_GAP = 78 * UNIT // 10
DEMO_CLEARANCE = COMET_RADIUS + UNIT // 8
CATCH, RELEASE, MOTE = 1, 2, 4
PLANET, MOON, EDGE, FIZZLE, DAWN = 1, 2, 3, 4, 5
AIM_DOTS = 6

# A 16-bit phase covers a full turn. Keep one quadrant and interpolate between samples.
_SINE = tuple(round(UNIT * sin(i * pi / 512)) for i in range(257))
_MOTE_ARC = tuple((round(UNIT * cos(a)), round(UNIT * sin(a))) for a in (-0.6, -0.17, 0.26))


def interpolate(previous, current, fraction):
    return previous + (current - previous) * fraction // TICK


def ring_bonus(index):
    return EARLY_RING_BONUS * max(0, min(13, 24 - index)) // 13


def hit_radius(body):
    return 85 * body // 100 + COMET_RADIUS


def sine(phase):
    phase &= 65535
    index = phase & 16383 if not phase & 16384 else 16384 - (phase & 16383)
    sample, fraction = index >> 6, index & 63
    value = _SINE[sample]
    if fraction:
        value += (_SINE[sample + 1] - value) * fraction >> 6
    return -value if phase & 32768 else value


def _sqrt(value):
    """Return the integer square root using shifts and subtraction."""
    bit = 1 << 28
    root = 0
    while bit > value:
        bit >>= 2
    while bit:
        if value >= root + bit:
            value -= root + bit
            root = (root >> 1) + bit
        else:
            root >>= 1
        bit >>= 2
    return root


class Mote:
    def __init__(self):
        self.x = self.y = 0
        self.live = False


class Planet:
    def __init__(self):
        self.index = -1
        self.x = self.y = self.radius = self.ring = 0
        self.kind = self.visited = 0
        self.moon_rate = self.moon_angle = self.moon_x = self.moon_y = 0
        self.previous_moon_x = self.previous_moon_y = 0
        self.motes = tuple(Mote() for _ in range(5))

    def move_moon(self):
        self.previous_moon_x, self.previous_moon_y = self.moon_x, self.moon_y
        self.moon_angle = (self.moon_angle + self.moon_rate) & 65535
        distance = (self.radius + self.ring) // 2
        self.moon_x = self.x + distance * sine(self.moon_angle + 16384) // UNIT
        self.moon_y = self.y + distance * sine(self.moon_angle) // UNIT


class Sky:
    """Keep a rolling set of planets, their moons, and their stardust."""

    def __init__(self, seed, ahead=22 * UNIT):
        self.planets = tuple(Planet() for _ in range(PLANETS))
        self.ahead = ahead
        self.tail_x = [0] * TAIL
        self.tail_y = [0] * TAIL
        self.reset(seed)

    def reset(self, seed):
        self.random = seed & 65535
        self.count = 0
        self.last = None
        for planet in self.planets:
            planet.index = -1
        self.x, self.y = 0, HEIGHT // 2
        self.vx, self.vy = SPEED, 0
        self.speed = SPEED
        self.orbit = self.departed = None
        self.radius = self.radial_x = self.radial_y = self.phase = self.angular_step = 0
        self.turn = 1
        self.glow = FULL_GLOW
        self.dawn = -16 * UNIT // 10
        self.previous_x, self.previous_y, self.previous_dawn = self.x, self.y, self.dawn
        self.fraction = self.twinkle = self.tail_index = 0
        i = 0
        while i < TAIL:
            self.tail_x[i] = self.x - (TAIL - i) * 2 * self.vx
            self.tail_y[i] = self.y
            i += 1
        self.furthest = 0
        self.chain = self.dust = self.score = self.reason = self.events = 0
        self.epoch = 1
        self.fill(self.x)

    def _random(self, limit):
        self.random = (109 * self.random + 1021) & 65535
        return (self.random >> 4) * limit // UNIT

    def fill(self, x):
        """Extend the sky beyond x without replacing a planet near the comet."""
        while self.last is None or self.last.x < x + self.ahead:
            planet = self.planets[self.count % PLANETS]
            if planet.index >= 0 and planet.x + planet.ring >= x - 4 * UNIT:
                return
            self._place(planet)
            self.last = planet
            self.count += 1

    def _place(self, planet):
        index = self.count
        previous = self.last
        if index < len(TUTORIAL):
            planet.x, planet.y, planet.kind = TUTORIAL[index]
        else:
            planet.kind = self._random(len(RADII))
            planet.y = (15 * HEIGHT + 99) // 100 + self._random(7 * HEIGHT // 10)
        planet.radius = RADII[planet.kind]
        planet.ring = RINGS[planet.kind] + ring_bonus(index)
        if index >= len(TUTORIAL):
            minimum = WIDE_MIN_GAP if index >= 40 else MIN_GAP + ring_bonus(index - 1)
            maximum = WIDE_MAX_GAP if index >= 40 else MAX_GAP
            gap = minimum + self._random(maximum - minimum)
            # Every centre beyond this pair is at least one maximum ring
            # radius outside the lane's x span. Use y separation within the pair.
            clear = previous.ring + planet.ring + RING_CLEARANCE
            dy = abs(planet.y - previous.y)
            if dy < clear:
                # The largest early pairs exceed the 32-bit small-int limit
                # when squared. Round outward before taking the root.
                half_clear, half_dy = (clear + 1) // 2, dy // 2
                gap = max(gap, 2 * _sqrt(half_clear * half_clear - half_dy * half_dy) + 2)
            planet.x = previous.x + gap
        planet.index = index
        planet.visited = 0
        planet.moon_rate = 0
        if index >= 20 and self._random(100) < 32:
            planet.moon_angle = self._random(65536)
            planet.moon_rate = 348 if index >= 40 and planet.kind == LAVA else 156
            planet.move_moon()
            planet.previous_moon_x, planet.previous_moon_y = planet.moon_x, planet.moon_y
        self._scatter(planet, previous)

    def _scatter(self, planet, previous):
        edge = 0
        dx, dy = planet.x, 0
        if previous is not None:
            edge = previous.ring
            dx, dy = planet.x - previous.x, planet.y - previous.y
        # Halve the inputs so their squares stay small integers on a 32-bit port.
        half_x, half_y = dx >> 1, dy >> 1
        length = 2 * _sqrt(half_x * half_x + half_y * half_y)
        dx, dy = dx * UNIT // length, dy * UNIT // length
        offset = DEMO_CLEARANCE + planet.radius
        if previous is not None:
            offset = max(offset, DEMO_CLEARANCE + previous.radius)
        if previous is None:
            offset = planet.y - HEIGHT // 2
        elif min(planet.y, previous.y) - dx * offset // UNIT < UNIT // 2:
            offset = -offset
        incoming = max(0, length - planet.ring - edge)
        spread = (planet.ring + planet.radius) // 2
        i = 0
        while i < len(planet.motes):
            mote = planet.motes[i]
            if i < 2:
                along = planet.ring + (i + 1) * incoming // 3
                mote.x = planet.x + (dy * offset - dx * along) // UNIT
                mote.y = planet.y - (dx * offset + dy * along) // UNIT
            else:
                c, s = _MOTE_ARC[i - 2]
                mote.x = planet.x + ((dy * c + dx * s) // UNIT) * spread // UNIT
                mote.y = planet.y + ((dy * s - dx * c) // UNIT) * spread // UNIT
            mote.live = True
            i += 1

    def _catch(self, planet, dx, dy, distance):
        self.orbit = planet
        self.radius = distance
        self.radial_x, self.radial_y = dx, dy
        self.phase = 0
        self.speed = _sqrt(self.vx * self.vx + self.vy * self.vy)
        self.turn = 1 if dx * self.vy - dy * self.vx >= 0 else -1
        self.angular_step = self.turn * (self.speed * 10430 // distance)
        self.glow = FULL_GLOW
        if planet.visited == self.epoch:
            self.epoch += 1
            self.chain = 0
        self.chain += 1
        planet.visited = self.epoch
        self.events |= CATCH

    def step(self, elapsed, held):
        """Take fixed-point elapsed time and return the portion played.

        Collisions and the demo pilot run on the original rule ticks. The
        fraction between ticks interpolates the two completed poses for draw.
        A demo passes None so its button is sampled on each rule tick.
        """
        self.events = 0
        if self.reason or elapsed <= 0:
            return 0
        elapsed = min(elapsed, MAX_ELAPSED)
        pending = self.fraction + elapsed
        while pending >= TICK:
            pending -= TICK
            self._advance(self.demo_held() if held is None else held)
            if self.reason:
                self.fraction = TICK
                return elapsed - pending
        self.fraction = pending
        return elapsed

    def _advance(self, held):
        self.previous_x, self.previous_y, self.previous_dawn = self.x, self.y, self.dawn
        if self.orbit is not None and not held:
            self.departed = self.orbit
            self.orbit = None
            self.events |= RELEASE
        if self.orbit is None and held:
            for planet in self.planets:
                if planet.index < 0:
                    continue
                dx, dy = self.x - planet.x, self.y - planet.y
                ring = planet.ring
                if abs(dx) <= ring and abs(dy) <= ring:
                    d2 = dx * dx + dy * dy
                    hit = hit_radius(planet.radius)
                    if hit * hit < d2 <= ring * ring:
                        self._catch(planet, dx, dy, _sqrt(d2))
                        break
        if self.orbit is None:
            self.x += self.vx
            self.y += self.vy
            self.glow -= 1
        else:
            self.phase = (self.phase + self.angular_step) & 65535
            c, s = sine(self.phase + 16384), sine(self.phase)
            dx = (self.radial_x * c - self.radial_y * s) // UNIT
            dy = (self.radial_x * s + self.radial_y * c) // UNIT
            self.x = self.orbit.x + dx
            self.y = self.orbit.y + dy
            self.vx = (-dy * self.speed * self.turn + self.radius // 2) // self.radius
            self.vy = (dx * self.speed * self.turn + self.radius // 2) // self.radius

        self.twinkle = (self.twinkle + 1) % 40
        if not self.twinkle & 1:
            self.tail_x[self.tail_index], self.tail_y[self.tail_index] = self.x, self.y
            self.tail_index = (self.tail_index + 1) % TAIL

        self.furthest = max(self.furthest, self.x)
        self.dawn += min(218, 58 + self.furthest // 8000)
        if self.y < 0 or self.y > HEIGHT:
            self.reason = EDGE
        elif self.x - COMET_RADIUS <= self.dawn:
            self.reason = DAWN
        elif self.glow <= 0:
            self.reason = FIZZLE

        self.fill(self.x)
        for planet in self.planets:
            if planet.index < 0:
                continue
            if planet.moon_rate:
                planet.move_moon()
            if abs(self.x - planet.x) > 2 * MAX_RING + UNIT:
                continue
            if self._within(planet.x, planet.y, hit_radius(planet.radius)):
                self.reason = PLANET
                break
            if planet.moon_rate and self._within(planet.moon_x, planet.moon_y, hit_radius(MOON_RADIUS)):
                self.reason = MOON
                break
            for mote in planet.motes:
                if mote.live and self._within(mote.x, mote.y, UNIT // 4):
                    mote.live = False
                    self.dust += 5 * max(1, self.chain)
                    self.events |= MOTE
        self.score = self.furthest // UNIT * 10 + (self.furthest % UNIT) * 10 // UNIT + self.dust

    def aim(self, xs, ys):
        """Fill the fixed pool with points on the current release tangent."""
        if self.orbit is None:
            return 0
        i = 0
        while i < AIM_DOTS:
            ticks = 7 + 5 * i
            xs[i] = self.x + ticks * self.vx
            ys[i] = self.y + ticks * self.vy
            i += 1
        return AIM_DOTS

    def in_ring(self, planet):
        return self._within(planet.x, planet.y, planet.ring)

    def _within(self, x, y, radius):
        dx, dy = self.x - x, self.y - y
        return abs(dx) <= radius and abs(dy) <= radius and dx * dx + dy * dy <= radius * radius

    def demo_held(self):
        """Hold for the next ring and release when the tangent clears its body."""
        if self.orbit is None:
            planet = self.departed
            if planet is not None and self.in_ring(planet):
                return False
            # Near an edge, catch closer to the body to keep the orbit in the sky.
            for planet in self.planets:
                if planet.index < 0 or not self.in_ring(planet):
                    continue
                limit = max(planet.radius + DEMO_CLEARANCE, min(planet.y, HEIGHT - planet.y) - UNIT // 6)
                if limit >= planet.ring:
                    return True
                dx, dy = self.x - planet.x, self.y - planet.y
                return dx * dx + dy * dy <= limit * limit or dx * self.vx + dy * self.vy >= 0
            return True
        for planet in self.planets:
            if planet.index == self.orbit.index + 1:
                dx, dy = planet.x - self.x, planet.y - self.y
                if self.vx * dx + self.vy * dy <= 0:
                    return True
                impact = abs(self.vx * dy - self.vy * dx) // self.speed
                return not (planet.radius + DEMO_CLEARANCE < impact < planet.ring - RING_CLEARANCE)
        return True
