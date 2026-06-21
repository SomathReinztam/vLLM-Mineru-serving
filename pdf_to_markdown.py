"""Convierte un PDF de `_docs/example` a Markdown usando el servicio remoto
MinerU2.5-Pro y guarda el resultado en el mismo directorio.

Se ejecuta desde tu PC; el cómputo ocurre en el servidor con GPUs
(AI_TEAM_SERVER). El script solo rasteriza las páginas, las envía y arma el .md.

Uso:
    python pdf_to_markdown.py documento.pdf
    python pdf_to_markdown.py documento.pdf --dpi 200 --image-analysis

Dependencias (en tu PC):
    pip install "mineru-vl-utils" pillow python-dotenv pymupdf
"""

import argparse
import os
from pathlib import Path

import fitz  # pymupdf
from dotenv import load_dotenv
from PIL import Image

from mineru_vl_utils import MinerUClient
from mineru_vl_utils.post_process import json2md

from strip_base64 import convert_base64_images

load_dotenv()

# Host del servidor con GPUs. El servicio vLLM expone el puerto 8003.
DEFAULT_SERVER = os.getenv("MINERU_SERVER") or f"{os.getenv('AI_TEAM_SERVER', 'http://10.8.0.11')}:8003"
MODEL = "MinerU2.5-Pro"
DOCS_DIR = Path(__file__).parent / "_docs" / "example"


def pdf_to_images(pdf_path: Path, dpi: int) -> list[Image.Image]:
    """Rasteriza cada página del PDF a una imagen RGB."""
    doc = fitz.open(pdf_path)
    pages = []
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    return pages


# Bloques que MinerU detecta como figura pero NO embebe (gráficas, imágenes
# sueltas). Los recortamos nosotros de la página rasterizada.
FIGURE_TYPES = {"image", "chart"}


def save_page_figures(result, page_image, image_dir, rel_prefix, first_index, label="figura"):
    """Recorta los bloques chart/image de una página, los guarda como PNG y deja
    en su `content` una referencia ![label](rel/archivo). Devuelve cuántos guardó.

    MinerU conserva estos bloques con su bbox aunque no extraiga la imagen, así
    que el recorte funciona con o sin --image-analysis.
    """
    width, height = page_image.size
    saved = 0
    for block in result:
        if block.get("type") not in FIGURE_TYPES:
            continue
        x1, y1, x2, y2 = block["bbox"]
        box = (int(x1 * width), int(y1 * height), int(x2 * width), int(y2 * height))
        crop = page_image.crop(box)
        if crop.width < 1 or crop.height < 1:
            continue
        fname = f"figura_{first_index + saved:03d}.png"
        crop.save(image_dir / fname)
        rel = f"{rel_prefix}/{fname}" if rel_prefix else fname
        block["content"] = f"![{label}]({rel})"
        saved += 1
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="PDF (_docs/example) → Markdown vía MinerU2.5-Pro")
    parser.add_argument("pdf", help="Nombre del PDF dentro de _docs/example (p.ej. documento.pdf)")
    parser.add_argument("--dpi", type=int, default=200, help="Resolución de rasterizado (default 200)")
    parser.add_argument("--server", default=DEFAULT_SERVER, help=f"URL del servidor (default {DEFAULT_SERVER})")
    parser.add_argument("--image-analysis", action="store_true", help="Analiza imágenes/charts dentro de la página")
    parser.add_argument("--concurrency", type=int, default=64, help="Páginas enviadas en paralelo (default 64)")
    parser.add_argument("--keep-images", action="store_true",
                        help="Conserva las imágenes base64 embebidas (por defecto se eliminan)")
    parser.add_argument("--placeholder", nargs="?", const="[imagen]", default="",
                        help='Guarda las imágenes en <nombre>_images/ y las enlaza usando este texto '
                             'como alt. Sin valor usa "[imagen]". Sin el flag, se eliminan sin guardar.')
    parser.add_argument("--no-figures", action="store_true",
                        help="No recortar las gráficas/imágenes a archivos (por defecto sí se guardan y referencian)")
    args = parser.parse_args()

    # Acepta tanto "documento.pdf" como una ruta; siempre resuelve en _docs/example.
    pdf_path = DOCS_DIR / Path(args.pdf).name
    if not pdf_path.exists():
        raise SystemExit(f"No se encontró el PDF: {pdf_path}")

    client = MinerUClient(
        backend="http-client",
        server_url=args.server,
        model_name=MODEL,
        image_analysis=args.image_analysis,
        max_concurrency=args.concurrency,
    )

    pages = pdf_to_images(pdf_path, args.dpi)
    print(f"Procesando '{pdf_path.name}' ({len(pages)} páginas) contra {args.server} "
          f"con concurrencia {args.concurrency} ...")

    # batch_two_step_extract envía todas las páginas en paralelo (hasta
    # max_concurrency); vLLM las agrupa en GPU con continuous batching.
    results = client.batch_two_step_extract(pages)

    out_path = pdf_path.with_suffix(".md")
    image_dir = out_path.parent / f"{out_path.stem}_images"

    # 1) Figuras (chart/image): MinerU las detecta pero no las embebe. Las
    #    recortamos de la página, las guardamos como archivo y las referenciamos.
    if not args.no_figures:
        image_dir.mkdir(parents=True, exist_ok=True)
        total = 0
        for page_image, result in zip(pages, results):
            total += save_page_figures(result, page_image, image_dir, image_dir.name, total + 1)
        if total:
            print(f"{total} figuras (gráficas/imágenes) guardadas en {image_dir}/ y referenciadas.")

    md = "\n\n".join(json2md(blocks) for blocks in results)

    # 2) Imágenes base64 embebidas (p.ej. dentro de tablas). Salvo --keep-images:
    #    con --placeholder se extraen a <nombre>_images/ y se enlazan; sin él se
    #    eliminan sin dejar rastro.
    if not args.keep_images:
        if args.placeholder:
            md, n = convert_base64_images(
                md, placeholder=args.placeholder, image_dir=image_dir, rel_prefix=image_dir.name
            )
            if n:
                print(f"{n} imágenes base64 guardadas en {image_dir}/ y enlazadas.")
        else:
            md, n = convert_base64_images(md)
            if n:
                print(f"Eliminadas {n} imágenes base64 embebidas.")

    out_path.write_text(md, encoding="utf-8")
    print(f"\n✅ Markdown guardado en: {out_path}")


if __name__ == "__main__":
    main()
