import { useState, useEffect } from 'react';
import api from '../services/api';
import { useConfirm } from '../context/ConfirmContext';
import fetchAll from '../utils/fetchAll';
import toast from 'react-hot-toast';
import PageHeader from '../components/PageHeader';
import Modal from '../components/Modal';
import LoadingSpinner from '../components/LoadingSpinner';
import EmptyState from '../components/EmptyState';
import { Plus, BookOpen, Users, ClipboardCheck, Calendar, Repeat, Trash2, RefreshCw, Edit2 } from 'lucide-react';
import { parseServerDatetime, toDatetimeLocalInput } from '../utils/datetime';

const DAY_NAMES = {
  0: 'Pazartesi',
  1: 'Salı',
  2: 'Çarşamba',
  3: 'Perşembe',
  4: 'Cuma',
  5: 'Cumartesi',
  6: 'Pazar',
};

export default function Lessons() {
  const confirm = useConfirm();
  const [activeTab, setActiveTab] = useState('lessons');
  const [lessons, setLessons] = useState([]);
  const [lessonView, setLessonView] = useState('upcoming');
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [attModalOpen, setAttModalOpen] = useState(false);
  const [schools, setSchools] = useState([]);
  const [students, setStudents] = useState([]);
  const [selectedLesson, setSelectedLesson] = useState(null);
  const [selectedStudents, setSelectedStudents] = useState([]);
  const [initialAttendance, setInitialAttendance] = useState({}); // student_id -> attendance_id
  const [editingLesson, setEditingLesson] = useState(null);
  const [form, setForm] = useState({ school_id: '', branch: 'WING_TSUN', lesson_type: 'GROUP', lesson_date: '', notes: '' });

  // Schedule states
  const [schedules, setSchedules] = useState([]);
  const [scheduleTotal, setScheduleTotal] = useState(0);
  const [scheduleLoading, setScheduleLoading] = useState(false);
  const [scheduleModalOpen, setScheduleModalOpen] = useState(false);
  const [scheduleForm, setScheduleForm] = useState({
    school_id: '', branch: 'WING_TSUN', lesson_type: 'GROUP',
    day_of_week: '1', start_time: '19:00',
    start_date: '', end_date: '', notes: '',
  });

  useEffect(() => {
    fetchLessons();
    fetchSchedules();
    api.get('/schools/?limit=100').then(r => setSchools(r.data.items || [])).catch(() => {});
  }, []);

  // -------- LESSONS --------
  const fetchLessons = async () => {
    try {
      const res = await fetchAll('/lessons/');
      setLessons(res.items);
      setTotal(res.total);
    } catch {} finally { setLoading(false); }
  };

  const openCreateLesson = () => {
    setEditingLesson(null);
    setForm({ school_id: '', branch: 'WING_TSUN', lesson_type: 'GROUP', lesson_date: '', notes: '' });
    setModalOpen(true);
  };

  const openEditLesson = (lesson) => {
    setEditingLesson(lesson);
    setForm({
      school_id: lesson.school_id,
      branch: lesson.branch,
      lesson_type: lesson.lesson_type,
      lesson_date: toDatetimeLocalInput(lesson.lesson_date),
      notes: lesson.notes || '',
    });
    setModalOpen(true);
  };

  const handleSubmitLesson = async (e) => {
    e.preventDefault();
    try {
      if (editingLesson) {
        await api.put(`/lessons/${editingLesson.id}`, {
          branch: form.branch,
          lesson_type: form.lesson_type,
          lesson_date: new Date(form.lesson_date).toISOString(),
          notes: form.notes,
        });
        toast.success('Ders güncellendi');
      } else {
        await api.post('/lessons/', { ...form, lesson_date: new Date(form.lesson_date).toISOString() });
        toast.success('Ders oluşturuldu');
      }
      setModalOpen(false);
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Hata oluştu');
    }
  };

  const handleDeleteLesson = async (lesson) => {
    if (!await confirm('Bu dersi silmek istediğinize emin misiniz? Derse ait yoklama saatleri öğrencilerden geri alınacak.')) return;
    try {
      await api.delete(`/lessons/${lesson.id}`);
      toast.success('Ders silindi');
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Silme başarısız');
    }
  };

  const openAttendance = async (lesson) => {
    setSelectedLesson(lesson);
    setSelectedStudents([]);
    setInitialAttendance({});
    try {
      const [studentsRes, attendanceRes] = await Promise.all([
        fetchAll(`/students/?school_id=${lesson.school_id}`),
        api.get(`/attendance/lesson/${lesson.id}`),
      ]);
      setStudents(studentsRes.items);
      const attMap = {};
      attendanceRes.data.items.forEach((a) => { attMap[a.student_id] = a.id; });
      setInitialAttendance(attMap);
      setSelectedStudents(Object.keys(attMap));
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Öğrenci/yoklama listesi yüklenemedi');
    }
    setAttModalOpen(true);
  };

  const handleAttendance = async () => {
    const initialIds = Object.keys(initialAttendance);
    const toAdd = selectedStudents.filter((id) => !initialIds.includes(id));
    const toRemove = initialIds.filter((id) => !selectedStudents.includes(id));

    if (toAdd.length === 0 && toRemove.length === 0) {
      setAttModalOpen(false);
      return;
    }

    try {
      await Promise.all([
        toAdd.length > 0 ? api.post('/attendance/', { lesson_id: selectedLesson.id, student_ids: toAdd }) : Promise.resolve(),
        ...toRemove.map((id) => api.delete(`/attendance/${initialAttendance[id]}`)),
      ]);
      toast.success('Yoklama güncellendi');
      setAttModalOpen(false);
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Hata oluştu');
    }
  };

  const toggleStudent = (id) => {
    setSelectedStudents(prev =>
      prev.includes(id) ? prev.filter(s => s !== id) : [...prev, id]
    );
  };

  // -------- SCHEDULES --------
  const fetchSchedules = async () => {
    setScheduleLoading(true);
    try {
      const res = await fetchAll('/lesson-schedules/');
      setSchedules(res.items);
      setScheduleTotal(res.total);
    } catch {} finally { setScheduleLoading(false); }
  };

  const handleCreateSchedule = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post('/lesson-schedules/', {
        ...scheduleForm,
        day_of_week: parseInt(scheduleForm.day_of_week),
      });
      toast.success(res.data.message || 'Program oluşturuldu');
      setScheduleModalOpen(false);
      setScheduleForm({
        school_id: '', branch: 'WING_TSUN', lesson_type: 'GROUP',
        day_of_week: '1', start_time: '19:00',
        start_date: '', end_date: '', notes: '',
      });
      fetchSchedules();
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Hata oluştu');
    }
  };

  const handleDeleteSchedule = async (id) => {
    if (!await confirm('Bu programı deaktif etmek istediğinize emin misiniz? Katılımsız gelecek dersler silinecek.')) return;
    try {
      const res = await api.delete(`/lesson-schedules/${id}`);
      toast.success(res.data.message || 'Program deaktif edildi');
      fetchSchedules();
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Hata');
    }
  };

  const handleExtendSchedule = async (id) => {
    const newEnd = prompt('Yeni bitiş tarihi (YYYY-MM-DD):');
    if (!newEnd) return;
    try {
      const res = await api.post(`/lesson-schedules/${id}/generate?new_end_date=${newEnd}`);
      toast.success(res.data.message || 'Dersler oluşturuldu');
      fetchSchedules();
      fetchLessons();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Hata');
    }
  };

  const update = (f, v) => setForm(p => ({ ...p, [f]: v }));
  const updateSchedule = (f, v) => setScheduleForm(p => ({ ...p, [f]: v }));

  if (loading) return <LoadingSpinner />;

  const tabs = [
    { id: 'lessons', label: 'Dersler', icon: BookOpen, count: total },
    { id: 'schedules', label: 'Ders Programı', icon: Repeat, count: scheduleTotal },
  ];


  // Yaklasan dersler en yakindan baslar; gecmis dersler en yeniden eskiye
  const todayStart = new Date(); todayStart.setHours(0, 0, 0, 0);
  const lessonTime = (l) => parseServerDatetime(l.lesson_date).getTime();
  const upcomingLessons = lessons.filter((l) => lessonTime(l) >= todayStart.getTime())
    .sort((a, b) => lessonTime(a) - lessonTime(b));
  const pastLessons = lessons.filter((l) => lessonTime(l) < todayStart.getTime())
    .sort((a, b) => lessonTime(b) - lessonTime(a));
  const lessonCounts = { upcoming: upcomingLessons.length, past: pastLessons.length, all: lessons.length };
  const visibleLessons = lessonView === 'upcoming' ? upcomingLessons : lessonView === 'past' ? pastLessons : lessons;

  return (
    <div>
      <PageHeader title="Dersler" subtitle="Ders yönetimi ve haftalık program">
        {activeTab === 'lessons' ? (
          <button onClick={openCreateLesson} className="btn-primary"><Plus size={18} /> Tek Ders Ekle</button>
        ) : (
          <button onClick={() => setScheduleModalOpen(true)} className="btn-primary"><Plus size={18} /> Yeni Program</button>
        )}
      </PageHeader>

      {/* Tabs */}
      <div className="flex gap-1 mb-6 bg-dark-100 p-1 rounded-xl">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-all ${
                activeTab === tab.id
                  ? 'bg-white text-dark-900 shadow-sm'
                  : 'text-dark-500 hover:text-dark-700'
              }`}
            >
              <Icon size={16} />
              {tab.label}
              <span className={`text-xs px-1.5 py-0.5 rounded-full ${
                activeTab === tab.id ? 'bg-primary-100 text-primary-700' : 'bg-dark-200 text-dark-500'
              }`}>{tab.count}</span>
            </button>
          );
        })}
      </div>

      {/* LESSONS TAB */}
      {activeTab === 'lessons' && (
        <>
          {lessons.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-4">
              {[
                { id: 'upcoming', label: 'Yaklaşan' },
                { id: 'past', label: 'Geçmiş' },
                { id: 'all', label: 'Tümü' },
              ].map((v) => (
                <button
                  key={v.id}
                  onClick={() => setLessonView(v.id)}
                  className={`btn-sm ${lessonView === v.id ? 'btn-primary' : 'btn-secondary'}`}
                >
                  {v.label} ({lessonCounts[v.id]})
                </button>
              ))}
            </div>
          )}
          {visibleLessons.length === 0 ? (
            <EmptyState
              message={lessons.length === 0 ? 'Henüz ders eklenmemiş' : lessonView === 'upcoming' ? 'Yaklaşan ders yok' : 'Geçmiş ders yok'}
              icon={BookOpen}
            />
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Tarih</th>
                    <th>Branş</th>
                    <th>Tür</th>
                    <th className="hidden sm:table-cell">Okul</th>
                    <th>Süre</th>
                    <th>Katılım</th>
                    <th>Kaynak</th>
                    <th>İşlem</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleLessons.map(l => (
                    <tr key={l.id}>
                      <td className="font-medium">{parseServerDatetime(l.lesson_date).toLocaleDateString('tr-TR')}</td>
                      <td>
                        <span className={`badge ${l.branch === 'WING_TSUN' ? 'badge-danger' : 'badge-info'}`}>
                          {l.branch === 'WING_TSUN' ? 'WT' : 'ESC'}
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${l.lesson_type === 'GROUP' ? 'badge-info' : 'badge-warning'}`}>
                          {l.lesson_type === 'GROUP' ? 'Grup' : 'Özel'}
                        </span>
                      </td>
                      <td className="hidden sm:table-cell text-dark-500">{l.school_name || '-'}</td>
                      <td>{l.duration_hours}h</td>
                      <td>
                        <span className="inline-flex items-center gap-1">
                          <Users size={14} /> {l.attendance_count}
                        </span>
                      </td>
                      <td>
                        {l.schedule_id ? (
                          <span className="inline-flex items-center gap-1 text-xs text-purple-600 bg-purple-50 px-2 py-0.5 rounded-full">
                            <Repeat size={10} /> Program
                          </span>
                        ) : (
                          <span className="text-xs text-dark-400">Manuel</span>
                        )}
                      </td>
                      <td>
                        <div className="flex items-center gap-2">
                          <button onClick={() => openAttendance(l)} className="text-blue-600 hover:text-blue-800" title="Yoklama">
                            <ClipboardCheck size={16} />
                          </button>
                          <button onClick={() => openEditLesson(l)} className="text-dark-500 hover:text-dark-700" title="Düzenle">
                            <Edit2 size={16} />
                          </button>
                          <button onClick={() => handleDeleteLesson(l)} className="text-red-500 hover:text-red-700" title="Sil">
                            <Trash2 size={16} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}

      {/* SCHEDULES TAB */}
      {activeTab === 'schedules' && (
        <>
          {scheduleLoading ? (
            <LoadingSpinner />
          ) : schedules.length === 0 ? (
            <EmptyState message="Henüz ders programı oluşturulmamış" icon={Repeat} />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {schedules.map(s => (
                <div key={s.id} className={`card border-l-4 ${s.is_active ? 'border-l-emerald-500' : 'border-l-dark-300'}`}>
                  <div className="flex items-start justify-between mb-3">
                    <div>
                      <h3 className="font-semibold text-lg">
                        Her {DAY_NAMES[s.day_of_week]} - {s.start_time}
                      </h3>
                      <p className="text-sm text-dark-500">{s.school_name || '-'}</p>
                    </div>
                    <div className="flex gap-1">
                      <span className={`badge ${s.branch === 'WING_TSUN' ? 'badge-danger' : 'badge-info'}`}>
                        {s.branch === 'WING_TSUN' ? 'WT' : 'ESC'}
                      </span>
                      <span className={`badge ${s.lesson_type === 'GROUP' ? 'badge-info' : 'badge-warning'}`}>
                        {s.lesson_type === 'GROUP' ? 'Grup' : 'Özel'}
                      </span>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 mb-3 text-sm">
                    <div className="flex items-center gap-1.5 text-dark-500">
                      <Calendar size={14} />
                      <span>{new Date(s.start_date).toLocaleDateString('tr-TR')}</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-dark-500">
                      <Calendar size={14} />
                      <span>{new Date(s.end_date).toLocaleDateString('tr-TR')}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-3 border-t border-dark-100">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-primary-600">
                        {s.generated_lesson_count} ders
                      </span>
                      {s.is_active ? (
                        <span className="badge badge-success text-xs">Aktif</span>
                      ) : (
                        <span className="badge badge-danger text-xs">Pasif</span>
                      )}
                    </div>
                    <div className="flex items-center gap-1">
                      {s.is_active && (
                        <button
                          onClick={() => handleExtendSchedule(s.id)}
                          className="p-1.5 text-blue-600 hover:bg-blue-50 rounded-lg"
                          title="Tarihi Uzat"
                        >
                          <RefreshCw size={15} />
                        </button>
                      )}
                      {s.is_active && (
                        <button
                          onClick={() => handleDeleteSchedule(s.id)}
                          className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg"
                          title="Deaktif Et"
                        >
                          <Trash2 size={15} />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {/* New/Edit Single Lesson Modal */}
      <Modal isOpen={modalOpen} onClose={() => setModalOpen(false)} title={editingLesson ? 'Dersi Düzenle' : 'Yeni Ders'}>
        <form onSubmit={handleSubmitLesson} className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-1">Okul *</label>
            <select
              value={form.school_id}
              onChange={(e) => update('school_id', e.target.value)}
              className="select-field"
              required
              disabled={!!editingLesson}
            >
              <option value="">Seçin...</option>
              {schools.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium mb-1">Branş</label>
              <select
                value={form.branch}
                onChange={(e) => update('branch', e.target.value)}
                className="select-field"
                disabled={editingLesson && editingLesson.attendance_count > 0}
              >
                <option value="WING_TSUN">Wing Tsun</option>
                <option value="ESCRIMA">Escrima</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Tür</label>
              <select
                value={form.lesson_type}
                onChange={(e) => update('lesson_type', e.target.value)}
                className="select-field"
                disabled={editingLesson && editingLesson.attendance_count > 0}
              >
                <option value="GROUP">Grup (2 saat)</option>
                <option value="PRIVATE">Özel (2 saat)</option>
              </select>
            </div>
          </div>
          {editingLesson && editingLesson.attendance_count > 0 && (
            <p className="text-xs text-amber-600">
              Bu derse yoklama alındığı için branş/tür değiştirilemiyor.
            </p>
          )}
          <div>
            <label className="block text-sm font-medium mb-1">Tarih *</label>
            <input type="datetime-local" value={form.lesson_date} onChange={(e) => update('lesson_date', e.target.value)} className="input-field" required />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Not</label>
            <textarea value={form.notes} onChange={(e) => update('notes', e.target.value)} className="input-field" rows={2} />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">İptal</button>
            <button type="submit" className="btn-primary">{editingLesson ? 'Güncelle' : 'Oluştur'}</button>
          </div>
        </form>
      </Modal>

      {/* New Schedule Modal */}
      <Modal isOpen={scheduleModalOpen} onClose={() => setScheduleModalOpen(false)} title="Yeni Ders Programı">
        <form onSubmit={handleCreateSchedule} className="space-y-4">
          <div className="p-3 bg-blue-50 rounded-lg text-sm text-blue-700">
            Haftalık tekrarlayan ders programı oluşturun. Belirtilen tarih aralığındaki tüm dersler otomatik oluşturulacaktır.
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Okul *</label>
            <select value={scheduleForm.school_id} onChange={(e) => updateSchedule('school_id', e.target.value)} className="select-field" required>
              <option value="">Seçin...</option>
              {schools.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium mb-1">Branş</label>
              <select value={scheduleForm.branch} onChange={(e) => updateSchedule('branch', e.target.value)} className="select-field">
                <option value="WING_TSUN">Wing Tsun</option>
                <option value="ESCRIMA">Escrima</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Tür</label>
              <select value={scheduleForm.lesson_type} onChange={(e) => updateSchedule('lesson_type', e.target.value)} className="select-field">
                <option value="GROUP">Grup (2 saat)</option>
                <option value="PRIVATE">Özel (2 saat)</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium mb-1">Gün *</label>
              <select value={scheduleForm.day_of_week} onChange={(e) => updateSchedule('day_of_week', e.target.value)} className="select-field" required>
                {Object.entries(DAY_NAMES).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Saat *</label>
              <input
                type="time"
                value={scheduleForm.start_time}
                onChange={(e) => updateSchedule('start_time', e.target.value)}
                className="input-field"
                required
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium mb-1">Başlangıç Tarihi *</label>
              <input
                type="date"
                value={scheduleForm.start_date}
                onChange={(e) => updateSchedule('start_date', e.target.value)}
                className="input-field"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Bitiş Tarihi *</label>
              <input
                type="date"
                value={scheduleForm.end_date}
                onChange={(e) => updateSchedule('end_date', e.target.value)}
                className="input-field"
                required
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Not</label>
            <textarea value={scheduleForm.notes} onChange={(e) => updateSchedule('notes', e.target.value)} className="input-field" rows={2} />
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={() => setScheduleModalOpen(false)} className="btn-secondary">İptal</button>
            <button type="submit" className="btn-primary">Program Oluştur</button>
          </div>
        </form>
      </Modal>

      {/* Attendance Modal */}
      <Modal isOpen={attModalOpen} onClose={() => setAttModalOpen(false)} title="Yoklama" size="lg">
        <div className="space-y-4">
          <p className="text-sm text-dark-500">
            Derse katilan ogrencileri isaretleyin, katilmayanlarin isaretini kaldirin. Her isaretli ogrenciye <strong>{selectedLesson?.duration_hours}h</strong> saat eklenir, isareti kaldirilanlarin saati geri alinir.
          </p>
          <div className="max-h-72 overflow-y-auto border border-dark-200 rounded-lg divide-y">
            {students.map(s => (
              <label key={s.id} className="flex items-center gap-3 px-4 py-3 hover:bg-dark-50 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedStudents.includes(s.id)}
                  onChange={() => toggleStudent(s.id)}
                  className="w-4 h-4 text-primary-600 rounded"
                />
                <span className="text-sm font-medium">{s.user_name || 'Bilinmiyor'}</span>
                {initialAttendance[s.id] && (
                  <span className="text-xs text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">Kayıtlı</span>
                )}
              </label>
            ))}
            {students.length === 0 && <p className="text-sm text-dark-400 p-4">Bu okulda öğrenci yok</p>}
          </div>
          <div className="flex justify-between items-center pt-2">
            <span className="text-sm text-dark-500">{selectedStudents.length} öğrenci isaretli</span>
            <div className="flex gap-3">
              <button onClick={() => setAttModalOpen(false)} className="btn-secondary">İptal</button>
              <button onClick={handleAttendance} className="btn-primary">Kaydet</button>
            </div>
          </div>
        </div>
      </Modal>
    </div>
  );
}
