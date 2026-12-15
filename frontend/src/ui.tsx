import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import i18n from "./i18n";

export function BackButton({ to }: { to: string }) {
  const { t } = useTranslation();
  const go = useNavigate();
  return (
    <button type="button" className="back" onClick={() => (window.history.state?.idx > 0 ? go(-1) : go(to))}>
      <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M14 8H3M7 3.5 2.5 8 7 12.5" /></svg>{t("back")}
    </button>
  );
}

export function Bar({ label, points, max }: { label: string; points: number; max: number }) {
  return (
    <div className="bar">
      <span>{label}</span><b>{points}/{max}</b>
      <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={points}>
        <i style={{ width: `${max ? (points / max) * 100 : 0}%` }} />
      </div>
    </div>
  );
}

/** Show a translated, short-lived notice. */
export const toast = (key: string) => window.dispatchEvent(new CustomEvent("toast", { detail: key }));

export function Toaster() {
  const { t } = useTranslation();
  const [note, setNote] = useState<{ key: string; id: number }>();
  useEffect(() => {
    let timer = 0;
    const show = (e: Event) => {
      const key = (e as CustomEvent<string>).detail;
      clearTimeout(timer);
      setNote({ key: i18n.exists(key) ? key : "failed", id: Date.now() });
      timer = window.setTimeout(() => setNote(undefined), 3500);
    };
    window.addEventListener("toast", show);
    return () => { window.removeEventListener("toast", show); clearTimeout(timer); };
  }, []);
  return <div className="toasts" role="status">{note && <p key={note.id}>{t(note.key)}</p>}</div>;
}
