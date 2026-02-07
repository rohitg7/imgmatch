import random
from io import BytesIO

from PIL import Image


def generate_embedding(image_bytes: bytes) -> list[float]:
    """
    Generate embedding from image bytes.

    TODO: Replace this with SigLIP 2 model when ready.
    For now, returns a random 768-dimensional vector for testing.
    """
    # Validate the image can be opened
    try:
        with Image.open(BytesIO(image_bytes)) as img:
            # Basic validation - ensure it's a valid image
            img.verify()
    except Exception as e:
        raise ValueError(f"Invalid image data: {e}")

    # Return dummy embedding - replace with actual SigLIP 2 later
    return [random.uniform(-1.0, 1.0) for _ in range(768)]
