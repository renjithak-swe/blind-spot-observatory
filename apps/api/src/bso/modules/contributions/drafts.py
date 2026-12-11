"""M08-S1: private contribution drafts, revisions, provisional consent options, preview, submission.

A draft is owner-only (policy.require_contribution own), has no consent record until the person
chooses one (deny by default), and is saved explicitly as numbered revisions. A save names the
revision it was based on; a mismatch is a 409 carrying the current revision, never a silent overwrite.
Consent vocabularies below are PROVISIONAL engineering defaults (no participant agreement or
community rule exists yet; those are collaborative decisions) and public publishing is disabled
until M09/M13. Authentication identity is not public attribution: the preview shows the chosen
attribution only.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import text

from bso import admission, policy
from bso.auth import ActorDep
from bso.db.session import DbDep
from bso.modules.contributions import media, pathways

router = APIRouter(tags=["contribution-drafts"])

CONTRIBUTION_TYPES = ("OBSERVATION", "INTERPRETATION", "CHALLENGE", "PROPOSAL", "NARRATIVE")
EPISTEMIC_CLASSES = ("EMPIRICAL", "INFERRED", "SITUATED", "SPECULATIVE")
PUBLIC_PUBLISHING_ENABLED = False  # no public projection exists before M09/M13

CONSENT_POLICY: dict[str, Any] = {
    "version": "provisional-0",
    "status": "PROVISIONAL",
    "note": "Provisional technical defaults for engineering. No participant agreement or community rule has been decided; wording needs co-design before any release.",
    "defaults": {"permitted_purposes": [], "permitted_audiences": [], "attribution_policy": None, "spatial_precision_policy": None,
                 "redistribution_allowed": False, "derivative_use_allowed": False, "ai_processing_allowed": False},
    "purposes": {"REVIEW": "Let reviewers read it to review it", "INVESTIGATION_DISPLAY": "Show it inside this investigation"},
    "audiences": {"STEWARDS": "Stewards (reviewers)", "INVESTIGATION_MEMBERS": "Members of this investigation",
                  "PUBLIC": "Anyone (not available: public publishing is not enabled)"},
    "attribution": {"ANONYMOUS": "Shown without a name", "DISPLAY_NAME": "Shown with my display name"},
    "spatial_precision": {"NONE": "Share no location", "AREA_ONLY": "Share only the investigation area, not exact coordinates"},
}


class DraftCreate(BaseModel):
    investigation_id: UUID
    contribution_type: str
    epistemic_class: str
    content: dict[str, Any]


class DraftSave(BaseModel):
    base_revision: int = Field(ge=1)
    content: dict[str, Any]


def _check_content(content: dict[str, Any]) -> None:
    if len(json.dumps(content)) > 100_000:
        raise HTTPException(status_code=413, detail="Draft content is too large (100 KB limit)")


def digest(content: dict[str, Any], revision: int, consent: dict[str, Any] | None) -> str:
    return hashlib.sha256(json.dumps({"content": content, "revision": revision, "consent": consent}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


async def _consent(db: Any, cid: UUID) -> dict[str, Any] | None:
    r = (await db.execute(text("""
        SELECT version_number, permitted_purposes, permitted_audiences, attribution_policy, spatial_precision_policy,
               redistribution_allowed, derivative_use_allowed, ai_processing_allowed, consent_text_version
        FROM bso.consent_record WHERE contribution_id = CAST(:c AS uuid) AND status = 'ACTIVE'
        ORDER BY version_number DESC LIMIT 1"""), {"c": str(cid)})).fetchone()
    return None if r is None else {k: (list(v) if isinstance(v, list) else v) for k, v in r._mapping.items()}


def eligibility(content: dict[str, Any], consent: dict[str, Any] | None) -> list[str]:
    """Reasons a draft cannot be submitted yet (empty = eligible). Explicit choices are required: no defaults are assumed."""
    why: list[str] = []
    if "pathway" in content:
        why.extend(pathways.missing(content))
    elif not any(isinstance(v, str) and v.strip() for v in content.values()):
        why.append("Write something in your own words first.")
    if consent is None:
        return [*why, "Choose who may see it (consent), how you are credited and what location is shared."]
    if not consent["permitted_purposes"] or not set(consent["permitted_purposes"]) <= set(CONSENT_POLICY["purposes"]):
        why.append("Choose at least one purpose from the offered list.")
    if not consent["permitted_audiences"] or not set(consent["permitted_audiences"]) <= set(CONSENT_POLICY["audiences"]):
        why.append("Choose at least one audience from the offered list.")
    if "PUBLIC" in consent["permitted_audiences"] and not PUBLIC_PUBLISHING_ENABLED:
        why.append("Public display is not available yet; remove it to submit.")
    if consent["attribution_policy"] not in CONSENT_POLICY["attribution"]:
        why.append("Choose how you want to be credited.")
    if consent["spatial_precision_policy"] not in CONSENT_POLICY["spatial_precision"]:
        why.append("Choose what location is shared.")
    return why


@router.get("/api/v1/consent/options")
async def consent_options() -> dict[str, Any]:
    """Public: the provisional vocabulary and deny-by-default starting point."""
    return {**CONSENT_POLICY, "public_publishing_enabled": PUBLIC_PUBLISHING_ENABLED}


@router.post("/api/v1/contribution-drafts", status_code=201)
async def create_draft(body: DraftCreate, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    if body.contribution_type not in CONTRIBUTION_TYPES or body.epistemic_class not in EPISTEMIC_CLASSES:
        raise HTTPException(status_code=422, detail="unknown contribution_type or epistemic_class")
    _check_content(body.content)
    pathways.validate(body.content, body.contribution_type, body.epistemic_class)
    await policy.require_investigation(db, actor, body.investigation_id, "write")
    row = (await db.execute(text("""
        INSERT INTO bso.contribution (investigation_id, contribution_type, epistemic_class, content, owner_actor_id, status)
        VALUES (CAST(:inv AS uuid), :t, CAST(:e AS bso.epistemic_class), CAST(:c AS jsonb), CAST(:o AS uuid), 'DRAFT')
        RETURNING id::text"""), {"inv": str(body.investigation_id), "t": body.contribution_type, "e": body.epistemic_class,
                                  "c": json.dumps(body.content), "o": str(actor.id)})).one()
    await db.execute(text("""INSERT INTO bso.contribution_revision (contribution_id, revision_number, content, saved_by_actor_id)
                             VALUES (CAST(:c AS uuid), 1, CAST(:j AS jsonb), CAST(:a AS uuid))"""),
                     {"c": row.id, "j": json.dumps(body.content), "a": str(actor.id)})
    return {"contribution_id": row.id, "revision": 1}


@router.get("/api/v1/me/contribution-drafts")
async def my_drafts(db: DbDep, actor: ActorDep) -> list[dict[str, Any]]:
    rows = (await db.execute(text("""
        SELECT id::text, investigation_id::text, contribution_type, epistemic_class::text AS epistemic_class, revision, updated_at::text AS updated_at
        FROM bso.contribution WHERE owner_actor_id = CAST(:a AS uuid) AND status = 'DRAFT' ORDER BY updated_at DESC LIMIT 100"""),
        {"a": str(actor.id)})).fetchall()
    return [dict(r._mapping) for r in rows]


@router.get("/api/v1/contributions/{contribution_id}/draft")
async def get_draft(contribution_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_contribution(db, actor, contribution_id, "own")
    r = (await db.execute(text("""SELECT id::text, investigation_id::text, contribution_type, epistemic_class::text AS epistemic_class,
        status, revision, content, submitted_digest FROM bso.contribution WHERE id = CAST(:c AS uuid)"""), {"c": str(contribution_id)})).one()
    consent = await _consent(db, contribution_id)
    return {**r._mapping, "consent": consent, "ineligible_reasons": eligibility(r.content, consent) if r.status == "DRAFT" else []}


@router.put("/api/v1/contributions/{contribution_id}/draft")
async def save_draft(contribution_id: UUID, body: DraftSave, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    _check_content(body.content)
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    cur = (await db.execute(text("SELECT status, revision, content, contribution_type, epistemic_class::text AS epistemic_class FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).one()
    if cur.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a draft can be edited; a submitted contribution is revised through review")
    pathways.validate(body.content, cur.contribution_type, cur.epistemic_class)
    if body.base_revision != cur.revision:
        raise HTTPException(status_code=409, detail={"error": "revision_conflict", "current_revision": cur.revision, "current_content": cur.content,
                                                    "message": "This draft changed since you opened it (another tab or device). Nothing was overwritten."})
    n = cur.revision + 1
    await db.execute(text("UPDATE bso.contribution SET content = CAST(:j AS jsonb), revision = :n WHERE id = CAST(:c AS uuid)"),
                     {"j": json.dumps(body.content), "n": n, "c": str(contribution_id)})
    await db.execute(text("""INSERT INTO bso.contribution_revision (contribution_id, revision_number, content, saved_by_actor_id)
                             VALUES (CAST(:c AS uuid), :n, CAST(:j AS jsonb), CAST(:a AS uuid))"""),
                     {"c": str(contribution_id), "n": n, "j": json.dumps(body.content), "a": str(actor.id)})
    return {"contribution_id": str(contribution_id), "revision": n}


@router.get("/api/v1/contributions/{contribution_id}/revisions")
async def revisions(contribution_id: UUID, db: DbDep, actor: ActorDep) -> list[dict[str, Any]]:
    await policy.require_contribution(db, actor, contribution_id, "own")
    rows = (await db.execute(text("""SELECT revision_number, created_at::text AS created_at, content FROM bso.contribution_revision
        WHERE contribution_id = CAST(:c AS uuid) ORDER BY revision_number DESC LIMIT 200"""), {"c": str(contribution_id)})).fetchall()
    return [dict(r._mapping) for r in rows]


@router.delete("/api/v1/contributions/{contribution_id}/draft", status_code=204)
async def discard_draft(contribution_id: UUID, db: DbDep, actor: ActorDep) -> None:
    """Explicit discard of a private, never-submitted draft: its revisions, consent choices and links go with it."""
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st != "DRAFT":
        raise HTTPException(status_code=409, detail="Only a private draft can be discarded; a submitted contribution is withdrawn, not deleted")
    for t in ("consent_record", "contribution_evidence_link"):
        await db.execute(text(f"DELETE FROM bso.{t} WHERE contribution_id = CAST(:c AS uuid)"), {"c": str(contribution_id)})
    await db.execute(text("DELETE FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})  # revisions cascade


@router.get("/api/v1/contributions/{contribution_id}/disclosure-preview")
async def disclosure_preview(contribution_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    """What each audience would see under the CURRENT consent, from the same eligibility rules as submission."""
    await policy.require_contribution(db, actor, contribution_id, "own")
    r = (await db.execute(text("SELECT status, content FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).one()
    consent = await _consent(db, contribution_id)
    attribution = {"ANONYMOUS": "Anonymous", "DISPLAY_NAME": actor.display_name}.get(str(consent["attribution_policy"]) if consent else "", "Not chosen")
    out = []
    for aud, label in CONSENT_POLICY["audiences"].items():
        allowed = consent is not None and aud in consent["permitted_audiences"]
        if aud == "PUBLIC":
            reason = "Public publishing is not enabled" if allowed or consent is None else "Not chosen"
            visible = False
        elif r.status == "DRAFT":
            visible, reason = False, "Nothing is shared while this is a draft"
        else:
            visible, reason = allowed, "Allowed by your consent" if allowed else "Not allowed by your consent"
        out.append({"audience": aud, "label": label, "visible": visible, "reason": reason,
                    "sees": {"text": True, "credited_as": attribution, "location": (consent or {}).get("spatial_precision_policy") or "NONE"} if visible else None})
    return {"status": r.status, "only_you_can_see_this_now": r.status == "DRAFT", "audiences": out, "consent_chosen": consent is not None}


@router.post("/api/v1/contributions/{contribution_id}/submit")
async def submit(contribution_id: UUID, db: DbDep, actor: ActorDep) -> dict[str, Any]:
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    r = (await db.execute(text("SELECT status, revision, content FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).one()
    if r.status != "DRAFT":
        raise HTTPException(status_code=409, detail="Already submitted")
    consent = await _consent(db, contribution_id)
    why = eligibility(r.content, consent)
    if why:
        raise HTTPException(status_code=422, detail={"error": "not_eligible", "reasons": why})
    assets = (await db.execute(text("SELECT sha256 FROM bso.contribution_asset WHERE contribution_id = CAST(:c AS uuid) ORDER BY created_at, id"), {"c": str(contribution_id)})).scalars().all()
    d = digest({**r.content, "_assets": list(assets)}, r.revision, consent)
    await db.execute(text("""UPDATE bso.contribution SET status = 'SUBMITTED', submitted_digest = :d, submitted_at = now()
                             WHERE id = CAST(:c AS uuid)"""), {"d": d, "c": str(contribution_id)})
    return {"contribution_id": str(contribution_id), "status": "SUBMITTED", "revision": r.revision, "digest": d, "review_state": "NOT_REVIEWED"}


# ---- sanitised image assets (M08-S2) -----------------------------------------------------------

# The decode runs in a resource-limited child process; at most two run at once so one account cannot starve the API.
_DECODE_SLOTS = asyncio.Semaphore(2)


@router.post("/api/v1/contributions/{contribution_id}/assets", status_code=201,
             dependencies=[admission.rate_limit("upload", lambda: admission.Limit(20, 12))])
async def upload_asset(contribution_id: UUID, db: DbDep, actor: ActorDep, file: Annotated[UploadFile, File()], alt_text: Annotated[str, Form(min_length=1, max_length=500)]) -> dict[str, Any]:
    await policy.require_contribution(db, actor, contribution_id, "own", lock=True)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if st != "DRAFT":
        raise HTTPException(status_code=409, detail="Images can only be added to a private draft")
    n = (await db.execute(text("SELECT count(*) FROM bso.contribution_asset WHERE contribution_id = CAST(:c AS uuid)"), {"c": str(contribution_id)})).scalar_one()
    if n >= media.MAX_ASSETS_PER_DRAFT:
        raise HTTPException(status_code=422, detail=f"At most {media.MAX_ASSETS_PER_DRAFT} images per draft")
    if not alt_text.strip():
        raise HTTPException(status_code=422, detail="Describe the image in a few words (alternative text)")
    raw = await file.read(media.MAX_UPLOAD_BYTES + 1)  # bounded read; the client's filename and Content-Type are ignored
    try:
        async with _DECODE_SLOTS:
            clean = await asyncio.to_thread(media.sanitize, raw)  # blocking subprocess: never on the event loop
    except media.MediaRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    row = (await db.execute(text("""INSERT INTO bso.contribution_asset (contribution_id, media_type, width, height, byte_size, sha256, alt_text, data)
        VALUES (CAST(:c AS uuid), :m, :w, :h, :n, :s, :a, :d) RETURNING id::text"""),
        {"c": str(contribution_id), "m": clean.media_type, "w": clean.width, "h": clean.height, "n": len(clean.data),
         "s": hashlib.sha256(clean.data).hexdigest(), "a": alt_text.strip(), "d": clean.data})).one()
    return {"asset_id": row.id, "media_type": clean.media_type, "width": clean.width, "height": clean.height, "byte_size": len(clean.data),
            "note": "Re-encoded: location, camera and other embedded data were removed. The original file was not kept."}


@router.get("/api/v1/contributions/{contribution_id}/assets")
async def list_assets(contribution_id: UUID, db: DbDep, actor: ActorDep) -> list[dict[str, Any]]:
    await policy.require_contribution(db, actor, contribution_id, "own")
    rows = (await db.execute(text("""SELECT id::text AS id, media_type, width, height, byte_size, alt_text FROM bso.contribution_asset
        WHERE contribution_id = CAST(:c AS uuid) ORDER BY created_at, id"""), {"c": str(contribution_id)})).fetchall()
    return [dict(r._mapping) for r in rows]


async def _asset_owner_check(db: Any, actor: Any, asset_id: UUID, lock: bool = False) -> Any:
    r = (await db.execute(text("SELECT contribution_id FROM bso.contribution_asset WHERE id = CAST(:a AS uuid)"), {"a": str(asset_id)})).fetchone()
    if r is None:
        raise HTTPException(status_code=404, detail="Not Found")
    await policy.require_contribution(db, actor, r.contribution_id, "own", lock=lock)  # 404 when not visible, 403 when visible but not yours
    return r.contribution_id


@router.get("/api/v1/contribution-assets/{asset_id}/content")
async def asset_content(asset_id: UUID, db: DbDep, actor: ActorDep) -> Response:
    """Authorised delivery only (owner in M08; scoped reviewer delivery arrives with M09). Never a reusable public URL."""
    await _asset_owner_check(db, actor, asset_id)
    r = (await db.execute(text("SELECT media_type, data FROM bso.contribution_asset WHERE id = CAST(:a AS uuid)"), {"a": str(asset_id)})).one()
    return Response(content=bytes(r.data), media_type=r.media_type, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox",
        "Cross-Origin-Resource-Policy": "same-origin"})


@router.delete("/api/v1/contribution-assets/{asset_id}", status_code=204)
async def delete_asset(asset_id: UUID, db: DbDep, actor: ActorDep) -> None:
    cid = await _asset_owner_check(db, actor, asset_id, lock=True)
    st = (await db.execute(text("SELECT status FROM bso.contribution WHERE id = CAST(:c AS uuid)"), {"c": str(cid)})).scalar_one()
    if st != "DRAFT":
        raise HTTPException(status_code=409, detail="Only an image on a private draft can be removed here; a submitted one is withdrawn")
    await db.execute(text("DELETE FROM bso.contribution_asset WHERE id = CAST(:a AS uuid)"), {"a": str(asset_id)})
