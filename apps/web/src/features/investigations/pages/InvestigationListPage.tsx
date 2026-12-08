import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { investigationsApi, type InvestigationSummary } from "../api";
import { CreateInvestigationForm } from "../components/CreateInvestigationForm";
import { Spinner } from "../../../shared/components/Spinner";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";
import { useSession } from "../../../shared/api/useSession";

function statusClass(s: string) {
  return `badge badge-status-${s.toLowerCase()}`;
}

function InvCard({ inv }: { inv: InvestigationSummary }) {
  const qc = useQueryClient();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const isLoggedIn = !!useSession()?.authenticated;

  const deleteMutation = useMutation({
    mutationFn: () => investigationsApi.delete(inv.id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investigations"] }),
  });

  const activateMutation = useMutation({
    mutationFn: () => investigationsApi.updateStatus(inv.id, "ACTIVE"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investigations"] }),
  });

  return (
    <div
      className="inv-card"
      style={{
        padding: 0,
        display: "flex",
        flexDirection: "column",
        ...(inv.status === "DRAFT" ? { borderStyle: "dashed" } : {}),
      }}
    >
      {/* Clickable body → navigates to detail */}
      <Link
        to={`/investigations/${inv.id}`}
        style={{ textDecoration: "none", color: "inherit", padding: "14px 16px", display: "block", flex: 1 }}
      >
        <div className="inv-card-header" style={{ padding: 0, border: "none", background: "none" }}>
          <span className="inv-card-title">{inv.title || inv.slug}</span>
          <span className={statusClass(inv.status)}>{inv.status}</span>
        </div>
        <div className="inv-card-slug" style={{ marginTop: 4 }}>{inv.slug}</div>
        {inv.primary_question && (
          <div style={{
            fontSize: 12, color: "var(--text-secondary)", marginTop: 6, fontStyle: "italic", lineHeight: 1.4,
            display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden",
          }}>
            {inv.primary_question}
          </div>
        )}
        <div className="inv-card-meta" style={{ marginTop: 6 }}>
          Created {new Date(inv.created_at).toLocaleDateString()}
        </div>
      </Link>

      {/* Action row — always visible, never navigates */}
      <div style={{
        display: "flex", gap: 6, alignItems: "center",
        padding: "8px 16px",
        borderTop: "1px solid var(--border)",
        background: "var(--surface-bg)",
        borderRadius: "0 0 var(--radius-md) var(--radius-md)",
      }}>
        <Link className="btn-secondary" to={`/investigations/${inv.id}`}>
          {inv.status === "DRAFT" ? "Resume →" : "Open →"}
        </Link>

        {inv.status === "DRAFT" && (
          <button
            type="button"
            className="btn-ghost"
            onClick={() => activateMutation.mutate()}
            disabled={activateMutation.isPending}
            style={{ color: "#166534", borderColor: "#166534" }}
          >
            {activateMutation.isPending ? "…" : "Activate"}
          </button>
        )}

        <div style={{ marginLeft: "auto", display: "flex", gap: 6, alignItems: "center" }}>
          {isLoggedIn && (!confirmDelete ? (
            <button type="button" className="btn-ghost" onClick={() => setConfirmDelete(true)}>
              Delete
            </button>
          ) : (
            <>
              <span style={{ fontSize: 12, color: "#991B1B", fontWeight: 600 }}>Archive?</span>
              <button type="button" className="btn-danger" onClick={() => deleteMutation.mutate()} disabled={deleteMutation.isPending}>
                {deleteMutation.isPending ? "…" : "Yes"}
              </button>
              <button type="button" className="btn-ghost" onClick={() => setConfirmDelete(false)}>
                No
              </button>
            </>
          ))}
        </div>
      </div>
    </div>
  );
}

export function InvestigationListPage() {
  const [creating, setCreating] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["investigations"],
    queryFn: investigationsApi.list,
  });

  return (
    <div className="page">
      <div className="page-header" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div>
          <div style={{ marginBottom: 8 }}>
            <Link to="/map" style={{ fontSize: 12, color: "var(--text-secondary)" }}>← Explore map</Link>
          </div>
          <h1>Investigations</h1>
          <p>Each investigation is a research context with a defined question, area, evidence and comparisons.</p>
        </div>
        {!creating && (
          <button className="btn-primary" style={{ flexShrink: 0, marginTop: 4 }} onClick={() => setCreating(true)}>
            + New investigation
          </button>
        )}
      </div>

      {creating && (
        <CreateInvestigationForm onCancel={() => setCreating(false)} />
      )}

      {isLoading && <Spinner label="Loading investigations…" />}
      {error && <ErrorMessage error={error} />}

      {!isLoading && !error && data?.length === 0 && !creating && (
        <div className="empty-state">
          <p>No investigations yet.</p>
          <p style={{ marginTop: 8, fontSize: 12 }}>Use the button above to create your first investigation.</p>
        </div>
      )}

      {data?.map((inv) => <InvCard key={inv.id} inv={inv} />)}
    </div>
  );
}
