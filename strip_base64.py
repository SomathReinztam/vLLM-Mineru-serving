"""Procesa imágenes embebidas en base64 (data URIs) dentro de un Markdown.

Las figuras/fotos llegan como
    <img src="data:image/jpeg;base64,....">           (HTML)
    ![alt](data:image/png;base64,....)                (Markdown)
y el base64 ocupa muchísimo espacio. Este módulo puede:

  - ELIMINARLAS (o sustituirlas por un texto placeholder), o
  - GUARDARLAS como archivos en una carpeta y reemplazar el base64 por un enlace
    relativo ![placeholder](carpeta/imagen_001.jpg) — el .md queda pequeño y las
    imágenes se conservan en disco.

Uso:
    python strip_base64.py doc.md                                  # → doc.clean.md (borra)
    python strip_base64.py doc.md --in-place                       # sobrescribe (borra)
    python strip_base64.py doc.md --in-place --placeholder "[imagen]"
    python strip_base64.py doc.md --in-place --save-images doc_images
"""

import argparse
import base64
import re
from pathlib import Path

# Extensión de archivo según el subtipo del data URI.
_EXT = {"jpeg": "jpg", "svg+xml": "svg"}

# Captura subtipo y datos base64, tanto en <img> HTML como en ![](...) Markdown.
# El base64 no contiene comillas ni ')', así que el cierre es inequívoco.
_HTML_IMG = re.compile(
    r'<img[^>]*\bsrc=["\']data:image/(?P<sub>[\w.+-]+);base64,(?P<data>[^"\']*)["\'][^>]*>',
    re.IGNORECASE,
)
_MD_IMG = re.compile(
    r'!\[[^\]]*\]\(\s*data:image/(?P<sub>[\w.+-]+);base64,(?P<data>[^)\s]*)\s*\)',
    re.IGNORECASE,
)


def convert_base64_images(md, placeholder="", image_dir=None, rel_prefix=""):
    """Reemplaza las imágenes base64 del markdown.

    - image_dir=None  → cada imagen se sustituye por `placeholder` (texto;
      vacío = se elimina sin rastro).
    - image_dir=ruta  → cada imagen se decodifica y se guarda como archivo en
      esa carpeta, y se sustituye por un enlace ![placeholder](rel_prefix/archivo).

    Devuelve (markdown, nº de imágenes).
    """
    if image_dir is not None:
        image_dir = Path(image_dir)
        image_dir.mkdir(parents=True, exist_ok=True)

    count = 0

    def replace(match: re.Match) -> str:
        nonlocal count
        count += 1
        if image_dir is None:
            return placeholder
        sub = match.group("sub").lower()
        ext = _EXT.get(sub, sub)
        data = re.sub(r"\s+", "", match.group("data"))
        fname = f"imagen_{count:03d}.{ext}"
        try:
            (image_dir / fname).write_bytes(base64.b64decode(data))
        except Exception:
            return placeholder  # base64 inválido → cae a placeholder / borrado
        rel = f"{rel_prefix}/{fname}" if rel_prefix else fname
        return f"![{placeholder or 'imagen'}]({rel})"

    md = _HTML_IMG.sub(replace, md)
    md = _MD_IMG.sub(replace, md)
    return md, count


def strip_base64_images(md, placeholder=""):
    """Compat: elimina (o sustituye por texto) las imágenes base64, sin guardarlas."""
    return convert_base64_images(md, placeholder=placeholder)


def main() -> None:
    parser = argparse.ArgumentParser(description="Procesa imágenes base64 de un Markdown")
    parser.add_argument("md", help="Ruta al archivo .md")
    parser.add_argument("--in-place", action="store_true", help="Sobrescribe el archivo original")
    parser.add_argument("--placeholder", default="", help='Texto/alt para cada imagen (default: nada)')
    parser.add_argument("--save-images", metavar="DIR",
                        help="Guarda las imágenes en DIR y las enlaza desde el .md (en vez de borrarlas)")
    args = parser.parse_args()

    path = Path(args.md)
    original = path.read_text(encoding="utf-8")
    cleaned, n = convert_base64_images(
        original,
        placeholder=args.placeholder,
        image_dir=args.save_images,
        rel_prefix=args.save_images or "",
    )

    out = path if args.in_place else path.with_suffix(".clean.md")
    out.write_text(cleaned, encoding="utf-8")

    saved = (len(original.encode("utf-8")) - len(cleaned.encode("utf-8"))) / 1024
    accion = f"guardadas en {args.save_images}/ y enlazadas" if args.save_images else "procesadas"
    print(f"{n} imágenes base64 {accion} — {saved:.1f} KiB menos")
    print(f"Guardado en: {out}")


if __name__ == "__main__":
    main()
