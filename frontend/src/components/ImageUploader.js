import { useRef, useState } from "react";
import { ImagePlus, X, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, apiError, fileUrl } from "@/lib/api";
import { t } from "@/translations/strings";

const TYPES = ["image/jpeg", "image/png", "image/webp"];

export const ImageUploader = ({ value, onChange, max, testId }) => {
  const input = useRef(null);
  const [busy, setBusy] = useState(false);

  const upload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!TYPES.includes(file.type)) return toast.error(t.upload.errType);
    if (file.size > 5 * 1024 * 1024) return toast.error(t.upload.errSize);
    const form = new FormData();
    form.append("file", file);
    setBusy(true);
    try {
      const { data } = await api.post("/uploads", form);
      onChange([...value, data.id]);
    } catch (err) { toast.error(apiError(err)); } finally { setBusy(false); }
  };

  return (
    <div data-testid={testId} className="flex flex-wrap gap-2">
      {value.map((id) => (
        <div key={id} className="relative h-20 w-20 rounded-xl overflow-hidden border border-[var(--pd-border)] bg-[var(--pd-subtle)]">
          <img src={fileUrl(id)} alt="" className="h-full w-full object-cover" />
          <button type="button" aria-label={t.upload.remove} data-testid={`${testId}-remove-${id}`}
            onClick={() => onChange(value.filter((x) => x !== id))}
            className="absolute top-1 right-1 h-6 w-6 grid place-items-center rounded-full bg-black/60 text-white"><X size={14} /></button>
        </div>
      ))}
      {value.length < max && (
        <button type="button" data-testid={`${testId}-add`} disabled={busy} onClick={() => input.current?.click()}
          className="h-20 w-20 rounded-xl border border-dashed border-[var(--pd-border)] bg-white flex flex-col items-center justify-center gap-1 text-xs text-[var(--pd-muted)] hover:border-[var(--pd-brand)]">
          {busy ? <Loader2 size={18} className="animate-spin" /> : <ImagePlus size={18} />}
          {busy ? t.upload.uploading : t.upload.add}
        </button>
      )}
      <input ref={input} type="file" accept={TYPES.join(",")} className="hidden" onChange={upload} data-testid={`${testId}-input`} />
    </div>
  );
};
