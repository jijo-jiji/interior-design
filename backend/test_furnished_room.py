"""A room with no kitchen yet but furniture along its walls: the AI is asked to clear
the furniture where the kitchen goes, instead of keeping it and squeezing the kitchen
around it ("Keep everything else exactly the same").

Run from the repo root:  python -m pytest backend/test_furnished_room.py
"""
import pytest
from fastapi import HTTPException

from backend import visualize as V

LOOK = ("flat_modern", "charcoal", "white_quartz", "matte_black", "")


def test_a_furnished_room_is_cleared_and_the_room_kept():
    p = V.build_prompt(*LOOK, mode="furnished", plan="Main wall, 2276 mm wide, left to right, lower: sink cabinet 900 mm")
    assert "take away the loose furniture" in p and "desks" in p
    assert "Lay it out as in this plan: Main wall, 2276 mm wide" in p
    assert V.KEEP_ROOM_SHELL in p and V.KEEP_ROOM not in p  # not told to keep everything, the desk included


def test_drawn_into_a_furnished_room_the_furniture_goes_too():
    p = V.build_prompt(*LOOK, mode="furnished", drawn=True)
    assert "Take away the furniture and clutter in front of the sketch" in p and V.KEEP_ROOM not in p


def test_an_empty_room_still_keeps_everything():
    p = V.build_prompt(*LOOK, mode="empty")
    assert V.KEEP_ROOM in p and "furniture" not in p


def test_an_unknown_mode_is_refused():
    with pytest.raises(HTTPException):
        V.build_prompt(*LOOK, mode="garden")
