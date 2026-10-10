import { useState } from "react";
import { BellRing, CheckCircle2 } from "lucide-react";
import { api, apiError, MOBILE_RE } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { fmt, t } from "@/translations/strings";

export const WaitlistForm = ({ pincode, onReset }) => {
  const { user } = useAuth();
  const [contact, setContact] = useState(user?.email || user?.mobile || "");
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    const c = contact.trim();
    if (!MOBILE_RE.test(c) && !/^\S+@\S+\.\S+$/.test(c)) return setError(t.waitlist.errContact);
    try { await api.post("/waitlist", { pincode, contact: c }); setDone(true); setError(""); }
    catch (err) { setError(apiError(err)); }
  };

  return (
    <div data-testid="waitlist-panel" className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-4 space-y-3">
      <div className="flex items-start gap-3">
        <BellRing size={20} className="text-[#92400E] shrink-0 mt-0.5" />
        <div>
          <p data-testid="waitlist-title" className="font-heading font-semibold">{t.waitlist.title}</p>
          {!done && <p className="text-sm text-[var(--pd-text2)]">{fmt(t.waitlist.body, { pincode })}</p>}
        </div>
      </div>
      {done ? (
        <p data-testid="waitlist-success" className="flex items-center gap-2 text-sm text-[#065F46]"><CheckCircle2 size={16} />{fmt(t.waitlist.done, { pincode })}</p>
      ) : (
        <form onSubmit={submit} className="flex gap-2">
          <input data-testid="waitlist-contact-input" className="pd-input" value={contact} onChange={(e) => setContact(e.target.value)} placeholder={t.waitlist.contactPh} />
          <button data-testid="waitlist-submit-btn" className="pd-btn px-4 shrink-0">{t.waitlist.submit}</button>
        </form>
      )}
      {error && <p data-testid="waitlist-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
      <button data-testid="waitlist-try-another" onClick={onReset} className="text-sm font-semibold text-[var(--pd-brand)]">{t.waitlist.tryAnother}</button>
    </div>
  );
};
