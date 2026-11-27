import { AlertCircle, Loader2, X } from "lucide-react";
import { useEffect, useId, useRef } from "react";

const VARIANTS = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover",
  secondary: "border border-line bg-surface hover:bg-subtle",
  ghost: "text-muted hover:bg-subtle hover:text-ink",
  danger: "border border-line bg-surface text-danger hover:bg-danger-soft",
};

export function buttonClass(variant = "primary", size = "md") {
  const sizing = size === "sm" ? "min-h-8 px-2.5 text-xs" : "min-h-9.5 px-3.5 text-sm";
  return `inline-flex items-center justify-center gap-2 rounded-lg font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${sizing} ${VARIANTS[variant]}`;
}

export function Button({ variant, size, loading, icon: Icon, children, className = "", type = "button", disabled, ...props }) {
  return (
    <button type={type} className={`${buttonClass(variant, size)} ${className}`} disabled={disabled || loading} {...props}>
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden="true" />
        : Icon && <Icon className="size-4" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Field({ label, hint, error, children, className = "" }) {
  const id = useId();
  const noteId = `${id}-note`;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">{label}</label>
      {children({ id, "aria-invalid": error ? true : undefined, "aria-describedby": error || hint ? noteId : undefined })}
      {(error || hint) && <p id={noteId} className={`mt-1 text-xs ${error ? "text-danger" : "text-muted"}`}>{error || hint}</p>}
    </div>
  );
}

export function Input({ label, hint, error, className, ...props }) {
  return <Field {...{ label, hint, error, className }}>{(aria) => <input className="input" {...aria} {...props} />}</Field>;
}

export function Textarea({ label, hint, error, className, rows = 4, ...props }) {
  return <Field {...{ label, hint, error, className }}>{(aria) => <textarea className="input" rows={rows} {...aria} {...props} />}</Field>;
}

export function Options({ options, placeholder }) {
  const entries = Array.isArray(options) ? options.map((o) => [o, o]) : Object.entries(options);
  return (
    <>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {entries.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
    </>
  );
}

export function Select({ label, hint, error, className, options, placeholder, ...props }) {
  return (
    <Field {...{ label, hint, error, className }}>
      {(aria) => <select className="input" {...aria} {...props}><Options options={options} placeholder={placeholder} /></select>}
    </Field>
  );
}

export function Card({ title, description, action, children, className = "" }) {
  return (
    <section className={`min-w-0 rounded-xl border border-line bg-surface shadow-xs ${className}`}>
      {title && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3 sm:px-5">
          <div>
            <h2 className="text-sm font-semibold">{title}</h2>
            {description && <p className="text-xs text-muted">{description}</p>}
          </div>
          {action}
        </header>
      )}
      <div className="p-4 sm:p-5">{children}</div>
    </section>
  );
}

const TONES = {
  neutral: "bg-subtle text-muted", accent: "bg-accent-soft text-accent-ink", info: "bg-info-soft text-info",
  warn: "bg-warn-soft text-warn", danger: "bg-danger-soft text-danger",
};

export function Badge({ tone = "neutral", children }) {
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${TONES[tone]}`}>{children}</span>;
}

export function Notice({ tone = "info", title, children }) {
  return (
    <div className={`rounded-lg p-3 text-sm ${TONES[tone]}`}>
      {title && <p className="font-semibold">{title}</p>}
      <div>{children}</div>
    </div>
  );
}

export function PageHeader({ title, description, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}

export function StatCard({ label, value, hint, icon: Icon }) {
  return (
    <div className="rounded-xl border border-line bg-surface p-4 shadow-xs">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-muted">{label}</p>
        {Icon && <Icon className="size-4 text-accent" aria-hidden="true" />}
      </div>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Skeleton({ rows = 4, label = "Loading" }) {
  return (
    <div role="status">
      <span className="sr-only">{label}</span>
      <div className="space-y-3" aria-hidden="true">
        {Array.from({ length: rows }, (_, i) => <div key={i} className="h-10 animate-pulse rounded-lg bg-subtle" />)}
      </div>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children, action }) {
  return (
    <div className="flex flex-col items-center px-4 py-10 text-center">
      {Icon && <Icon className="mb-3 size-8 text-muted" aria-hidden="true" />}
      <p className="font-medium">{title}</p>
      {children && <p className="mt-1 max-w-md text-sm text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }) {
  return (
    <div role="alert" className="flex flex-col items-center px-4 py-10 text-center">
      <AlertCircle className="mb-3 size-8 text-danger" aria-hidden="true" />
      <p className="font-medium">Could not load this</p>
      <p className="mt-1 text-sm text-muted">{error?.message}</p>
      {onRetry && <Button variant="secondary" className="mt-4" onClick={onRetry}>Try again</Button>}
    </div>
  );
}

// Shows loading and error states for a query, then its content.
export function Loaded({ query, rows, children }) {
  if (query.isPending) return <Skeleton rows={rows} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  return children(query.data);
}

// The browser's <dialog> keeps focus inside and closes with Escape.
export function Modal({ title, onClose, children, wide }) {
  const ref = useRef(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog.open) dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog ref={ref} aria-labelledby={titleId} onCancel={(e) => { e.preventDefault(); onClose(); }}
      className={`m-auto max-h-[92dvh] w-[calc(100%-1.5rem)] rounded-2xl border border-line bg-surface p-0 text-ink shadow-xl ${wide ? "max-w-3xl" : "max-w-lg"}`}>
      <div className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-line bg-surface px-5 py-3">
        <h2 id={titleId} className="font-semibold">{title}</h2>
        <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close"><X className="size-4" /></Button>
      </div>
      <div className="p-5">{children}</div>
    </dialog>
  );
}

export function ConfirmDialog({ title, children, confirmLabel, onConfirm, onClose, loading, danger, disabled }) {
  return (
    <Modal title={title} onClose={onClose}>
      <div className="text-sm text-muted">{children}</div>
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        {/* For destructive actions the safe choice is the prominent one. */}
        <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} loading={loading} disabled={disabled}
          className={danger ? "" : "order-2"}>{confirmLabel}</Button>
        <Button variant={danger ? "primary" : "secondary"} onClick={onClose}>Cancel</Button>
      </div>
    </Modal>
  );
}

export function Pagination({ page, pageSize, total, onChange }) {
  if (!total) return null;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <nav className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-4 py-3 text-sm text-muted" aria-label="Pagination">
      <p>{Math.min((page - 1) * pageSize + 1, total)}–{Math.min(page * pageSize, total)} of {total}</p>
      <div className="flex items-center gap-2">
        <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</Button>
        <span>Page {page} of {pages}</span>
        <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</Button>
      </div>
    </nav>
  );
}

export function Tabs({ tabs, value, onChange, label }) {
  return (
    <div role="tablist" aria-label={label} className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
      {tabs.map(([key, text]) => (
        <button key={key} type="button" role="tab" aria-selected={value === key} onClick={() => onChange(key)}
          className={`-mb-px border-b-2 px-3 py-2 text-sm font-medium whitespace-nowrap ${value === key ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink"}`}>
          {text}
        </button>
      ))}
    </div>
  );
}
