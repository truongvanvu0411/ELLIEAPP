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
    DashboardService,
    ExcelImportService,
    MasterDataService,
    OpportunityService,
    TaskService,
    UserService,
    ValidationError,
    WorkspaceService,
)


WEB_DIST_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
FONT_DIR = Path(__file__).resolve().parents[2] / "font-montserrat"


class OpportunityPayload(BaseModel):
    title: str
    department_name: str = ""
    pipeline_status: str
    priority_stage: str
    detail: str = ""
    external_pic_name: str = ""


class StagePayload(BaseModel):
    opportunity_id: int
    stage_name: str
    stage_status: str
    description: str = ""


class StageUpdatePayload(BaseModel):
    stage_name: str
    stage_status: str
    description: str = ""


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


class TaskStatusPayload(BaseModel):
    manual_status: str = Field(..., min_length=1)


class ImportPayload(BaseModel):
    sheet_name: str = DEFAULT_SHEET_NAME


class MasterValuePayload(BaseModel):
    value: str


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
        self.dashboard = DashboardService(db)
        self.opportunities = OpportunityService(db)
        self.tasks = TaskService(db)
        self.imports = ExcelImportService(db)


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
        "task_pics": services.tasks.list_task_pics(),
    }


@router.get("/dashboard")
def dashboard(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    metrics = services.dashboard.metrics()
    opportunities = services.opportunities.list_opportunities()
    active_opportunity = opportunities[0] if opportunities else None
    active_detail = None
    if active_opportunity:
        active_detail = services.opportunities.get_opportunity_detail(active_opportunity["id"])
    return {
        "metrics": metrics,
        "active_opportunity": active_opportunity,
        "active_detail": active_detail,
        "opportunities": opportunities[:8],
    }


@router.get("/master-data")
def list_master_data(services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    return {
        "task_status": services.master_data.list_values(MASTER_CATEGORY_TASK_STATUS, include_inactive=True),
        "pipeline_status": services.master_data.list_values(MASTER_CATEGORY_PIPELINE_STATUS, include_inactive=True),
        "priority_stage": services.master_data.list_values(MASTER_CATEGORY_PRIORITY_STAGE, include_inactive=True),
    }


@router.get("/master-data/{category}")
def list_master_data_category(
    category: str,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    return {
        "category": target,
        "items": services.master_data.list_values(target, include_inactive=True),
    }


@router.get("/users")
def list_users(services: ServiceRegistry = Depends(get_services)) -> list[dict[str, Any]]:
    return services.users.list_all_users()


@router.post("/users")
def create_user(payload: MasterValuePayload, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    user_id = services.users.ensure_user(payload.value)
    items = services.users.list_all_users()
    item = next((row for row in items if row["id"] == user_id), None)
    return {"item": item, "items": items}


@router.patch("/users/{user_id}")
def update_user(
    user_id: int,
    payload: MasterValuePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    services.users.rename_user(user_id, payload.value)
    items = services.users.list_all_users()
    item = next((row for row in items if row["id"] == user_id), None)
    return {"item": item, "items": items}


@router.delete("/users/{user_id}")
def deactivate_user(user_id: int, services: ServiceRegistry = Depends(get_services)) -> dict[str, Any]:
    services.users.deactivate_user(user_id)
    return {"ok": True, "items": services.users.list_all_users()}


@router.post("/master-data/{category}")
def create_master_value(
    category: str,
    payload: MasterValuePayload,
    services: ServiceRegistry = Depends(get_services),
) -> dict[str, Any]:
    target = validate_category(category)
    value_id = services.master_data.add_value(target, payload.value)
    items = services.master_data.list_values(target, include_inactive=True)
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
    items = services.master_data.list_values(target, include_inactive=True)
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
    return {"ok": True, "items": services.master_data.list_values(target, include_inactive=True)}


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
