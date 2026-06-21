"""Smoke test del servicio MinerU2.5-Pro.

Convierte la primera página de un PDF (o una imagen) a bloques estructurados y
luego a Markdown, usando el backend http-client de mineru-vl-utils contra el
servidor vLLM levantado con docker-compose.

Dependencias del cliente:
    pip install "mineru-vl-utils" pillow python-dotenv pymupdf
"""

import os
import sys

from dotenv import load_dotenv
from PIL import Image

from mineru_vl_utils import MinerUClient
from mineru_vl_utils.post_process import json2md

load_dotenv()

SERVER = os.getenv("MINERU_SERVER", "http://localhost:8003")
MODEL = "MinerU2.5-Pro"

client = MinerUClient(
    backend="http-client",
    server_url=SERVER,
    model_name=MODEL,
    image_analysis=False,  # True → analiza imágenes/charts dentro de la página
)


def load_page(path: str) -> Image.Image:
    """Carga una imagen, o rasteriza la primera página de un PDF a imagen."""
    if path.lower().endswith(".pdf"):
        import fitz  # pymupdf

        doc = fitz.open(path)
        pix = doc[0].get_pixmap(dpi=200)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return Image.open(path).convert("RGB")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python test.py /ruta/a/page.png|documento.pdf")
        sys.exit(1)

    page = load_page(sys.argv[1])
    blocks = client.two_step_extract(page)

    print("=== Bloques (JSON) ===")
    print(blocks)
    print("\n=== Markdown ===")
    print(json2md(blocks))
