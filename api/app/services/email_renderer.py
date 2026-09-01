from pathlib import Path
from typing import Any

import jinja2

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates" / "email"

_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(_TEMPLATES_DIR),
    autoescape=jinja2.select_autoescape(["html", "jinja2"]),
)


def _subject_for(template: str, payload: dict[str, Any]) -> str:
    if template == "lead.prospect_confirmation":
        return "We've received your submission"
    if template == "lead.attorney_notification":
        return f"New lead: {payload['first_name']} {payload['last_name']}"
    raise ValueError(f"unknown email template: {template}")


def render_email(template: str, payload: dict[str, Any]) -> tuple[str, str, str]:
    """Returns (subject, html_body, text_body)."""
    base_name = template.replace(".", "_")
    html_body = _env.get_template(f"{base_name}.html.jinja2").render(**payload)
    text_body = _env.get_template(f"{base_name}.txt.jinja2").render(**payload)
    subject = _subject_for(template, payload)
    return subject, html_body, text_body
