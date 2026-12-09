// Reusable private image attachments for a draft (ADR A11 P0: JPEG/PNG, re-encoded server-side).
// The picture is shown through an authorised same-origin endpoint only. Alternative text is required.
import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { assetsApi } from "./api";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { C } from "../explore/pages/PlaceObservatoryPage";

export function AssetUploader({ draftId, locked }: { draftId: string; locked: boolean }) {
  const qc = useQueryClient();
  const assets = useQuery({ queryKey: ["draft-assets", draftId], queryFn: () => assetsApi.list(draftId) });
  const [alt, setAlt] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["draft-assets", draftId] }); };
  const up = useMutation({
    mutationFn: (f: File) => assetsApi.upload(draftId, f, alt.trim()),
    onSuccess: (r) => { setMsg(r.note); setAlt(""); if (input.current) input.current.value = ""; refresh(); },
  });
  const del = useMutation({ mutationFn: (id: string) => assetsApi.remove(id), onSuccess: refresh });
  return (
    <section aria-labelledby="as-h" style={{ marginTop: 14 }}>
      <h3 id="as-h" style={{ margin: "0 0 4px", fontSize: 16, color: C.ink }}>Photographs</h3>
      <p style={{ fontSize: 11, color: C.muted, margin: "0 0 6px" }}>JPEG or PNG, up to 10 MB. Each file is re-encoded on the server: location, camera and other hidden data are removed and the original is not kept. Only you can see them while this is a draft.</p>
      <ul style={{ display: "flex", gap: 8, flexWrap: "wrap", listStyle: "none", padding: 0, margin: "0 0 8px" }}>
        {assets.data?.map((a) => (
          <li key={a.id} style={{ width: 120, fontSize: 11 }}>
            <img src={assetsApi.url(a.id)} alt={a.alt_text} width={120} height={Math.round(120 * a.height / a.width)} style={{ maxWidth: "100%", height: "auto", borderRadius: 6 }} loading="lazy" />
            <div>{a.alt_text}</div>
            {!locked && <button type="button" onClick={() => del.mutate(a.id)} style={{ background: "none", border: "none", color: "#9B2C2C", cursor: "pointer", padding: 0, fontFamily: "inherit" }}>Remove</button>}
          </li>))}
      </ul>
      {assets.error && <ErrorMessage error={assets.error} />}
      {!locked && (
        <div style={{ display: "grid", gap: 6, maxWidth: 360 }}>
          <label style={{ fontSize: 12 }}>Describe the picture (alternative text, required)
            <input value={alt} maxLength={500} onChange={(e) => setAlt(e.target.value)} style={{ display: "block", width: "100%", boxSizing: "border-box", padding: 6, border: `1px solid ${C.line}`, borderRadius: 6, fontFamily: "inherit" }} /></label>
          <label style={{ fontSize: 12 }}>Choose a JPEG or PNG
            <input ref={input} type="file" accept="image/jpeg,image/png" disabled={!alt.trim() || up.isPending}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) up.mutate(f); }} style={{ display: "block" }} /></label>
          {!alt.trim() && <span style={{ fontSize: 11, color: C.muted }}>Write the description first; then the file chooser unlocks.</span>}
        </div>)}
      {up.isPending && <p role="status" style={{ fontSize: 12 }}>Checking and re-encoding…</p>}
      {msg && !up.isPending && <p role="status" style={{ fontSize: 12 }}>{msg}</p>}
      {up.error && <ErrorMessage error={up.error} />}
      {del.error && <ErrorMessage error={del.error} />}
    </section>
  );
}
