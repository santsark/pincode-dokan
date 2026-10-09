import { useCallback, useEffect, useState } from "react";
import { api, apiError } from "@/lib/api";

export function useApi(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const reload = useCallback(
    () => api.get(path).then((r) => { setData(r.data); setError(""); }).catch((e) => setError(apiError(e))),
    [path]
  );
  useEffect(() => { reload(); }, [reload]);
  return { data, error, reload, setData };
}
