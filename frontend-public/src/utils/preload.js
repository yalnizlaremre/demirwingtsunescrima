/**
 * Listedeki gorsellerden yalnizca tarayicida gercekten yuklenebilenleri dondurur
 * (sirayi korur). Sunucuda dosyasi olmayan medya kayitlari (ornegin 2026-11
 * Hetzner kaybindan kalanlar) slayt gosterisinde bos kare olarak gorunmesin diye.
 */
export function keepLoadable(items, getUrl, timeoutMs = 8000) {
  const checks = items.map(
    (item) =>
      new Promise((resolve) => {
        const url = getUrl(item);
        if (!url) return resolve(false);
        const img = new Image();
        const timer = setTimeout(() => resolve(false), timeoutMs);
        img.onload = () => { clearTimeout(timer); resolve(img.naturalWidth > 0); };
        img.onerror = () => { clearTimeout(timer); resolve(false); };
        img.src = url;
      })
  );
  return Promise.all(checks).then((ok) => items.filter((_, i) => ok[i]));
}
