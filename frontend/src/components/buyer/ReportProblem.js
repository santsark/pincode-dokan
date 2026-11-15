import { useState } from "react";
import { toast } from "sonner";
import { Flag } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { useApi } from "@/hooks/useApi";
import { ImageUploader } from "@/components/ImageUploader";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { t } from "@/translations/strings";

const O = t.orders;

export const ReportProblem = ({ order }) => {
  const { data, setData } = useApi(`/buyer/orders/${order.id}/dispute`);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ type: "wrong_item", note: "", photos: [] });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!data) return null;
  const d = data.dispute;
  if (d) return (
    <section data-testid="dispute-status" className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-4 text-sm space-y-1">
      <p className="font-semibold">{O.problemStatus}: {O.problemTypes[d.type]}</p>
      <p>{d.status === "open" ? O.disputeOpen : `${O.disputeResolved} \u2013 ${O.outcomes[d.outcome.decision]}`}</p>
    </section>
  );
  const within = Date.now() - new Date(order.delivered_at || order.updated_at).getTime() < 48 * 3600 * 1000;
  if (!within) return null;

  const submit = async () => {
    if (f.type === "other" && f.note.trim().length < 3) return setError(O.problemErr);
    setBusy(true);
    try {
      const { data: res } = await api.post(`/buyer/orders/${order.id}/dispute`, { type: f.type, note: f.note.trim(), photo: f.photos[0] || null });
      setData({ dispute: res }); setOpen(false); toast.success(O.problemSent);
    } catch (e) { setError(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <>
      <button data-testid="btn-report-problem" onClick={() => setOpen(true)} className="w-full h-12 rounded-xl border border-[var(--pd-border)] bg-white font-semibold inline-flex items-center justify-center gap-2"><Flag size={16} />{O.reportProblem}</button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent aria-describedby={undefined} data-testid="report-problem-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md max-h-[90vh] overflow-y-auto">
          <DialogHeader><DialogTitle className="font-heading">{O.problemTitle}</DialogTitle></DialogHeader>
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(O.problemTypes).map(([k, label]) => (
              <button key={k} type="button" data-testid={`problem-type-${k}`} onClick={() => { setF({ ...f, type: k }); setError(""); }}
                className={`h-10 rounded-xl border text-sm ${f.type === k ? "border-[var(--pd-brand)] bg-[#FFF4ED] text-[var(--pd-brand)] font-semibold" : "border-[var(--pd-border)]"}`}>{label}</button>
            ))}
          </div>
          <label className="block space-y-1.5"><span className="text-sm font-medium text-[var(--pd-text2)]">{O.problemNote}</span>
            <textarea data-testid="problem-note-input" rows={3} className="pd-input h-auto py-3" value={f.note} placeholder={O.problemNotePh} onChange={(e) => { setF({ ...f, note: e.target.value }); setError(""); }} />
          </label>
          <div className="space-y-1.5"><span className="text-sm font-medium text-[var(--pd-text2)]">{O.problemPhoto}</span>
            <ImageUploader testId="problem-photo" max={1} value={f.photos} onChange={(photos) => setF({ ...f, photos })} />
          </div>
          {error && <p data-testid="problem-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
          <div className="flex gap-2">
            <button data-testid="problem-cancel-btn" onClick={() => setOpen(false)} className="h-11 px-4 rounded-xl border border-[var(--pd-border)]">{O.problemCancel}</button>
            <button data-testid="problem-submit-btn" disabled={busy} onClick={submit} className="pd-btn flex-1 h-11">{O.problemSubmit}</button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
};
