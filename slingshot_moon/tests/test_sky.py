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
from records import record_end
from sky import TICK, UNIT, Sky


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
            run.step(TICK, True)
            x, y = run.x - planet.x, run.y - planet.y
            assert run.orbit is planet
            assert abs(sqrt(x * x + y * y) - 2 * UNIT) < 5
            assert abs(sqrt(run.vx * run.vx + run.vy * run.vy) - speed) < 2
            assert turn * (x * run.vy - y * run.vx) > 0
            assert run.glow == sky.FULL_GLOW and not run.reason


def test_release():
    run, planet = caught(1)
    dt = TICK
    run.step(dt, True)
    x, y, vx, vy = run.x, run.y, run.vx, run.vy
    run.step(dt, False)
    assert run.orbit is None and run.events & sky.RELEASE
    assert abs(vx * (x - planet.x) + vy * (y - planet.y)) < run.radius
    assert run.x == x + vx and run.y == y + vy
    assert run.vx == vx and run.vy == vy and run.glow < sky.FULL_GLOW


def test_aim():
    xs, ys = [0] * 6, [0] * 6
    for turn in (-1, 1):
        run, _ = caught(turn)
        assert run.aim(xs, ys) == 0
        run.step(TICK, True)
        assert run.aim(xs, ys) == 6
        for i in range(6):
            ticks = 7 + i * 5
            assert xs[i] - run.x == run.vx * ticks
            assert ys[i] - run.y == run.vy * ticks
        run.step(4 * TICK, False)
        run.step(3 * TICK, False)
        assert run.x == xs[0] and run.y == ys[0] and run.aim(xs, ys) == 0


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
            clear = planet.ring + previous.ring + sky.RING_CLEARANCE
            assert length > clear, "missing clearance between rings"
            if planet.index >= 3:
                minimum, maximum = (3.839, 6) if planet.index < 40 else (4.799, 7.8)
                assert dx / UNIT >= minimum
                if dx / UNIT > maximum:
                    # Outward rounding keeps the large pairs in small integers.
                    assert (dx - 5) ** 2 + dy * dy <= clear * clear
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
        assert planet.ring >= UNIT + 8 * planet.radius // 5
        seen |= 1 << planet.kind
        run.fill(planet.x + 1)
    assert seen == 0b111111


def test_early_ring_ramp():
    run = Sky(17, ahead=0)
    previous = UNIT
    for i in range(30):
        planet = run.last
        bonus = planet.ring - (UNIT + 8 * planet.radius // 5)
        if i < 12:
            assert bonus == 2 * UNIT // 5
        elif i < 24:
            assert 0 < bonus < previous
        else:
            assert bonus == 0
        previous = bonus
        run.fill(planet.x + 1)


def test_forgiving_planet_hit():
    for held in (False, True):
        for margin in (-24, 24):
            run = Sky(17)
            planet = run.planets[0]
            hit = 85 * planet.radius // 100 + sky.COMET_RADIUS
            run.x = planet.x - hit - margin - (0 if held else run.vx)
            run.y = planet.y
            if held:
                run.vx, run.vy = 0, sky.SPEED
            run.step(TICK, held)
            assert run.reason == (sky.PLANET if margin < 0 else 0)
            assert bool(run.orbit) == (held and margin > 0)


def test_forgiving_moon_hit():
    for margin in (-16, 16):
        run = Sky(17)
        planet = run.planets[0]
        planet.moon_rate = 1
        planet.move_moon()
        hit = 85 * sky.MOON_RADIUS // 100 + sky.COMET_RADIUS
        run.x = planet.moon_x + hit + margin - run.vx
        run.y = planet.moon_y
        run.step(TICK, False)
        assert run.reason == (sky.MOON if margin < 0 else 0)


def test_ringed_decoration():
    run = Sky(17)
    planet = run.planets[0]
    assert planet.kind == sky.RINGED
    # Fly inside the decorative rings, then just inside the solid hit radius.
    for margin, reason in ((UNIT // 5, 0), (-1, sky.PLANET)):
        run.x = planet.x - (85 * planet.radius // 100 + sky.COMET_RADIUS) - run.vx - margin
        run.y = planet.y
        run.step(TICK, False)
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
    run.step(TICK, True)
    assert run.reason == sky.PLANET


def test_moon():
    run = Sky(17)
    planet = run.planets[0]
    planet.moon_rate = 156
    planet.move_moon()
    run.x, run.y = planet.moon_x, planet.moon_y
    run.step(TICK, False)
    assert run.reason == sky.MOON


def test_edge():
    for y in (-1, sky.HEIGHT + 1):
        run = Sky(17)
        run.y = y
        run.step(TICK, False)
        assert run.reason == sky.EDGE


def test_fizzle():
    run = Sky(17)
    run.glow = 1
    run.step(TICK, False)
    assert run.reason == sky.FIZZLE


def test_dawn():
    run = Sky(17)
    run.dawn = run.x
    run.step(TICK, False)
    assert run.reason == sky.DAWN


def test_glow_duration():
    run = Sky(17)
    assert run.glow == 420
    run.vx = 0
    run.dawn = -100 * UNIT
    for _ in range(69):
        run.step(6 * TICK, False)
    run.step(5 * TICK, False)
    assert run.glow == 1 and not run.reason
    run.step(TICK, False)
    assert run.glow == 0 and run.reason == sky.FIZZLE


def test_dawn_acceleration():
    for distance, speed in ((0, 58), (20, 68), (100, 109), (1000, 218)):
        run = Sky(17)
        start = run.dawn
        assert start == -16 * UNIT // 10
        run.furthest = distance * UNIT
        run.step(TICK, False)
        assert run.dawn - start == speed


def test_end_tally():
    saved = {"best": 341, "still_here": True}
    assert not record_end(saved, 0, 900)
    for reason in (sky.PLANET, sky.MOON, sky.EDGE, sky.FIZZLE, sky.DAWN):
        assert not record_end(saved, reason, 100)
    assert record_end(saved, sky.EDGE, 342)
    assert not record_end(saved, sky.EDGE, 342)
    assert saved == {
        "best": 342, "still_here": True,
        "ends": {"planet": 1, "moon": 1, "edge": 3, "fizzle": 1, "dawn": 1},
    }


def test_chain_and_score():
    run = Sky(17)
    for index, chain in ((0, 1), (1, 2), (0, 1)):
        planet = run.planets[index]
        radius = (planet.radius + sky.COMET_RADIUS + planet.ring) // 2
        run.x, run.y = planet.x, planet.y - radius
        run.orbit = None
        run.step(TICK, True)
        assert run.chain == chain and run.events & sky.CATCH
    mote = run.planets[0].motes[0]
    mote.x, mote.y = run.x, run.y
    dust = run.dust
    run.step(TICK, True)
    assert not mote.live and run.dust == dust + 5
    assert run.score == run.furthest * 10 // UNIT + run.dust



def test_fractional_pose():
    run = Sky(17)
    first = run.planets[0]
    first.moon_rate = 156
    first.move_moon()
    moon_y = first.moon_y
    start_dawn = run.dawn
    run.step(TICK, False)
    for i in range(1, 4):
        run.step(TICK // 4, False)
        assert run.fraction == i * TICK // 4
        assert sky.interpolate(run.previous_x, run.x, run.fraction) == sky.SPEED * i // 4
        assert sky.interpolate(run.previous_dawn, run.dawn, run.fraction) == start_dawn + 58 * i // 4
        assert first.previous_moon_y == moon_y
        assert sky.interpolate(moon_y, first.moon_y, run.fraction) == moon_y + (first.moon_y - moon_y) * i // 4
    assert run.twinkle == 1 and run.tail_index == 0
    run.step(TICK // 4, False)
    assert run.twinkle == 2 and run.tail_index == 1 and run.tail_x[0] == 2 * sky.SPEED


def test_stall_clamp():
    run = Sky(17)
    assert run.step(0, False) == 0 and not run.x
    played = run.step(sky.SECOND, False)
    assert played == 6 * TICK and run.x == 6 * sky.SPEED
    assert run.glow == sky.FULL_GLOW - 6


def test_mote_at_15_fps():
    run = Sky(17)
    first = run.planets[0]
    mote = first.motes[0]
    mote.x = 2 * sky.SPEED
    mote.y = run.y + UNIT // 4 - 1
    assert not run._within(mote.x, mote.y, UNIT // 4)
    assert run.step(sky.SECOND // 15, False) == 4 * TICK
    assert run.x == 4 * sky.SPEED and not run.reason
    assert not mote.live and run.events & sky.MOTE and run.dust >= 5


def test_planet_at_15_fps():
    run = Sky(17)
    first = run.planets[0]
    hit = sky.hit_radius(first.radius)
    run.x = first.x - 2 * sky.SPEED
    run.y = first.y + hit - 1
    assert not run._within(first.x, first.y, hit)
    assert run.step(sky.SECOND // 15, False) == 2 * TICK
    assert run.reason == sky.PLANET and run.x == first.x


def _replay_state(run, fraction):
    x = sky.interpolate(run.previous_x, run.x, fraction)
    y = sky.interpolate(run.previous_y, run.y, fraction)
    dawn = sky.interpolate(run.previous_dawn, run.dawn, fraction)
    return (x, y, dawn, run.glow, run.reason, run.score, run.twinkle, tuple(run.tail_x), tuple(run.tail_y))


def _check_frame_rate(hundredths_fps):
    # End between rule ticks. The reference bypasses the frame clock and
    # executes the pilot and original rule ticks directly.
    total = 12 * sky.SECOND + 2 * TICK + TICK // 3
    reference = Sky(17)
    ticks, fraction = divmod(total, TICK)
    for _ in range(ticks):
        reference._advance(reference.demo_held())
        assert not reference.reason
    run = Sky(17)
    whole, increment = divmod(100 * sky.SECOND, hundredths_fps)
    carry = 0
    while total:
        extra, carry = divmod(carry + increment, hundredths_fps)
        elapsed = min(total, whole + extra)
        assert run.step(elapsed, None) == elapsed
        total -= elapsed
    assert run.fraction == fraction
    assert _replay_state(run, run.fraction) == _replay_state(reference, fraction)


def test_60_fps():
    _check_frame_rate(6000)


def test_45_15_fps():
    _check_frame_rate(4515)


def test_22_6_fps():
    _check_frame_rate(2260)


def test_15_fps():
    _check_frame_rate(1500)

def test_step_heap():
    import gc

    if sys.implementation.name != "micropython":
        import pytest

        pytest.skip("MicroPython heap counters")
    run = Sky(17, ahead=12 * UNIT)
    before = after = catches = releases = furthest = 0
    times = (TICK, 100 * sky.SECOND // 4515, 10 * sky.SECOND // 226, 4 * TICK, sky.MAX_ELAPSED + 17)
    xs, ys = [0] * 6, [0] * 6
    gc.collect()
    gc.disable()
    try:
        before = gc.mem_alloc()
        remaining = 2000
        while remaining:
            if run.reason:
                furthest = max(furthest, run.count)
                run.reset(17)
            run.step(times[remaining % len(times)], None)
            run.aim(xs, ys)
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
    test_orbit, test_release, test_aim, test_layout, test_six_kinds, test_early_ring_ramp,
    test_ringed_decoration, test_forgiving_planet_hit, test_forgiving_moon_hit,
    test_seed, test_planet, test_moon, test_edge, test_fizzle, test_dawn,
    test_glow_duration, test_dawn_acceleration, test_end_tally, test_chain_and_score,
    test_fractional_pose, test_stall_clamp, test_mote_at_15_fps, test_planet_at_15_fps,
    test_60_fps, test_45_15_fps, test_22_6_fps, test_15_fps, test_step_heap,
)
