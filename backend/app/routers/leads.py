from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..deps import DB, CurrentUser, current_user
from ..models import Lead, LeadStatus, WebsiteStatus
from ..schemas import EraseIn, LeadCreate, LeadOut, LeadPage, LeadUpdate
from ..services import activity, csv_io, leads
from ..services.timeutils import now, today

router = APIRouter(prefix="/leads", tags=["Leads"], dependencies=[Depends(current_user)])


def get_lead(db: Session, lead_id: int, for_update: bool = False) -> Lead:
    lead = db.get(Lead, lead_id, with_for_update=for_update)
    if not lead:
        raise HTTPException(404, "Lead not found")
    return lead


def filters(
    search: Annotated[str, Query(max_length=100)] = "",
    industry: str = "", state: str = "", city: str = "",
    website_status: WebsiteStatus | Literal[""] = "",
    status: LeadStatus | Literal[""] = "",
    archived: bool = False,
) -> dict:
    return {"search": search, "industry": industry, "state": state, "city": city,
            "website_status": website_status, "status": status, "archived": archived}


Filters = Annotated[dict, Depends(filters)]
SortField = Literal["business_name", "industry", "city", "status", "created_at",
                    "last_contacted_at", "next_follow_up_date"]


def _download(content: str, filename: str) -> Response:
    return Response(content, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("", response_model=LeadPage)
def list_leads(db: DB, f: Filters, sort: SortField = "created_at",
               direction: Literal["asc", "desc"] = "desc",
               page: Annotated[int, Query(ge=1)] = 1,
               page_size: Annotated[int, Query(ge=1, le=100)] = 20):
    query = leads.filtered(**f)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(leads.ordered(query, sort, direction).offset((page - 1) * page_size).limit(page_size))
    return {"items": items.all(), "total": total, "page": page, "page_size": page_size}


@router.get("/options")
def filter_options(db: DB):
    """Values for the filter dropdowns, taken from real records."""
    def distinct(column):
        return list(db.scalars(
            select(func.min(column)).where(Lead.archived_at.is_(None), column != "")
            .group_by(func.lower(column)).order_by(func.lower(column))
        ))
    return {"industries": distinct(Lead.industry), "states": distinct(Lead.state),
            "cities": distinct(Lead.city), "sources": distinct(Lead.source)}


@router.get("/export")
def export_leads(db: DB, f: Filters, sort: SortField = "created_at",
                 direction: Literal["asc", "desc"] = "desc"):
    items = db.scalars(leads.ordered(leads.filtered(**f), sort, direction)).all()
    return _download(csv_io.export(items), f"hazetech-leads-{today():%Y-%m-%d}.csv")


@router.get("/import/template")
def import_template():
    return _download(csv_io.write_csv([csv_io.IMPORT_FIELDS]), "hazetech-leads-template.csv")


@router.post("/import")
def import_leads(db: DB, user: CurrentUser, file: Annotated[UploadFile, File()],
                 dry_run: bool = True, include_possible: bool = False):
    content = file.file.read(csv_io.MAX_BYTES + 1)
    result = csv_io.import_csv(db, content, user.id, dry_run, include_possible)
    db.commit()
    return result


@router.post("", response_model=LeadOut, status_code=201)
def create_lead(data: LeadCreate, db: DB, user: CurrentUser):
    lead = leads.create(db, data, user.id)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/{lead_id}", response_model=LeadOut)
def read_lead(lead_id: int, db: DB):
    return get_lead(db, lead_id)


@router.patch("/{lead_id}", response_model=LeadOut)
def update_lead(lead_id: int, data: LeadUpdate, db: DB, user: CurrentUser):
    lead = get_lead(db, lead_id, for_update=True)
    if lead.archived_at:
        raise HTTPException(409, "Restore this lead before editing it")
    leads.update(db, lead, data, user.id)
    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}", status_code=204)
def archive_lead(lead_id: int, db: DB, user: CurrentUser):
    """'Delete' archives, so outreach history survives and the lead can be restored."""
    lead = get_lead(db, lead_id, for_update=True)
    if not lead.archived_at:
        lead.archived_at = now()
        activity.log(db, user.id, "lead_archived", f"Deleted lead {lead.business_name}", lead.id)
        db.commit()


@router.post("/{lead_id}/restore", response_model=LeadOut)
def restore_lead(lead_id: int, db: DB, user: CurrentUser):
    lead = get_lead(db, lead_id, for_update=True)
    if lead.archived_at:
        lead.archived_at = None
        activity.log(db, user.id, "lead_restored", f"Restored lead {lead.business_name}", lead.id)
        db.commit()
        db.refresh(lead)
    return lead


@router.post("/{lead_id}/erase", status_code=204)
def erase_lead(lead_id: int, data: EraseIn, db: DB, user: CurrentUser):
    """Permanent removal, for data-erasure requests. Also removes the lead's history."""
    lead = get_lead(db, lead_id, for_update=True)
    if not lead.archived_at:
        raise HTTPException(409, "Delete (archive) the lead first")
    if data.confirm_name.casefold() != lead.business_name.casefold():
        raise HTTPException(422, "The business name does not match")
    db.delete(lead)
    activity.log(db, user.id, "lead_erased", "Permanently erased a lead")
    db.commit()
