"""The one change tested in leftover_wood_test.ipynb: hide the old cabinets in the NEW
cabinet colour. Today's recipe (hide="blur") keeps the old colour in the blur, and the
AI sometimes paints side panels with it. Not used by the app."""
import io

import numpy as np
from PIL import Image

# The finish as a flat colour, for the finishes the bench uses.
FINISH_RGB = {"white_matte": (238, 238, 235), "navy": (38, 52, 96), "sage_green": (142, 158, 134)}


def tint_hidden(prepped: bytes, soft_mask: Image.Image, rgb: tuple) -> bytes:
    """Recolour the blurred area of _prep_mask's photo, keeping a softened light and shadow."""
    img = np.asarray(Image.open(io.BytesIO(prepped)).convert("RGB"), dtype=np.float32)
    inside = np.asarray(soft_mask) > 127
    light = img.mean(axis=2)
    shade = np.clip((light / max(light[inside].mean(), 1)) ** 0.35, 0.75, 1.0)[..., None]
    out = np.where(inside[..., None], np.clip(np.array(rgb, np.float32) * shade, 0, 255), img)
    buf = io.BytesIO()
    Image.fromarray(out.astype(np.uint8)).save(buf, format="PNG")
    return buf.getvalue()
