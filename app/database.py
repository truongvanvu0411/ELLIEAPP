import sqlite3
from contextlib import contextmanager
from pathlib import Path
from shutil import copy2

from app.constants import BUNDLED_DB_PATH, DB_PATH, MASTER_DEFAULTS


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name TEXT NOT NULL UNIQUE,
    email TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    color_seed TEXT,
    user_type TEXT NOT NULL DEFAULT 'internal',
    is_selectable_for_owner INTEGER NOT NULL DEFAULT 1,
    is_selectable_for_pic INTEGER NOT NULL DEFAULT 1,
    search_alias TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    department_name TEXT,
    company_name TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name, department_name)
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    customer_id INTEGER,
    department_name TEXT,
    external_pic_id INTEGER,
    pipeline_status TEXT NOT NULL,
    priority_stage TEXT NOT NULL,
    money_currency TEXT NOT NULL DEFAULT 'JPY',
    exchange_rate_jpy_vnd REAL NOT NULL DEFAULT 165,
    expected_revenue TEXT,
    expected_revenue_jpy REAL NOT NULL DEFAULT 0,
    expected_revenue_vnd REAL NOT NULL DEFAULT 0,
    target_start_time TEXT,
    forecast_certainty TEXT,
    contract_signing_date TEXT,
    target_contract_month TEXT,
    expected_revenue_onsite REAL NOT NULL DEFAULT 0,
    expected_revenue_onsite_jpy REAL NOT NULL DEFAULT 0,
    expected_revenue_onsite_vnd REAL NOT NULL DEFAULT 0,
    expected_revenue_offshore REAL NOT NULL DEFAULT 0,
    expected_revenue_offshore_jpy REAL NOT NULL DEFAULT 0,
    expected_revenue_offshore_vnd REAL NOT NULL DEFAULT 0,
    actual_revenue_onsite REAL NOT NULL DEFAULT 0,
    actual_revenue_onsite_jpy REAL NOT NULL DEFAULT 0,
    actual_revenue_onsite_vnd REAL NOT NULL DEFAULT 0,
    actual_revenue_offshore REAL NOT NULL DEFAULT 0,
    actual_revenue_offshore_jpy REAL NOT NULL DEFAULT 0,
    actual_revenue_offshore_vnd REAL NOT NULL DEFAULT 0,
    forecast_note TEXT,
    planning_target_revenue TEXT,
    planning_target_revenue_jpy REAL NOT NULL DEFAULT 0,
    planning_target_revenue_vnd REAL NOT NULL DEFAULT 0,
    planning_target_quarter TEXT,
    planning_fiscal_year TEXT,
    planning_target_start_date TEXT,
    planning_target_end_date TEXT,
    contract_lead_time_days INTEGER NOT NULL DEFAULT 14,
    delivery_prep_days INTEGER NOT NULL DEFAULT 14,
    onsite_unit_price REAL NOT NULL DEFAULT 900000,
    onsite_unit_price_jpy REAL NOT NULL DEFAULT 900000,
    onsite_unit_price_vnd REAL NOT NULL DEFAULT 148500000,
    offshore_unit_price REAL NOT NULL DEFAULT 450000,
    offshore_unit_price_jpy REAL NOT NULL DEFAULT 450000,
    offshore_unit_price_vnd REAL NOT NULL DEFAULT 74250000,
    sales_model_preference TEXT,
    customer_need_type TEXT,
    delivery_mode TEXT,
    planning_assumptions TEXT,
    planning_questions TEXT,
    detail TEXT,
    account_year TEXT,
    tags TEXT,
    source_row_ref TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers(id),
    FOREIGN KEY (external_pic_id) REFERENCES contacts(id)
);

CREATE TABLE IF NOT EXISTS phases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    order_index INTEGER NOT NULL DEFAULT 0,
    phase_status TEXT,
    planned_start_date TEXT,
    planned_end_date TEXT,
    actual_end_date TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT,
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE,
    UNIQUE(opportunity_id, name, phase_status)
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_id INTEGER NOT NULL,
    phase_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    owner_user_id INTEGER,
    pic_user_id INTEGER,
    manual_status TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'Normal',
    start_date TEXT,
    end_date TEXT,
    deadline TEXT,
    completed_at TEXT,
    next_action TEXT,
    latest_update_summary TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    source_row_ref TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT,
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE,
    FOREIGN KEY (phase_id) REFERENCES phases(id) ON DELETE CASCADE,
    FOREIGN KEY (owner_user_id) REFERENCES users(id),
    FOREIGN KEY (pic_user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS task_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    author_user_id INTEGER,
    entry_type TEXT NOT NULL DEFAULT 'note',
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (author_user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS subtasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    pic_user_id INTEGER,
    deadline TEXT,
    note TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (pic_user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS attachments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    content_type TEXT,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS forecast_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER,
    opportunity_id INTEGER,
    member_name TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    source_row_ref TEXT NOT NULL,
    project_name TEXT NOT NULL,
    certainty TEXT,
    win_rate_label TEXT,
    rev_type TEXT,
    project_type TEXT,
    account_type TEXT,
    domain TEXT,
    customer_type TEXT,
    detailed_status TEXT,
    techline TEXT,
    am_name TEXT,
    sales_team TEXT,
    bj_name TEXT,
    du_onsite_host TEXT,
    du_name TEXT,
    du_group TEXT,
    contract_signing_date TEXT,
    currency TEXT,
    exchange_rate REAL,
    unit_price REAL,
    project_mm REAL,
    project_sales_volume REAL,
    annual_rev_jpy REAL,
    annual_rev_vnd REAL,
    monthly_rev_vnd_json TEXT,
    monthly_rev_jpy_json TEXT,
    source_hash TEXT,
    baseline_payload_json TEXT,
    imported_snapshot_json TEXT,
    imported_diff_json TEXT,
    is_overridden INTEGER NOT NULL DEFAULT 0,
    override_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers(id),
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id)
);

CREATE TABLE IF NOT EXISTS forecast_targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    member_name TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    month_key TEXT NOT NULL,
    target_rev_vnd REAL NOT NULL DEFAULT 0,
    source_hash TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(member_name, sheet_name, month_key)
);

CREATE TABLE IF NOT EXISTS opportunity_stakeholders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_id INTEGER NOT NULL,
    person_name TEXT NOT NULL,
    stakeholder_type TEXT NOT NULL DEFAULT 'Support',
    party_type TEXT NOT NULL DEFAULT 'internal',
    role_title TEXT,
    responsibility TEXT,
    involvement_stage TEXT,
    action_deadline TEXT,
    note TEXT,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS mindmaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    document_json TEXT NOT NULL,
    viewport_json TEXT,
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entity_type, entity_id)
);

CREATE TABLE IF NOT EXISTS mindmap_nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    label TEXT NOT NULL,
    node_type TEXT NOT NULL DEFAULT 'note',
    x REAL NOT NULL DEFAULT 0,
    y REAL NOT NULL DEFAULT 0,
    parent_id INTEGER,
    sort_order INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_id) REFERENCES mindmap_nodes(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS mindmap_edges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    source_node_id INTEGER NOT NULL,
    target_node_id INTEGER NOT NULL,
    label TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_node_id) REFERENCES mindmap_nodes(id) ON DELETE CASCADE,
    FOREIGN KEY (target_node_id) REFERENCES mindmap_nodes(id) ON DELETE CASCADE,
    UNIQUE(entity_type, entity_id, source_node_id, target_node_id)
);

CREATE TABLE IF NOT EXISTS imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_path TEXT NOT NULL,
    sheet_name TEXT NOT NULL,
    opportunities_created INTEGER NOT NULL DEFAULT 0,
    phases_created INTEGER NOT NULL DEFAULT 0,
    tasks_created INTEGER NOT NULL DEFAULT 0,
    skipped_rows INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS master_values (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    value TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at TEXT,
    UNIQUE(category, value)
);

CREATE INDEX IF NOT EXISTS idx_opportunities_active_updated
ON opportunities(archived_at, updated_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_tasks_active_opportunity
ON tasks(archived_at, opportunity_id, manual_status);

CREATE INDEX IF NOT EXISTS idx_tasks_active_phase
ON tasks(archived_at, phase_id, sort_order, id);

CREATE INDEX IF NOT EXISTS idx_tasks_deadline
ON tasks(archived_at, deadline, id);

CREATE INDEX IF NOT EXISTS idx_phases_active_opportunity
ON phases(opportunity_id, archived_at, order_index, id);

CREATE INDEX IF NOT EXISTS idx_contacts_name_department
ON contacts(name, department_name);

CREATE INDEX IF NOT EXISTS idx_customers_active_name
ON customers(archived_at, name);

CREATE INDEX IF NOT EXISTS idx_subtasks_task
ON subtasks(task_id, sort_order, id);

CREATE INDEX IF NOT EXISTS idx_attachments_entity
ON attachments(entity_type, entity_id, id);

CREATE INDEX IF NOT EXISTS idx_forecast_active_sheet
ON forecast_records(archived_at, sheet_name, member_name, certainty);

CREATE INDEX IF NOT EXISTS idx_forecast_customer
ON forecast_records(customer_id, opportunity_id, certainty);

CREATE INDEX IF NOT EXISTS idx_forecast_targets_member
ON forecast_targets(sheet_name, member_name, month_key);

CREATE INDEX IF NOT EXISTS idx_opportunity_stakeholders_opportunity
ON opportunity_stakeholders(opportunity_id, sort_order, id);

CREATE INDEX IF NOT EXISTS idx_mindmaps_entity
ON mindmaps(entity_type, entity_id, updated_at);

CREATE INDEX IF NOT EXISTS idx_mindmap_nodes_entity
ON mindmap_nodes(entity_type, entity_id, sort_order, id);

CREATE INDEX IF NOT EXISTS idx_mindmap_edges_entity
ON mindmap_edges(entity_type, entity_id, id);
"""


class DatabaseManager:
    def __init__(self, db_path: Path | None = None):
        self.db_path = Path(db_path or DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.seed_db_path = Path(BUNDLED_DB_PATH)

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        self._seed_if_needed()
        with self.connection() as conn:
            conn.executescript(SCHEMA)
            self._migrate_users_table(conn)
            self._migrate_customers_table(conn)
            self._migrate_opportunities_table(conn)
            self._migrate_phases_table(conn)
            self._migrate_tasks_table(conn)
            self._seed_master_values(conn)

    def exists(self) -> bool:
        return self.db_path.exists()

    def _seed_if_needed(self) -> None:
        if self.db_path.exists():
            return
        if not self.seed_db_path.exists():
            return
        if self.seed_db_path.resolve() == self.db_path.resolve():
            return
        copy2(self.seed_db_path, self.db_path)

    def _seed_master_values(self, conn) -> None:
        for category, values in MASTER_DEFAULTS.items():
            for index, value in enumerate(values, start=1):
                conn.execute(
                    """
                    INSERT OR IGNORE INTO master_values (category, value, sort_order, is_active)
                    VALUES (?, ?, ?, 1)
                    """,
                    (category, value, index),
                )

    def _migrate_customers_table(self, conn) -> None:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(customers)").fetchall()
        }
        if columns and "updated_at" not in columns:
            conn.execute("ALTER TABLE customers ADD COLUMN updated_at TEXT")
            conn.execute("UPDATE customers SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL")

    def _migrate_users_table(self, conn) -> None:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "user_type" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN user_type TEXT NOT NULL DEFAULT 'internal'")
        if "is_selectable_for_owner" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN is_selectable_for_owner INTEGER NOT NULL DEFAULT 1")
        if "is_selectable_for_pic" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN is_selectable_for_pic INTEGER NOT NULL DEFAULT 1")
        if "search_alias" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN search_alias TEXT")

    def _migrate_phases_table(self, conn) -> None:
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'phases'"
        ).fetchone()
        if not row or "UNIQUE(opportunity_id, name, phase_status)" in (row["sql"] or ""):
            return
        conn.execute("PRAGMA foreign_keys = OFF;")
        conn.execute("ALTER TABLE phases RENAME TO phases_legacy")
        conn.execute(
            """
            CREATE TABLE phases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                opportunity_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT,
                order_index INTEGER NOT NULL DEFAULT 0,
                phase_status TEXT,
                planned_start_date TEXT,
                planned_end_date TEXT,
                actual_end_date TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                archived_at TEXT,
                FOREIGN KEY (opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE,
                UNIQUE(opportunity_id, name, phase_status)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO phases (
                id, opportunity_id, name, description, order_index, phase_status,
                planned_start_date, planned_end_date, actual_end_date, created_at, archived_at
            )
            SELECT
                id, opportunity_id, name, description, order_index, phase_status,
                planned_start_date, planned_end_date, actual_end_date, created_at, archived_at
            FROM phases_legacy
            """
        )
        conn.execute("DROP TABLE phases_legacy")
        conn.execute("PRAGMA foreign_keys = ON;")

    def _migrate_opportunities_table(self, conn) -> None:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(opportunities)").fetchall()
        }
        if "money_currency" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN money_currency TEXT NOT NULL DEFAULT 'JPY'")
        if "exchange_rate_jpy_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN exchange_rate_jpy_vnd REAL NOT NULL DEFAULT 165")
        if "customer_id" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN customer_id INTEGER")
        if "expected_revenue" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue TEXT")
        if "expected_revenue_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_jpy REAL NOT NULL DEFAULT 0")
        if "expected_revenue_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_vnd REAL NOT NULL DEFAULT 0")
        if "target_start_time" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN target_start_time TEXT")
        if "forecast_certainty" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN forecast_certainty TEXT")
        if "contract_signing_date" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN contract_signing_date TEXT")
        if "target_contract_month" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN target_contract_month TEXT")
        if "expected_revenue_onsite" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_onsite REAL NOT NULL DEFAULT 0")
        if "expected_revenue_onsite_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_onsite_jpy REAL NOT NULL DEFAULT 0")
        if "expected_revenue_onsite_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_onsite_vnd REAL NOT NULL DEFAULT 0")
        if "expected_revenue_offshore" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_offshore REAL NOT NULL DEFAULT 0")
        if "expected_revenue_offshore_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_offshore_jpy REAL NOT NULL DEFAULT 0")
        if "expected_revenue_offshore_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN expected_revenue_offshore_vnd REAL NOT NULL DEFAULT 0")
        if "actual_revenue_onsite" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_onsite REAL NOT NULL DEFAULT 0")
        if "actual_revenue_onsite_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_onsite_jpy REAL NOT NULL DEFAULT 0")
        if "actual_revenue_onsite_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_onsite_vnd REAL NOT NULL DEFAULT 0")
        if "actual_revenue_offshore" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_offshore REAL NOT NULL DEFAULT 0")
        if "actual_revenue_offshore_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_offshore_jpy REAL NOT NULL DEFAULT 0")
        if "actual_revenue_offshore_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN actual_revenue_offshore_vnd REAL NOT NULL DEFAULT 0")
        if "forecast_note" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN forecast_note TEXT")
        if "planning_target_revenue" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_revenue TEXT")
        if "planning_target_revenue_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_revenue_jpy REAL NOT NULL DEFAULT 0")
        if "planning_target_revenue_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_revenue_vnd REAL NOT NULL DEFAULT 0")
        if "planning_target_quarter" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_quarter TEXT")
        if "planning_fiscal_year" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_fiscal_year TEXT")
        if "planning_target_start_date" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_start_date TEXT")
        if "planning_target_end_date" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_target_end_date TEXT")
        if "contract_lead_time_days" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN contract_lead_time_days INTEGER NOT NULL DEFAULT 14")
        if "delivery_prep_days" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN delivery_prep_days INTEGER NOT NULL DEFAULT 14")
        if "onsite_unit_price" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN onsite_unit_price REAL NOT NULL DEFAULT 900000")
        if "onsite_unit_price_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN onsite_unit_price_jpy REAL NOT NULL DEFAULT 900000")
        if "onsite_unit_price_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN onsite_unit_price_vnd REAL NOT NULL DEFAULT 148500000")
        if "offshore_unit_price" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN offshore_unit_price REAL NOT NULL DEFAULT 450000")
        if "offshore_unit_price_jpy" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN offshore_unit_price_jpy REAL NOT NULL DEFAULT 450000")
        if "offshore_unit_price_vnd" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN offshore_unit_price_vnd REAL NOT NULL DEFAULT 74250000")
        if "sales_model_preference" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN sales_model_preference TEXT")
        if "customer_need_type" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN customer_need_type TEXT")
        if "delivery_mode" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN delivery_mode TEXT")
        if "planning_assumptions" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_assumptions TEXT")
        if "planning_questions" not in columns:
            conn.execute("ALTER TABLE opportunities ADD COLUMN planning_questions TEXT")

    def _migrate_tasks_table(self, conn) -> None:
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(tasks)").fetchall()
        }
        if "start_date" not in columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN start_date TEXT")
        if "end_date" not in columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN end_date TEXT")
        conn.execute(
            """
            UPDATE tasks
            SET end_date = deadline
            WHERE end_date IS NULL
              AND deadline IS NOT NULL
            """
        )
