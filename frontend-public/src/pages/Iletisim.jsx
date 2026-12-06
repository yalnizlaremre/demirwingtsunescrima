import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Phone, MessageCircle, Clock, Navigation } from 'lucide-react';
import api from '../services/api';
import LoadingSpinner from '../components/LoadingSpinner';
import usePageMeta from '../hooks/usePageMeta';
import useSchoolsJsonLd from '../hooks/useSchoolsJsonLd';
import { TRIAL_LESSON } from '../content/homepage';
import { telHref, formatPhone, mapsHref, whatsappHref, mapsEmbedSrc } from '../utils/contact';

export default function Iletisim() {
  const [items, setItems] = useState([]);
  const [schools, setSchools] = useState([]);
  const [loading, setLoading] = useState(true);

  usePageMeta(
    'İletişim',
    'Kadıköy ve Tekirdağ okullarımızın adres, telefon ve ders saatleri. Ücretsiz deneme dersi için bizi arayın.'
  );
  useSchoolsJsonLd(schools);

  useEffect(() => {
    Promise.all([
      api.get('/content/iletisim').then((res) => setItems(res.data.items || [])).catch(() => setItems([])),
      api.get('/schools').then((res) => setSchools(res.data || [])).catch(() => setSchools([])),
    ]).finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingSpinner />;

  return (
    <div className="max-w-6xl mx-auto px-6 py-16">
      <div className="text-center mb-12">
        <img src="/logo-light.png" alt="Demir Wing Tsun Akademi logosu" className="h-16 w-auto mx-auto mb-4" />
        <h1 className="text-3xl md:text-4xl font-bold mb-4">İletişim</h1>
        <p className="text-dark-300 max-w-2xl mx-auto">
          {TRIAL_LESSON.title}. Bilgi almak ve deneme dersi randevusu oluşturmak için size en yakın okulumuzu arayın
          ya da WhatsApp'tan yazın.
        </p>
      </div>

      {schools.length > 0 && (
        <div className="grid md:grid-cols-2 gap-8 mb-16">
          {schools.map((s) => {
            const embed = mapsEmbedSrc(s.address, s.name);
            const maps = mapsHref(s.address, s.name);
            return (
              <div key={s.id} className="card overflow-hidden flex flex-col">
                {embed && (
                  <div className="-mt-6 -mx-6 mb-6 h-56 bg-dark-800">
                    <iframe
                      title={`${s.name} konumu`}
                      src={embed}
                      className="w-full h-full border-0"
                      loading="lazy"
                      referrerPolicy="no-referrer-when-downgrade"
                    />
                  </div>
                )}
                <h2 className="text-xl font-bold mb-4">{s.name}</h2>
                <ul className="space-y-3 text-dark-300 mb-6 flex-1">
                  {s.address && (
                    <li className="flex gap-3">
                      <MapPin size={18} className="text-primary-500 shrink-0 mt-0.5" />
                      <a href={maps} target="_blank" rel="noopener noreferrer" className="hover:text-primary-500">
                        {s.address}
                      </a>
                    </li>
                  )}
                  {s.phone && (
                    <li className="flex gap-3">
                      <Phone size={18} className="text-primary-500 shrink-0 mt-0.5" />
                      <a href={telHref(s.phone)} className="hover:text-primary-500">{formatPhone(s.phone)}</a>
                    </li>
                  )}
                  {s.description && (
                    <li className="flex gap-3">
                      <Clock size={18} className="text-primary-500 shrink-0 mt-0.5" />
                      <span className="whitespace-pre-line">{s.description}</span>
                    </li>
                  )}
                </ul>
                <div className="flex flex-wrap gap-3">
                  {s.phone && (
                    <a href={telHref(s.phone)} className="btn-primary">
                      <Phone size={16} /> Ara
                    </a>
                  )}
                  {s.phone && (
                    <a href={whatsappHref(s.phone)} target="_blank" rel="noopener noreferrer" className="btn-secondary">
                      <MessageCircle size={16} /> WhatsApp
                    </a>
                  )}
                  {maps && (
                    <a href={maps} target="_blank" rel="noopener noreferrer" className="btn-secondary">
                      <Navigation size={16} /> Yol Tarifi
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Panelde "iletisim" slug'iyla girilen ek bilgiler (salon adi, sorumlu kisi vb.) */}
      {items.length > 0 && (
        <div className="max-w-3xl mx-auto space-y-8">
          {items.map((block) => (
            <div key={block.id} className="card text-center">
              {block.title && <h2 className="text-xl font-bold mb-3">{block.title}</h2>}
              {block.body && <p className="text-dark-300 leading-relaxed whitespace-pre-line">{block.body}</p>}
              {block.image_url && (
                <img src={block.image_url} alt={block.title || 'İletişim görseli'} className="w-full rounded-xl border border-dark-700 mt-4" />
              )}
            </div>
          ))}
        </div>
      )}

      {schools.length === 0 && items.length === 0 && (
        <p className="text-center text-dark-400">
          İletişim bilgileri yakında eklenecek. <Link to="/okullar" className="text-primary-500">Okullarımıza göz atın.</Link>
        </p>
      )}
    </div>
  );
}
