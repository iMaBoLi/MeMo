"""Whether the place about to be clicked looks as it did when the click was recorded.

Only a tiny grey picture of the surroundings of the point is kept and compared.
"""

import base64

from memo.tools import control

PART = (0.16, 0.10)  # of the screen: the width and height compared
SIZE = (32, 20)
ALIKE = 14  # mean difference of the grey levels (0 to 255) still taken as the same


def take(image, x: int, y: int) -> str:
    """x and y on the 0 to 1000 grid."""
    from PIL import Image

    width, height = image.width * PART[0], image.height * PART[1]
    left = x * image.width / control.GRID - width / 2
    top = y * image.height / control.GRID - height / 2
    box = (round(left), round(top), round(left + width), round(top + height))
    part = image.crop(box).convert("L").resize(SIZE, Image.Resampling.BOX)
    return base64.b64encode(part.tobytes()).decode()


def alike(one: str, other: str) -> bool:
    a, b = base64.b64decode(one), base64.b64decode(other)
    return len(a) == len(b) > 0 and sum(abs(i - j) for i, j in zip(a, b)) / len(a) <= ALIKE
