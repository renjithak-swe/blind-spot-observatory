# Evidence classification: evaluation of the existing fields (owner item 6, D-F-6)

**Conclusion: no new enum and no migration now.** The existing fields can already keep
measurements, computed products, inferred claims, situated knowledge and speculation distinct.
M05 reviews this when it starts producing assessed products.

| Owner category | Existing representation |
|---|---|
| Measurement | `bso.evidence.evidence_kind = SOURCE_OBSERVATION` (sensor product as catalogued) or `FIELD_OBSERVATION`, with `epistemic_class = EMPIRICAL` |
| Computed product | `evidence_kind = DERIVED_PRODUCT`, plus a `processing_manifest` naming exact inputs, method, parameters and checksum (invariant 5) |
| Inferred claim | `bso.claim` with `epistemic_class = INFERRED`, linked to supporting and challenging evidence (invariant 6) |
| Situated knowledge | `epistemic_class = SITUATED` on evidence (e.g. a contribution) or on a claim |
| Speculation | `epistemic_class = SPECULATIVE` on a claim or alternative explanation (invariant 8) |

`evidence_kind` (what the item is) and `epistemic_class` (how it is known) are separate
columns. Both are independent of `review_state` (invariant 2).

**Scientific validation of unvalidated products.** Every processing manifest carries
`scientific_validation`, and the worker always writes `{"status": "NOT_ASSESSED"}`, separate
from `technical_validation`. Processing SUCCEEDED is not suitability (invariant 3). This status
is already explicit, so no new column is needed.

**Open for M05 (not decided here):**
- The status values that come after `NOT_ASSESSED`, and who may set them.
- The worker currently registers each published product as `DERIVED_PRODUCT` + `EMPIRICAL` (`worker/src/bso_worker/manifest.py`; deferred by D-S5-1). Whether a computed index should stay `EMPIRICAL` or become `INFERRED` is a scientific decision for M05.
- Whether `DERIVED_PRODUCT` evidence should be constrained to particular epistemic classes. Today
  the DB allows any combination. A rule would be a CHECK added by a forward-only migration,
  after existing rows are audited.
- How the passport and UI show `scientific_validation` next to the epistemic badge.
