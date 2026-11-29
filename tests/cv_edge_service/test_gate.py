"""Direction detection and debouncing, driven by hand-written (mock YOLO) detections."""

import pytest

from services.cv_edge_service.gate import (
    CrossingEvent,
    Detection,
    GateCounter,
    GateLine,
    Point,
)

FPS = 10.0
# Horizontal gate across the middle of the frame, drawn left to right: driving up
# (from the bottom half to the top half) is an entry.
GATE = GateLine(Point(0.1, 0.5), Point(0.9, 0.5))
CAR, PERSON, TRUCK = 2, 0, 7


def car(track_id: int | None, x: float, y: float, conf: float = 0.9, cls: int = CAR) -> Detection:
    return Detection(track_id, cls, conf, (x - 0.05, y - 0.05, x + 0.05, y + 0.05))


def drive(
    counter: GateCounter, path: list[list[Detection]], start_frame: int = 0
) -> list[CrossingEvent]:
    events: list[CrossingEvent] = []
    for i, dets in enumerate(path, start=start_frame):
        events += counter.update(i, i / FPS, dets)
    return events


def straight(track_id: int, x: float, ys: list[float], **kw) -> list[list[Detection]]:  # type: ignore[no-untyped-def]
    return [[car(track_id, x, y, **kw)] for y in ys]


UP = [0.9, 0.8, 0.7, 0.6, 0.4, 0.3, 0.2, 0.1]
DOWN = list(reversed(UP))


def test_driving_up_across_the_line_is_one_entry():
    events = drive(GateCounter(GATE), straight(1, 0.5, UP))
    assert [e.type for e in events] == ["entered"]
    assert events[0].track_id == 1 and events[0].confidence == 0.9


def test_driving_down_is_an_exit():
    events = drive(GateCounter(GATE), straight(1, 0.5, DOWN))
    assert [e.type for e in events] == ["exited"]


def test_invert_swaps_the_directions():
    gate = GateLine(GATE.a, GATE.b, invert=True)
    assert [e.type for e in drive(GateCounter(gate), straight(1, 0.5, UP))] == ["exited"]
    assert [e.type for e in drive(GateCounter(gate), straight(2, 0.5, DOWN))] == ["entered"]


def test_line_drawn_right_to_left_flips_the_sides():
    gate = GateLine(GATE.b, GATE.a)
    assert [e.type for e in drive(GateCounter(gate), straight(1, 0.5, UP))] == ["exited"]


def test_vertical_gate():
    # Drawn top to bottom: its right-hand side is the left of the screen, so left-to-right
    # driving is an entry.
    gate = GateLine(Point(0.5, 0.0), Point(0.5, 1.0))
    path = [[car(1, x, 0.5)] for x in (0.1, 0.2, 0.3, 0.7, 0.8, 0.9)]
    assert [e.type for e in drive(GateCounter(gate), path)] == ["entered"]


def test_each_car_counts_once_and_cars_are_independent():
    frames = [[car(1, 0.3, y1), car(2, 0.7, y2)] for y1, y2 in zip(UP, DOWN, strict=True)]
    events = drive(GateCounter(GATE), frames)
    assert sorted((e.track_id, e.type) for e in events) == [(1, "entered"), (2, "exited")]


def test_jitter_on_the_line_is_not_counted():
    ys = [0.8, 0.7, 0.51, 0.49, 0.51, 0.49, 0.505, 0.495, 0.51, 0.7, 0.8]
    assert drive(GateCounter(GATE), straight(1, 0.5, ys)) == []


def test_a_single_flicker_frame_is_not_a_crossing():
    ys = [0.8, 0.7, 0.6, 0.4, 0.6, 0.7, 0.8]  # one frame on the far side, then back
    assert drive(GateCounter(GATE, confirm_frames=2), straight(1, 0.5, ys)) == []


def test_bounce_back_within_the_cooldown_is_held_until_it_settles():
    counter = GateCounter(GATE, cooldown_s=2.0)
    # In, then straight back out after 0.4 s: the exit waits for the cooldown and is only
    # emitted because the car stays out.
    ys = [0.8, 0.7, 0.3, 0.2, 0.7, 0.8] + [0.8] * 30
    events = drive(counter, straight(1, 0.5, ys))
    assert [e.type for e in events] == ["entered", "exited"]
    assert events[1].video_time_s - events[0].video_time_s >= 2.0


def test_bounce_that_returns_inside_during_the_cooldown_counts_once():
    ys = [0.8, 0.7, 0.3, 0.2, 0.7, 0.8, 0.3, 0.2] + [0.2] * 30
    events = drive(GateCounter(GATE, cooldown_s=2.0), straight(1, 0.5, ys))
    assert [e.type for e in events] == ["entered"]


def test_low_confidence_detections_are_ignored():
    events = drive(GateCounter(GATE, min_confidence=0.5), straight(1, 0.5, UP, conf=0.3))
    assert events == []


def test_only_vehicle_classes_count():
    assert drive(GateCounter(GATE), straight(1, 0.5, UP, cls=PERSON)) == []
    assert [e.type for e in drive(GateCounter(GATE), straight(2, 0.5, UP, cls=TRUCK))] == [
        "entered"
    ]


def test_untracked_detections_are_ignored():
    frames = [[car(None, 0.5, y)] for y in UP]
    assert drive(GateCounter(GATE), frames) == []


def test_crossing_beside_the_gate_segment_is_not_counted():
    # the line spans x 0.1..0.9; this car drives up at x = 0.98
    assert drive(GateCounter(GATE), straight(1, 0.98, UP)) == []


def test_a_car_first_seen_past_the_line_is_not_counted():
    assert drive(GateCounter(GATE), straight(1, 0.5, [0.3, 0.2, 0.1])) == []


def test_lost_tracks_are_forgotten():
    counter = GateCounter(GATE, max_missing_frames=5)
    drive(counter, straight(1, 0.5, [0.8, 0.7]))
    drive(counter, [[]] * 10, start_frame=2)
    # The id comes back on the other side: a new track, so no guess about where it came from.
    assert drive(counter, straight(1, 0.5, [0.3, 0.2]), start_frame=12) == []


def test_events_have_unique_ids():
    frames = [[car(1, 0.3, y1), car(2, 0.6, y1)] for y1 in UP]
    events = drive(GateCounter(GATE), frames)
    assert len(events) == 2 and events[0].event_id != events[1].event_id


def test_degenerate_line_is_rejected():
    with pytest.raises(ValueError):
        GateLine(Point(0.5, 0.5), Point(0.5, 0.5))
