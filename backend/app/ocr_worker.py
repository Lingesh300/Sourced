"""Run bounded English OCR in an isolated process."""
import io
import sys
from importlib.resources import files
from pathlib import Path

from PIL import Image
from tesserocr import PyTessBaseAPI

def main():
    data = Path(str(files("sourced_ocr_data").joinpath("eng.traineddata")))
    with Image.open(io.BytesIO(sys.stdin.buffer.read())) as image, PyTessBaseAPI(path=str(data.parent), lang="eng") as api:
        api.SetImage(image)
        sys.stdout.buffer.write(api.GetUTF8Text().encode("utf-8"))

if __name__ == "__main__":
    main()
