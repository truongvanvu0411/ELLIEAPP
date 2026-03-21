from __future__ import annotations

import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.requests import Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRouter
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.constants import (
    BUNDLED_LOGO_PATH,
    DEFAULT_SHEET_NAME,
    LOGO_PATH,
    MASTER_CATEGORY_PIPELINE_STATUS,
    MASTER_CATEGORY_PRIORITY_STAGE,
    MASTER_CATEGORY_TASK_STATUS,
    TASK_PRIORITIES,
)
from app.database import DatabaseManager
from app.services.core import (
    AttachmentService,
    CustomerService,
    DashboardService,
    ExcelImportService,
    MasterDataService,
    OpportunityService,
    TaskService,
    UserService,
    ValidationError,
    WorkspaceService,
)
from app.services.extensions import AIService, AppSettingsService, ForecastService, MindmapService


WEB_DIST_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
FONT_DIR = Path(__file__).resolve().parents[2] / "font-montserrat"


class OpportunityPayload(BaseModel):
    title: str
    customer_id: int | None = None
    department_name: str = ""
    pipeline_status: str
    priority_stage: str
    money_currency: str = "JPY"
    exchange_rate_jpy_vnd: float = 165.0
    expected_revenue: str = ""
    expected_revenue_jpy: float = 0
    expected_revenue_vnd: float = 0
    target_start_time: str = ""
    forecast_certainty: str = ""
    contract_signing_date: str = ""
    target_contract_month: str = ""
    expected_revenue_onsite: float = 0
    expected_revenue_onsite_jpy: float = 0
    expected_revenue_onsite_vnd: float = 0
    expected_revenue_offshore: float = 0
    expected_revenue_offshore_jpy: float = 0
    expected_revenue_offshore_vnd: float = 0
    actual_revenue_onsite: float = 0
    actual_revenue_onsite_jpy: float = 0
    actual_revenue_onsite_vnd: float = 0
    actual_revenue_offshore: float = 0
    actual_revenue_offshore_jpy: float = 0
    actual_revenue_offshore_vnd: float = 0
    forecast_note: str = ""
    planning_target_revenue: str = ""
    planning_target_revenue_jpy: float = 0
    planning_target_revenue_vnd: float = 0
    planning_target_quarter: str = ""
    planning_fiscal_year: str = ""
    planning_target_start_date: str = ""
    planning_target_end_date: str = ""
    contract_lead_time_days: int = 14
    delivery_prep_days: int = 14
    onsite_unit_price: float = 900000
    onsite_unit_price_jpy: float = 900000
    onsite_unit_price_vnd: float = 148500000
    offshore_unit_price: float = 450000
    offshore_unit_price_jpy: float = 450000
    offshore_unit_price_vnd: float = 74250000
    sales_model_preference: str = ""
    customer_need_type: str = ""
    delivery_mode: str = ""
    planning_assumptions: str = ""
    planning_questions: str = ""
    stakeholders: list["StakeholderPayload"] | None = None
    detail: str = ""
    external_pic_name: str = ""


class StakeholderPayload(BaseModel):
    id: int | None = None
    person_name: str = ""
    stakeholder_type: str = "Support"
    party_type: str = "internal"
    role_title: str = ""
    responsibility: str = ""
    involvement_stage: str = ""
    action_deadline: str = ""
    note: str = ""


class StagePayload(BaseModel):
    opportunity_id: int
    stage_name: str
    stage_status: str
    description: str = ""


class StageUpdatePayload(BaseModel):
    stage_name: str
    stage_status: str
    description: str = ""


class SubtaskPayload(BaseModel):
    id: int | None = None
    title: str = ""
    pic_name: str = ""
    deadline: str | None = None
    note: str = ""


class TaskPayload(BaseModel):
    opportunity_id: int
    phase_id: int | None = None
    stage_name: str = ""
    stage_status: str = ""
    title: str
    owner_name: str = ""
    pic_name: str = ""
    manual_status: str = "Not Started"
    start_date: str | None = None
    end_date: str | None = None
    deadline: str | None = None
    next_action: str = ""
    description: str = ""
    priority: str = "Normal"
    latest_update_summary: str = ""
    subtasks: list[SubtaskPayload] | None = None


class TaskStatusPayload(BaseModel):
    manual_status: str = Field(..., min_length=1)


class ImportPayload(BaseModel):
    sheet_name: str = DEFAULT_SHEET_NAME


class MasterValuePayload(BaseModel):
    value: str


class CustomerPayload(BaseModel):
    name: str
    note: str = ""


class UserPayload(BaseModel):
    value: str
    email: str = ""
    user_type: str = "internal"
    is_selectable_for_owner: bool = True
    is_selectable_for_pic: bool = True
    search_alias: str = ""


class ForecastRecordUpdatePayload(BaseModel):
    certainty: str = ""
    rev_type: str = ""
    override_note: str = ""
    monthly_rev_vnd: dict[str, float] | None = None
    opportunity_id: int | None = None


class AISettingsPayload(BaseModel):
    ai_enabled: bool = False
    ai_provider: str = "gemini"
    openai_api_key: str = ""
    gemini_api_key: str = ""
    openai_reasoning_level: str = "medium"
    openai_planning_model: str = "gpt-5.4"
    openai_text_model: str = "gpt-5-mini"
    gemini_planning_model: str = "gemini-2.5-flash"
    gemini_text_model: str = "gemini-2.5-flash-lite"


class SystemSettingsPayload(BaseModel):
    jpy_vnd_rate: float = 165.0


class AIActionPayload(BaseModel):
    text: str
    context: str = ""


class MindmapNodePayload(BaseModel):
    label: str
    node_type: str = "note"
    x: float = 0
    y: float = 0
    parent_id: int | None = None
    sort_order: int | None = None
    metadata: dict[str, Any] | None = None


class MindmapNodeUpdatePayload(BaseModel):
    label: str | None = None
    node_type: str | None = None
    x: float | None = None
    y: float | None = None
    parent_id: int | None = None
    metadata: dict[str, Any] | None = None


class MindmapEdgePayload(BaseModel):
    source_node_id: int
    target_node_id: int
    label: str = ""


class MindmapDocumentPayload(BaseModel):
    title: str | None = None
    document: dict[str, Any]
    viewport: dict[str, Any] | None = None


class MindmapAIExpandPayload(BaseModel):
    node_text: str
    node_note: str = ""
    max_children: int = 5


class MindmapAIPolishPayload(BaseModel):
    node_text: str
    node_note: str = ""


class MindmapAISmartCreatePayload(BaseModel):
    max_branches: int = 6
    target_revenue: str = ""
    target_quarter: str = ""
    fiscal_year: str = ""
    target_start_date: str = ""
    target_end_date: str = ""
    contract_lead_time_days: int = 14
    delivery_prep_days: int = 14
    onsite_unit_price: float = 900000
    offshore_unit_price: float = 450000
    sales_model_preference: str = ""
    customer_need_type: str = ""
    delivery_mode: str = ""
    planning_notes: str = ""
    planning_questions: str = ""
    stakeholders: list[StakeholderPayload] | None = None


class MindmapAIConvertTasksPayload(BaseModel):
    focus_node_id: str | None = None


VALID_MASTER_CATEGORIES = {
    MASTER_CATEGORY_TASK_STATUS,
    MASTER_CATEGORY_PIPELINE_STATUS,
    MASTER_CATEGORY_PRIORITY_STAGE,
}


class ServiceRegistry:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.workspace = WorkspaceService(db)
        self.workspace.ensure_workspace()
        self.master_data = MasterDataService(db)
        self.users = UserService(db)
        self.customers = CustomerService(db)
        self.attachments = AttachmentService(db)
        self.dashboard = DashboardService(db)
        self.opportunities = OpportunityService(db)
        self.tasks = TaskService(db)
        self.imports = ExcelImportService(db)
        self.app_settings = AppSettingsService(db)
        self.ai = AIService(self.app_settings)
        self.forecast = ForecastService(db)
        self.mindmap = MindmapService(db)


def get_services(request: Request) -> ServiceRegistry:
    return request.app.state.services


def resolve_brand_logo() -> Path:
    for candidate in (BUNDLED_LOGO_PATH, LOGO_PATH):
        path = Path(candidate)
        if path.exists():
            return path
    raise FileNotFoundError("Brand logo not found.")


def validate_category(category: str) -> str:
    if category not in VALID_MASTER_CATEGORIES:
        raise HTTPException(status_code=404, detail="Master data category not found.")
    return category


def resolve_phase_id(payload: TaskPayload, services: ServiceRegistry) -> int:
    if payload.phase_id:
        return payload.phase_id
    return services.opportunities.ensure_stage(
        payload.opportunity_id,
        payload.stage_name,
        payload.stage_status,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = DatabaseManager()
    db.initialize()
    app.state.services = ServiceRegistry(db)
    yield


router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/bootstrap")
def bootstrap(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {
        "task_statuses": services.master_data.task_statuses(),
        "pipeline_statuses": services.master_data.pipeline_statuses(),
        "priority_stages": services.master_data.priority_stages(),
        "task_priorities": TASK_PRIORITIES,
        "users": services.users.list_users(),
        "customers": services.customers.list_customers(),
        "task_pics": services.tasks.list_task_pics(),
        "forecast_members": services.forecast.list_members(),
        "ai_settings": services.app_settings.get_ai_settings(),
        "system_settings": services.app_settings.get_system_settings(),
    }


@router.get("/dashboard")
def dashboard(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    metrics = services.dashboard.metrics()
    forecast = services.forecast.dashboard_summary()
    opportunities = services.opportunities.list_opportunities()
    active_opportunity = opportunities[0] if opportunities else None
    active_detail = None
    if active_opportunity:
        active_detail = services.opportunities.get_opportunity_detail(active_opportunity["id"])
    return {
        "metrics": metrics,
        "forecast": forecast,
        "active_opportunity": active_opportunity,
        "active_detail": active_detail,
        "opportunities": opportunities,
    }


@router.get("/master-data")
def list_master_data(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {
        "task_status": services.master_data.list_values(MASTER_CATEGORY_TASK_STATUS),
        "pipeline_status": services.master_data.list_values(MASTER_CATEGORY_PIPELINE_STATUS),
        "priority_stage": services.master_data.list_values(MASTER_CATEGORY_PRIORITY_STAGE),
    }


@router.get("/master-data/{category}")
def list_master_data_category(
    category: str,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    return {
        "category": target,
        "items": services.master_data.list_values(target),
    }


@router.get("/users")
def list_users(services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.users.list_users()


@router.get("/people")
def search_people(
    q: str = "",
    role: str = "pic",
    services: ServiceRegistry = Depends(get_services),
) -> list[dict[str, Any]]:
    people = services.users.search_people(q, role=role)
    with services.db.connection() as conn:
        contact_rows = conn.execute(
            """
            SELECT id, name, department_name, company_name
            FROM contacts
            WHERE (? = '' OR LOWER(name) LIKE ? OR LOWER(COALESCE(department_name, '')) LIKE ?)
            ORDER BY name COLLATE NOCASE
            LIMIT 20
            """,
            (q.lower(), f"%{q.lower()}%", f"%{q.lower()}%"),
        ).fetchall()
    if role == "pic":
        for row in contact_rows:
            people.append(
                {
                    "id": f"contact:{row['id']}",
                    "display_name": row["name"],
                    "email": "",
                    "user_type": "external_pic",
                    "is_selectable_for_owner": False,
                    "is_selectable_for_pic": True,
                    "search_alias": row["department_name"] or row["company_name"] or "",
                }
            )
    deduped: dict[str, dict[str, Any]] = {}
    for item in people:
        deduped.setdefault(str(item["display_name"]).lower(), item)
    return list(deduped.values())[:30]


@router.get("/attachments/{entity_type}/{entity_id}")
def list_attachments(entity_type: str, entity_id: int, services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.attachments.list_attachments(entity_type, entity_id)


@router.post("/attachments/{entity_type}/{entity_id}")
async def upload_attachment(
    entity_type: str,
    entity_id: int,
    file: UploadFile = File(...),
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    suffix = Path(file.filename or "attachment.bin").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        temp_path = Path(handle.name)
        handle.write(await file.read())
    try:
        attachment_id = services.attachments.add_attachment(
            entity_type,
            entity_id,
            temp_path,
            file.filename or temp_path.name,
            file.content_type or "",
        )
        item = services.attachments.get_attachment(attachment_id)
        item.pop("absolute_path", None)
        return {"item": item, "items": services.attachments.list_attachments(entity_type, entity_id)}
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.delete("/attachments/{attachment_id}")
def delete_attachment(attachment_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    item = services.attachments.get_attachment(attachment_id)
    services.attachments.delete_attachment(attachment_id)
    return {"ok": True, "entity_type": item["entity_type"], "entity_id": item["entity_id"]}


@router.get("/attachments/{attachment_id}/download")
def download_attachment(attachment_id: int, services: ServiceRegistry = Depends(get_services)):
    item = services.attachments.get_attachment(attachment_id)
    response = FileResponse(
        item["absolute_path"],
        filename=item["original_name"],
        media_type=item.get("content_type") or "application/octet-stream",
    )
    return response


@router.get("/customers")
def list_customers(services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.customers.list_customers()


@router.get("/customers/{customer_id}")
def get_customer_detail(customer_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.forecast.customer_summary(customer_id)


@router.post("/customers")
def create_customer(payload: CustomerPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    customer_id = services.customers.create_customer(payload.name, payload.note)
    items = services.customers.list_customers()
    item = next((row for row in items if row["id"] == customer_id), None)
    return {"item": item, "items": items}


@router.patch("/customers/{customer_id}")
def update_customer(
    customer_id: int,
    payload: CustomerPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    services.customers.update_customer(customer_id, payload.name, payload.note)
    items = services.customers.list_customers()
    item = next((row for row in items if row["id"] == customer_id), None)
    return {"item": item, "items": items}


@router.delete("/customers/{customer_id}")
def delete_customer(customer_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    services.customers.archive_customer(customer_id)
    return {"ok": True, "items": services.customers.list_customers()}


@router.post("/users")
def create_user(payload: UserPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    user_id = services.users.ensure_user(
        payload.value,
        user_type=payload.user_type,
        selectable_for_owner=payload.is_selectable_for_owner,
        selectable_for_pic=payload.is_selectable_for_pic,
        email=payload.email,
        search_alias=payload.search_alias,
    )
    items = services.users.list_users()
    item = next((row for row in items if row["id"] == user_id), None)
    return {"item": item, "items": items}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    services.users.rename_user(
        user_id,
        payload.value,
        email=payload.email,
        user_type=payload.user_type,
        selectable_for_owner=payload.is_selectable_for_owner,
        selectable_for_pic=payload.is_selectable_for_pic,
        search_alias=payload.search_alias,
    )
    items = services.users.list_users()
    item = next((row for row in items if row["id"] == user_id), None)
    return {"item": item, "items": items}


@router.delete("/users/{user_id}")
def deactivate_user(user_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    services.users.deactivate_user(user_id)
    return {"ok": True, "items": services.users.list_users()}


@router.post("/master-data/{category}")
def create_master_value(
    category: str,
    payload: MasterValuePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    value_id = services.master_data.add_value(target, payload.value)
    items = services.master_data.list_values(target)
    item = next((row for row in items if row["id"] == value_id), None)
    return {"item": item, "items": items}


@router.patch("/master-data/{category}/{value_id}")
def update_master_value(
    category: str,
    value_id: int,
    payload: MasterValuePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    services.master_data.rename_value(target, value_id, payload.value)
    items = services.master_data.list_values(target)
    item = next((row for row in items if row["id"] == value_id), None)
    return {"item": item, "items": items}


@router.delete("/master-data/{category}/{value_id}")
def deactivate_master_value(
    category: str,
    value_id: int,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    services.master_data.deactivate_value(target, value_id)
    return {"ok": True, "items": services.master_data.list_values(target)}


@router.get("/opportunities")
def list_opportunities(services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.opportunities.list_opportunities()


@router.post("/opportunities")
def create_opportunity(payload: OpportunityPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    opportunity_id = services.opportunities.create_opportunity(**payload.model_dump())
    return services.opportunities.get_opportunity_detail(opportunity_id)


@router.get("/opportunities/{opportunity_id}")
def get_opportunity(opportunity_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.opportunities.get_opportunity_detail(opportunity_id)


@router.patch("/opportunities/{opportunity_id}")
def update_opportunity(
    opportunity_id: int,
    payload: OpportunityPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    services.opportunities.update_opportunity(opportunity_id=opportunity_id, **payload.model_dump())
    return services.opportunities.get_opportunity_detail(opportunity_id)


@router.delete("/opportunities/{opportunity_id}")
def delete_opportunity(opportunity_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, bool]:
    services.opportunities.archive_opportunity(opportunity_id)
    return {"ok": True}


@router.post("/stages")
def create_stage(payload: StagePayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    stage_id = services.opportunities.create_stage(**payload.model_dump())
    detail = services.opportunities.get_opportunity_detail(payload.opportunity_id)
    stage = next((item for item in detail["stages"] if item["id"] == stage_id), None)
    return {"stage": stage, "detail": detail}


@router.patch("/stages/{stage_id}")
def update_stage(stage_id: int, payload: StageUpdatePayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    services.opportunities.update_stage(stage_id=stage_id, **payload.model_dump())
    with services.db.connection() as conn:
        row = conn.execute("SELECT opportunity_id FROM phases WHERE id = ?", (stage_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Stage not found.")
    detail = services.opportunities.get_opportunity_detail(int(row["opportunity_id"]))
    stage = next((item for item in detail["stages"] if item["id"] == stage_id), None)
    return {"stage": stage, "detail": detail}


@router.delete("/stages/{stage_id}")
def delete_stage(stage_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    with services.db.connection() as conn:
        row = conn.execute("SELECT opportunity_id FROM phases WHERE id = ?", (stage_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Stage not found.")
    services.opportunities.archive_stage(stage_id)
    return {"ok": True, "opportunity_id": int(row["opportunity_id"])}


@router.get("/tasks")
def list_tasks(services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.tasks.list_tasks()


@router.post("/tasks")
def create_task(payload: TaskPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    task_data = payload.model_dump()
    task_data["phase_id"] = resolve_phase_id(payload, services)
    if not task_data.get("deadline") and task_data.get("end_date"):
        task_data["deadline"] = task_data["end_date"]
    task_data.pop("stage_name", None)
    task_data.pop("stage_status", None)
    task_id = services.tasks.create_task(**task_data)
    return services.tasks.get_task(task_id)


@router.get("/tasks/{task_id}")
def get_task(task_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.tasks.get_task(task_id)


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, payload: TaskPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    task_data = payload.model_dump()
    task_data["phase_id"] = resolve_phase_id(payload, services)
    if not task_data.get("deadline") and task_data.get("end_date"):
        task_data["deadline"] = task_data["end_date"]
    task_data.pop("opportunity_id", None)
    task_data.pop("stage_name", None)
    task_data.pop("stage_status", None)
    services.tasks.update_task(task_id=task_id, **task_data)
    return services.tasks.get_task(task_id)


@router.patch("/tasks/{task_id}/status")
def update_task_status(
    task_id: int,
    payload: TaskStatusPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    services.tasks.update_task_status(task_id, payload.manual_status)
    return services.tasks.get_task(task_id)


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, bool]:
    services.tasks.archive_task(task_id)
    return {"ok": True}


@router.get("/task-board")
def task_board(
    status: str | None = None,
    pic: str | None = None,
    search: str = "",
    limit: int = 5,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    active_statuses = services.master_data.task_statuses()
    limits = {item: limit for item in active_statuses}
    if status and status not in limits:
        limits[status] = limit
    return services.tasks.board_snapshot(
        status_filter=status,
        pic_filter=pic,
        search_term=search,
        limits_by_status=limits,
    )


@router.get("/forecast/dashboard")
def forecast_dashboard(
    member: str = "",
    customer_id: int | None = None,
    certainty: str = "",
    rev_type: str = "",
    month_key: str = "",
    project_type: str = "",
    keyword: str = "",
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.forecast.dashboard_summary(
        member=member,
        customer_id=customer_id,
        certainty=certainty,
        rev_type=rev_type,
        month_key=month_key,
        project_type=project_type,
        keyword=keyword,
    )


@router.get("/forecast/opportunities/{opportunity_id}")
def forecast_opportunity_detail(opportunity_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.forecast.opportunity_summary(opportunity_id)


@router.patch("/forecast/records/{record_id}")
def update_forecast_record(
    record_id: int,
    payload: ForecastRecordUpdatePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.forecast.update_record(record_id, **payload.model_dump())


@router.post("/forecast/records/{record_id}/promote-contract")
def promote_forecast_contract(record_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.forecast.promote_contract(record_id)


@router.post("/imports/excel")
async def import_excel(
    file: UploadFile = File(...),
    sheet_name: str = Form(DEFAULT_SHEET_NAME),
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    suffix = Path(file.filename or "upload.xlsx").suffix or ".xlsx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        temp_path = Path(handle.name)
        handle.write(await file.read())
    try:
        report = services.imports.import_workbook(temp_path, sheet_name=sheet_name)
        return report.__dict__
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.post("/forecast/import/preview")
async def preview_forecast_import(
    file: UploadFile = File(...),
    sheet_name: str = Form(...),
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    suffix = Path(file.filename or "upload.xlsx").suffix or ".xlsx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        temp_path = Path(handle.name)
        handle.write(await file.read())
    try:
        preview = services.forecast.preview_import(temp_path, sheet_name=sheet_name)
        return preview.__dict__
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.post("/forecast/import/commit")
async def commit_forecast_import(
    file: UploadFile = File(...),
    sheet_name: str = Form(...),
    reset_workspace: bool = Form(False),
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    suffix = Path(file.filename or "upload.xlsx").suffix or ".xlsx"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
        temp_path = Path(handle.name)
        handle.write(await file.read())
    try:
        commit = services.forecast.commit_import(temp_path, sheet_name=sheet_name, reset_workspace=reset_workspace)
        return commit.__dict__
    finally:
        if temp_path.exists():
            temp_path.unlink()


@router.get("/settings/ai")
def get_ai_settings(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.app_settings.get_ai_settings()


@router.get("/settings/system")
def get_system_settings(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.app_settings.get_system_settings()


@router.patch("/settings/ai")
def update_ai_settings(payload: AISettingsPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.app_settings.update_ai_settings(**payload.model_dump())


@router.patch("/settings/system")
def update_system_settings(payload: SystemSettingsPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.app_settings.update_system_settings(**payload.model_dump())


@router.post("/ai/polish")
def ai_polish(payload: AIActionPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {"result": services.ai.polish_text(payload.text, context=payload.context)}


@router.post("/ai/summarize")
def ai_summarize(payload: AIActionPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {"result": services.ai.summarize_text(payload.text, context=payload.context)}


@router.post("/ai/next-action")
def ai_next_action(payload: AIActionPayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {"result": services.ai.suggest_next_action(payload.text, context=payload.context)}


@router.get("/mindmap/{entity_type}/{entity_id}")
def get_mindmap(entity_type: str, entity_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return services.mindmap.list_graph(entity_type, entity_id)


@router.put("/mindmap/{entity_type}/{entity_id}")
def save_mindmap(
    entity_type: str,
    entity_id: int,
    payload: MindmapDocumentPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.save_document(
        entity_type,
        entity_id,
        title=payload.title,
        document=payload.document,
        viewport=payload.viewport,
    )


@router.post("/mindmap/{entity_type}/{entity_id}/ai-expand")
def mindmap_ai_expand(
    entity_type: str,
    entity_id: int,
    payload: MindmapAIExpandPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.ai_expand(
        entity_type,
        entity_id,
        node_text=payload.node_text,
        node_note=payload.node_note,
        max_children=payload.max_children,
        ai_service=services.ai,
    )


@router.post("/mindmap/{entity_type}/{entity_id}/ai-polish")
def mindmap_ai_polish(
    entity_type: str,
    entity_id: int,
    payload: MindmapAIPolishPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.ai_polish(
        entity_type,
        entity_id,
        node_text=payload.node_text,
        node_note=payload.node_note,
        ai_service=services.ai,
    )


@router.post("/mindmap/{entity_type}/{entity_id}/ai-smart-create")
def mindmap_ai_smart_create(
    entity_type: str,
    entity_id: int,
    payload: MindmapAISmartCreatePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.ai_smart_create(
        entity_type,
        entity_id,
        **payload.model_dump(),
        ai_service=services.ai,
    )


@router.post("/mindmap/{entity_type}/{entity_id}/ai-convert-tasks")
def mindmap_ai_convert_tasks(
    entity_type: str,
    entity_id: int,
    payload: MindmapAIConvertTasksPayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.ai_convert_tasks(
        entity_type,
        entity_id,
        focus_node_id=payload.focus_node_id,
        ai_service=services.ai,
    )


@router.post("/mindmap/{entity_type}/{entity_id}/nodes")
def create_mindmap_node(
    entity_type: str,
    entity_id: int,
    payload: MindmapNodePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.create_node(entity_type, entity_id, **payload.model_dump())


@router.patch("/mindmap/nodes/{node_id}")
def update_mindmap_node(
    node_id: int,
    payload: MindmapNodeUpdatePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.update_node(node_id, **payload.model_dump())


@router.delete("/mindmap/nodes/{node_id}")
def delete_mindmap_node(node_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, bool]:
    services.mindmap.delete_node(node_id)
    return {"ok": True}


@router.post("/mindmap/{entity_type}/{entity_id}/edges")
def create_mindmap_edge(
    entity_type: str,
    entity_id: int,
    payload: MindmapEdgePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    return services.mindmap.create_edge(entity_type, entity_id, **payload.model_dump())


@router.delete("/mindmap/edges/{edge_id}")
def delete_mindmap_edge(edge_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, bool]:
    services.mindmap.delete_edge(edge_id)
    return {"ok": True}


def create_app() -> FastAPI:
    app = FastAPI(title="Ellie Web", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException):
        return await http_exception_handler(request, exc)

    app.include_router(router)

    @app.get("/brand/logo", include_in_schema=False)
    async def brand_logo():
        return FileResponse(resolve_brand_logo(), media_type="image/png")

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        return FileResponse(resolve_brand_logo(), media_type="image/png")

    if WEB_DIST_DIR.exists():
        app.mount("/assets", StaticFiles(directory=WEB_DIST_DIR / "assets"), name="assets")
        if FONT_DIR.exists():
            app.mount("/fonts", StaticFiles(directory=FONT_DIR), name="fonts")

        @app.get("/{full_path:path}")
        async def spa_index(full_path: str):
            if full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "API route not found."})
            requested = WEB_DIST_DIR / full_path
            if full_path and requested.exists() and requested.is_file():
                return FileResponse(requested)
            return FileResponse(WEB_DIST_DIR / "index.html")

    else:

        @app.get("/")
        async def missing_frontend():
            return {
                "message": "Frontend bundle not found. Run `npm install` and `npm run build` inside the `web` folder.",
                "frontend_dir": str(WEB_DIST_DIR.parent),
            }

    return app


app = create_app()
