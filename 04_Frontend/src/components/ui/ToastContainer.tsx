import { CheckCircle2, Info, XCircle, X } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import type { ToastVariant } from '../../context/ToastContext';

const icons: Record<ToastVariant, typeof CheckCircle2> = {
  success: CheckCircle2,
  info: Info,
  error: XCircle,
};

const accents: Record<ToastVariant, string> = {
  success: 'text-emerald-500',
  info: 'text-brand-500',
  error: 'text-red-500',
};

export function ToastContainer() {
  const { toasts, dismissToast } = useToast();

  return (
    <div className="fixed bottom-6 right-6 z-[60] flex flex-col gap-3">
      {toasts.map((toast) => {
        const Icon = icons[toast.variant];
        return (
          <div
            key={toast.id}
            role="status"
            className="flex w-80 items-start gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-lg animate-[fadeIn_0.2s_ease-out]"
          >
            <Icon className={`mt-0.5 shrink-0 ${accents[toast.variant]}`} size={20} />
            <p className="flex-1 text-sm text-slate-700">{toast.message}</p>
            <button
              onClick={() => dismissToast(toast.id)}
              className="shrink-0 text-slate-400 transition-colors hover:text-slate-600"
              aria-label="Cerrar notificación"
            >
              <X size={16} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
