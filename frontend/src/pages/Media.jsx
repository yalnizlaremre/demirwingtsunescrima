import { useState, useEffect, useRef } from 'react';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';
import { useConfirm } from '../context/ConfirmContext';
import toast from 'react-hot-toast';
import PageHeader from '../components/PageHeader';
import Modal from '../components/Modal';
import LoadingSpinner from '../components/LoadingSpinner';
import EmptyState from '../components/EmptyState';
import { Upload, Trash2, Image, Film, Play, Globe, X } from 'lucide-react';

export default function Media() {
  const confirm = useConfirm();
  const { user, isAdmin, isManager } = useAuth();
  const [media, setMedia] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [youtubeModal, setYoutubeModal] = useState(false);
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [youtubeTitle, setYoutubeTitle] = useState('');
  const [makePublic, setMakePublic] = useState(false);
  const [filter, setFilter] = useState('ALL');
  const [player, setPlayer] = useState(null);
  const fileRef = useRef(null);

  const canUpload = isAdmin || (isManager && user?.can_upload_media);

  useEffect(() => { fetchMedia(); }, [filter]);

  const fetchMedia = async () => {
    try {
      let url = '/media/';
      if (filter !== 'ALL') {
        url += `?media_type=${filter}`;
      }
      const res = await api.get(url);
      setMedia(res.data);
    } catch {} finally { setLoading(false); }
  };

  const handleUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);
    setUploading(true);

    try {
      await api.post(`/media/upload?is_public=${makePublic}`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      toast.success('Dosya yüklendi');
      fetchMedia();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Yükleme hatası');
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const handleYoutubeImport = async (e) => {
    e.preventDefault();
    if (!youtubeUrl) return;

    try {
      await api.post('/media/youtube', {
        youtube_url: youtubeUrl,
        title: youtubeTitle || null,
        is_public: makePublic,
      });
      toast.success('YouTube video eklendi');
      setYoutubeModal(false);
      setYoutubeUrl('');
      setYoutubeTitle('');
      fetchMedia();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'YouTube import hatası');
    }
  };

  const handleDelete = async (id) => {
    if (!await confirm('Bu medyayı silmek istediğinize emin misiniz?')) return;
    try {
      await api.delete(`/media/${id}`);
      toast.success('Medya silindi');
      fetchMedia();
    } catch (err) { toast.error(err.response?.data?.detail || 'Hata'); }
  };

  const handleTogglePublic = async (m) => {
    try {
      await api.patch(`/media/${m.id}`, { is_public: !m.is_public });
      setMedia((prev) => prev.map((x) => (x.id === m.id ? { ...x, is_public: !m.is_public } : x)));
      toast.success(!m.is_public ? 'Tanıtım sitesinde gösterilecek' : 'Tanıtım sitesinden kaldırıldı');
    } catch (err) { toast.error(err.response?.data?.detail || 'Hata'); }
  };

  const formatSize = (bytes) => {
    if (!bytes || bytes === 0) return '-';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const getYouTubeThumbnail = (url) => {
    if (!url) return null;
    const match = url.match(/(?:youtube\.com\/(?:watch\?v=|embed\/)|youtu\.be\/)([a-zA-Z0-9_-]{11})/);
    return match ? `https://img.youtube.com/vi/${match[1]}/mqdefault.jpg` : null;
  };

  if (loading) return <LoadingSpinner />;

  return (
    <div>
      <PageHeader title="Medya" subtitle={`${media.length} dosya`}>
        <div className="flex items-center gap-3">
          {canUpload && (
            <>
              {isAdmin && (
              <label className="flex items-center gap-2 text-sm text-dark-500 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={makePublic}
                  onChange={(e) => setMakePublic(e.target.checked)}
                />
                Tanıtım sitesinde göster
              </label>
              )}
              <button
                onClick={() => setYoutubeModal(true)}
                className="btn-secondary flex items-center gap-2"
              >
                <Play size={16} /> YouTube Ekle
              </button>
              <label className={`btn-primary cursor-pointer flex items-center gap-2 ${uploading ? 'opacity-50 pointer-events-none' : ''}`}>
                <Upload size={18} /> {uploading ? 'Yükleniyor...' : 'Dosya Yükle'}
                <input ref={fileRef} type="file" accept="image/*,video/*" onChange={handleUpload} className="hidden" />
              </label>
            </>
          )}
        </div>
      </PageHeader>

      {/* Filter */}
      <div className="flex gap-2 mb-4">
        {[
          { key: 'ALL', label: 'Tümü' },
          { key: 'IMAGE', label: 'Fotoğraflar' },
          { key: 'VIDEO', label: 'Videolar' },
          { key: 'YOUTUBE', label: 'YouTube' },
        ].map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              filter === f.key
                ? 'bg-primary-600 text-white'
                : 'bg-dark-100 text-dark-600 hover:bg-dark-200'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {media.length === 0 ? (
        <EmptyState message="Henüz medya yüklenmemiş" icon={Image} />
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
          {media.map(m => (
            <div key={m.id} className="card p-3 group relative">
              {m.is_public && (
                <div className="absolute top-1 right-1 bg-primary-600 text-white text-xs px-1.5 py-0.5 rounded z-10">
                  Genel
                </div>
              )}
              {m.media_type === 'IMAGE' ? (
                <img src={m.file_url} alt={m.title || m.filename} className="w-full h-32 object-cover rounded-lg" />
              ) : m.media_type === 'YOUTUBE' ? (
                <a
                  href={m.youtube_url || m.file_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block w-full h-32 rounded-lg overflow-hidden relative"
                >
                  {getYouTubeThumbnail(m.youtube_url || m.file_url) ? (
                    <img
                      src={getYouTubeThumbnail(m.youtube_url || m.file_url)}
                      alt={m.title || 'YouTube'}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="w-full h-full bg-red-50 flex items-center justify-center">
                      <Play size={32} className="text-red-600" />
                    </div>
                  )}
                  <div className="absolute inset-0 bg-black/20 flex items-center justify-center opacity-0 hover:opacity-100 transition-opacity">
                    <Play size={32} className="text-white" />
                  </div>
                  <div className="absolute top-1 left-1 bg-red-600 text-white text-xs px-1.5 py-0.5 rounded">
                    YT
                  </div>
                </a>
              ) : (
                <button
                  onClick={() => setPlayer(m)}
                  className="w-full h-32 bg-dark-100 rounded-lg flex items-center justify-center relative group/play"
                >
                  <Film size={32} className="text-dark-400" />
                  <div className="absolute inset-0 bg-black/20 flex items-center justify-center opacity-0 group-hover/play:opacity-100 transition-opacity">
                    <Play size={32} className="text-white" />
                  </div>
                </button>
              )}
              <p className="text-xs text-dark-500 mt-2 truncate">{m.title || m.filename}</p>
              {m.media_type !== 'YOUTUBE' && <p className="text-xs text-dark-400">{formatSize(m.file_size)}</p>}
              {isAdmin && (
                <button
                  onClick={() => handleTogglePublic(m)}
                  title={m.is_public ? 'Tanıtım sitesinden kaldır' : 'Tanıtım sitesinde göster'}
                  className={`absolute bottom-2 right-2 p-1.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity ${m.is_public ? 'bg-primary-600 text-white' : 'bg-dark-200 text-dark-600'}`}
                >
                  <Globe size={14} />
                </button>
              )}
              {isAdmin && (
                <button
                  onClick={() => handleDelete(m.id)}
                  className="absolute top-2 right-2 bg-red-500 text-white p-1.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity"
                >
                  <Trash2 size={14} />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {/* YouTube Import Modal */}
      <Modal isOpen={youtubeModal} onClose={() => setYoutubeModal(false)} title="YouTube Video Ekle">
        <form onSubmit={handleYoutubeImport} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">YouTube Linki *</label>
            <input
              value={youtubeUrl}
              onChange={(e) => setYoutubeUrl(e.target.value)}
              placeholder="https://www.youtube.com/watch?v=..."
              className="input-field"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Başlık</label>
            <input
              value={youtubeTitle}
              onChange={(e) => setYoutubeTitle(e.target.value)}
              placeholder="Video başlığı (opsiyonel)"
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={() => setYoutubeModal(false)} className="btn-secondary">İptal</button>
            <button type="submit" className="btn-primary">Ekle</button>
          </div>
        </form>
      </Modal>

      {/* Video Player */}
      {player && (
        <div
          className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-6"
          onClick={() => setPlayer(null)}
        >
          <button
            onClick={() => setPlayer(null)}
            className="absolute top-6 right-6 text-white hover:text-dark-300"
            title="Kapat"
          >
            <X size={32} />
          </button>
          <video
            src={player.file_url}
            controls
            autoPlay
            className="max-w-full max-h-full rounded-lg"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </div>
  );
}
