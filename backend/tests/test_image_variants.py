import os

from PIL import Image

from app.services import image_variants


def test_make_variants_creates_small_webp_copies(tmp_path):
    src = tmp_path / "photo.jpg"
    Image.new("RGB", (3000, 2000), "red").save(src, "JPEG")

    image_variants.make_variants(str(src))

    thumb = tmp_path / "photo__thumb.webp"
    large = tmp_path / "photo__large.webp"
    assert thumb.exists() and large.exists()
    with Image.open(thumb) as t:
        assert max(t.size) == 480
    with Image.open(large) as l:
        assert max(l.size) == 1600


def test_backfill_skips_variants_and_non_images(tmp_path):
    Image.new("RGB", (100, 100), "blue").save(tmp_path / "a.png", "PNG")
    (tmp_path / "video.mp4").write_bytes(b"x")
    assert image_variants.backfill(str(tmp_path)) == 1
    # ikinci calistirmada yapacak is kalmaz
    assert image_variants.backfill(str(tmp_path)) == 0
    assert not any("__" in n for n in os.listdir(tmp_path) if n.startswith("video"))


def test_corrupt_image_is_ignored(tmp_path):
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not an image")
    image_variants.make_variants(str(bad))  # hata firlatmamali
    assert not (tmp_path / "bad__thumb.webp").exists()
