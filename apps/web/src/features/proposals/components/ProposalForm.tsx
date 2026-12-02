import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { proposalsApi, type CreateProposalRequest } from "../api";

const METHOD_TYPES = [
  "FIELD_ACOUSTIC_MONITORING",
  "REMOTE_SENSING",
  "GROUND_TRUTH_SURVEY",
  "WATER_QUALITY_SAMPLING",
  "COMMUNITY_OBSERVATION",
  "EXPLORATORY",
  "OTHER",
];

export function ProposalForm({ investigationId, originatingLimitationId, onCreated, onCancel }: {
  investigationId: string;
  originatingLimitationId?: string;
  onCreated: () => void;
  onCancel?: () => void;
}) {
  const qc = useQueryClient();

  const [question, setQuestion] = useState("");
  const [methodType, setMethodType] = useState("EXPLORATORY");
  const [methodDesc, setMethodDesc] = useState("");
  const [isExploratory, setIsExploratory] = useState(true);
  const [frequency, setFrequency] = useState("");
  const [duration, setDuration] = useState("");
  const [equipment, setEquipment] = useState("");

  const mutation = useMutation({
    mutationFn: (body: CreateProposalRequest) => proposalsApi.create(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["proposals", investigationId] });
      onCreated();
      setQuestion("");
      setMethodDesc("");
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim() || !methodDesc.trim()) return;

    mutation.mutate({
      investigation_id: investigationId,
      question: question.trim(),
      target_variables: { primary: "— not yet specified" },
      proposed_method: {
        type: methodType,
        description: methodDesc.trim(),
        is_exploratory: isExploratory,
      },
      ...(originatingLimitationId ? { originating_limitation_id: originatingLimitationId } : {}),
      ...(frequency.trim() ? { proposed_frequency: frequency.trim() } : {}),
      ...(duration.trim() ? { proposed_duration: duration.trim() } : {}),
      ...(equipment.trim() ? { equipment_or_source: equipment.trim() } : {}),
    });
  }

  return (
    <form onSubmit={handleSubmit} style={{ padding: "16px 0" }}>
      {originatingLimitationId && (
        <div style={{ marginBottom: 12, padding: "8px 12px", fontSize: 12, background: "#F5F3FF", border: "1px solid #DDD6FE", borderRadius: 4, color: "#6D28D9" }}>
          This proposal will be linked to the limitation above.
        </div>
      )}
      <label className="form-label" style={{ marginBottom: 12 }}>
        Research question or observation gap
        <textarea
          className="form-textarea"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          rows={3}
          placeholder="What additional observation would address a known gap?"
          required
        />
      </label>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 12 }}>
        <label className="form-label">
          Method type
          <select
            className="form-select"
            value={methodType}
            onChange={(e) => setMethodType(e.target.value)}
          >
            {METHOD_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
        </label>
        <label className="form-label" style={{ justifyContent: "flex-end", paddingTop: 20 }}>
          <span style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={isExploratory}
              onChange={(e) => setIsExploratory(e.target.checked)}
            />
            <span style={{ fontSize: 12 }}>Exploratory (no established protocol)</span>
          </span>
        </label>
      </div>

      <label className="form-label" style={{ marginBottom: 12 }}>
        Method description
        <textarea
          className="form-textarea"
          value={methodDesc}
          onChange={(e) => setMethodDesc(e.target.value)}
          rows={2}
          placeholder="Describe the proposed approach"
          required
        />
      </label>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 12, marginBottom: 16 }}>
        <label className="form-label">
          Frequency (optional)
          <input
            className="form-input"
            value={frequency}
            onChange={(e) => setFrequency(e.target.value)}
            placeholder="e.g. Monthly"
          />
        </label>
        <label className="form-label">
          Duration (optional)
          <input
            className="form-input"
            value={duration}
            onChange={(e) => setDuration(e.target.value)}
            placeholder="e.g. 12 months"
          />
        </label>
        <label className="form-label">
          Equipment / source (optional)
          <input
            className="form-input"
            value={equipment}
            onChange={(e) => setEquipment(e.target.value)}
            placeholder="e.g. AudioMoth"
          />
        </label>
      </div>

      {mutation.error && (
        <div className="error-box" style={{ marginBottom: 8 }}>
          {String(mutation.error)}
        </div>
      )}

      <div style={{ display: "flex", gap: 8 }}>
        <button
          type="submit"
          className="btn-primary"
          disabled={mutation.isPending || !question.trim() || !methodDesc.trim()}
        >
          {mutation.isPending ? "Submitting…" : "Submit proposal"}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} style={{ padding: "7px 14px", fontSize: 13, background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
