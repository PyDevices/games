# SPDX-FileCopyrightText: 2026 Brad Barnett
#
# SPDX-License-Identifier: MIT
"""Check the sky on CPython and MicroPython with the same assertions."""

import sys
from math import sqrt

if sys.implementation.name == "cpython":
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sky
from sky import UNIT, Sky


def caught(turn):
    run = Sky(17)
    planet = run.planets[0]
    run.x, run.y = planet.x + 2 * UNIT, planet.y
    run.vx, run.vy = -82, turn * 157
    return run, planet


def test_orbit():
    for turn in (-1, 1):
        run, planet = caught(turn)
        speed = sqrt(run.vx * run.vx + run.vy * run.vy)
        run.glow = 1
        for _ in range(75):
            run.step(1, True)
            x, y = run.x - planet.x, run.y - planet.y
            assert run.orbit is planet
            assert abs(sqrt(x * x + y * y) - 2 * UNIT) < 5
            assert abs(sqrt(run.vx * run.vx + run.vy * run.vy) - speed) < 2
            assert turn * (x * run.vy - y * run.vx) > 0
            assert run.glow == sky.FULL_GLOW and not run.reason


def test_release():
    run, planet = caught(1)
    dt = 1
    run.step(dt, True)
    x, y, vx, vy = run.x, run.y, run.vx, run.vy
    run.step(dt, False)
    assert run.orbit is None and run.events & sky.RELEASE
    assert abs(vx * (x - planet.x) + vy * (y - planet.y)) < run.radius
    assert run.x == x + vx and run.y == y + vy
    assert run.vx == vx and run.vy == vy and run.glow < sky.FULL_GLOW


def segment_distance2(px, py, x, y, dx, dy):
    fraction = ((px - x) * dx + (py - y) * dy) / (dx * dx + dy * dy)
    fraction = max(0.0, min(fraction, 1.0))
    return (px - x - fraction * dx) ** 2 + (py - y - fraction * dy) ** 2


def test_layout():
    widened = 0
    for seed in range(17):
        run = Sky(seed, ahead=0)
        moons = 0
        for _ in range(150):
            previous = run.last
            run.fill(previous.x + 1)
            planet = run.last
            assert planet.index == previous.index + 1
            assert 1.8 <= planet.y / UNIT <= 10.2
            dx, dy = planet.x - previous.x, planet.y - previous.y
            length = sqrt(dx * dx + dy * dy)
            assert length > planet.ring + previous.ring, "overlapping neighbours"
            if planet.index >= 3:
                minimum, maximum = (3.839, 6) if planet.index < 40 else (4.799, 7.8)
                assert dx / UNIT >= minimum
                clear = planet.ring + previous.ring + sky.RING_CLEARANCE
                assert length > clear, "missing clearance between rings"
                if dx / UNIT > maximum:
                    # A wider gap must be needed to give the pair its clearance.
                    assert (dx - 1) ** 2 + dy * dy <= clear * clear
                    widened += 1
            sx = previous.x + dx * previous.ring / length
            sy = previous.y + dy * previous.ring / length
            gap = 1 - (previous.ring + planet.ring) / length
            for other in run.planets:
                if other.index < 0 or other is planet:
                    continue
                distance2 = (planet.x - other.x) ** 2 + (planet.y - other.y) ** 2
                assert distance2 > (planet.ring + other.ring) ** 2, "overlapping rings"
                if other is not previous:
                    clearance2 = segment_distance2(other.x, other.y, sx, sy, dx * gap, dy * gap)
                    assert clearance2 > other.ring ** 2, "blocked lane"
            if planet.moon_rate:
                moons += 1
                distance = sqrt((planet.moon_x - planet.x) ** 2 + (planet.moon_y - planet.y) ** 2)
                assert planet.index >= 20
                assert planet.radius + sky.MOON_RADIUS < distance < planet.ring - sky.MOON_RADIUS
        assert moons > 0
    assert widened > 0, "large pairs never widened the gap"


def test_six_kinds():
    run = Sky(17, ahead=0)
    seen = 0
    for _ in range(80):
        planet = run.last
        body = (170, 95, 110, 120, 80, 100)[planet.kind]
        assert abs(100 * planet.radius - body * UNIT) <= 50
        assert planet.ring == UNIT + 8 * planet.radius // 5
        seen |= 1 << planet.kind
        run.fill(planet.x + 1)
    assert seen == 0b111111


def test_ringed_decoration():
    run = Sky(17)
    planet = run.planets[0]
    assert planet.kind == sky.RINGED
    # Fly inside the decorative rings, then just inside the solid hit radius.
    for margin, reason in ((UNIT // 5, 0), (-1, sky.PLANET)):
        run.x = planet.x - planet.radius - sky.COMET_RADIUS - run.vx - margin
        run.y = planet.y
        run.step(1, False)
        assert run.reason == reason


def signature(seed):
    run = Sky(seed, ahead=0)
    result = []
    for _ in range(80):
        planet = run.last
        motes = tuple((mote.x, mote.y) for mote in planet.motes)
        result.append((planet.x, planet.y, planet.kind, planet.radius, planet.moon_rate, planet.moon_angle, motes))
        run.fill(planet.x + 1)
    return result


def test_seed():
    assert signature(17) == signature(17)
    assert signature(17) != signature(18)


def test_planet():
    run = Sky(17)
    planet = run.planets[0]
    run.x, run.y = planet.x - planet.radius, planet.y
    run.step(1, True)
    assert run.reason == sky.PLANET


def test_moon():
    run = Sky(17)
    planet = run.planets[0]
    planet.moon_rate = 156
    planet.move_moon()
    run.x, run.y = planet.moon_x, planet.moon_y
    run.step(1, False)
    assert run.reason == sky.MOON


def test_edge():
    for y in (-1, sky.HEIGHT + 1):
        run = Sky(17)
        run.y = y
        run.step(1, False)
        assert run.reason == sky.EDGE


def test_fizzle():
    run = Sky(17)
    run.glow = 1
    run.step(1, False)
    assert run.reason == sky.FIZZLE


def test_dawn():
    run = Sky(17)
    run.dawn = run.x
    run.step(1, False)
    assert run.reason == sky.DAWN


def test_chain_and_score():
    run = Sky(17)
    for index, chain in ((0, 1), (1, 2), (0, 1)):
        planet = run.planets[index]
        radius = (planet.radius + sky.COMET_RADIUS + planet.ring) // 2
        run.x, run.y = planet.x, planet.y - radius
        run.orbit = None
        run.step(1, True)
        assert run.chain == chain and run.events & sky.CATCH
    mote = run.planets[0].motes[0]
    mote.x, mote.y = run.x, run.y
    dust = run.dust
    run.step(1, True)
    assert not mote.live and run.dust == dust + 5
    assert run.score == run.furthest * 10 // UNIT + run.dust


def test_step_heap():
    import gc

    if sys.implementation.name != "micropython":
        import pytest

        pytest.skip("MicroPython heap counters")
    run = Sky(17, ahead=12 * UNIT)
    before = after = catches = releases = furthest = 0
    dt = 1
    gc.collect()
    gc.disable()
    try:
        before = gc.mem_alloc()
        remaining = 2000
        while remaining:
            if run.reason:
                furthest = max(furthest, run.count)
                run.reset(17)
            run.step(dt, run.demo_held())
            catches += bool(run.events & sky.CATCH)
            releases += bool(run.events & sky.RELEASE)
            remaining -= 1
        after = gc.mem_alloc()
    finally:
        gc.enable()
    assert catches > 3 and releases > 3 and max(furthest, run.count) > 5
    assert after == before, (before, after)
    print("2000 steps, %d catches, %d releases, %d bytes allocated" % (catches, releases, after - before))


CHECKS = (
    test_orbit, test_release, test_layout, test_six_kinds, test_ringed_decoration,
    test_seed, test_planet, test_moon,
    test_edge, test_fizzle, test_dawn, test_chain_and_score, test_step_heap,
)
