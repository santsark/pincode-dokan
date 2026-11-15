import { useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, apiError } from "@/lib/api";
import { t } from "@/translations/strings";

const D = t.delivery;

export const IssueDialog = ({ open, orderId, onClose, onDone }) => {
  const [type, setType] = useState("shop_closed");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const reset = () => { setType("shop_closed"); setNote(""); setError(""); };

  const submit = async () => {
    if (type === "other" && note.trim().length < 3) return setError(D.issueNoteRequired);
    setBusy(true);
    try { await api.post(`/delivery/jobs/${orderId}/issue`, { type, note: note.trim() }); toast.success(D.issueSent); reset(); onDone(); }
    catch (e) { setError(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <Dialog open={open} onOpenChange={(o) => { if (!o) { reset(); onClose(); } }}>
      <DialogContent aria-describedby={undefined} data-testid="issue-dialog" className="rounded-2xl w-[calc(100vw-2rem)] max-w-md">
        <DialogHeader><DialogTitle className="font-heading">{D.issueTitle}</DialogTitle></DialogHeader>
        <div className="grid gap-2">
          {Object.entries(D.issueTypes).map(([k, label]) => (
            <label key={k} data-testid={`issue-type-${k}`} className={`flex items-center gap-2 rounded-xl border p-3 text-sm cursor-pointer ${type === k ? "border-[var(--pd-brand)] bg-[#FFF4ED]" : "border-[var(--pd-border)]"}`}>
              <input type="radio" name="issue" className="accent-[#C2410C]" checked={type === k} onChange={() => { setType(k); setError(""); }} />{label}
            </label>
          ))}
        </div>
        <label className="block space-y-1.5">
          <span className="text-sm font-medium text-[var(--pd-text2)]">{D.issueNote}</span>
          <textarea data-testid="issue-note-input" rows={3} className="pd-input h-auto py-3" value={note} onChange={(e) => { setNote(e.target.value); setError(""); }} placeholder={D.issueNotePh} />
        </label>
        {error && <p data-testid="issue-error" role="alert" className="text-sm text-[#991B1B]">{error}</p>}
        <div className="flex gap-2">
          <button data-testid="issue-cancel-btn" onClick={() => { reset(); onClose(); }} className="h-11 px-4 rounded-xl border border-[var(--pd-border)]">{D.cancel}</button>
          <button data-testid="issue-submit-btn" disabled={busy} onClick={submit} className="flex-1 h-11 rounded-xl bg-[var(--pd-brand)] text-white font-semibold disabled:opacity-60">{D.submit}</button>
        </div>
      </DialogContent>
    </Dialog>
  );
};
