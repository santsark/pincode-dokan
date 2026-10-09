import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export function usePincodes() {
  const [pincodes, setPincodes] = useState([]);
  useEffect(() => { api.get("/pincodes").then((r) => setPincodes(r.data)).catch(() => {}); }, []);
  return pincodes;
}
