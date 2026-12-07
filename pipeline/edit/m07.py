"""The switch for loop build 5's stricter checks (R565 and the cold read's C2, K15, P3 gaps).

Off by default while module 06's last video finishes on the old behaviour; module 07's chain sets AIDV_M07_CHECKS=1.
"""
import os


def on() -> bool:
    return os.environ.get("AIDV_M07_CHECKS") == "1"
