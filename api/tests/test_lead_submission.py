from sqlalchemy import select

from app.core.config import get_settings
from app.models.enums import LeadState, OutboxStatus
from app.models.lead import Lead
from app.models.lead_state_transition import LeadStateTransition
from app.models.outbox_message import OutboxMessage

VALID_PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
FAKE_EXECUTABLE = b"MZ" + b"\x90" * 100


def _submission_fields(**overrides):
    fields = {
        "first_name": "Jane",
        "last_name": "Doe",
        "email": "jane.doe@example.com",
    }
    fields.update(overrides)
    return fields


async def test_valid_submission_creates_lead_transition_and_outbox_rows(client, db_session):
    response = await client.post(
        "/api/v1/leads",
        data=_submission_fields(),
        files={"resume": ("resume.pdf", VALID_PDF, "application/pdf")},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["state"] == "PENDING"

    lead = await db_session.get(Lead, body["id"])
    assert lead is not None
    assert lead.state == LeadState.PENDING
    assert lead.email == "jane.doe@example.com"

    transitions = (
        await db_session.execute(
            select(LeadStateTransition).where(LeadStateTransition.lead_id == lead.id)
        )
    ).scalars().all()
    assert len(transitions) == 1
    assert transitions[0].from_state is None
    assert transitions[0].to_state == LeadState.PENDING

    outbox_rows = (
        await db_session.execute(
            select(OutboxMessage).where(
                OutboxMessage.payload["lead_id"].astext == str(lead.id)
            )
        )
    ).scalars().all()
    assert len(outbox_rows) == 2
    templates = {row.template for row in outbox_rows}
    assert templates == {"lead.prospect_confirmation", "lead.attorney_notification"}
    assert all(row.status == OutboxStatus.PENDING for row in outbox_rows)


async def test_oversized_file_returns_413(client):
    settings = get_settings()
    oversized = b"%PDF-1.4\n" + b"A" * (settings.max_upload_bytes + 1)

    response = await client.post(
        "/api/v1/leads",
        data=_submission_fields(email="oversized@example.com"),
        files={"resume": ("resume.pdf", oversized, "application/pdf")},
    )

    assert response.status_code == 413
    assert "MB" in response.json()["detail"]


async def test_disguised_executable_returns_400(client):
    response = await client.post(
        "/api/v1/leads",
        data=_submission_fields(email="disguised@example.com"),
        files={"resume": ("resume.pdf", FAKE_EXECUTABLE, "application/pdf")},
    )

    assert response.status_code == 400
    assert "match" in response.json()["detail"].lower()


async def test_path_traversal_filename_cannot_escape_storage(client, db_session):
    response = await client.post(
        "/api/v1/leads",
        data=_submission_fields(email="traversal@example.com"),
        files={"resume": ("../../../../etc/passwd.pdf", VALID_PDF, "application/pdf")},
    )

    assert response.status_code == 201, response.text
    lead_id = response.json()["id"]

    lead = await db_session.get(Lead, lead_id)
    assert lead is not None
    # The storage key is always server-generated (leads/{uuid}/{uuid}.ext);
    # the client's path components never reach it.
    assert lead.resume_key.startswith(f"leads/{lead_id}/")
    assert ".." not in lead.resume_key
    assert "/" not in lead.resume_key.removeprefix(f"leads/{lead_id}/")
    # The original filename is kept only as a sanitized display value.
    assert lead.resume_filename == "passwd.pdf"


async def test_rate_limit_trips_on_lead_submission(client):
    settings = get_settings()
    last_response = None
    for i in range(settings.rate_limit_per_hour + 1):
        last_response = await client.post(
            "/api/v1/leads",
            data=_submission_fields(email=f"rate-limit-{i}@example.com"),
            files={"resume": ("resume.pdf", VALID_PDF, "application/pdf")},
        )

    assert last_response.status_code == 429
