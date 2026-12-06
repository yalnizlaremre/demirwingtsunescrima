import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { AlertTriangle } from 'lucide-react';

const ConfirmContext = createContext(null);

/**
 * Tarayicinin "window.confirm" kutusu yerine panel tasarimina uygun onay penceresi.
 * Kullanim:  const confirm = useConfirm();  if (!(await confirm('Silinsin mi?'))) return;
 */
export function ConfirmProvider({ children }) {
  const [state, setState] = useState(null); // { message, confirmText, resolve }
  const cancelBtn = useRef(null);

  const confirm = useCallback(
    (message, { confirmText = 'Evet, devam et', cancelText = 'Vazgeç', title = 'Emin misiniz?' } = {}) =>
      new Promise((resolve) => setState((prev) => {
        prev?.resolve(false); // acik bir onay varsa "vazgec" sayilir
        return { message, confirmText, cancelText, title, resolve };
      })),
    []
  );

  const close = (result) => {
    state?.resolve(result);
    setState(null);
  };

  useEffect(() => {
    if (!state) return undefined;
    cancelBtn.current?.focus();
    const onKey = (e) => { if (e.key === 'Escape') close(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {state && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4" role="alertdialog" aria-modal="true">
          <div className="fixed inset-0 bg-black/50" onClick={() => close(false)} />
          <div className="relative bg-white rounded-xl shadow-xl w-full max-w-md z-10 p-6">
            <div className="flex gap-4">
              <div className="shrink-0 w-10 h-10 rounded-full bg-red-100 flex items-center justify-center">
                <AlertTriangle size={20} className="text-red-600" />
              </div>
              <div>
                <h2 className="text-lg font-semibold mb-1">{state.title}</h2>
                <p className="text-sm text-dark-500 whitespace-pre-line">{state.message}</p>
              </div>
            </div>
            <div className="flex justify-end gap-3 mt-6">
              <button type="button" ref={cancelBtn} onClick={() => close(false)} className="btn-secondary">{state.cancelText}</button>
              <button type="button" onClick={() => close(true)} className="btn-danger">
                {state.confirmText}
              </button>
            </div>
          </div>
        </div>
      )}
    </ConfirmContext.Provider>
  );
}

export function useConfirm() {
  const ctx = useContext(ConfirmContext);
  return ctx || ((message) => Promise.resolve(window.confirm(message)));
}
