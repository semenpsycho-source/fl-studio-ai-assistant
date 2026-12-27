import io
import base64
import datetime
import logging

import mss
from PIL import Image

from config import SCREENSHOTS_DIR

logger = logging.getLogger("fl_tutor.screen")


def capture_screen():
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    fname = SCREENSHOTS_DIR / ("shot_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".jpg")
    try:
        with open(fname, "wb") as f:
            f.write(buffer.getvalue())
    except Exception as e:
        logger.warning("save screenshot failed: %s", e)
        fname = None
    return encoded, (str(fname) if fname else None)
