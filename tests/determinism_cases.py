"""Components for the determinism check to run in its own processes."""

import os
import time

import numpy as np


def steady(x):
    return {"b": np.arange(x) / 3, "a": [x, None, float("nan"), {"p", "q", "r"}]}


def set_order(words):
    return list(set(words))


def reads_clock():
    return time.time()


def key_order(words):
    return {word: 1 for word in set(words)}


def process_id():
    return os.getpid()


def fails(x):
    raise ValueError("no good")


def opaque():
    return object()


def leaves_files():
    before = sorted(os.listdir("."))
    with open("left-behind", "w") as stream:
        stream.write("x")
    print("noise on standard output")
    return before


WORDS = [f"word{i}" for i in range(30)]


def cases():
    return {
        "steady": (steady, [{"x": 3}, {"x": 5}]),
        "set_order": (set_order, [{"words": ["one"]}, {"words": WORDS}]),
        "key_order": (key_order, [{"words": WORDS}]),
        "reads_clock": (reads_clock, [{}]),
        "process_id": (process_id, [{}]),
        "fails": (fails, [{"x": 1}]),
        "opaque": (opaque, [{}]),
        "leaves_files": (leaves_files, [{}]),
    }
