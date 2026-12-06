import { useEffect } from 'react';

const ORIGIN = 'https://demirwingtsun.com';

function absoluteUrl(url) {
  if (!url) return null;
  return /^https?:\/\//i.test(url) ? url : `${ORIGIN}${url.startsWith('/') ? '' : '/'}${url}`;
}

// Okullari Google'a yapilandirilmis veri (schema.org SportsActivityLocation) olarak
// bildirir; arama sonuclarinda adres/telefon gosterilmesine yardimci olur.
export default function useSchoolsJsonLd(schools) {
  useEffect(() => {
    if (!schools || schools.length === 0) return undefined;
    const data = {
      '@context': 'https://schema.org',
      '@graph': schools.map((s) => ({
        '@type': 'SportsActivityLocation',
        '@id': `${ORIGIN}/okullar#${s.id}`,
        name: `Demir Wing Tsun Akademi – ${s.name}`,
        description: s.description || undefined,
        telephone: s.phone || undefined,
        address: s.address ? { '@type': 'PostalAddress', streetAddress: s.address, addressCountry: 'TR' } : undefined,
        image: absoluteUrl(s.cover_image_url) || `${ORIGIN}/og-image.jpg`,
        url: `${ORIGIN}/okullar`,
        parentOrganization: { '@type': 'SportsOrganization', name: 'Demir Wing Tsun Akademi', url: ORIGIN },
      })),
    };
    const tag = document.createElement('script');
    tag.type = 'application/ld+json';
    tag.id = 'ld-schools';
    tag.textContent = JSON.stringify(data);
    document.getElementById('ld-schools')?.remove();
    document.head.appendChild(tag);
    return () => tag.remove();
  }, [schools]);
}
