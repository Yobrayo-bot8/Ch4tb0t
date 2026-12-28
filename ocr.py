"""Optional local OCR for user-provided screenshots. OCR is not visual fact verification."""
from pathlib import Path
import pytesseract
from PIL import Image


def extract_image_text(path):
    path = Path(path)
    with Image.open(path) as image:
        image = image.convert("RGB")
        return pytesseract.image_to_string(image).strip()
