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


# 40 MP ustu gorseller kopyalanmaz (bellek: sunucu 4 GB, 2 worker). Normal telefon
# fotograflari 12-50 MP arasidir; daha buyukleri orijinal haliyle gosterilir.
MAX_PIXELS = 50_000_000


def make_variants(path: str) -> None:
    """Verilen orijinal gorsel icin eksik kopyalari uretir.

    Bellek icin: tam boy goruntunun kopyasi alinmaz; JPEG'ler `draft` ile daha
    kucuk okunur, once tek bir 1600 px kopya uretilir, kucuk kopya ondan turetilir."""
    if os.path.splitext(path)[1].lower() not in IMAGE_EXTS or MARKER in os.path.basename(path):
        return
    try:
        from PIL import Image, ImageOps
    except ImportError:  # pragma: no cover - Pillow kurulu degilse
        return
    folder = os.path.dirname(path)
    targets = {kind: os.path.join(folder, variant_name(path, kind)) for kind in VARIANTS}
    if all(os.path.exists(t) for t in targets.values()):
        return
    try:
        with Image.open(path) as src:
            if src.width * src.height > MAX_PIXELS:
                logger.info("Gorsel cok buyuk, kopya uretilmedi (%sx%s): %s", src.width, src.height, path)
                return
            if src.format == "JPEG":
                src.draft("RGB", (VARIANTS["large"], VARIANTS["large"]))
            img = src.convert("RGBA" if src.mode in ("RGBA", "LA", "P") else "RGB")
            # Yonlendirmeyi (EXIF) kucultmeden sonra uygula: daha az bellek
            img.thumbnail((VARIANTS["large"], VARIANTS["large"]))
            exif = src.getexif()
            if exif.get(0x0112, 1) != 1:
                img.info["exif"] = exif.tobytes()
                img = ImageOps.exif_transpose(img)
        for kind in sorted(VARIANTS, key=VARIANTS.get, reverse=True):  # once large, sonra thumb
            if kind != "large":
                img.thumbnail((VARIANTS[kind], VARIANTS[kind]))
            if os.path.exists(targets[kind]):
                continue
            tmp = f"{targets[kind]}.{os.getpid()}.tmp"
            img.save(tmp, "WEBP", quality=80, method=4)
            os.replace(tmp, targets[kind])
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
    """Kopyasi olmayan tum gorseller icin kopya uretir (uygulama acilisinda).

    Birden fazla worker ayni anda acilir; kilit dosyasi sayesinde isi yalnizca biri yapar."""
    upload_dir = upload_dir or settings.UPLOAD_DIR
    if not os.path.isdir(upload_dir):
        return 0
    lock_path = os.path.join(upload_dir, ".variants.lock")
    try:
        import fcntl
        lock_file = open(lock_path, "w")
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            lock_file.close()
            return 0
    except (ImportError, OSError):
        lock_file = None
    count = 0
    try:
        for name in os.listdir(upload_dir):
            path = os.path.join(upload_dir, name)
            if not os.path.isfile(path):
                continue
            if name.endswith(".tmp") and MARKER in name:  # yarim kalmis eski kopya
                os.remove(path)
                continue
            if MARKER in name or os.path.splitext(name)[1].lower() not in IMAGE_EXTS:
                continue
            if all(os.path.exists(os.path.join(upload_dir, variant_name(name, k))) for k in VARIANTS):
                continue
            make_variants(path)
            count += 1
    except Exception as exc:
        logger.warning("Gorsel kopyalari uretilirken hata: %s", exc)
    finally:
        if lock_file:
            lock_file.close()
    return count
