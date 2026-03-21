from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from calendar import monthrange
from shutil import copyfileobj
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request
from uuid import uuid4

from openpyxl import load_workbook

from app.constants import (
    ATTACHMENTS_DIR,
    AI_SETTING_KEYS,
    DEFAULT_JPY_VND_RATE,
    DEFAULT_DUE_SOON_DAYS,
    DEFAULT_SHEET_NAME,
    FORECAST_CERTAINTIES,
    MANUAL_STATUSES,
    MASTER_CATEGORY_PIPELINE_STATUS,
    MASTER_CATEGORY_PRIORITY_STAGE,
    MASTER_CATEGORY_TASK_STATUS,
    MASTER_DEFAULTS,
    MINDMAP_NODE_TYPES,
    PIPELINE_STATUSES,
    PRIORITY_STAGES,
    REV_TYPES,
    TASK_PRIORITIES,
)
from app.database import DatabaseManager


class ValidationError(Exception):
    """Raised when app data does not satisfy business rules."""


@dataclass
class ImportReport:
    opportunities_created: int
    phases_created: int
    tasks_created: int
    skipped_rows: int
    source_path: str
    sheet_name: str


@dataclass
class ForecastImportPreview:
    member_name: str
    sheet_name: str
    records_total: int
    target_monthly_vnd: dict[str, float]
    certainty_counts: dict[str, int]
    new_count: int
    update_count: int
    skipped_count: int
    unmatched_count: int


@dataclass
class ForecastImportCommit:
    member_name: str
    sheet_name: str
    created_count: int
    updated_count: int
    skipped_count: int
    unmatched_count: int
    target_months: int


def _clean(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()
    return str(value).strip()


def _parse_deadline(raw: Any) -> str | None:
    if raw in (None, ""):
        return None
    if isinstance(raw, datetime):
        return raw.date().isoformat()
    if hasattr(raw, "isoformat") and not isinstance(raw, str):
        return raw.isoformat()
    text = str(raw).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text


def _normalize_task_dates(start_date: Any, end_date: Any, deadline: Any = None) -> tuple[str | None, str | None, str | None]:
    parsed_start = _parse_deadline(start_date)
    parsed_end = _parse_deadline(end_date if end_date not in (None, "") else deadline)
    parsed_deadline = _parse_deadline(deadline if deadline not in (None, "") else parsed_end)
    return parsed_start, parsed_end, parsed_deadline


def _normalize_expected_revenue(raw: Any) -> str:
    text = _clean(raw)
    if not text:
        return ""
    match = re.fullmatch(r"([+-]?[\d\s,]+(?:\.\d+)?)\s*([A-Za-z$€¥₫đĐ]{0,8})", text)
    if not match:
        return text
    number_part, currency_part = match.groups()
    compact = number_part.replace(" ", "").replace(",", "")
    if compact.count(".") > 1:
        return text
    sign = ""
    if compact.startswith(("+", "-")):
        sign, compact = compact[0], compact[1:]
    if not compact:
        return text
    if "." in compact:
        whole, fractional = compact.split(".", 1)
    else:
        whole, fractional = compact, ""
    if not whole.isdigit() or (fractional and not fractional.isdigit()):
        return text
    formatted_whole = f"{int(whole):,}"
    normalized = f"{sign}{formatted_whole}"
    if fractional:
        normalized = f"{normalized}.{fractional}"
    currency = currency_part.upper()
    return f"{normalized} {currency}".strip()


def _normalize_currency_code(raw: Any, default: str = "JPY") -> str:
    text = _clean(raw).upper()
    if text == "VND":
        return "VND"
    if text == "JPY":
        return "JPY"
    return default


def _parse_money_input(raw: Any, default_currency: str = "JPY") -> tuple[float, str]:
    if raw in (None, ""):
        return 0.0, _normalize_currency_code(default_currency)
    if isinstance(raw, (int, float)):
        return _money_round(raw), _normalize_currency_code(default_currency)
    text = _normalize_expected_revenue(raw)
    if not text:
        return 0.0, _normalize_currency_code(default_currency)
    match = re.fullmatch(r"([+-]?[\d\s,]+(?:\.\d+)?)\s*([A-Za-z]{3})?", text)
    if not match:
        return _to_float(text), _normalize_currency_code(default_currency)
    value_text, currency_text = match.groups()
    return _money_round(value_text), _normalize_currency_code(currency_text or default_currency)


def _safe_exchange_rate(raw: Any, default: float = DEFAULT_JPY_VND_RATE) -> float:
    return max(0.01, _money_round(raw or default or DEFAULT_JPY_VND_RATE))


def _convert_money_value(value: Any, from_currency: str, to_currency: str, exchange_rate: Any) -> float:
    amount = _money_round(value)
    if not amount:
        return 0.0
    source = _normalize_currency_code(from_currency)
    target = _normalize_currency_code(to_currency)
    rate = _safe_exchange_rate(exchange_rate)
    if source == target:
        return amount
    if source == "JPY" and target == "VND":
        return _money_round(amount * rate)
    if source == "VND" and target == "JPY":
        return _money_round(amount / rate)
    return amount


def _resolve_dual_money(
    *,
    preferred_currency: str,
    exchange_rate: Any,
    legacy_value: Any = None,
    legacy_currency: str | None = None,
    explicit_jpy: Any = None,
    explicit_vnd: Any = None,
) -> tuple[float, float]:
    rate = _safe_exchange_rate(exchange_rate)
    jpy_amount = _money_round(explicit_jpy)
    vnd_amount = _money_round(explicit_vnd)
    if jpy_amount or vnd_amount:
        if not jpy_amount and vnd_amount:
            jpy_amount = _convert_money_value(vnd_amount, "VND", "JPY", rate)
        if not vnd_amount and jpy_amount:
            vnd_amount = _convert_money_value(jpy_amount, "JPY", "VND", rate)
        return _money_round(jpy_amount), _money_round(vnd_amount)
    parsed_value, parsed_currency = _parse_money_input(legacy_value, legacy_currency or preferred_currency)
    if not parsed_value:
        return 0.0, 0.0
    if parsed_currency == "VND":
        return _convert_money_value(parsed_value, "VND", "JPY", rate), _money_round(parsed_value)
    return _money_round(parsed_value), _convert_money_value(parsed_value, "JPY", "VND", rate)


def _format_money_text(value: Any, currency: str) -> str:
    amount = _money_round(value)
    if not amount:
        return ""
    if abs(amount - round(amount)) < 0.000001:
        amount_text = f"{int(round(amount)):,}"
    else:
        amount_text = f"{amount:,.2f}"
    return f"{amount_text} {_normalize_currency_code(currency)}"


def _to_float(raw: Any) -> float:
    if raw in (None, ""):
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().replace(",", "")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def _money_round(value: Any) -> float:
    return round(_to_float(value), 2)


def _json_dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _json_loads(text: Any, default: Any):
    if not text:
        return default
    try:
        return json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        return default


def _normalize_month_key(value: Any) -> str:
    text = _clean(value)
    if not text:
        return ""
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text
    parsed = _parse_deadline(text)
    if parsed:
        return parsed[:7]
    return text


def _local_date_string(value: date | datetime) -> str:
    if isinstance(value, datetime):
        value = value.date()
    return f"{value.year:04d}-{value.month:02d}-{value.day:02d}"


def _end_of_month_iso(month_key: str) -> str:
    year, month = [int(part) for part in month_key.split("-", 1)]
    return f"{year:04d}-{month:02d}-{monthrange(year, month)[1]:02d}"


def _source_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(_json_dumps(payload).encode("utf-8")).hexdigest()


def _resolve_due_date(task: dict[str, Any]) -> str | None:
    return task.get("end_date") or task.get("deadline")


def compute_health_status(manual_status: str, deadline: str | None, due_soon_days: int = DEFAULT_DUE_SOON_DAYS) -> str:
    if manual_status == "Completed":
        return "Completed"
    if not deadline:
        return "No Deadline"
    try:
        due = datetime.fromisoformat(deadline).date()
    except ValueError:
        return "No Deadline"
    today = date.today()
    if due < today:
        return "Delayed"
    if due <= today + timedelta(days=due_soon_days):
        return "Due Soon"
    return "On Track"


def split_phase_from_pipeline(pipeline_title: str) -> tuple[str, str]:
    title = (pipeline_title or "").strip()
    if not title:
        return "", "General"
    match = re.search(r"(.+?)(?:/|\n)\s*(Phase\s*[\w\d-]+)\s*$", title, re.IGNORECASE)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return title, "General"


def _load_workbook_resilient(source: Path):
    try:
        return load_workbook(source, data_only=True)
    except (PermissionError, OSError):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as temp_file:
            temp_path = Path(temp_file.name)
        command = [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Copy-Item -LiteralPath '{source}' -Destination '{temp_path}' -Force",
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
            workbook = load_workbook(temp_path, data_only=True)
        finally:
            if temp_path.exists():
                temp_path.unlink()
        return workbook


class WorkspaceService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def ensure_workspace(self) -> None:
        self.db.initialize()


class MasterDataService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def list_values(self, category: str, include_inactive: bool = False) -> list[dict[str, Any]]:
        query = """
            SELECT id, category, value, sort_order, is_active
            FROM master_values
            WHERE category = ? AND archived_at IS NULL
        """
        params: list[Any] = [category]
        if not include_inactive:
            query += " AND is_active = 1"
        query += " ORDER BY sort_order, value COLLATE NOCASE"
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        records = [dict(row) for row in rows]
        if records:
            return records
        defaults = MASTER_DEFAULTS.get(category, [])
        return [
            {"id": 0, "category": category, "value": value, "sort_order": index, "is_active": 1}
            for index, value in enumerate(defaults, start=1)
        ]

    def list_names(self, category: str, include_inactive: bool = False) -> list[str]:
        return [item["value"] for item in self.list_values(category, include_inactive=include_inactive)]

    def add_value(self, category: str, value: str) -> int:
        clean_value = _clean(value)
        if not clean_value:
            raise ValidationError("Value is required.")
        with self.db.connection() as conn:
            existing = conn.execute(
                """
                SELECT id, is_active
                FROM master_values
                WHERE category = ? AND value = ? AND archived_at IS NULL
                """,
                (category, clean_value),
            ).fetchone()
            if existing:
                if existing["is_active"]:
                    raise ValidationError("Value already exists.")
                conn.execute("UPDATE master_values SET is_active = 1 WHERE id = ?", (existing["id"],))
                return int(existing["id"])
            next_order = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM master_values WHERE category = ? AND archived_at IS NULL",
                (category,),
            ).fetchone()["next_order"]
            cur = conn.execute(
                "INSERT INTO master_values (category, value, sort_order, is_active) VALUES (?, ?, ?, 1)",
                (category, clean_value, next_order),
            )
            return int(cur.lastrowid)

    def rename_value(self, category: str, value_id: int, new_value: str) -> None:
        clean_value = _clean(new_value)
        if not clean_value:
            raise ValidationError("Value is required.")
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id, value FROM master_values WHERE id = ? AND category = ? AND archived_at IS NULL",
                (value_id, category),
            ).fetchone()
            if not existing:
                raise ValidationError("Master data item not found.")
            duplicate = conn.execute(
                """
                SELECT id
                FROM master_values
                WHERE category = ? AND value = ? AND archived_at IS NULL AND id != ?
                """,
                (category, clean_value, value_id),
            ).fetchone()
            if duplicate:
                raise ValidationError("Value already exists.")
            conn.execute("UPDATE master_values SET value = ? WHERE id = ?", (clean_value, value_id))
            old_value = existing["value"]
            if category == MASTER_CATEGORY_TASK_STATUS:
                conn.execute("UPDATE tasks SET manual_status = ?, updated_at = CURRENT_TIMESTAMP WHERE manual_status = ?", (clean_value, old_value))
            elif category == MASTER_CATEGORY_PIPELINE_STATUS:
                conn.execute(
                    "UPDATE opportunities SET pipeline_status = ?, updated_at = CURRENT_TIMESTAMP WHERE pipeline_status = ?",
                    (clean_value, old_value),
                )
                conn.execute(
                    "UPDATE phases SET phase_status = ? WHERE COALESCE(phase_status, '') = COALESCE(?, '')",
                    (clean_value, old_value),
                )
            elif category == MASTER_CATEGORY_PRIORITY_STAGE:
                conn.execute(
                    "UPDATE opportunities SET priority_stage = ?, updated_at = CURRENT_TIMESTAMP WHERE priority_stage = ?",
                    (clean_value, old_value),
                )
                conn.execute("UPDATE phases SET name = ? WHERE name = ?", (clean_value, old_value))

    def deactivate_value(self, category: str, value_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM master_values WHERE id = ? AND category = ? AND archived_at IS NULL",
                (value_id, category),
            ).fetchone()
            if not existing:
                raise ValidationError("Master data item not found.")
            conn.execute("UPDATE master_values SET is_active = 0 WHERE id = ?", (value_id,))

    def task_statuses(self, include_inactive: bool = False) -> list[str]:
        return self.list_names(MASTER_CATEGORY_TASK_STATUS, include_inactive=include_inactive)

    def pipeline_statuses(self, include_inactive: bool = False) -> list[str]:
        return self.list_names(MASTER_CATEGORY_PIPELINE_STATUS, include_inactive=include_inactive)

    def priority_stages(self, include_inactive: bool = False) -> list[str]:
        return self.list_names(MASTER_CATEGORY_PRIORITY_STAGE, include_inactive=include_inactive)


class UserService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def ensure_user(
        self,
        display_name: str | None,
        conn=None,
        *,
        user_type: str = "internal",
        selectable_for_owner: bool = True,
        selectable_for_pic: bool = True,
        email: str = "",
        search_alias: str = "",
    ) -> int | None:
        name = _clean(display_name)
        if not name:
            return None
        if conn is None:
            with self.db.connection() as own_conn:
                return self.ensure_user(
                    name,
                    conn=own_conn,
                    user_type=user_type,
                    selectable_for_owner=selectable_for_owner,
                    selectable_for_pic=selectable_for_pic,
                    email=email,
                    search_alias=search_alias,
                )
        row = conn.execute(
            "SELECT id, is_active FROM users WHERE display_name = ?",
            (name,),
        ).fetchone()
        if row:
            if not row["is_active"]:
                conn.execute("UPDATE users SET is_active = 1 WHERE id = ?", (row["id"],))
            conn.execute(
                """
                UPDATE users
                SET user_type = COALESCE(user_type, ?),
                    is_selectable_for_owner = CASE WHEN ? THEN 1 ELSE is_selectable_for_owner END,
                    is_selectable_for_pic = CASE WHEN ? THEN 1 ELSE is_selectable_for_pic END,
                    email = COALESCE(NULLIF(?, ''), email),
                    search_alias = COALESCE(NULLIF(?, ''), search_alias)
                WHERE id = ?
                """,
                (
                    user_type,
                    1 if selectable_for_owner else 0,
                    1 if selectable_for_pic else 0,
                    _clean(email),
                    _clean(search_alias),
                    row["id"],
                ),
            )
            return row["id"]
        cur = conn.execute(
            """
            INSERT INTO users (
                display_name, email, is_active, color_seed, user_type,
                is_selectable_for_owner, is_selectable_for_pic, search_alias
            ) VALUES (?, ?, 1, ?, ?, ?, ?, ?)
            """,
            (
                name,
                _clean(email) or None,
                name[:1].upper(),
                user_type,
                1 if selectable_for_owner else 0,
                1 if selectable_for_pic else 0,
                _clean(search_alias) or None,
            ),
        )
        return int(cur.lastrowid)

    def list_users(self) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    id, display_name, email, is_active, user_type,
                    is_selectable_for_owner, is_selectable_for_pic, search_alias
                FROM users
                WHERE is_active = 1
                ORDER BY display_name
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def list_all_users(self) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    id, display_name, email, is_active, user_type,
                    is_selectable_for_owner, is_selectable_for_pic, search_alias
                FROM users
                ORDER BY is_active DESC, display_name
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def rename_user(
        self,
        user_id: int,
        display_name: str,
        *,
        email: str = "",
        user_type: str = "internal",
        selectable_for_owner: bool = True,
        selectable_for_pic: bool = True,
        search_alias: str = "",
    ) -> None:
        clean_name = _clean(display_name)
        if not clean_name:
            raise ValidationError("PIC name is required.")
        with self.db.connection() as conn:
            existing = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if not existing:
                raise ValidationError("PIC not found.")
            duplicate = conn.execute(
                "SELECT id FROM users WHERE display_name = ? AND id != ?",
                (clean_name, user_id),
            ).fetchone()
            if duplicate:
                raise ValidationError("PIC already exists.")
            conn.execute(
                """
                UPDATE users
                SET display_name = ?,
                    email = ?,
                    user_type = ?,
                    is_selectable_for_owner = ?,
                    is_selectable_for_pic = ?,
                    search_alias = ?
                WHERE id = ?
                """,
                (
                    clean_name,
                    _clean(email) or None,
                    _clean(user_type) or "internal",
                    1 if selectable_for_owner else 0,
                    1 if selectable_for_pic else 0,
                    _clean(search_alias) or None,
                    user_id,
                ),
            )

    def deactivate_user(self, user_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if not existing:
                raise ValidationError("PIC not found.")
            conn.execute("UPDATE users SET is_active = 0 WHERE id = ?", (user_id,))

    def search_people(self, query: str = "", role: str = "pic") -> list[dict[str, Any]]:
        clean_query = _clean(query).lower()
        selector_column = "is_selectable_for_owner" if role == "owner" else "is_selectable_for_pic"
        params: list[Any] = []
        filters = [f"{selector_column} = 1", "is_active = 1"]
        if clean_query:
            filters.append(
                "("
                "LOWER(display_name) LIKE ? OR LOWER(COALESCE(email, '')) LIKE ? OR LOWER(COALESCE(search_alias, '')) LIKE ?"
                ")"
            )
            pattern = f"%{clean_query}%"
            params.extend([pattern, pattern, pattern])
        with self.db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    id, display_name, email, is_active, user_type,
                    is_selectable_for_owner, is_selectable_for_pic, search_alias
                FROM users
                WHERE {' AND '.join(filters)}
                ORDER BY
                    CASE user_type WHEN 'internal' THEN 0 ELSE 1 END,
                    display_name COLLATE NOCASE
                LIMIT 30
                """,
                params,
            ).fetchall()
        return [dict(row) for row in rows]


class CustomerService:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def list_customers(self) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    c.id,
                    c.name,
                    c.note,
                    c.updated_at,
                    COUNT(o.id) AS opportunity_count
                FROM customers c
                LEFT JOIN opportunities o
                    ON o.customer_id = c.id
                   AND o.archived_at IS NULL
                WHERE c.archived_at IS NULL
                GROUP BY c.id
                ORDER BY c.name COLLATE NOCASE
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def ensure_customer(self, customer_id: int | None, conn=None) -> int | None:
        if not customer_id:
            return None
        if conn is None:
            with self.db.connection() as own_conn:
                return self.ensure_customer(customer_id, conn=own_conn)
        row = conn.execute(
            "SELECT id FROM customers WHERE id = ? AND archived_at IS NULL",
            (customer_id,),
        ).fetchone()
        if not row:
            raise ValidationError("Customer not found.")
        return int(row["id"])

    def create_customer(self, name: str, note: str = "") -> int:
        clean_name = _clean(name)
        clean_note = _clean(note)
        if not clean_name:
            raise ValidationError("Customer name is required.")
        with self.db.connection() as conn:
            duplicate = conn.execute(
                "SELECT id FROM customers WHERE name = ? AND archived_at IS NULL",
                (clean_name,),
            ).fetchone()
            if duplicate:
                raise ValidationError("Customer already exists.")
            cur = conn.execute(
                "INSERT INTO customers (name, note) VALUES (?, ?)",
                (clean_name, clean_note or None),
            )
            return int(cur.lastrowid)

    def update_customer(self, customer_id: int, name: str, note: str = "") -> None:
        clean_name = _clean(name)
        clean_note = _clean(note)
        if not clean_name:
            raise ValidationError("Customer name is required.")
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM customers WHERE id = ? AND archived_at IS NULL",
                (customer_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Customer not found.")
            duplicate = conn.execute(
                """
                SELECT id
                FROM customers
                WHERE name = ? AND archived_at IS NULL AND id != ?
                """,
                (clean_name, customer_id),
            ).fetchone()
            if duplicate:
                raise ValidationError("Customer already exists.")
            conn.execute(
                """
                UPDATE customers
                SET name = ?, note = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (clean_name, clean_note or None, customer_id),
            )

    def archive_customer(self, customer_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM customers WHERE id = ? AND archived_at IS NULL",
                (customer_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Customer not found.")
            linked = conn.execute(
                """
                SELECT COUNT(*) AS count
                FROM opportunities
                WHERE customer_id = ? AND archived_at IS NULL
                """,
                (customer_id,),
            ).fetchone()
            if linked["count"]:
                raise ValidationError("Delete or move linked opportunities before deleting this customer.")
            timestamp = datetime.utcnow().isoformat()
            conn.execute(
                """
                UPDATE customers
                SET archived_at = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (timestamp, customer_id),
            )


class AttachmentService:
    VALID_ENTITY_TYPES = {"opportunity", "task"}

    def __init__(self, db: DatabaseManager):
        self.db = db
        self.base_dir = ATTACHMENTS_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def list_attachments(self, entity_type: str, entity_id: int, conn=None) -> list[dict[str, Any]]:
        target_type = self._validate_entity_type(entity_type)
        if conn is None:
            with self.db.connection() as own_conn:
                return self.list_attachments(target_type, entity_id, conn=own_conn)
        rows = conn.execute(
            """
            SELECT id, entity_type, entity_id, original_name, stored_name, relative_path, content_type, size_bytes, created_at
            FROM attachments
            WHERE entity_type = ? AND entity_id = ?
            ORDER BY id DESC
            """,
            (target_type, entity_id),
        ).fetchall()
        return [dict(row) for row in rows]

    def add_attachment(
        self,
        entity_type: str,
        entity_id: int,
        source_path: Path,
        original_name: str,
        content_type: str = "",
    ) -> int:
        target_type = self._validate_entity_type(entity_type)
        clean_name = Path(_clean(original_name) or source_path.name).name
        if not clean_name:
            raise ValidationError("Attachment name is required.")
        source = Path(source_path)
        if not source.exists() or not source.is_file():
            raise ValidationError("Attachment file not found.")
        with self.db.connection() as conn:
            self._ensure_entity_exists(target_type, entity_id, conn)
            target_dir = self.base_dir / target_type / str(entity_id)
            target_dir.mkdir(parents=True, exist_ok=True)
            suffix = Path(clean_name).suffix
            stored_name = f"{uuid4().hex}{suffix}"
            destination = target_dir / stored_name
            with source.open("rb") as src_handle, destination.open("wb") as dst_handle:
                copyfileobj(src_handle, dst_handle)
            relative_path = destination.relative_to(self.base_dir).as_posix()
            cur = conn.execute(
                """
                INSERT INTO attachments (
                    entity_type, entity_id, original_name, stored_name, relative_path, content_type, size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_type,
                    entity_id,
                    clean_name,
                    stored_name,
                    relative_path,
                    _clean(content_type) or None,
                    destination.stat().st_size,
                ),
            )
            return int(cur.lastrowid)

    def get_attachment(self, attachment_id: int) -> dict[str, Any]:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, entity_type, entity_id, original_name, stored_name, relative_path, content_type, size_bytes, created_at
                FROM attachments
                WHERE id = ?
                """,
                (attachment_id,),
            ).fetchone()
        if not row:
            raise ValidationError("Attachment not found.")
        item = dict(row)
        item["absolute_path"] = str((self.base_dir / item["relative_path"]).resolve())
        return item

    def delete_attachment(self, attachment_id: int) -> None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT id, relative_path FROM attachments WHERE id = ?",
                (attachment_id,),
            ).fetchone()
            if not row:
                raise ValidationError("Attachment not found.")
            conn.execute("DELETE FROM attachments WHERE id = ?", (attachment_id,))
        target = self.base_dir / row["relative_path"]
        if target.exists():
            target.unlink()

    def _validate_entity_type(self, entity_type: str) -> str:
        target = _clean(entity_type).lower()
        if target not in self.VALID_ENTITY_TYPES:
            raise ValidationError("Attachment entity type is invalid.")
        return target

    def _ensure_entity_exists(self, entity_type: str, entity_id: int, conn) -> None:
        if entity_type == "opportunity":
            row = conn.execute(
                "SELECT id FROM opportunities WHERE id = ? AND archived_at IS NULL",
                (entity_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM tasks WHERE id = ? AND archived_at IS NULL",
                (entity_id,),
            ).fetchone()
        if not row:
            raise ValidationError("Attachment owner not found.")


class OpportunityService:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.users = UserService(db)
        self.customers = CustomerService(db)
        self.attachments = AttachmentService(db)
        self.master_data = MasterDataService(db)

    def _normalize_money_fields(
        self,
        *,
        money_currency: str = "JPY",
        exchange_rate_jpy_vnd: Any = DEFAULT_JPY_VND_RATE,
        expected_revenue: Any = "",
        expected_revenue_jpy: Any = 0,
        expected_revenue_vnd: Any = 0,
        planning_target_revenue: Any = "",
        planning_target_revenue_jpy: Any = 0,
        planning_target_revenue_vnd: Any = 0,
        expected_revenue_onsite: Any = 0,
        expected_revenue_onsite_jpy: Any = 0,
        expected_revenue_onsite_vnd: Any = 0,
        expected_revenue_offshore: Any = 0,
        expected_revenue_offshore_jpy: Any = 0,
        expected_revenue_offshore_vnd: Any = 0,
        actual_revenue_onsite: Any = 0,
        actual_revenue_onsite_jpy: Any = 0,
        actual_revenue_onsite_vnd: Any = 0,
        actual_revenue_offshore: Any = 0,
        actual_revenue_offshore_jpy: Any = 0,
        actual_revenue_offshore_vnd: Any = 0,
        onsite_unit_price: Any = 900000,
        onsite_unit_price_jpy: Any = 900000,
        onsite_unit_price_vnd: Any = 0,
        offshore_unit_price: Any = 450000,
        offshore_unit_price_jpy: Any = 450000,
        offshore_unit_price_vnd: Any = 0,
    ) -> dict[str, Any]:
        selected_currency = _normalize_currency_code(money_currency)
        exchange_rate = _safe_exchange_rate(exchange_rate_jpy_vnd)
        expected_currency = _parse_money_input(expected_revenue, selected_currency)[1]
        target_currency = _parse_money_input(planning_target_revenue, selected_currency)[1]

        expected_total_jpy, expected_total_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=expected_revenue,
            legacy_currency=expected_currency,
            explicit_jpy=expected_revenue_jpy,
            explicit_vnd=expected_revenue_vnd,
        )
        planning_total_jpy, planning_total_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=planning_target_revenue,
            legacy_currency=target_currency,
            explicit_jpy=planning_target_revenue_jpy,
            explicit_vnd=planning_target_revenue_vnd,
        )
        expected_onsite_jpy, expected_onsite_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=expected_revenue_onsite,
            legacy_currency=expected_currency,
            explicit_jpy=expected_revenue_onsite_jpy,
            explicit_vnd=expected_revenue_onsite_vnd,
        )
        expected_offshore_jpy, expected_offshore_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=expected_revenue_offshore,
            legacy_currency=expected_currency,
            explicit_jpy=expected_revenue_offshore_jpy,
            explicit_vnd=expected_revenue_offshore_vnd,
        )
        actual_onsite_jpy, actual_onsite_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=actual_revenue_onsite,
            legacy_currency=selected_currency,
            explicit_jpy=actual_revenue_onsite_jpy,
            explicit_vnd=actual_revenue_onsite_vnd,
        )
        actual_offshore_jpy, actual_offshore_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=actual_revenue_offshore,
            legacy_currency=selected_currency,
            explicit_jpy=actual_revenue_offshore_jpy,
            explicit_vnd=actual_revenue_offshore_vnd,
        )
        onsite_price_jpy, onsite_price_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=onsite_unit_price,
            legacy_currency=selected_currency,
            explicit_jpy=onsite_unit_price_jpy,
            explicit_vnd=onsite_unit_price_vnd,
        )
        offshore_price_jpy, offshore_price_vnd = _resolve_dual_money(
            preferred_currency=selected_currency,
            exchange_rate=exchange_rate,
            legacy_value=offshore_unit_price,
            legacy_currency=selected_currency,
            explicit_jpy=offshore_unit_price_jpy,
            explicit_vnd=offshore_unit_price_vnd,
        )

        def display_value(jpy_value: float, vnd_value: float) -> float:
            return _money_round(jpy_value if selected_currency == "JPY" else vnd_value)

        return {
            "money_currency": selected_currency,
            "exchange_rate_jpy_vnd": exchange_rate,
            "expected_revenue": _format_money_text(display_value(expected_total_jpy, expected_total_vnd), selected_currency),
            "expected_revenue_jpy": expected_total_jpy,
            "expected_revenue_vnd": expected_total_vnd,
            "planning_target_revenue": _format_money_text(display_value(planning_total_jpy, planning_total_vnd), selected_currency),
            "planning_target_revenue_jpy": planning_total_jpy,
            "planning_target_revenue_vnd": planning_total_vnd,
            "expected_revenue_onsite": display_value(expected_onsite_jpy, expected_onsite_vnd),
            "expected_revenue_onsite_jpy": expected_onsite_jpy,
            "expected_revenue_onsite_vnd": expected_onsite_vnd,
            "expected_revenue_offshore": display_value(expected_offshore_jpy, expected_offshore_vnd),
            "expected_revenue_offshore_jpy": expected_offshore_jpy,
            "expected_revenue_offshore_vnd": expected_offshore_vnd,
            "actual_revenue_onsite": display_value(actual_onsite_jpy, actual_onsite_vnd),
            "actual_revenue_onsite_jpy": actual_onsite_jpy,
            "actual_revenue_onsite_vnd": actual_onsite_vnd,
            "actual_revenue_offshore": display_value(actual_offshore_jpy, actual_offshore_vnd),
            "actual_revenue_offshore_jpy": actual_offshore_jpy,
            "actual_revenue_offshore_vnd": actual_offshore_vnd,
            "onsite_unit_price": display_value(onsite_price_jpy, onsite_price_vnd),
            "onsite_unit_price_jpy": onsite_price_jpy,
            "onsite_unit_price_vnd": onsite_price_vnd,
            "offshore_unit_price": display_value(offshore_price_jpy, offshore_price_vnd),
            "offshore_unit_price_jpy": offshore_price_jpy,
            "offshore_unit_price_vnd": offshore_price_vnd,
        }

    def create_opportunity(
        self,
        title: str,
        department_name: str,
        pipeline_status: str,
        priority_stage: str,
        detail: str = "",
        external_pic_name: str = "",
        customer_id: int | None = None,
        money_currency: str = "JPY",
        exchange_rate_jpy_vnd: Any = DEFAULT_JPY_VND_RATE,
        expected_revenue: str = "",
        expected_revenue_jpy: Any = 0,
        expected_revenue_vnd: Any = 0,
        target_start_time: str = "",
        forecast_certainty: str = "",
        contract_signing_date: str = "",
        target_contract_month: str = "",
        expected_revenue_onsite: Any = 0,
        expected_revenue_onsite_jpy: Any = 0,
        expected_revenue_onsite_vnd: Any = 0,
        expected_revenue_offshore: Any = 0,
        expected_revenue_offshore_jpy: Any = 0,
        expected_revenue_offshore_vnd: Any = 0,
        actual_revenue_onsite: Any = 0,
        actual_revenue_onsite_jpy: Any = 0,
        actual_revenue_onsite_vnd: Any = 0,
        actual_revenue_offshore: Any = 0,
        actual_revenue_offshore_jpy: Any = 0,
        actual_revenue_offshore_vnd: Any = 0,
        forecast_note: str = "",
        planning_target_revenue: str = "",
        planning_target_revenue_jpy: Any = 0,
        planning_target_revenue_vnd: Any = 0,
        planning_target_quarter: str = "",
        planning_fiscal_year: str = "",
        planning_target_start_date: str = "",
        planning_target_end_date: str = "",
        contract_lead_time_days: Any = 14,
        delivery_prep_days: Any = 14,
        onsite_unit_price: Any = 900000,
        onsite_unit_price_jpy: Any = 900000,
        onsite_unit_price_vnd: Any = 0,
        offshore_unit_price: Any = 450000,
        offshore_unit_price_jpy: Any = 450000,
        offshore_unit_price_vnd: Any = 0,
        sales_model_preference: str = "",
        customer_need_type: str = "",
        delivery_mode: str = "",
        planning_assumptions: str = "",
        planning_questions: str = "",
        stakeholders: list[dict[str, Any]] | None = None,
        conn=None,
    ) -> int:
        title = _clean(title)
        department_name = _clean(department_name)
        pipeline_status = _clean(pipeline_status)
        priority_stage = _clean(priority_stage)
        detail = _clean(detail)
        external_pic_name = _clean(external_pic_name)
        target_start_time = _parse_deadline(target_start_time) or _clean(target_start_time)
        forecast_certainty = _clean(forecast_certainty)
        contract_signing_date = _parse_deadline(contract_signing_date)
        target_contract_month = _normalize_month_key(target_contract_month)
        forecast_note = _clean(forecast_note)
        planning_target_quarter = _clean(planning_target_quarter)
        planning_fiscal_year = _clean(planning_fiscal_year)
        planning_target_start_date = _parse_deadline(planning_target_start_date)
        planning_target_end_date = _parse_deadline(planning_target_end_date)
        contract_lead_time_days = max(0, int(_to_float(contract_lead_time_days) or 0))
        delivery_prep_days = max(0, int(_to_float(delivery_prep_days) or 0))
        sales_model_preference = _clean(sales_model_preference)
        customer_need_type = _clean(customer_need_type)
        delivery_mode = _clean(delivery_mode)
        planning_assumptions = _clean(planning_assumptions)
        planning_questions = _clean(planning_questions)
        money_fields = self._normalize_money_fields(
            money_currency=money_currency,
            exchange_rate_jpy_vnd=exchange_rate_jpy_vnd,
            expected_revenue=expected_revenue,
            expected_revenue_jpy=expected_revenue_jpy,
            expected_revenue_vnd=expected_revenue_vnd,
            planning_target_revenue=planning_target_revenue,
            planning_target_revenue_jpy=planning_target_revenue_jpy,
            planning_target_revenue_vnd=planning_target_revenue_vnd,
            expected_revenue_onsite=expected_revenue_onsite,
            expected_revenue_onsite_jpy=expected_revenue_onsite_jpy,
            expected_revenue_onsite_vnd=expected_revenue_onsite_vnd,
            expected_revenue_offshore=expected_revenue_offshore,
            expected_revenue_offshore_jpy=expected_revenue_offshore_jpy,
            expected_revenue_offshore_vnd=expected_revenue_offshore_vnd,
            actual_revenue_onsite=actual_revenue_onsite,
            actual_revenue_onsite_jpy=actual_revenue_onsite_jpy,
            actual_revenue_onsite_vnd=actual_revenue_onsite_vnd,
            actual_revenue_offshore=actual_revenue_offshore,
            actual_revenue_offshore_jpy=actual_revenue_offshore_jpy,
            actual_revenue_offshore_vnd=actual_revenue_offshore_vnd,
            onsite_unit_price=onsite_unit_price,
            onsite_unit_price_jpy=onsite_unit_price_jpy,
            onsite_unit_price_vnd=onsite_unit_price_vnd,
            offshore_unit_price=offshore_unit_price,
            offshore_unit_price_jpy=offshore_unit_price_jpy,
            offshore_unit_price_vnd=offshore_unit_price_vnd,
        )

        if not title:
            raise ValidationError("Opportunity title is required.")
        valid_pipeline_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        valid_priority_stages = self.master_data.priority_stages(include_inactive=True) or PRIORITY_STAGES
        if not pipeline_status:
            raise ValidationError("Pipeline status is required.")
        if pipeline_status not in valid_pipeline_statuses:
            raise ValidationError("Pipeline status is invalid.")
        if not priority_stage:
            raise ValidationError("Priority stage is required.")
        if priority_stage not in valid_priority_stages:
            raise ValidationError("Priority stage is invalid.")

        if conn is None:
            with self.db.connection() as own_conn:
                return self.create_opportunity(
                    title=title,
                    department_name=department_name,
                    pipeline_status=pipeline_status,
                    priority_stage=priority_stage,
                    detail=detail,
                    external_pic_name=external_pic_name,
                    customer_id=customer_id,
                    money_currency=money_fields["money_currency"],
                    exchange_rate_jpy_vnd=money_fields["exchange_rate_jpy_vnd"],
                    expected_revenue=money_fields["expected_revenue"],
                    expected_revenue_jpy=money_fields["expected_revenue_jpy"],
                    expected_revenue_vnd=money_fields["expected_revenue_vnd"],
                    target_start_time=target_start_time,
                    forecast_certainty=forecast_certainty,
                    contract_signing_date=contract_signing_date,
                    target_contract_month=target_contract_month,
                    expected_revenue_onsite=money_fields["expected_revenue_onsite"],
                    expected_revenue_onsite_jpy=money_fields["expected_revenue_onsite_jpy"],
                    expected_revenue_onsite_vnd=money_fields["expected_revenue_onsite_vnd"],
                    expected_revenue_offshore=money_fields["expected_revenue_offshore"],
                    expected_revenue_offshore_jpy=money_fields["expected_revenue_offshore_jpy"],
                    expected_revenue_offshore_vnd=money_fields["expected_revenue_offshore_vnd"],
                    actual_revenue_onsite=money_fields["actual_revenue_onsite"],
                    actual_revenue_onsite_jpy=money_fields["actual_revenue_onsite_jpy"],
                    actual_revenue_onsite_vnd=money_fields["actual_revenue_onsite_vnd"],
                    actual_revenue_offshore=money_fields["actual_revenue_offshore"],
                    actual_revenue_offshore_jpy=money_fields["actual_revenue_offshore_jpy"],
                    actual_revenue_offshore_vnd=money_fields["actual_revenue_offshore_vnd"],
                    forecast_note=forecast_note,
                    planning_target_revenue=money_fields["planning_target_revenue"],
                    planning_target_revenue_jpy=money_fields["planning_target_revenue_jpy"],
                    planning_target_revenue_vnd=money_fields["planning_target_revenue_vnd"],
                    planning_target_quarter=planning_target_quarter,
                    planning_fiscal_year=planning_fiscal_year,
                    planning_target_start_date=planning_target_start_date,
                    planning_target_end_date=planning_target_end_date,
                    contract_lead_time_days=contract_lead_time_days,
                    delivery_prep_days=delivery_prep_days,
                    onsite_unit_price=money_fields["onsite_unit_price"],
                    onsite_unit_price_jpy=money_fields["onsite_unit_price_jpy"],
                    onsite_unit_price_vnd=money_fields["onsite_unit_price_vnd"],
                    offshore_unit_price=money_fields["offshore_unit_price"],
                    offshore_unit_price_jpy=money_fields["offshore_unit_price_jpy"],
                    offshore_unit_price_vnd=money_fields["offshore_unit_price_vnd"],
                    sales_model_preference=sales_model_preference,
                    customer_need_type=customer_need_type,
                    delivery_mode=delivery_mode,
                    planning_assumptions=planning_assumptions,
                    planning_questions=planning_questions,
                    stakeholders=stakeholders,
                    conn=own_conn,
                )

        customer_id = self.customers.ensure_customer(customer_id, conn=conn)
        external_pic_id = None
        if external_pic_name:
            row = conn.execute(
                "SELECT id FROM contacts WHERE name = ? AND COALESCE(department_name, '') = COALESCE(?, '')",
                (external_pic_name, department_name or None),
            ).fetchone()
            if row:
                external_pic_id = row["id"]
            else:
                cur = conn.execute(
                    "INSERT INTO contacts (name, department_name) VALUES (?, ?)",
                    (external_pic_name, department_name or None),
                )
                external_pic_id = int(cur.lastrowid)

        values = (
            title,
            customer_id,
            department_name or None,
            external_pic_id,
            pipeline_status,
            priority_stage,
            money_fields["money_currency"],
            money_fields["exchange_rate_jpy_vnd"],
            money_fields["expected_revenue"] or None,
            money_fields["expected_revenue_jpy"],
            money_fields["expected_revenue_vnd"],
            target_start_time or None,
            forecast_certainty or None,
            contract_signing_date,
            target_contract_month or None,
            money_fields["expected_revenue_onsite"],
            money_fields["expected_revenue_onsite_jpy"],
            money_fields["expected_revenue_onsite_vnd"],
            money_fields["expected_revenue_offshore"],
            money_fields["expected_revenue_offshore_jpy"],
            money_fields["expected_revenue_offshore_vnd"],
            money_fields["actual_revenue_onsite"],
            money_fields["actual_revenue_onsite_jpy"],
            money_fields["actual_revenue_onsite_vnd"],
            money_fields["actual_revenue_offshore"],
            money_fields["actual_revenue_offshore_jpy"],
            money_fields["actual_revenue_offshore_vnd"],
            forecast_note or None,
            money_fields["planning_target_revenue"] or None,
            money_fields["planning_target_revenue_jpy"],
            money_fields["planning_target_revenue_vnd"],
            planning_target_quarter or None,
            planning_fiscal_year or None,
            planning_target_start_date,
            planning_target_end_date,
            contract_lead_time_days,
            delivery_prep_days,
            money_fields["onsite_unit_price"],
            money_fields["onsite_unit_price_jpy"],
            money_fields["onsite_unit_price_vnd"],
            money_fields["offshore_unit_price"],
            money_fields["offshore_unit_price_jpy"],
            money_fields["offshore_unit_price_vnd"],
            sales_model_preference or None,
            customer_need_type or None,
            delivery_mode or None,
            planning_assumptions or None,
            planning_questions or None,
            detail or None,
        )
        cur = conn.execute(
            f"""
            INSERT INTO opportunities (
                title, customer_id, department_name, external_pic_id, pipeline_status, priority_stage,
                money_currency, exchange_rate_jpy_vnd, expected_revenue, expected_revenue_jpy, expected_revenue_vnd,
                target_start_time, forecast_certainty, contract_signing_date,
                target_contract_month, expected_revenue_onsite, expected_revenue_onsite_jpy, expected_revenue_onsite_vnd,
                expected_revenue_offshore, expected_revenue_offshore_jpy, expected_revenue_offshore_vnd,
                actual_revenue_onsite, actual_revenue_onsite_jpy, actual_revenue_onsite_vnd,
                actual_revenue_offshore, actual_revenue_offshore_jpy, actual_revenue_offshore_vnd, forecast_note,
                planning_target_revenue, planning_target_revenue_jpy, planning_target_revenue_vnd, planning_target_quarter, planning_fiscal_year,
                planning_target_start_date, planning_target_end_date, contract_lead_time_days,
                delivery_prep_days, onsite_unit_price, onsite_unit_price_jpy, onsite_unit_price_vnd,
                offshore_unit_price, offshore_unit_price_jpy, offshore_unit_price_vnd, sales_model_preference,
                customer_need_type, delivery_mode, planning_assumptions, planning_questions, detail
            ) VALUES ({", ".join("?" for _ in values)})
            """,
            values,
        )
        opportunity_id = int(cur.lastrowid)
        self._save_stakeholders(conn, opportunity_id, stakeholders)
        conn.execute(
            "INSERT INTO phases (opportunity_id, name, phase_status, order_index) VALUES (?, ?, ?, ?)",
            (opportunity_id, priority_stage or "General", pipeline_status or None, 1),
        )
        return opportunity_id

    def update_opportunity(
        self,
        opportunity_id: int,
        title: str,
        department_name: str,
        pipeline_status: str,
        priority_stage: str,
        detail: str = "",
        external_pic_name: str = "",
        customer_id: int | None = None,
        money_currency: str = "JPY",
        exchange_rate_jpy_vnd: Any = DEFAULT_JPY_VND_RATE,
        expected_revenue: str = "",
        expected_revenue_jpy: Any = 0,
        expected_revenue_vnd: Any = 0,
        target_start_time: str = "",
        forecast_certainty: str = "",
        contract_signing_date: str = "",
        target_contract_month: str = "",
        expected_revenue_onsite: Any = 0,
        expected_revenue_onsite_jpy: Any = 0,
        expected_revenue_onsite_vnd: Any = 0,
        expected_revenue_offshore: Any = 0,
        expected_revenue_offshore_jpy: Any = 0,
        expected_revenue_offshore_vnd: Any = 0,
        actual_revenue_onsite: Any = 0,
        actual_revenue_onsite_jpy: Any = 0,
        actual_revenue_onsite_vnd: Any = 0,
        actual_revenue_offshore: Any = 0,
        actual_revenue_offshore_jpy: Any = 0,
        actual_revenue_offshore_vnd: Any = 0,
        forecast_note: str = "",
        planning_target_revenue: str = "",
        planning_target_revenue_jpy: Any = 0,
        planning_target_revenue_vnd: Any = 0,
        planning_target_quarter: str = "",
        planning_fiscal_year: str = "",
        planning_target_start_date: str = "",
        planning_target_end_date: str = "",
        contract_lead_time_days: Any = 14,
        delivery_prep_days: Any = 14,
        onsite_unit_price: Any = 900000,
        onsite_unit_price_jpy: Any = 900000,
        onsite_unit_price_vnd: Any = 0,
        offshore_unit_price: Any = 450000,
        offshore_unit_price_jpy: Any = 450000,
        offshore_unit_price_vnd: Any = 0,
        sales_model_preference: str = "",
        customer_need_type: str = "",
        delivery_mode: str = "",
        planning_assumptions: str = "",
        planning_questions: str = "",
        stakeholders: list[dict[str, Any]] | None = None,
    ) -> None:
        title = _clean(title)
        department_name = _clean(department_name)
        pipeline_status = _clean(pipeline_status)
        priority_stage = _clean(priority_stage)
        detail = _clean(detail)
        external_pic_name = _clean(external_pic_name)
        target_start_time = _parse_deadline(target_start_time) or _clean(target_start_time)
        forecast_certainty = _clean(forecast_certainty)
        contract_signing_date = _parse_deadline(contract_signing_date)
        target_contract_month = _normalize_month_key(target_contract_month)
        forecast_note = _clean(forecast_note)
        planning_target_quarter = _clean(planning_target_quarter)
        planning_fiscal_year = _clean(planning_fiscal_year)
        planning_target_start_date = _parse_deadline(planning_target_start_date)
        planning_target_end_date = _parse_deadline(planning_target_end_date)
        contract_lead_time_days = max(0, int(_to_float(contract_lead_time_days) or 0))
        delivery_prep_days = max(0, int(_to_float(delivery_prep_days) or 0))
        sales_model_preference = _clean(sales_model_preference)
        customer_need_type = _clean(customer_need_type)
        delivery_mode = _clean(delivery_mode)
        planning_assumptions = _clean(planning_assumptions)
        planning_questions = _clean(planning_questions)
        money_fields = self._normalize_money_fields(
            money_currency=money_currency,
            exchange_rate_jpy_vnd=exchange_rate_jpy_vnd,
            expected_revenue=expected_revenue,
            expected_revenue_jpy=expected_revenue_jpy,
            expected_revenue_vnd=expected_revenue_vnd,
            planning_target_revenue=planning_target_revenue,
            planning_target_revenue_jpy=planning_target_revenue_jpy,
            planning_target_revenue_vnd=planning_target_revenue_vnd,
            expected_revenue_onsite=expected_revenue_onsite,
            expected_revenue_onsite_jpy=expected_revenue_onsite_jpy,
            expected_revenue_onsite_vnd=expected_revenue_onsite_vnd,
            expected_revenue_offshore=expected_revenue_offshore,
            expected_revenue_offshore_jpy=expected_revenue_offshore_jpy,
            expected_revenue_offshore_vnd=expected_revenue_offshore_vnd,
            actual_revenue_onsite=actual_revenue_onsite,
            actual_revenue_onsite_jpy=actual_revenue_onsite_jpy,
            actual_revenue_onsite_vnd=actual_revenue_onsite_vnd,
            actual_revenue_offshore=actual_revenue_offshore,
            actual_revenue_offshore_jpy=actual_revenue_offshore_jpy,
            actual_revenue_offshore_vnd=actual_revenue_offshore_vnd,
            onsite_unit_price=onsite_unit_price,
            onsite_unit_price_jpy=onsite_unit_price_jpy,
            onsite_unit_price_vnd=onsite_unit_price_vnd,
            offshore_unit_price=offshore_unit_price,
            offshore_unit_price_jpy=offshore_unit_price_jpy,
            offshore_unit_price_vnd=offshore_unit_price_vnd,
        )
        valid_pipeline_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        valid_priority_stages = self.master_data.priority_stages(include_inactive=True) or PRIORITY_STAGES

        if not title:
            raise ValidationError("Opportunity title is required.")
        if pipeline_status not in valid_pipeline_statuses:
            raise ValidationError("Pipeline status is invalid.")
        if priority_stage not in valid_priority_stages:
            raise ValidationError("Priority stage is invalid.")

        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM opportunities WHERE id = ? AND archived_at IS NULL",
                (opportunity_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Opportunity not found.")
            customer_id = self.customers.ensure_customer(customer_id, conn=conn)
            external_pic_id = None
            if external_pic_name:
                row = conn.execute(
                    "SELECT id FROM contacts WHERE name = ? AND COALESCE(department_name, '') = COALESCE(?, '')",
                    (external_pic_name, department_name or None),
                ).fetchone()
                if row:
                    external_pic_id = row["id"]
                else:
                    cur = conn.execute(
                        "INSERT INTO contacts (name, department_name) VALUES (?, ?)",
                        (external_pic_name, department_name or None),
                    )
                    external_pic_id = int(cur.lastrowid)
            conn.execute(
                """
                UPDATE opportunities
                SET title = ?, customer_id = ?, department_name = ?, external_pic_id = ?, pipeline_status = ?,
                    priority_stage = ?, money_currency = ?, exchange_rate_jpy_vnd = ?, expected_revenue = ?, expected_revenue_jpy = ?, expected_revenue_vnd = ?, target_start_time = ?, forecast_certainty = ?,
                    contract_signing_date = ?, target_contract_month = ?,
                    expected_revenue_onsite = ?, expected_revenue_onsite_jpy = ?, expected_revenue_onsite_vnd = ?,
                    expected_revenue_offshore = ?, expected_revenue_offshore_jpy = ?, expected_revenue_offshore_vnd = ?,
                    actual_revenue_onsite = ?, actual_revenue_onsite_jpy = ?, actual_revenue_onsite_vnd = ?, actual_revenue_offshore = ?, actual_revenue_offshore_jpy = ?, actual_revenue_offshore_vnd = ?,
                    forecast_note = ?, planning_target_revenue = ?, planning_target_revenue_jpy = ?, planning_target_revenue_vnd = ?, planning_target_quarter = ?,
                    planning_fiscal_year = ?, planning_target_start_date = ?, planning_target_end_date = ?,
                    contract_lead_time_days = ?, delivery_prep_days = ?, onsite_unit_price = ?, onsite_unit_price_jpy = ?, onsite_unit_price_vnd = ?,
                    offshore_unit_price = ?, offshore_unit_price_jpy = ?, offshore_unit_price_vnd = ?, sales_model_preference = ?, customer_need_type = ?,
                    delivery_mode = ?, planning_assumptions = ?, planning_questions = ?,
                    detail = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    title,
                    customer_id,
                    department_name or None,
                    external_pic_id,
                    pipeline_status,
                    priority_stage,
                    money_fields["money_currency"],
                    money_fields["exchange_rate_jpy_vnd"],
                    money_fields["expected_revenue"] or None,
                    money_fields["expected_revenue_jpy"],
                    money_fields["expected_revenue_vnd"],
                    target_start_time or None,
                    forecast_certainty or None,
                    contract_signing_date,
                    target_contract_month or None,
                    money_fields["expected_revenue_onsite"],
                    money_fields["expected_revenue_onsite_jpy"],
                    money_fields["expected_revenue_onsite_vnd"],
                    money_fields["expected_revenue_offshore"],
                    money_fields["expected_revenue_offshore_jpy"],
                    money_fields["expected_revenue_offshore_vnd"],
                    money_fields["actual_revenue_onsite"],
                    money_fields["actual_revenue_onsite_jpy"],
                    money_fields["actual_revenue_onsite_vnd"],
                    money_fields["actual_revenue_offshore"],
                    money_fields["actual_revenue_offshore_jpy"],
                    money_fields["actual_revenue_offshore_vnd"],
                    forecast_note or None,
                    money_fields["planning_target_revenue"] or None,
                    money_fields["planning_target_revenue_jpy"],
                    money_fields["planning_target_revenue_vnd"],
                    planning_target_quarter or None,
                    planning_fiscal_year or None,
                    planning_target_start_date,
                    planning_target_end_date,
                    contract_lead_time_days,
                    delivery_prep_days,
                    money_fields["onsite_unit_price"],
                    money_fields["onsite_unit_price_jpy"],
                    money_fields["onsite_unit_price_vnd"],
                    money_fields["offshore_unit_price"],
                    money_fields["offshore_unit_price_jpy"],
                    money_fields["offshore_unit_price_vnd"],
                    sales_model_preference or None,
                    customer_need_type or None,
                    delivery_mode or None,
                    planning_assumptions or None,
                    planning_questions or None,
                    detail or None,
                    opportunity_id,
                ),
            )
            self._save_stakeholders(conn, opportunity_id, stakeholders)

    def archive_opportunity(self, opportunity_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM opportunities WHERE id = ? AND archived_at IS NULL",
                (opportunity_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Opportunity not found.")
            timestamp = datetime.utcnow().isoformat()
            conn.execute("UPDATE opportunities SET archived_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (timestamp, opportunity_id))
            conn.execute("UPDATE phases SET archived_at = ? WHERE opportunity_id = ? AND archived_at IS NULL", (timestamp, opportunity_id))
            conn.execute("UPDATE tasks SET archived_at = ?, updated_at = CURRENT_TIMESTAMP WHERE opportunity_id = ? AND archived_at IS NULL", (timestamp, opportunity_id))

    def create_stage(self, opportunity_id: int, stage_name: str, stage_status: str, description: str = "") -> int:
        stage_name = _clean(stage_name)
        stage_status = _clean(stage_status)
        valid_stage_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        if not stage_name:
            raise ValidationError("Stage name is required.")
        if not stage_status:
            raise ValidationError("Stage status is required.")
        if stage_status not in valid_stage_statuses:
            raise ValidationError("Stage status is invalid.")
        with self.db.connection() as conn:
            duplicate = conn.execute(
                """
                SELECT id
                FROM phases
                WHERE opportunity_id = ? AND name = ? AND COALESCE(phase_status, '') = COALESCE(?, '') AND archived_at IS NULL
                """,
                (opportunity_id, stage_name, stage_status or None),
            ).fetchone()
            if duplicate:
                raise ValidationError("Stage + status already exists.")
            row = conn.execute(
                "SELECT COALESCE(MAX(order_index), 0) + 1 AS next_order FROM phases WHERE opportunity_id = ?",
                (opportunity_id,),
            ).fetchone()
            cur = conn.execute(
                """
                INSERT INTO phases (opportunity_id, name, description, phase_status, order_index)
                VALUES (?, ?, ?, ?, ?)
                """,
                (opportunity_id, stage_name, _clean(description) or None, stage_status or None, row["next_order"]),
            )
            return int(cur.lastrowid)

    def create_phase(self, opportunity_id: int, name: str, description: str = "") -> int:
        return self.create_stage(opportunity_id, name, PIPELINE_STATUSES[0], description)

    def ensure_stage(self, opportunity_id: int, stage_name: str, stage_status: str, description: str = "") -> int:
        stage_name = _clean(stage_name)
        stage_status = _clean(stage_status)
        valid_stage_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        if not stage_name:
            raise ValidationError("Stage name is required.")
        if not stage_status:
            raise ValidationError("Stage status is required.")
        if stage_status not in valid_stage_statuses:
            raise ValidationError("Stage status is invalid.")
        with self.db.connection() as conn:
            existing = conn.execute(
                """
                SELECT id
                FROM phases
                WHERE opportunity_id = ? AND name = ? AND COALESCE(phase_status, '') = COALESCE(?, '') AND archived_at IS NULL
                """,
                (opportunity_id, stage_name, stage_status or None),
            ).fetchone()
            if existing:
                return int(existing["id"])
        return self.create_stage(opportunity_id, stage_name, stage_status, description)

    def update_stage(self, stage_id: int, stage_name: str, stage_status: str, description: str = "") -> None:
        stage_name = _clean(stage_name)
        stage_status = _clean(stage_status)
        valid_stage_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        if not stage_name:
            raise ValidationError("Stage name is required.")
        if not stage_status:
            raise ValidationError("Stage status is required.")
        if stage_status not in valid_stage_statuses:
            raise ValidationError("Stage status is invalid.")
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id, opportunity_id FROM phases WHERE id = ? AND archived_at IS NULL",
                (stage_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Stage not found.")
            duplicate = conn.execute(
                """
                SELECT id
                FROM phases
                WHERE opportunity_id = ? AND name = ? AND COALESCE(phase_status, '') = COALESCE(?, '')
                    AND archived_at IS NULL AND id != ?
                """,
                (existing["opportunity_id"], stage_name, stage_status or None, stage_id),
            ).fetchone()
            if duplicate:
                raise ValidationError("Stage + status already exists.")
            conn.execute(
                """
                UPDATE phases
                SET name = ?, phase_status = ?, description = ?
                WHERE id = ?
                """,
                (stage_name, stage_status or None, _clean(description) or None, stage_id),
            )

    def archive_stage(self, stage_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM phases WHERE id = ? AND archived_at IS NULL",
                (stage_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Stage not found.")
            timestamp = datetime.utcnow().isoformat()
            conn.execute("UPDATE phases SET archived_at = ? WHERE id = ?", (timestamp, stage_id))
            conn.execute("UPDATE tasks SET archived_at = ?, updated_at = CURRENT_TIMESTAMP WHERE phase_id = ? AND archived_at IS NULL", (timestamp, stage_id))

    def list_opportunities(self) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    o.id,
                    o.title,
                    cust.name AS customer_name,
                    o.customer_id,
                    o.department_name,
                    c.name AS external_pic_name,
                    o.pipeline_status,
                    o.priority_stage,
                    o.money_currency,
                    o.exchange_rate_jpy_vnd,
                    o.expected_revenue,
                    o.expected_revenue_jpy,
                    o.expected_revenue_vnd,
                    o.target_start_time,
                    o.forecast_certainty,
                    o.contract_signing_date,
                    o.target_contract_month,
                    o.expected_revenue_onsite,
                    o.expected_revenue_onsite_jpy,
                    o.expected_revenue_onsite_vnd,
                    o.expected_revenue_offshore,
                    o.expected_revenue_offshore_jpy,
                    o.expected_revenue_offshore_vnd,
                    o.actual_revenue_onsite,
                    o.actual_revenue_onsite_jpy,
                    o.actual_revenue_onsite_vnd,
                    o.actual_revenue_offshore,
                    o.actual_revenue_offshore_jpy,
                    o.actual_revenue_offshore_vnd,
                    o.forecast_note,
                    o.planning_target_revenue,
                    o.planning_target_revenue_jpy,
                    o.planning_target_revenue_vnd,
                    o.planning_target_quarter,
                    o.planning_fiscal_year,
                    o.planning_target_start_date,
                    o.planning_target_end_date,
                    o.contract_lead_time_days,
                    o.delivery_prep_days,
                    o.onsite_unit_price,
                    o.onsite_unit_price_jpy,
                    o.onsite_unit_price_vnd,
                    o.offshore_unit_price,
                    o.offshore_unit_price_jpy,
                    o.offshore_unit_price_vnd,
                    o.sales_model_preference,
                    o.customer_need_type,
                    o.delivery_mode,
                    o.planning_assumptions,
                    o.planning_questions,
                    COUNT(DISTINCT t.id) AS task_count,
                    SUM(CASE WHEN t.manual_status != 'Completed' THEN 1 ELSE 0 END) AS open_task_count
                FROM opportunities o
                LEFT JOIN customers cust ON cust.id = o.customer_id
                LEFT JOIN contacts c ON c.id = o.external_pic_id
                LEFT JOIN tasks t ON t.opportunity_id = o.id AND t.archived_at IS NULL
                WHERE o.archived_at IS NULL
                GROUP BY o.id
                ORDER BY o.updated_at DESC, o.id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_opportunity_detail(self, opportunity_id: int) -> dict[str, Any]:
        with self.db.connection() as conn:
            opportunity = conn.execute(
                """
                SELECT o.*, c.name AS external_pic_name, cust.name AS customer_name
                FROM opportunities o
                LEFT JOIN customers cust ON cust.id = o.customer_id
                LEFT JOIN contacts c ON c.id = o.external_pic_id
                WHERE o.id = ?
                """,
                (opportunity_id,),
            ).fetchone()
            if not opportunity:
                raise ValidationError("Opportunity not found.")
            phases = conn.execute(
                "SELECT * FROM phases WHERE opportunity_id = ? AND archived_at IS NULL ORDER BY order_index, id",
                (opportunity_id,),
            ).fetchall()
            tasks = conn.execute(
                """
                SELECT
                    t.*,
                    p.name AS stage_name,
                    p.phase_status AS stage_status,
                    owner.display_name AS owner_name,
                    pic.display_name AS pic_name
                FROM tasks t
                JOIN phases p ON p.id = t.phase_id
                LEFT JOIN users owner ON owner.id = t.owner_user_id
                LEFT JOIN users pic ON pic.id = t.pic_user_id
                WHERE t.opportunity_id = ? AND t.archived_at IS NULL
                ORDER BY COALESCE(t.end_date, t.deadline) IS NULL, COALESCE(t.end_date, t.deadline), t.sort_order, t.id
                """,
                (opportunity_id,),
            ).fetchall()
            attachments = self.attachments.list_attachments("opportunity", opportunity_id, conn)
            forecast_rows = conn.execute(
                """
                SELECT
                    id, member_name, sheet_name, source_row_ref, project_name, certainty, rev_type,
                    project_type, am_name, contract_signing_date, annual_rev_vnd, annual_rev_jpy,
                    monthly_rev_vnd_json, monthly_rev_jpy_json, is_overridden, override_note
                FROM forecast_records
                WHERE opportunity_id = ? AND archived_at IS NULL
                ORDER BY member_name, project_name
                """,
                (opportunity_id,),
            ).fetchall()
            stakeholder_rows = conn.execute(
                """
                SELECT *
                FROM opportunity_stakeholders
                WHERE opportunity_id = ?
                ORDER BY sort_order, id
                """,
                (opportunity_id,),
            ).fetchall()
        task_items = []
        for task in tasks:
            item = dict(task)
            item["health_status"] = compute_health_status(item["manual_status"], _resolve_due_date(item))
            item["stage_label"] = f"{item.get('stage_name') or '-'} | {item.get('stage_status') or '-'}"
            task_items.append(item)
        stage_items = []
        for row in phases:
            item = dict(row)
            item["stage_name"] = item.get("name")
            item["stage_status"] = item.get("phase_status") or opportunity["pipeline_status"]
            item["task_count"] = sum(1 for task in task_items if task["phase_id"] == item["id"])
            stage_items.append(item)
        return {
            "opportunity": {
                **dict(opportunity),
                "attachments": attachments,
                "linked_forecasts": [
                    {
                        **dict(row),
                        "monthly_rev_vnd": _json_loads(row["monthly_rev_vnd_json"], {}),
                        "monthly_rev_jpy": _json_loads(row["monthly_rev_jpy_json"], {}),
                    }
                    for row in forecast_rows
                ],
                "stakeholders": [dict(row) for row in stakeholder_rows],
            },
            "stages": stage_items,
            "phases": [dict(row) for row in phases],
            "tasks": task_items,
        }

    def _normalize_stakeholders(self, stakeholders: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for item in stakeholders or []:
            person_name = _clean((item or {}).get("person_name"))
            stakeholder_type = _clean((item or {}).get("stakeholder_type")) or "Support"
            party_type = _clean((item or {}).get("party_type")) or "internal"
            role_title = _clean((item or {}).get("role_title"))
            responsibility = _clean((item or {}).get("responsibility"))
            involvement_stage = _clean((item or {}).get("involvement_stage"))
            action_deadline = _parse_deadline((item or {}).get("action_deadline"))
            note = _clean((item or {}).get("note"))
            if not any((person_name, role_title, responsibility, involvement_stage, action_deadline, note)):
                continue
            if not person_name:
                raise ValidationError("Stakeholder name is required.")
            normalized.append(
                {
                    "id": int(item["id"]) if (item or {}).get("id") not in (None, "", 0, "0") else None,
                    "person_name": person_name,
                    "stakeholder_type": stakeholder_type,
                    "party_type": party_type,
                    "role_title": role_title,
                    "responsibility": responsibility,
                    "involvement_stage": involvement_stage,
                    "action_deadline": action_deadline,
                    "note": note,
                }
            )
        return normalized

    def _save_stakeholders(self, conn, opportunity_id: int, stakeholders: list[dict[str, Any]] | None) -> None:
        if stakeholders is None:
            return
        normalized = self._normalize_stakeholders(stakeholders)
        existing_rows = conn.execute(
            "SELECT id FROM opportunity_stakeholders WHERE opportunity_id = ?",
            (opportunity_id,),
        ).fetchall()
        existing_ids = {int(row["id"]) for row in existing_rows}
        kept_ids: set[int] = set()

        for index, item in enumerate(normalized, start=1):
            if item["id"] and item["id"] in existing_ids:
                conn.execute(
                    """
                    UPDATE opportunity_stakeholders
                    SET person_name = ?, stakeholder_type = ?, party_type = ?, role_title = ?, responsibility = ?,
                        involvement_stage = ?, action_deadline = ?, note = ?, sort_order = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND opportunity_id = ?
                    """,
                    (
                        item["person_name"],
                        item["stakeholder_type"],
                        item["party_type"],
                        item["role_title"] or None,
                        item["responsibility"] or None,
                        item["involvement_stage"] or None,
                        item["action_deadline"],
                        item["note"] or None,
                        index,
                        item["id"],
                        opportunity_id,
                    ),
                )
                kept_ids.add(item["id"])
                continue
            cur = conn.execute(
                """
                INSERT INTO opportunity_stakeholders (
                    opportunity_id, person_name, stakeholder_type, party_type, role_title, responsibility,
                    involvement_stage, action_deadline, note, sort_order, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (
                    opportunity_id,
                    item["person_name"],
                    item["stakeholder_type"],
                    item["party_type"],
                    item["role_title"] or None,
                    item["responsibility"] or None,
                    item["involvement_stage"] or None,
                    item["action_deadline"],
                    item["note"] or None,
                    index,
                ),
            )
            kept_ids.add(int(cur.lastrowid))
        stale_ids = existing_ids - kept_ids
        if stale_ids:
            placeholders = ",".join("?" for _ in stale_ids)
            conn.execute(
                f"DELETE FROM opportunity_stakeholders WHERE opportunity_id = ? AND id IN ({placeholders})",
                [opportunity_id, *sorted(stale_ids)],
            )


class TaskService:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.users = UserService(db)
        self.attachments = AttachmentService(db)
        self.master_data = MasterDataService(db)

    def _serialize_subtask_row(self, row) -> dict[str, Any]:
        item = dict(row)
        item["pic_name"] = item.pop("subtask_pic_name", None) or ""
        return item

    def _list_subtasks(self, conn, task_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        if not task_ids:
            return {}
        placeholders = ",".join("?" for _ in task_ids)
        rows = conn.execute(
            f"""
            SELECT
                s.*,
                pic.display_name AS subtask_pic_name
            FROM subtasks s
            LEFT JOIN users pic ON pic.id = s.pic_user_id
            WHERE s.task_id IN ({placeholders})
            ORDER BY s.task_id, s.sort_order, s.id
            """,
            task_ids,
        ).fetchall()
        grouped: dict[int, list[dict[str, Any]]] = {task_id: [] for task_id in task_ids}
        for row in rows:
            grouped.setdefault(int(row["task_id"]), []).append(self._serialize_subtask_row(row))
        return grouped

    def _normalize_subtasks(self, subtasks: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for item in subtasks or []:
            title = _clean((item or {}).get("title"))
            pic_name = _clean((item or {}).get("pic_name"))
            deadline = _parse_deadline((item or {}).get("deadline"))
            note = _clean((item or {}).get("note"))
            if not any((title, pic_name, deadline, note)):
                continue
            if not title:
                raise ValidationError("Subtask name is required.")
            normalized.append(
                {
                    "id": int(item["id"]) if (item or {}).get("id") not in (None, "", 0, "0") else None,
                    "title": title,
                    "pic_name": pic_name,
                    "deadline": deadline,
                    "note": note,
                }
            )
        return normalized

    def _save_subtasks(self, conn, task_id: int, subtasks: list[dict[str, Any]] | None) -> None:
        if subtasks is None:
            return
        normalized = self._normalize_subtasks(subtasks)
        existing_rows = conn.execute(
            "SELECT id FROM subtasks WHERE task_id = ?",
            (task_id,),
        ).fetchall()
        existing_ids = {int(row["id"]) for row in existing_rows}
        kept_ids: set[int] = set()

        for index, item in enumerate(normalized, start=1):
            pic_id = self.users.ensure_user(item["pic_name"], conn=conn)
            if item["id"] and item["id"] in existing_ids:
                conn.execute(
                    """
                    UPDATE subtasks
                    SET title = ?, pic_user_id = ?, deadline = ?, note = ?, sort_order = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND task_id = ?
                    """,
                    (
                        item["title"],
                        pic_id,
                        item["deadline"],
                        item["note"] or None,
                        index,
                        item["id"],
                        task_id,
                    ),
                )
                kept_ids.add(int(item["id"]))
                continue

            cur = conn.execute(
                """
                INSERT INTO subtasks (task_id, title, pic_user_id, deadline, note, sort_order)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    item["title"],
                    pic_id,
                    item["deadline"],
                    item["note"] or None,
                    index,
                ),
            )
            kept_ids.add(int(cur.lastrowid))

        for subtask_id in existing_ids - kept_ids:
            conn.execute("DELETE FROM subtasks WHERE id = ? AND task_id = ?", (subtask_id, task_id))

    def _serialize_task_row(self, row) -> dict[str, Any]:
        item = dict(row)
        item["health_status"] = compute_health_status(item["manual_status"], _resolve_due_date(item))
        item["stage_label"] = f"{item.get('stage_name') or '-'} | {item.get('stage_status') or '-'}"
        return item

    def create_task(
        self,
        opportunity_id: int,
        phase_id: int,
        title: str,
        owner_name: str = "",
        pic_name: str = "",
        manual_status: str = "Not Started",
        start_date: str | None = None,
        end_date: str | None = None,
        deadline: str | None = None,
        next_action: str = "",
        description: str = "",
        priority: str = "Normal",
        latest_update_summary: str = "",
        subtasks: list[dict[str, Any]] | None = None,
    ) -> int:
        title = _clean(title)
        manual_status = _clean(manual_status) or "Not Started"
        priority = _clean(priority) or "Normal"
        valid_statuses = self.master_data.task_statuses(include_inactive=True) or MANUAL_STATUSES
        if not title:
            raise ValidationError("Task title is required.")
        if manual_status not in valid_statuses:
            raise ValidationError("Task status is invalid.")
        if priority not in TASK_PRIORITIES:
            raise ValidationError("Task priority is invalid.")

        with self.db.connection() as conn:
            parsed_start, parsed_end, parsed_deadline = _normalize_task_dates(start_date, end_date, deadline)
            owner_id = self.users.ensure_user(owner_name, conn=conn)
            pic_id = self.users.ensure_user(pic_name, conn=conn)
            row = conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM tasks WHERE phase_id = ?",
                (phase_id,),
            ).fetchone()
            completed_at = datetime.utcnow().isoformat() if manual_status == "Completed" else None
            cur = conn.execute(
                """
                INSERT INTO tasks (
                    opportunity_id, phase_id, title, description, owner_user_id, pic_user_id,
                    manual_status, priority, start_date, end_date, deadline, completed_at, next_action,
                    latest_update_summary, sort_order
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    opportunity_id,
                    phase_id,
                    title,
                    _clean(description) or None,
                    owner_id,
                    pic_id,
                    manual_status,
                    priority,
                    parsed_start,
                    parsed_end,
                    parsed_deadline,
                    completed_at,
                    _clean(next_action) or None,
                    _clean(latest_update_summary) or None,
                    row["next_order"],
                ),
            )
            task_id = int(cur.lastrowid)
            if latest_update_summary:
                conn.execute(
                    "INSERT INTO task_updates (task_id, author_user_id, entry_type, content) VALUES (?, ?, ?, ?)",
                    (task_id, owner_id or pic_id, "note", latest_update_summary),
                )
            self._save_subtasks(conn, task_id, subtasks)
            return task_id

    def get_task(self, task_id: int) -> dict[str, Any]:
        with self.db.connection() as conn:
            row = conn.execute(
                """
                SELECT
                    t.*,
                    o.title AS opportunity_title,
                    p.name AS phase_name,
                    p.name AS stage_name,
                    p.phase_status AS stage_status,
                    owner.display_name AS owner_name,
                    pic.display_name AS pic_name
                FROM tasks t
                JOIN opportunities o ON o.id = t.opportunity_id
                JOIN phases p ON p.id = t.phase_id
                LEFT JOIN users owner ON owner.id = t.owner_user_id
                LEFT JOIN users pic ON pic.id = t.pic_user_id
                WHERE t.id = ? AND t.archived_at IS NULL
                """,
                (task_id,),
            ).fetchone()
            subtasks = self._list_subtasks(conn, [task_id]).get(task_id, [])
        if not row:
            raise ValidationError("Task not found.")
        task = dict(row)
        task["health_status"] = compute_health_status(task["manual_status"], _resolve_due_date(task))
        task["stage_label"] = f"{task.get('stage_name') or '-'} | {task.get('stage_status') or '-'}"
        task["subtasks"] = subtasks
        task["attachments"] = self.attachments.list_attachments("task", task_id)
        return task

    def update_task(
        self,
        task_id: int,
        phase_id: int,
        title: str,
        owner_name: str = "",
        pic_name: str = "",
        manual_status: str = "Not Started",
        start_date: str | None = None,
        end_date: str | None = None,
        deadline: str | None = None,
        next_action: str = "",
        description: str = "",
        priority: str = "Normal",
        latest_update_summary: str = "",
        subtasks: list[dict[str, Any]] | None = None,
    ) -> None:
        title = _clean(title)
        manual_status = _clean(manual_status) or "Not Started"
        priority = _clean(priority) or "Normal"
        valid_statuses = self.master_data.task_statuses(include_inactive=True) or MANUAL_STATUSES
        if not title:
            raise ValidationError("Task title is required.")
        if manual_status not in valid_statuses:
            raise ValidationError("Task status is invalid.")
        if priority not in TASK_PRIORITIES:
            raise ValidationError("Task priority is invalid.")

        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id, opportunity_id FROM tasks WHERE id = ? AND archived_at IS NULL",
                (task_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Task not found.")
            phase = conn.execute(
                "SELECT id, opportunity_id FROM phases WHERE id = ? AND archived_at IS NULL",
                (phase_id,),
            ).fetchone()
            if not phase or phase["opportunity_id"] != existing["opportunity_id"]:
                raise ValidationError("Selected phase is invalid.")
            parsed_start, parsed_end, parsed_deadline = _normalize_task_dates(start_date, end_date, deadline)
            owner_id = self.users.ensure_user(owner_name, conn=conn)
            pic_id = self.users.ensure_user(pic_name, conn=conn)
            completed_at = datetime.utcnow().isoformat() if manual_status == "Completed" else None
            conn.execute(
                """
                UPDATE tasks
                SET phase_id = ?, title = ?, description = ?, owner_user_id = ?, pic_user_id = ?,
                    manual_status = ?, priority = ?, start_date = ?, end_date = ?, deadline = ?, completed_at = ?, next_action = ?,
                    latest_update_summary = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    phase_id,
                    title,
                    _clean(description) or None,
                    owner_id,
                    pic_id,
                    manual_status,
                    priority,
                    parsed_start,
                    parsed_end,
                    parsed_deadline,
                    completed_at,
                    _clean(next_action) or None,
                    _clean(latest_update_summary) or None,
                    task_id,
                ),
            )
            if latest_update_summary:
                conn.execute(
                    "INSERT INTO task_updates (task_id, author_user_id, entry_type, content) VALUES (?, ?, ?, ?)",
                    (task_id, owner_id or pic_id, "note", latest_update_summary),
                )
            self._save_subtasks(conn, task_id, subtasks)

    def archive_task(self, task_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM tasks WHERE id = ? AND archived_at IS NULL",
                (task_id,),
            ).fetchone()
            if not existing:
                raise ValidationError("Task not found.")
            conn.execute(
                "UPDATE tasks SET archived_at = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (datetime.utcnow().isoformat(), task_id),
            )

    def update_task_status(self, task_id: int, manual_status: str) -> None:
        manual_status = _clean(manual_status)
        valid_statuses = self.master_data.task_statuses(include_inactive=True) or MANUAL_STATUSES
        if manual_status not in valid_statuses:
            raise ValidationError("Task status is invalid.")
        with self.db.connection() as conn:
            existing = conn.execute("SELECT id FROM tasks WHERE id = ? AND archived_at IS NULL", (task_id,)).fetchone()
            if not existing:
                raise ValidationError("Task not found.")
            completed_at = datetime.utcnow().isoformat() if manual_status == "Completed" else None
            conn.execute(
                """
                UPDATE tasks
                SET manual_status = ?, completed_at = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (manual_status, completed_at, task_id),
            )
            conn.execute(
                "INSERT INTO task_updates (task_id, entry_type, content) VALUES (?, ?, ?)",
                (task_id, "status_change", f"Status changed to {manual_status}"),
            )

    def list_tasks(self) -> list[dict[str, Any]]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.*,
                    o.title AS opportunity_title,
                    p.name AS phase_name,
                    p.name AS stage_name,
                    p.phase_status AS stage_status,
                    owner.display_name AS owner_name,
                    pic.display_name AS pic_name
                FROM tasks t
                JOIN opportunities o ON o.id = t.opportunity_id
                JOIN phases p ON p.id = t.phase_id
                LEFT JOIN users owner ON owner.id = t.owner_user_id
                LEFT JOIN users pic ON pic.id = t.pic_user_id
                WHERE t.archived_at IS NULL
                ORDER BY COALESCE(t.end_date, t.deadline) IS NULL, COALESCE(t.end_date, t.deadline), t.id
                """
            ).fetchall()
        return [self._serialize_task_row(row) for row in rows]

    def list_task_pics(self) -> list[str]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT pic.display_name AS pic_name
                FROM tasks t
                LEFT JOIN users pic ON pic.id = t.pic_user_id
                WHERE t.archived_at IS NULL
                  AND pic.display_name IS NOT NULL
                ORDER BY pic.display_name COLLATE NOCASE
                """
            ).fetchall()
        return [row["pic_name"] for row in rows if row["pic_name"]]

    def board_snapshot(
        self,
        status_filter: str | None = None,
        pic_filter: str | None = None,
        search_term: str = "",
        limits_by_status: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        active_statuses = self.master_data.task_statuses() or MANUAL_STATUSES
        if status_filter and status_filter not in active_statuses:
            active_statuses = [status_filter] + active_statuses
        statuses = [status_filter] if status_filter else active_statuses
        search_text = (search_term or "").strip().lower()
        limit_map = limits_by_status or {}

        filters = ["t.archived_at IS NULL"]
        params: list[Any] = []
        if pic_filter:
            filters.append("pic.display_name = ?")
            params.append(pic_filter)
        if search_text:
            filters.append(
                "("
                "LOWER(t.title) LIKE ? OR LOWER(COALESCE(o.title, '')) LIKE ? "
                "OR LOWER(COALESCE(pic.display_name, '')) LIKE ?"
                ")"
            )
            pattern = f"%{search_text}%"
            params.extend([pattern, pattern, pattern])
        where_clause = " AND ".join(filters)

        counts_by_status = {status: 0 for status in statuses}
        items_by_status = {status: [] for status in statuses}

        with self.db.connection() as conn:
            count_rows = conn.execute(
                f"""
                SELECT t.manual_status, COUNT(*) AS total
                FROM tasks t
                JOIN opportunities o ON o.id = t.opportunity_id
                JOIN phases p ON p.id = t.phase_id
                LEFT JOIN users pic ON pic.id = t.pic_user_id
                WHERE {where_clause}
                GROUP BY t.manual_status
                """,
                params,
            ).fetchall()
            for row in count_rows:
                if row["manual_status"] in counts_by_status:
                    counts_by_status[row["manual_status"]] = row["total"]

            for status in statuses:
                limit = max(1, int(limit_map.get(status, 5)))
                status_rows = conn.execute(
                    f"""
                    SELECT
                        t.*,
                        o.title AS opportunity_title,
                        p.name AS phase_name,
                        p.name AS stage_name,
                        p.phase_status AS stage_status,
                        owner.display_name AS owner_name,
                        pic.display_name AS pic_name
                    FROM tasks t
                    JOIN opportunities o ON o.id = t.opportunity_id
                    JOIN phases p ON p.id = t.phase_id
                    LEFT JOIN users owner ON owner.id = t.owner_user_id
                    LEFT JOIN users pic ON pic.id = t.pic_user_id
                    WHERE {where_clause} AND t.manual_status = ?
                    ORDER BY COALESCE(t.end_date, t.deadline) IS NULL, COALESCE(t.end_date, t.deadline), t.id
                    LIMIT ?
                    """,
                    [*params, status, limit],
                ).fetchall()
                items_by_status[status] = [self._serialize_task_row(row) for row in status_rows]

        return {
            "statuses": statuses,
            "counts_by_status": counts_by_status,
            "items_by_status": items_by_status,
        }

    def board_columns(self) -> dict[str, list[dict[str, Any]]]:
        statuses = self.master_data.task_statuses() or MANUAL_STATUSES
        columns = {status: [] for status in statuses}
        for task in self.list_tasks():
            columns.setdefault(task["manual_status"], []).append(task)
        return columns


class DashboardService:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.tasks = TaskService(db)

    def metrics(self) -> dict[str, Any]:
        tasks = self.tasks.list_tasks()
        opportunities = OpportunityService(self.db).list_opportunities()
        overdue = [task for task in tasks if task["health_status"] == "Delayed"]
        due_soon = [task for task in tasks if task["health_status"] == "Due Soon"]
        recent = sorted(tasks, key=lambda item: (item["updated_at"], item["id"]), reverse=True)[:5]
        return {
            "opportunity_count": len(opportunities),
            "task_count": len(tasks),
            "overdue_count": len(overdue),
            "due_soon_count": len(due_soon),
            "all_tasks": tasks,
            "recent_tasks": recent,
            "overdue_tasks": overdue[:8],
            "due_soon_tasks": due_soon[:8],
        }


class ExcelImportService:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self.workspace = WorkspaceService(db)
        self.users = UserService(db)
        self.master_data = MasterDataService(db)

    def import_workbook(self, workbook_path: str | Path, sheet_name: str = DEFAULT_SHEET_NAME) -> ImportReport:
        source = Path(workbook_path)
        if not source.exists():
            raise ValidationError(f"Workbook not found: {source}")

        self.workspace.ensure_workspace()
        workbook = _load_workbook_resilient(source)
        if sheet_name not in workbook.sheetnames:
            raise ValidationError(f"Worksheet '{sheet_name}' not found.")
        sheet = workbook[sheet_name]

        opportunities_created = 0
        phases_created = 0
        tasks_created = 0
        skipped_rows = 0
        current_context = {key: "" for key in ("B", "C", "D", "E", "F", "G")}
        opportunity_cache: dict[tuple[str, ...], int] = {}
        phase_cache: dict[tuple[int, str], int] = {}
        contact_cache: dict[tuple[str, str], int] = {}
        pipeline_statuses = self.master_data.pipeline_statuses(include_inactive=True) or PIPELINE_STATUSES
        priority_stages = self.master_data.priority_stages(include_inactive=True) or PRIORITY_STAGES
        task_statuses = self.master_data.task_statuses(include_inactive=True) or MANUAL_STATUSES

        with self.db.connection() as conn:
            for row_idx in range(6, sheet.max_row + 1):
                row = {
                    "B": _clean(sheet[f"B{row_idx}"].value),
                    "C": _clean(sheet[f"C{row_idx}"].value),
                    "D": _clean(sheet[f"D{row_idx}"].value),
                    "E": _clean(sheet[f"E{row_idx}"].value),
                    "F": _clean(sheet[f"F{row_idx}"].value),
                    "G": _clean(sheet[f"G{row_idx}"].value),
                    "H": _clean(sheet[f"H{row_idx}"].value),
                    "I": _clean(sheet[f"I{row_idx}"].value),
                    "J": _clean(sheet[f"J{row_idx}"].value),
                    "K": sheet[f"K{row_idx}"].value,
                    "L": _clean(sheet[f"L{row_idx}"].value),
                    "N": _clean(sheet[f"N{row_idx}"].value),
                    "P": _clean(sheet[f"P{row_idx}"].value),
                }
                if not any(row.values()):
                    continue

                for key in ("B", "C", "D", "E", "F", "G"):
                    if row[key]:
                        current_context[key] = row[key]

                if not current_context["D"]:
                    skipped_rows += 1
                    continue

                title, phase_name = split_phase_from_pipeline(current_context["D"])
                pipeline_status = current_context["F"] if current_context["F"] in pipeline_statuses else (current_context["F"] or pipeline_statuses[0])
                priority_stage = current_context["G"] if current_context["G"] in priority_stages else (current_context["G"] or priority_stages[0])

                external_pic_id = None
                contact_key = (current_context["C"], current_context["B"])
                if current_context["C"]:
                    if contact_key in contact_cache:
                        external_pic_id = contact_cache[contact_key]
                    else:
                        existing = conn.execute(
                            "SELECT id FROM contacts WHERE name = ? AND COALESCE(department_name, '') = COALESCE(?, '')",
                            (current_context["C"], current_context["B"] or None),
                        ).fetchone()
                        if existing:
                            external_pic_id = existing["id"]
                        else:
                            cur = conn.execute(
                                "INSERT INTO contacts (name, department_name) VALUES (?, ?)",
                                (current_context["C"], current_context["B"] or None),
                            )
                            external_pic_id = int(cur.lastrowid)
                        contact_cache[contact_key] = external_pic_id

                opportunity_key = (
                    title,
                    current_context["B"],
                    str(external_pic_id or ""),
                    pipeline_status,
                    priority_stage,
                    current_context["E"],
                )
                if opportunity_key in opportunity_cache:
                    opportunity_id = opportunity_cache[opportunity_key]
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO opportunities (
                            title, department_name, external_pic_id, pipeline_status, priority_stage, detail, source_row_ref
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            title,
                            current_context["B"] or None,
                            external_pic_id,
                            pipeline_status,
                            priority_stage,
                            current_context["E"] or None,
                            f"row:{row_idx}",
                        ),
                    )
                    opportunity_id = int(cur.lastrowid)
                    opportunity_cache[opportunity_key] = opportunity_id
                    opportunities_created += 1

                phase_key = (opportunity_id, phase_name)
                if phase_key in phase_cache:
                    phase_id = phase_cache[phase_key]
                else:
                    existing_phase = conn.execute(
                        "SELECT id FROM phases WHERE opportunity_id = ? AND name = ?",
                        (opportunity_id, phase_name),
                    ).fetchone()
                    if existing_phase:
                        phase_id = existing_phase["id"]
                    else:
                        next_order = conn.execute(
                            "SELECT COALESCE(MAX(order_index), 0) + 1 AS next_order FROM phases WHERE opportunity_id = ?",
                            (opportunity_id,),
                        ).fetchone()["next_order"]
                        cur = conn.execute(
                            "INSERT INTO phases (opportunity_id, name, phase_status, order_index) VALUES (?, ?, ?, ?)",
                            (opportunity_id, phase_name, pipeline_status or None, next_order),
                        )
                        phase_id = int(cur.lastrowid)
                        phases_created += 1
                    phase_cache[phase_key] = phase_id

                if not row["H"]:
                    continue

                owner_id = self.users.ensure_user(row["I"], conn=conn)
                pic_id = self.users.ensure_user(row["J"], conn=conn)
                manual_status = row["L"] if row["L"] in task_statuses else task_statuses[0]
                completed_at = datetime.utcnow().isoformat() if manual_status == "Completed" else None
                deadline = _parse_deadline(row["K"])
                cur = conn.execute(
                    """
                    INSERT INTO tasks (
                        opportunity_id, phase_id, title, owner_user_id, pic_user_id, manual_status,
                        priority, deadline, completed_at, next_action, latest_update_summary, source_row_ref
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        opportunity_id,
                        phase_id,
                        row["H"],
                        owner_id,
                        pic_id,
                        manual_status,
                        "Normal",
                        deadline,
                        completed_at,
                        row["P"] or None,
                        row["N"] or None,
                        f"row:{row_idx}",
                    ),
                )
                task_id = int(cur.lastrowid)
                tasks_created += 1
                if row["N"]:
                    conn.execute(
                        "INSERT INTO task_updates (task_id, author_user_id, entry_type, content) VALUES (?, ?, ?, ?)",
                        (task_id, owner_id or pic_id, "note", row["N"]),
                    )

            conn.execute(
                """
                INSERT INTO imports (
                    source_path, sheet_name, opportunities_created, phases_created, tasks_created, skipped_rows
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (str(source), sheet_name, opportunities_created, phases_created, tasks_created, skipped_rows),
            )

        return ImportReport(
            opportunities_created=opportunities_created,
            phases_created=phases_created,
            tasks_created=tasks_created,
            skipped_rows=skipped_rows,
            source_path=str(source),
            sheet_name=sheet_name,
        )
