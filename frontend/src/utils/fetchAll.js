import api from '../services/api';

/**
 * Sayfali liste uclarindan (skip/limit + {items, total}) TUM kayitlari ceker.
 * Sunucu tek seferde en fazla 100 kayit dondurdugu icin listeler 100'de
 * kesiliyordu. `url` icinde limit/skip olmamali.
 */
export default async function fetchAll(url, pageSize = 100) {
  const sep = url.includes('?') ? '&' : '?';
  let items = [];
  let total = 0;
  for (let skip = 0; ; skip += pageSize) {
    const res = await api.get(`${url}${sep}limit=${pageSize}&skip=${skip}`);
    const page = res.data.items || [];
    items = items.concat(page);
    total = res.data.total ?? items.length;
    if (page.length < pageSize || items.length >= total) break;
  }
  return { items, total };
}
