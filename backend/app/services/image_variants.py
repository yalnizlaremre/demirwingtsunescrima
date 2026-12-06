"""Yuklenen fotograflarin kucultulmus kopyalari.

Her gorsel icin uploads klasorunde iki WebP kopya tutulur:
  <ad>__thumb.webp  (en uzun kenar 480 px)  -> galeri/kucuk kartlar
  <ad>__large.webp  (en uzun kenar 1600 px) -> anasayfa slayti, buyutulmus gorunum
Orijinal dosyaya dokunulmaz. Kopya uretilemezse (Pillow yok, bozuk dosya vb.)
sessizce atlanir; site orijinal dosyayi kullanmaya devam eder.
"""
import logging
import os

from app.config import settings

logger = logging.getLogger(__name__)

VARIANTS = {"thumb": 480, "large": 1600}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MARKER = "__"


def variant_name(filename: str, kind: str) -> str:
    return f"{os.path.splitext(os.path.basename(filename))[0]}{MARKER}{kind}.webp"


def variant_url(filename: str | None, kind: str) -> str | None:
    """Kopya diskte varsa /uploads/... adresini dondurur, yoksa None."""
    if not filename:
        return None
    name = variant_name(filename, kind)
    if os.path.isfile(os.path.join(settings.UPLOAD_DIR, name)):
        return f"/uploads/{name}"
    return None


def variant_urls(filename: str | None) -> dict:
    return {f"{kind}_url": variant_url(filename, kind) for kind in VARIANTS}


def make_variants(path: str) -> None:
    """Verilen orijinal gorsel icin eksik kopyalari uretir."""
    if os.path.splitext(path)[1].lower() not in IMAGE_EXTS or MARKER in os.path.basename(path):
        return
    try:
        from PIL import Image, ImageOps
    except ImportError:  # pragma: no cover - Pillow kurulu degilse
        return
    folder = os.path.dirname(path)
    try:
        with Image.open(path) as src:
            src = ImageOps.exif_transpose(src)
            if src.mode not in ("RGB", "RGBA"):
                src = src.convert("RGBA" if "transparency" in src.info else "RGB")
            for kind, size in VARIANTS.items():
                target = os.path.join(folder, variant_name(path, kind))
                if os.path.exists(target):
                    continue
                img = src.copy()
                img.thumbnail((size, size))
                tmp = f"{target}.{os.getpid()}.tmp"
                img.save(tmp, "WEBP", quality=80, method=4)
                os.replace(tmp, target)
    except Exception as exc:  # bozuk/okunamayan dosya
        logger.warning("Gorsel kopyasi uretilemedi (%s): %s", path, exc)


def remove_variants(filename: str | None) -> None:
    if not filename:
        return
    for kind in VARIANTS:
        p = os.path.join(settings.UPLOAD_DIR, variant_name(filename, kind))
        if os.path.exists(p):
            os.remove(p)


def backfill(upload_dir: str | None = None) -> int:
    """Kopyasi olmayan tum gorseller icin kopya uretir (uygulama acilisinda)."""
    upload_dir = upload_dir or settings.UPLOAD_DIR
    if not os.path.isdir(upload_dir):
        return 0
    count = 0
    for name in os.listdir(upload_dir):
        path = os.path.join(upload_dir, name)
        if not os.path.isfile(path) or MARKER in name:
            continue
        if os.path.splitext(name)[1].lower() not in IMAGE_EXTS:
            continue
        if all(os.path.exists(os.path.join(upload_dir, variant_name(name, k))) for k in VARIANTS):
            continue
        make_variants(path)
        count += 1
    return count
