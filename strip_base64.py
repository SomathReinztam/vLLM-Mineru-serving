"""Elimina imágenes embebidas en base64 (data URIs) de un Markdown.

Las páginas con figuras/fotos llegan como
    <img src="data:image/jpeg;base64,....">           (HTML)
    ![alt](data:image/png;base64,....)                (Markdown)
y el base64 ocupa muchísimo espacio. Este módulo las quita (o las sustituye por
un placeholder) dejando intacto el resto del Markdown.

Uso:
    python strip_base64.py _docs/example/estudio.md              # → estudio.clean.md
    python strip_base64.py _docs/example/estudio.md --in-place   # sobrescribe
    python strip_base64.py _docs/example/estudio.md --placeholder "[imagen]"
"""

import argparse
import re
from pathlib import Path

# <img ... src="data:image/...;base64,...."> (HTML) y ![alt](data:image/...) (MD).
# El base64 no contiene comillas ni ')', así que [^"] / [^)] cortan justo al final.
_HTML_IMG = re.compile(r'<img[^>]*\bsrc=["\']data:image/[^"\']*["\'][^>]*>', re.IGNORECASE)
_MD_IMG = re.compile(r'!\[[^\]]*\]\(\s*data:image/[^)]*\)', re.IGNORECASE)


def strip_base64_images(md: str, placeholder: str = "") -> tuple[str, int]:
    """Devuelve (markdown_limpio, nº de imágenes base64 eliminadas)."""
    count = 0

    def repl(_match: re.Match) -> str:
        nonlocal count
        count += 1
        return placeholder

    md = _HTML_IMG.sub(repl, md)
    md = _MD_IMG.sub(repl, md)
    return md, count


def main() -> None:
    parser = argparse.ArgumentParser(description="Quita imágenes base64 de un Markdown")
    parser.add_argument("md", help="Ruta al archivo .md")
    parser.add_argument("--in-place", action="store_true", help="Sobrescribe el archivo original")
    parser.add_argument("--placeholder", default="", help='Texto que reemplaza cada imagen (default: nada)')
    args = parser.parse_args()

    path = Path(args.md)
    original = path.read_text(encoding="utf-8")
    cleaned, n = strip_base64_images(original, args.placeholder)

    out = path if args.in_place else path.with_suffix(".clean.md")
    out.write_text(cleaned, encoding="utf-8")

    saved = (len(original.encode("utf-8")) - len(cleaned.encode("utf-8"))) / 1024
    print(f"Eliminadas {n} imágenes base64 — {saved:.1f} KiB menos")
    print(f"Guardado en: {out}")


if __name__ == "__main__":
    main()
