import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, School, Users, GraduationCap, Image as ImageIcon, Shield, Target, Heart, Phone } from 'lucide-react';
import api from '../services/api';
import { keepLoadable } from '../utils/preload';
import LoadingSpinner from '../components/LoadingSpinner';
import YouTubeEmbed from '../components/YouTubeEmbed';
import usePageMeta from '../hooks/usePageMeta';
import useSchoolsJsonLd from '../hooks/useSchoolsJsonLd';
import { WHY_WING_TSUN, TRIAL_LESSON } from '../content/homepage';
import { telHref, formatPhone } from '../utils/contact';

const HIGHLIGHT_ICONS = { shield: Shield, users: Users, target: Target, heart: Heart };

const ORG_NAME = 'Demir Wing Tsun Akademi';
const DEFAULT_TAGLINE =
  'Türkiye ve çevresindeki okullarımızı tek çatıda toplayan Wing Tsun ve Escrima organizasyonu.';

function isVideoUrl(url) {
  return !!url && /\.(mp4|webm|mov)$/i.test(url);
}

const SLIDESHOW_INTERVAL_MS = 7500;

export default function Anasayfa() {
  const [items, setItems] = useState([]);
  const [slideshow, setSlideshow] = useState([]);
  const [slideIndex, setSlideIndex] = useState(0);
  const [loading, setLoading] = useState(true);
  const [why, setWhy] = useState(null);
  const [schools, setSchools] = useState([]);

  usePageMeta(
    'Kadıköy & Tekirdağ Wing Tsun ve Escrima',
    "Kadıköy ve Tekirdağ'da Wing Tsun ve Escrima eğitimi veren okullarımızı, eğitmenlerimizi ve derslerimizi keşfedin."
  );
  useSchoolsJsonLd(schools);

  useEffect(() => {
    Promise.all([
      api.get('/content/anasayfa').then((res) => setItems(res.data.items)).catch(() => setItems([])),
      api.get('/media?media_type=IMAGE')
        .then((res) => keepLoadable(res.data, (m) => m.large_url || m.file_url))
        .then(setSlideshow)
        .catch(() => setSlideshow([])),
      api.get('/content/neden-wing-tsun').then((res) => setWhy(res.data.items?.[0] || null)).catch(() => setWhy(null)),
      api.get('/schools').then((res) => setSchools(res.data || [])).catch(() => setSchools([])),
    ]).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (slideshow.length < 2) return;
    const timer = setInterval(() => {
      setSlideIndex((i) => (i + 1) % slideshow.length);
    }, SLIDESHOW_INTERVAL_MS);
    return () => clearInterval(timer);
  }, [slideshow.length]);

  if (loading) return <LoadingSpinner />;

  // Ilk blok sadece hero arkaplan medyasini (video/gorsel) secmek icin kullanilir;
  // metin icerigi (baslik/govde/youtube) diger butun bloklarla ayni sekilde asagida, alt alta gosterilir.
  const [heroMedia] = items;
  const heroIsVideo = isVideoUrl(heroMedia?.image_url);
  const hasSlideshow = !heroIsVideo && slideshow.length > 0;
  const whyTitle = why?.title || WHY_WING_TSUN.title;
  const whyParagraphs = why?.body
    ? why.body.split('\n').map((p) => p.trim()).filter(Boolean)
    : WHY_WING_TSUN.paragraphs;
  const callableSchools = schools.filter((s) => s.phone);

  return (
    <div>
      {/* Hero */}
      <section className="theme-dark text-ink relative min-h-[85vh] flex items-center overflow-hidden bg-dark-900">
        <div className="absolute inset-0 z-0">
          {heroIsVideo ? (
            <video
              src={heroMedia.image_url}
              autoPlay
              muted
              loop
              playsInline
              className="w-full h-full object-cover"
            />
          ) : hasSlideshow ? (
            slideshow.map((img, i) => (
              <img
                key={img.id}
                src={img.large_url || img.file_url}
                alt=""
                className={`absolute inset-0 w-full h-full object-cover transition-opacity duration-1000 ease-in-out ${
                  i === slideIndex ? 'opacity-100' : 'opacity-0'
                }`}
              />
            ))
          ) : heroMedia?.image_url ? (
            <img src={heroMedia.image_url} alt="" className="w-full h-full object-cover" />
          ) : (
            <div className="w-full h-full bg-gradient-to-br from-dark-800 via-dark-900 to-black" />
          )}
        </div>
        <div className="absolute inset-0 z-0 bg-gradient-to-t from-dark-900 via-dark-900/70 to-dark-900/40" />

        <div className="relative z-10 max-w-6xl mx-auto px-6 py-24 text-center w-full">
          <img src="/logo.png" alt={ORG_NAME} className="h-16 w-auto mx-auto mb-6" />
          <h1 className="text-4xl md:text-6xl font-bold mb-4">{ORG_NAME}</h1>
          <p className="text-dark-300 text-lg max-w-2xl mx-auto mb-10 whitespace-pre-line">
            {DEFAULT_TAGLINE}
          </p>
          <div className="flex items-center justify-center gap-4">
            <Link to="/okullar" className="btn-primary text-base px-6 py-3">
              Okullarımızı Keşfet <ArrowRight size={18} />
            </Link>
            <Link to="/egitmenler" className="btn-secondary text-base px-6 py-3">
              Eğitmenlerimiz
            </Link>
          </div>
        </div>
      </section>

      {/* Neden Wing Tsun? */}
      <section className="max-w-6xl mx-auto px-6 py-16 border-b border-dark-700">
        <div className="max-w-3xl mx-auto text-center mb-10">
          <h2 className="text-3xl font-bold mb-6">{whyTitle}</h2>
          {whyParagraphs.map((p, i) => (
            <p key={i} className="text-dark-300 leading-relaxed mb-4">{p}</p>
          ))}
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {WHY_WING_TSUN.highlights.map((h) => {
            const Icon = HIGHLIGHT_ICONS[h.icon] || Shield;
            return (
              <div key={h.title} className="card text-center">
                <Icon className="mx-auto mb-3 text-primary-500" size={28} />
                <h3 className="font-semibold mb-2">{h.title}</h3>
                <p className="text-dark-400 text-sm">{h.text}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Kurucu anma seridi */}
      <section className="max-w-6xl mx-auto px-6 py-12 border-b border-dark-700">
        <Link
          to="/kurucumuz"
          className="card flex flex-col sm:flex-row items-center gap-6 hover:border-primary-600 transition-colors"
        >
          <img
            src="/sifu-serhat-demir.jpg"
            alt="Kurucumuz Sifu Serhat Demir"
            loading="lazy"
            className="w-28 h-28 rounded-full object-cover grayscale border border-dark-700 shrink-0"
          />
          <div className="text-center sm:text-left flex-1">
            <p className="text-xs uppercase tracking-widest text-primary-500 mb-1">Sevgi ve Özlem İle</p>
            <h2 className="text-2xl font-bold mb-1">Kurucumuz Sifu Serhat Demir</h2>
            <p className="text-dark-400 text-sm mb-2">1978 – 26 Ekim 2025</p>
            <p className="text-dark-300 text-sm">
              Wing Tsun yolculuğunu ve akademimize bıraktığı mirası saygıyla anıyoruz.
            </p>
          </div>
          <span className="btn-secondary shrink-0">
            Hikâyesini okuyun <ArrowRight size={16} />
          </span>
        </Link>
      </section>

      {/* Icerik bloklari - hepsi (Site Icerigi'nde girilen sirayla) alt alta, ayni sekilde gosterilir */}
      {items.map((block) => (
        <section key={block.id} className="max-w-4xl mx-auto px-6 py-16 border-b border-dark-700 last:border-b-0">
          {block.title && <h2 className="text-2xl font-bold mb-4">{block.title}</h2>}
          {block.body && <p className="text-dark-300 leading-relaxed whitespace-pre-line mb-6">{block.body}</p>}
          {block.image_url && (
            isVideoUrl(block.image_url) ? (
              <video src={block.image_url} controls className="w-full rounded-xl border border-dark-700 mb-6" />
            ) : (
              <img src={block.image_url} alt={block.title || 'Demir Wing Tsun Akademi'} className="w-full rounded-xl border border-dark-700 mb-6" />
            )
          )}
          {block.youtube_url && <YouTubeEmbed url={block.youtube_url} title={block.title} />}
        </section>
      ))}

      {/* Quick links */}
      <section className="max-w-6xl mx-auto px-6 py-16 border-t border-dark-700">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <Link to="/okullar" className="card hover:border-primary-600 transition-colors text-center">
            <School className="mx-auto mb-4 text-primary-500" size={32} />
            <h3 className="font-semibold text-lg mb-2">Okullarımız</h3>
            <p className="text-dark-400 text-sm">Birden fazla şehirde faaliyet gösteren okul ağımızı inceleyin.</p>
          </Link>
          <Link to="/egitmenler" className="card hover:border-primary-600 transition-colors text-center">
            <Users className="mx-auto mb-4 text-primary-500" size={32} />
            <h3 className="font-semibold text-lg mb-2">Eğitmenlerimiz</h3>
            <p className="text-dark-400 text-sm">Deneyimli eğitmen kadromuzla tanışın.</p>
          </Link>
          <Link to="/demirwteo" className="card hover:border-primary-600 transition-colors text-center">
            <GraduationCap className="mx-auto mb-4 text-primary-500" size={32} />
            <h3 className="font-semibold text-lg mb-2">DemirWteo</h3>
            <p className="text-dark-400 text-sm">Sistemimiz ve eğitim felsefemiz hakkında bilgi alın.</p>
          </Link>
          <Link to="/medya" className="card hover:border-primary-600 transition-colors text-center">
            <ImageIcon className="mx-auto mb-4 text-primary-500" size={32} />
            <h3 className="font-semibold text-lg mb-2">Medya</h3>
            <p className="text-dark-400 text-sm">Okullarımızdan fotoğraf ve videoları izleyin.</p>
          </Link>
        </div>
      </section>
      {/* Deneme dersi */}
      <section className="max-w-6xl mx-auto px-6 pb-20">
        <div className="card text-center border-primary-600/40 py-10">
          <h2 className="text-2xl md:text-3xl font-bold mb-3">{TRIAL_LESSON.title}</h2>
          <p className="text-dark-300 max-w-2xl mx-auto mb-8">{TRIAL_LESSON.text}</p>
          {callableSchools.length > 0 ? (
            <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
              {callableSchools.map((s) => (
                <a key={s.id} href={telHref(s.phone)} className="btn-primary text-base px-6 py-3">
                  <Phone size={18} /> {s.name}: {formatPhone(s.phone)}
                </a>
              ))}
            </div>
          ) : (
            <Link to="/iletisim" className="btn-primary text-base px-6 py-3">
              İletişime Geçin <ArrowRight size={18} />
            </Link>
          )}
        </div>
      </section>
    </div>
  );
}
