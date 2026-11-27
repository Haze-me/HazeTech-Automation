"""CSV import and export."""
import csv
import io

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..models import Lead
from ..schemas import LeadCreate
from . import activity, leads
from .timeutils import APP_TZ

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000

IMPORT_FIELDS = [
    "business_name", "industry", "contact_person", "phone", "whatsapp", "email", "city", "state",
    "address", "website_url", "social_url", "source", "website_status", "status", "notes",
    "consent_status", "consent_source", "do_not_contact",
]
EXPORT_FIELDS = IMPORT_FIELDS + ["created_at", "last_contacted_at", "next_follow_up_date"]

ALIASES = {
    "business": "business_name", "company": "business_name", "company_name": "business_name",
    "name": "business_name", "contact": "contact_person", "contact_name": "contact_person",
    "phone_number": "phone", "telephone": "phone", "whatsapp_number": "whatsapp",
    "email_address": "email", "business_address": "address", "website": "website_url",
    "social": "social_url", "social_media": "social_url", "social_media_url": "social_url",
    "lead_source": "source", "lead_status": "status",
}

# Spreadsheets run cells that start with these as formulas.
RISKY = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value) -> str:
    value = "" if value is None else str(value)
    return f"'{value}" if value.startswith(RISKY) else value


def _restore(value: str) -> str:
    return value[1:] if value.startswith("'") and value[1:].startswith(RISKY) else value


def write_csv(rows: list[list]) -> str:
    buffer = io.StringIO()
    csv.writer(buffer).writerows([[safe_cell(c) for c in row] for row in rows])
    return "﻿" + buffer.getvalue()  # BOM so Excel reads it as UTF-8


def export(items: list[Lead]) -> str:
    def value(lead: Lead, field: str):
        v = getattr(lead, field)
        if field == "do_not_contact":
            return "yes" if v else "no"
        if field in ("created_at", "last_contacted_at") and v:
            return v.astimezone(APP_TZ).strftime("%Y-%m-%d %H:%M")
        return v

    return write_csv([EXPORT_FIELDS] + [[value(lead, f) for f in EXPORT_FIELDS] for lead in items])


def _header(name: str) -> str:
    key = "_".join(name.strip().lower().replace("-", " ").split())
    return ALIASES.get(key, key)


def _row_values(raw: dict) -> dict:
    values = {}
    for field in IMPORT_FIELDS:
        cell = _restore((raw.get(field) or "").strip())
        if not cell:
            continue
        if field in ("status", "website_status", "consent_status"):
            cell = "_".join(cell.lower().replace("-", " ").split())
        if field == "do_not_contact":
            if cell.lower() not in ("yes", "no", "true", "false", "1", "0"):
                raise ValueError("do_not_contact: use yes or no")
            cell = cell.lower() in ("yes", "true", "1")
        values[field] = cell
    return values


def import_csv(db: Session, content: bytes, user_id: int, dry_run: bool, include_possible: bool) -> dict:
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 2 MB")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "Save the file as 'CSV UTF-8' and try again") from None
    try:
        reader = csv.reader(io.StringIO(text, newline=""))
        table = list(reader)
    except csv.Error as error:
        raise HTTPException(422, f"Could not read the CSV file: {error}") from None
    if not table:
        raise HTTPException(422, "The file is empty")
    headers = [_header(h) for h in table[0]]
    if "business_name" not in headers:
        raise HTTPException(422, "The file needs a 'business_name' column")
    if len(set(headers)) != len(headers):
        raise HTTPException(422, "Two columns have the same meaning. Remove one of them")
    data = [(n, row) for n, row in enumerate(table[1:], start=2) if any(c.strip() for c in row)]
    if len(data) > MAX_ROWS:
        raise HTTPException(422, f"Import at most {MAX_ROWS} rows at a time")

    created = 0
    skipped: list[dict] = []
    # Preview runs the real import and rolls it back, so both always agree.
    savepoint = db.begin_nested()
    for number, row in data:
        raw = dict(zip(headers, row, strict=False))
        name = (raw.get("business_name") or "").strip()
        try:
            item = LeadCreate(**_row_values(raw), allow_possible_duplicate=include_possible)
            with db.begin_nested():
                leads.create(db, item, user_id, log_activity=False)
            created += 1
        except leads.DuplicateLead as dup:
            match = dup.matches[0]
            reason = (f"{'Duplicate' if dup.blocking else 'Possible duplicate'} of "
                      f"'{match['business_name']}' (same {', '.join(match['reasons'])})"
                      f"{' — archived' if match['archived'] else ''}")
            skipped.append({"row": number, "business_name": name, "type": "duplicate" if dup.blocking
                            else "possible_duplicate", "reason": reason})
        except ValidationError as error:
            first = error.errors()[0]
            skipped.append({"row": number, "business_name": name, "type": "invalid",
                            "reason": f"{first['loc'][-1]}: {first['msg'].removeprefix('Value error, ')}"})
        except (ValueError, HTTPException) as error:
            skipped.append({"row": number, "business_name": name, "type": "invalid",
                            "reason": getattr(error, "detail", str(error))})
    if dry_run:
        savepoint.rollback()
    else:
        savepoint.commit()
        if created:
            activity.log(db, user_id, "leads_imported", f"Imported {created} lead(s) from CSV")
    return {"dry_run": dry_run, "total_rows": len(data), "created": created, "skipped": skipped}
