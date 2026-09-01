import uuid

from app.models.enums import LeadState
from app.repositories.lead_repository import LeadRepository
from app.repositories.lead_state_transition_repository import LeadStateTransitionRepository


async def _create_lead(db_session, email: str = "lead@example.com"):
    lead = await LeadRepository(db_session).create(
        id=uuid.uuid4(),
        first_name="Jane",
        last_name="Doe",
        email=email,
        resume_key=f"leads/{uuid.uuid4()}/resume.pdf",
        resume_filename="resume.pdf",
        resume_content_type="application/pdf",
        resume_size_bytes=1024,
        resume_sha256="0" * 64,
    )
    # Mirror LeadSubmissionService.submit(), which always writes the
    # initial null -> PENDING transition alongside the lead itself.
    await LeadStateTransitionRepository(db_session).create(
        lead_id=lead.id, from_state=None, to_state=LeadState.PENDING
    )
    await db_session.commit()
    return lead


async def test_valid_transition_sets_state_and_first_contacted_at(authed_client, db_session):
    lead = await _create_lead(db_session)

    response = await authed_client.patch(
        f"/api/v1/leads/{lead.id}/state",
        json={"to_state": "REACHED_OUT", "note": "Called and left a voicemail"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["state"] == "REACHED_OUT"
    assert body["first_contacted_at"] is not None
    assert len(body["transitions"]) == 2
    assert body["transitions"][-1]["note"] == "Called and left a voicemail"


async def test_illegal_transition_returns_409(authed_client, db_session):
    lead = await _create_lead(db_session, email="already-reached@example.com")

    first = await authed_client.patch(
        f"/api/v1/leads/{lead.id}/state", json={"to_state": "REACHED_OUT"}
    )
    assert first.status_code == 200

    second = await authed_client.patch(
        f"/api/v1/leads/{lead.id}/state", json={"to_state": "REACHED_OUT"}
    )
    assert second.status_code == 409
    assert second.json()["allowed_targets"] == []
