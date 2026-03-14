import {
  createContext,
  startTransition,
  useContext,
  useDeferredValue,
  useEffect,
  useRef,
  useState,
} from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  BriefcaseBusiness,
  CalendarDays,
  CheckCircle2,
  Clock3,
  Grid2X2,
  LayoutDashboard,
  LoaderCircle,
  PencilLine,
  Plus,
  Power,
  RefreshCcw,
  Search,
  Save,
  Settings,
  Target,
  Trash2,
} from "lucide-react";
import { api } from "./api";

const NAV_ITEMS = [
  { to: "/dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard },
  { to: "/opportunities", labelKey: "nav.opportunities", icon: BriefcaseBusiness },
  { to: "/task-board", labelKey: "nav.taskBoard", icon: Grid2X2 },
  { to: "/settings", labelKey: "nav.settings", icon: Settings },
];

const TASK_PRIORITIES = ["Low", "Normal", "High", "Critical"];
const MASTER_CATEGORY_META = [
  { key: "task_status", titleKey: "master.taskStatuses", subtitleKey: "master.taskStatusesSub" },
  { key: "pipeline_status", titleKey: "master.pipelineStatuses", subtitleKey: "master.pipelineStatusesSub" },
  { key: "priority_stage", titleKey: "master.priorityStages", subtitleKey: "master.priorityStagesSub" },
];

const I18N = {
  vi: {
    "nav.dashboard": "Tổng quan",
    "nav.opportunities": "Cơ hội",
    "nav.taskBoard": "Bảng việc",
    "nav.settings": "Thiết lập",
    "shell.recentOpportunities": "Cơ hội gần đây",
    "shell.caption": "Quản lý cơ hội",
    "shell.localApi": "Web shell dùng API cục bộ",
    "shell.readyDesktop": "Sẵn sàng đóng gói desktop sau",
    "shell.workspaceUnavailable": "Không kết nối được workspace",
    "shell.connecting": "Đang kết nối workspace cục bộ...",
    "lang.vi": "VI",
    "lang.en": "EN",
    "task.details": "Chi tiết công việc",
    "task.updated": "Đã cập nhật công việc.",
    "dashboard.title": "Tổng quan",
    "dashboard.loading": "Đang tải tổng quan...",
    "dashboard.unavailable": "Không tải được tổng quan",
    "dashboard.empty": "Chưa có dữ liệu",
    "dashboard.emptyBody": "Hãy seed dữ liệu hoặc import Excel để bắt đầu.",
    "dashboard.opportunities": "Cơ hội",
    "dashboard.tasks": "Công việc",
    "dashboard.overdue": "Quá hạn",
    "dashboard.dueSoon": "Sắp đến hạn",
    "dashboard.overdueTitle": "Công việc quá hạn",
    "dashboard.overdueSub": "Những việc cần xử lý gấp trước tiên",
    "dashboard.recentTitle": "Công việc gần đây",
    "dashboard.recentSub": "Các cập nhật mới nhất trong workspace",
    "dashboard.focusList": "Tập trung",
    "dashboard.viewAll": "Xem tất cả",
    "dashboard.dueSoonTitle": "Sắp đến hạn",
    "dashboard.dueSoonSub": "Các deadline vẫn còn kịp xoay chuyển",
    "opportunities.title": "Cơ hội",
    "opportunities.search": "Tìm pipeline...",
    "opportunities.loadingList": "Đang tải danh sách cơ hội...",
    "opportunities.unavailable": "Không tải được cơ hội",
    "opportunities.projectTasks": "Công việc dự án",
    "opportunities.selectHint": "Chọn một cơ hội để xem công việc.",
    "opportunities.table": "Bảng",
    "opportunities.schedule": "Lịch tổng",
    "opportunities.stage": "Giai đoạn",
    "opportunities.status": "Trạng thái",
    "opportunities.allStages": "Tất cả giai đoạn",
    "opportunities.allStatuses": "Tất cả trạng thái",
    "opportunities.newTask": "Công việc mới",
    "opportunities.loadingDetail": "Đang tải chi tiết cơ hội...",
    "opportunities.showing": "Hiển thị {from}-{to} trên {total} công việc",
    "opportunities.previous": "Trước",
    "opportunities.next": "Sau",
    "opportunities.create": "Tạo cơ hội",
    "opportunities.edit": "Sửa cơ hội",
    "opportunities.formTitle": "Tên cơ hội",
    "opportunities.department": "Phòng ban",
    "opportunities.externalPic": "PIC bên ngoài",
    "opportunities.pipeline": "Pipeline",
    "opportunities.priorityStage": "Giai đoạn ưu tiên",
    "opportunities.detail": "Chi tiết",
    "opportunities.created": "Đã tạo cơ hội trong workspace.",
    "opportunities.updated": "Đã cập nhật cơ hội.",
    "opportunities.deleted": "Đã xóa cơ hội.",
    "opportunities.deleteConfirm": "Xóa cơ hội này?",
    "taskboard.title": "Bảng việc",
    "taskboard.kanban": "Kanban",
    "taskboard.pic": "PIC",
    "taskboard.allPics": "Tất cả PIC",
    "taskboard.search": "Tìm công việc, người phụ trách, hoặc tag...",
    "taskboard.loading": "Đang tải bảng việc...",
    "taskboard.unavailable": "Không tải được bảng việc",
    "taskboard.newTaskHint": "Hãy dùng màn Cơ hội để tạo công việc trong bản web này.",
    "taskboard.noTasks": "Không có công việc",
    "taskboard.noTasksBody": "Cột này đang trống theo bộ lọc hiện tại.",
    "taskboard.loadMore": "Tải thêm",
    "settings.title": "Thiết lập",
    "settings.unavailable": "Không tải được thiết lập",
    "settings.loading": "Đang tải dữ liệu master...",
    "settings.heroEyebrow": "Thiết lập workspace",
    "settings.heroTitle": "Dữ liệu dùng chung",
    "settings.heroBody": "Bản web này đang đọc cùng master data và SQLite workspace với app desktop.",
    "master.taskStatuses": "Trạng thái công việc",
    "master.taskStatusesSub": "Dùng cho board và chỉnh sửa công việc inline",
    "master.pipelineStatuses": "Trạng thái pipeline",
    "master.pipelineStatusesSub": "Dùng cho cặp stage-status của cơ hội",
    "master.priorityStages": "Giai đoạn ưu tiên",
    "master.priorityStagesSub": "Các stage lõi dùng lại toàn workspace",
    "master.users": "Người dùng",
    "master.usersSub": "Người dùng hiện có trong workspace và có thể sửa tại đây",
    "master.addValue": "Thêm giá trị mới",
    "master.addUser": "Thêm người dùng",
    "common.add": "Thêm",
    "common.save": "Lưu",
    "common.cancel": "Hủy",
    "common.rename": "Đổi tên",
    "common.delete": "Xóa",
    "common.active": "Đang dùng",
    "common.inactive": "Ngừng dùng",
    "common.loading": "Đang tải...",
    "common.updated": "Đã cập nhật",
    "common.saved": "Đã lưu",
    "common.deleted": "Đã xóa",
    "common.noTasksFound": "Không tìm thấy công việc",
    "common.noTasksFoundBody": "Hãy đổi bộ lọc hoặc tạo công việc mới.",
    "common.nothingHere": "Chưa có gì",
    "task.form.create": "Tạo công việc",
    "task.form.stage": "Giai đoạn",
    "task.form.pairStatus": "Trạng thái cặp",
    "task.form.title": "Tên công việc",
    "task.form.owner": "Owner",
    "task.form.pic": "PIC",
    "task.form.status": "Trạng thái",
    "task.form.priority": "Ưu tiên",
    "task.form.startDate": "Ngày bắt đầu",
    "task.form.endDate": "Ngày kết thúc",
    "task.form.nextAction": "Hành động tiếp theo",
    "task.form.description": "Mô tả",
    "task.form.latestUpdate": "Cập nhật mới nhất",
    "task.created": "Đã tạo công việc.",
    "task.moved": "Đã chuyển công việc sang {status}.",
    "task.timelineUpdated": "Đã cập nhật timeline.",
    "task.noSchedule": "Chưa có lịch",
    "task.noScheduleBody": "Hãy thêm công việc có ngày để hiển thị lịch tổng.",
    "task.table.name": "Tên việc",
    "task.table.assignee": "Người phụ trách",
    "task.table.stage": "Giai đoạn",
    "task.table.pairStatus": "Trạng thái cặp",
    "task.table.priority": "Ưu tiên",
    "task.table.status": "Trạng thái việc",
    "task.table.endDate": "Ngày kết thúc",
    "task.table.oppTasks": "Cơ hội & Công việc",
  },
  en: {
    "nav.dashboard": "Dashboard",
    "nav.opportunities": "Opportunities",
    "nav.taskBoard": "Task Board",
    "nav.settings": "Settings",
    "shell.recentOpportunities": "Recent Opportunities",
    "shell.caption": "Opportunity Management",
    "shell.localApi": "Local API web shell",
    "shell.readyDesktop": "Ready for desktop packaging later",
    "shell.workspaceUnavailable": "Workspace unavailable",
    "shell.connecting": "Connecting local workspace...",
    "lang.vi": "VI",
    "lang.en": "EN",
    "task.details": "Task Details",
    "task.updated": "Task updated.",
    "dashboard.title": "Dashboard",
    "dashboard.loading": "Loading dashboard...",
    "dashboard.unavailable": "Dashboard unavailable",
    "dashboard.empty": "No data yet",
    "dashboard.emptyBody": "Seed the workspace or import Excel to begin.",
    "dashboard.opportunities": "Opportunities",
    "dashboard.tasks": "Tasks",
    "dashboard.overdue": "Overdue",
    "dashboard.dueSoon": "Due Soon",
    "dashboard.overdueTitle": "Overdue Tasks",
    "dashboard.overdueSub": "Urgent items that need attention first",
    "dashboard.recentTitle": "Recent Tasks",
    "dashboard.recentSub": "Latest momentum across your workspace",
    "dashboard.focusList": "Focus list",
    "dashboard.viewAll": "View all",
    "dashboard.dueSoonTitle": "Due Soon",
    "dashboard.dueSoonSub": "Upcoming deadlines you can still shape",
    "opportunities.title": "Opportunities",
    "opportunities.search": "Search pipeline...",
    "opportunities.loadingList": "Loading opportunities...",
    "opportunities.unavailable": "Opportunities unavailable",
    "opportunities.projectTasks": "Project Tasks",
    "opportunities.selectHint": "Select an opportunity to see tasks.",
    "opportunities.table": "Table",
    "opportunities.schedule": "Master Schedule",
    "opportunities.stage": "Stage",
    "opportunities.status": "Status",
    "opportunities.allStages": "All Stages",
    "opportunities.allStatuses": "All Statuses",
    "opportunities.newTask": "New Task",
    "opportunities.loadingDetail": "Loading opportunity detail...",
    "opportunities.showing": "Showing {from}-{to} of {total} tasks",
    "opportunities.previous": "Previous",
    "opportunities.next": "Next",
    "opportunities.create": "Create Opportunity",
    "opportunities.edit": "Edit Opportunity",
    "opportunities.formTitle": "Opportunity title",
    "opportunities.department": "Department",
    "opportunities.externalPic": "External PIC",
    "opportunities.pipeline": "Pipeline",
    "opportunities.priorityStage": "Priority stage",
    "opportunities.detail": "Detail",
    "opportunities.created": "Opportunity created in the local workspace.",
    "opportunities.updated": "Opportunity updated.",
    "opportunities.deleted": "Opportunity deleted.",
    "opportunities.deleteConfirm": "Delete this opportunity?",
    "taskboard.title": "Task Board",
    "taskboard.kanban": "Kanban View",
    "taskboard.pic": "PIC",
    "taskboard.allPics": "All PICs",
    "taskboard.search": "Search tasks, people, or tags...",
    "taskboard.loading": "Loading task board...",
    "taskboard.unavailable": "Task board unavailable",
    "taskboard.newTaskHint": "Use Opportunities to add new tasks in this first web slice.",
    "taskboard.noTasks": "No tasks",
    "taskboard.noTasksBody": "This column is clear for the current filter.",
    "taskboard.loadMore": "Load more",
    "settings.title": "Settings",
    "settings.unavailable": "Settings unavailable",
    "settings.loading": "Loading master data...",
    "settings.heroEyebrow": "Workspace setup",
    "settings.heroTitle": "Shared Lookup Data",
    "settings.heroBody": "This web build reads the same master data and SQLite workspace as the desktop app.",
    "master.taskStatuses": "Task Statuses",
    "master.taskStatusesSub": "Used by boards and inline task edits",
    "master.pipelineStatuses": "Pipeline Statuses",
    "master.pipelineStatusesSub": "Available for opportunity stage-status pairs",
    "master.priorityStages": "Priority Stages",
    "master.priorityStagesSub": "Core stage values reused across the workspace",
    "master.users": "Users",
    "master.usersSub": "Detected from the current workspace and editable here",
    "master.addValue": "Add new value",
    "master.addUser": "Add new user",
    "common.add": "Add",
    "common.save": "Save",
    "common.cancel": "Cancel",
    "common.rename": "Rename",
    "common.delete": "Delete",
    "common.active": "Active",
    "common.inactive": "Inactive",
    "common.loading": "Loading...",
    "common.updated": "Updated",
    "common.saved": "Saved",
    "common.deleted": "Deleted",
    "common.noTasksFound": "No tasks found",
    "common.noTasksFoundBody": "Adjust your filters or create a fresh task.",
    "common.nothingHere": "Nothing here",
    "task.form.create": "Create Task",
    "task.form.stage": "Stage",
    "task.form.pairStatus": "Pair status",
    "task.form.title": "Task title",
    "task.form.owner": "Owner",
    "task.form.pic": "PIC",
    "task.form.status": "Status",
    "task.form.priority": "Priority",
    "task.form.startDate": "Start date",
    "task.form.endDate": "End date",
    "task.form.nextAction": "Next action",
    "task.form.description": "Description",
    "task.form.latestUpdate": "Latest update",
    "task.created": "Task created.",
    "task.moved": "Task moved to {status}.",
    "task.timelineUpdated": "Timeline updated.",
    "task.noSchedule": "No schedule yet",
    "task.noScheduleBody": "Add tasks with dates to populate the master schedule.",
    "task.table.name": "Task Name",
    "task.table.assignee": "Assignee",
    "task.table.stage": "Stage",
    "task.table.pairStatus": "Pair Status",
    "task.table.priority": "Priority",
    "task.table.status": "Task Status",
    "task.table.endDate": "End Date",
    "task.table.oppTasks": "Opportunities & Tasks",
  },
};

const I18nContext = createContext({
  language: "vi",
  setLanguage: () => {},
  t: (key) => key,
});

export default function App() {
  const location = useLocation();
  const [language, setLanguage] = useState(() => {
    if (typeof window === "undefined") {
      return "vi";
    }
    return window.localStorage.getItem("ellie-web-language") || "vi";
  });
  const [bootstrap, setBootstrap] = useState(null);
  const [loadingBootstrap, setLoadingBootstrap] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState(null);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [taskRefreshTick, setTaskRefreshTick] = useState(0);
  const [taskEditor, setTaskEditor] = useState({
    task: null,
    stageNames: [],
    stageStatuses: [],
  });

  function pushToast(message, tone = "info") {
    if (!message) {
      return;
    }
    setToast({ id: Date.now(), message, tone });
  }

  async function loadBootstrap(options = {}) {
    const { silent = false } = options;
    if (!silent) {
      setLoadingBootstrap(true);
    }
    try {
      const payload = await api.getBootstrap();
      setBootstrap(payload);
      setError("");
    } catch (err) {
      setError(err.message);
      pushToast(err.message, "error");
    } finally {
      if (!silent) {
        setLoadingBootstrap(false);
      }
    }
  }

  useEffect(() => {
    loadBootstrap();
  }, []);

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem("ellie-web-language", language);
    }
  }, [language]);

  useEffect(() => {
    if (!toast) {
      return undefined;
    }
    const handle = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(handle);
  }, [toast]);

  const t = (key, params) => translate(language, key, params);
  const title =
    t(NAV_ITEMS.find((item) => location.pathname.startsWith(item.to))?.labelKey || "nav.dashboard");

  async function openTaskEditor(task) {
    try {
      const detail = await api.getOpportunity(task.opportunity_id);
      setTaskEditor({
        task,
        stageNames: uniqueValues([
          ...(bootstrap?.priority_stages || []),
          ...(detail?.stages || []).map((stage) => stage.stage_name),
          task.stage_name,
        ]),
        stageStatuses: uniqueValues([
          ...(bootstrap?.pipeline_statuses || []),
          ...(detail?.stages || []).map((stage) => stage.stage_status),
          task.stage_status,
        ]),
      });
    } catch (err) {
      pushToast(err.message, "error");
    }
  }

  function closeTaskEditor() {
    setTaskEditor({ task: null, stageNames: [], stageStatuses: [] });
  }

  async function saveTaskPatch(task, patch, successMessage = t("task.updated")) {
    const payload = buildTaskUpdatePayload(task, patch);
    await api.updateTask(task.id, payload);
    setTaskRefreshTick((value) => value + 1);
    pushToast(successMessage, "success");
  }

  async function handleTaskEditorSubmit(formData) {
    try {
      await saveTaskPatch(taskEditor.task, formData);
      closeTaskEditor();
    } catch (err) {
      pushToast(err.message, "error");
    }
  }

  return (
    <I18nContext.Provider value={{ language, setLanguage, t }}>
      <div className={`app-shell${sidebarCollapsed ? " sidebar-collapsed" : ""}`}>
        <aside className="sidebar">
        <button
          className="icon-button sidebar-toggle"
          type="button"
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          onClick={() => setSidebarCollapsed((value) => !value)}
        >
          {sidebarCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
        </button>
        <div className="brand-card">
          <div className="brand-mark">
            <img src="/brand/logo" alt="Ellie logo" />
          </div>
          <div>
            <div className="brand-name">Ellie</div>
            <div className="brand-caption">{t("shell.caption")}</div>
          </div>
        </div>

        <nav className="nav-list">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
              >
                <Icon size={18} />
                <span>{t(item.labelKey)}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <span className="footer-label">{t("shell.recentOpportunities")}</span>
          <div className="footer-card">
            {t("shell.localApi")}
            <br />
            {t("shell.readyDesktop")}
          </div>
        </div>
      </aside>

        <main className="content-shell">
        <header className="topbar">
          <div className="topbar-title">
            <h1>{title}</h1>
          </div>
          <div className="topbar-actions">
            <div className="language-switch" role="group" aria-label="Language switch">
              <button
                type="button"
                className={language === "vi" ? "active" : ""}
                onClick={() => setLanguage("vi")}
              >
                {t("lang.vi")}
              </button>
              <button
                type="button"
                className={language === "en" ? "active" : ""}
                onClick={() => setLanguage("en")}
              >
                {t("lang.en")}
              </button>
            </div>
            <div className="topbar-wordmark">Ellie</div>
          </div>
        </header>

        {toast ? <div className={`toast ${toast.tone || "info"}`}>{toast.message}</div> : null}

        {loadingBootstrap ? (
          <div className="page-loader">
            <LoaderCircle className="spin" size={28} />
            <span>{t("shell.connecting")}</span>
          </div>
        ) : error && !bootstrap ? (
          <InlineState tone="error" title={t("shell.workspaceUnavailable")} body={error} />
        ) : (
          <Routes>
            <Route
              path="/dashboard"
              element={
                <DashboardView
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onEditTask={openTaskEditor}
                  taskRefreshTick={taskRefreshTick}
                />
              }
            />
            <Route
              path="/opportunities"
              element={
                <OpportunitiesView
                  bootstrap={bootstrap}
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onEditTask={openTaskEditor}
                  onTaskPatch={saveTaskPatch}
                  taskRefreshTick={taskRefreshTick}
                />
              }
            />
            <Route
              path="/task-board"
              element={
                <TaskBoardView
                  bootstrap={bootstrap}
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onEditTask={openTaskEditor}
                  taskRefreshTick={taskRefreshTick}
                />
              }
            />
            <Route
              path="/settings"
              element={
                <SettingsView
                  bootstrap={bootstrap}
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onBootstrapChange={loadBootstrap}
                />
              }
            />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        )}
        </main>

        <Modal open={Boolean(taskEditor.task)} title={t("task.details")} onClose={closeTaskEditor}>
          <TaskForm
            bootstrap={bootstrap}
            stageNames={taskEditor.stageNames}
            stageStatuses={taskEditor.stageStatuses}
            initialData={taskEditor.task}
            onCancel={closeTaskEditor}
            onSubmit={handleTaskEditorSubmit}
          />
        </Modal>
      </div>
    </I18nContext.Provider>
  );
}

function DashboardView({ onNotice, onError, onEditTask, taskRefreshTick }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const overdueRef = useRef(null);
  const dueSoonRef = useRef(null);

  useEffect(() => {
    let isActive = true;
    setLoading(true);
    api
      .getDashboard()
      .then((payload) => {
        if (isActive) {
          setData(payload);
          setError("");
        }
      })
      .catch((err) => {
        if (isActive) {
          setError(err.message);
          onError(err.message);
        }
      })
      .finally(() => {
        if (isActive) {
          setLoading(false);
        }
      });
    return () => {
      isActive = false;
    };
  }, [taskRefreshTick]);

  if (loading) {
    return <PageSkeleton label={t("dashboard.loading")} />;
  }
  if (error) {
    return <InlineState tone="error" title={t("dashboard.unavailable")} body={error} />;
  }
  if (!data) {
    return <InlineState title={t("dashboard.empty")} body={t("dashboard.emptyBody")} />;
  }

  const metrics = data.metrics;
  const recentTasks = metrics.recent_tasks || [];
  const overdueTasks = metrics.overdue_tasks || [];
  const dueSoonTasks = metrics.due_soon_tasks || [];

  function scrollToSection(ref) {
    ref.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <section className="page-layout">
      <section className="metric-row">
        <MetricCard icon={BriefcaseBusiness} label={t("dashboard.opportunities")} value={metrics.opportunity_count} />
        <MetricCard icon={Target} label={t("dashboard.tasks")} value={metrics.task_count} />
        <MetricCard
          icon={Clock3}
          label={t("dashboard.overdue")}
          value={metrics.overdue_count}
          accent="danger"
          onClick={() => scrollToSection(overdueRef)}
        />
        <MetricCard
          icon={CalendarDays}
          label={t("dashboard.dueSoon")}
          value={metrics.due_soon_count}
          accent="warning"
          onClick={() => scrollToSection(dueSoonRef)}
        />
      </section>

      <div className="split-grid">
        <div ref={overdueRef}>
          <Panel title={t("dashboard.overdueTitle")} subtitle={t("dashboard.overdueSub")} actionLabel={t("dashboard.focusList")}>
            <TaskList
              tasks={overdueTasks}
              emptyMessage={t("common.nothingHere")}
              onTaskSelect={onEditTask}
            />
          </Panel>
        </div>

        <Panel title={t("dashboard.recentTitle")} subtitle={t("dashboard.recentSub")} actionLabel={t("dashboard.viewAll")}>
          <TaskList
            tasks={recentTasks}
            emptyMessage={t("common.nothingHere")}
            onTaskSelect={onEditTask}
          />
        </Panel>
      </div>

      <div ref={dueSoonRef}>
        <Panel title={t("dashboard.dueSoonTitle")} subtitle={t("dashboard.dueSoonSub")}>
          <TaskTable rows={dueSoonTasks} compact onTaskSelect={onEditTask} />
        </Panel>
      </div>
    </section>
  );
}

function OpportunitiesView({ bootstrap, onNotice, onError, onEditTask, onTaskPatch, taskRefreshTick }) {
  const { t } = useI18n();
  const [opportunities, setOpportunities] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState("table");
  const [opportunitySearch, setOpportunitySearch] = useState("");
  const [stageFilter, setStageFilter] = useState("All Stages");
  const [statusFilter, setStatusFilter] = useState("All Statuses");
  const [page, setPage] = useState(1);
  const [showOpportunityModal, setShowOpportunityModal] = useState(false);
  const [editingOpportunity, setEditingOpportunity] = useState(null);
  const [showTaskModal, setShowTaskModal] = useState(false);
  const deferredOpportunitySearch = useDeferredValue(opportunitySearch);

  useEffect(() => {
    loadOpportunities();
  }, [taskRefreshTick]);

  useEffect(() => {
    setPage(1);
  }, [stageFilter, statusFilter, mode, selectedId]);

  async function loadOpportunities(preferredId) {
    setLoadingList(true);
    try {
      const items = await api.getOpportunities();
      setOpportunities(items);
      setError("");
      const nextId = preferredId || selectedId || items[0]?.id || null;
      if (nextId) {
        startTransition(() => setSelectedId(nextId));
        await loadDetail(nextId);
      } else {
        setDetail(null);
      }
    } catch (err) {
      setError(err.message);
      onError(err.message);
    } finally {
      setLoadingList(false);
    }
  }

  async function loadDetail(opportunityId) {
    if (!opportunityId) {
      return;
    }
    setLoadingDetail(true);
    try {
      const payload = await api.getOpportunity(opportunityId);
      setDetail(payload);
      setError("");
    } catch (err) {
      setError(err.message);
      onError(err.message);
    } finally {
      setLoadingDetail(false);
    }
  }

  async function handleSelectOpportunity(opportunityId) {
    startTransition(() => setSelectedId(opportunityId));
    await loadDetail(opportunityId);
  }

  async function handleCreateOpportunity(formData) {
    try {
      if (editingOpportunity?.id) {
        const payload = await api.updateOpportunity(editingOpportunity.id, formData);
        setEditingOpportunity(null);
        setShowOpportunityModal(false);
        await loadOpportunities(payload.opportunity.id);
        onNotice(t("opportunities.updated"));
      } else {
        const payload = await api.createOpportunity(formData);
        setShowOpportunityModal(false);
        await loadOpportunities(payload.opportunity.id);
        onNotice(t("opportunities.created"));
      }
    } catch (err) {
      onError(err.message);
    }
  }

  async function handleDeleteOpportunity(opportunityId) {
    if (!window.confirm(t("opportunities.deleteConfirm"))) {
      return;
    }
    try {
      await api.deleteOpportunity(opportunityId);
      const nextSelected = selectedId === opportunityId ? null : selectedId;
      if (selectedId === opportunityId) {
        setSelectedId(null);
        setDetail(null);
      }
      await loadOpportunities(nextSelected || undefined);
      onNotice(t("opportunities.deleted"));
    } catch (err) {
      onError(err.message);
    }
  }

  async function handleSubmitTask(formData) {
    if (!selectedId) {
      return;
    }
    try {
      await api.createTask({ opportunity_id: selectedId, ...formData });
      onNotice(t("task.created"));
      setShowTaskModal(false);
      await loadDetail(selectedId);
    } catch (err) {
      onError(err.message);
    }
  }

  async function handleStatusChange(taskId, manualStatus) {
    try {
      await api.updateTaskStatus(taskId, manualStatus);
      await loadDetail(selectedId);
      onNotice(t("task.moved", { status: manualStatus }));
    } catch (err) {
      onError(err.message);
    }
  }

  function applyTaskPatchLocally(taskId, patch) {
    setDetail((current) => {
      if (!current) {
        return current;
      }
      const nextTasks = current.tasks.map((task) => {
        if (task.id !== taskId) {
          return task;
        }
        const nextTask = {
          ...task,
          ...patch,
          deadline: patch.deadline ?? patch.end_date ?? task.deadline,
          end_date: patch.end_date ?? task.end_date ?? task.deadline,
        };
        nextTask.health_status = computeTaskHealth(nextTask.manual_status, nextTask.end_date || nextTask.deadline);
        nextTask.stage_label = `${nextTask.stage_name || "-"} | ${nextTask.stage_status || "-"}`;
        return nextTask;
      });
      return { ...current, tasks: nextTasks };
    });
  }

  async function handleTimelineRangeCommit(task, patch) {
    const payload = buildTaskUpdatePayload(task, patch);
    await api.updateTask(task.id, payload);
    applyTaskPatchLocally(task.id, payload);
    onNotice(t("task.timelineUpdated"));
  }

  const filteredTasks = detail
    ? detail.tasks.filter((task) => {
        const matchesStage = stageFilter === "All Stages" || task.stage_name === stageFilter;
        const matchesStatus =
          statusFilter === "All Statuses" || task.manual_status === statusFilter;
        return matchesStage && matchesStatus;
      })
    : [];

  const pageSize = 12;
  const pageCount = Math.max(1, Math.ceil(filteredTasks.length / pageSize));
  const pagedTasks = filteredTasks.slice((page - 1) * pageSize, page * pageSize);
  const timeline = buildTimeline(detail);

  const activeOpportunity = detail?.opportunity;
  const filteredOpportunities = opportunities.filter((item) => {
    const text = deferredOpportunitySearch.trim().toLowerCase();
    if (!text) {
      return true;
    }
    return [item.title, item.department_name, item.external_pic_name, item.pipeline_status]
      .filter(Boolean)
      .some((value) => value.toLowerCase().includes(text));
  });
  const stageOptions = ["All Stages", ...(detail?.stages || []).map((stage) => stage.stage_name)];
  const taskStatuses = ["All Statuses", ...(bootstrap?.task_statuses || [])];
  const formStageNames = Array.from(
    new Set([...(bootstrap?.priority_stages || []), ...(detail?.stages || []).map((stage) => stage.stage_name)]),
  );
  const formStageStatuses = Array.from(
    new Set([...(bootstrap?.pipeline_statuses || []), ...(detail?.stages || []).map((stage) => stage.stage_status)]),
  );

  return (
    <section className="page-layout opportunities-page">
      {error && !opportunities.length ? (
        <InlineState tone="error" title={t("opportunities.unavailable")} body={error} />
      ) : null}
      <div className="opportunities-layout">
        <aside className="opportunity-rail reveal">
          <div className="rail-header">
            <h2>{t("opportunities.title")}</h2>
            <div className="rail-header-actions">
              <span className="count-pill">{opportunities.length}</span>
              <button
                className="icon-button primary-icon-button"
                type="button"
                aria-label="New opportunity"
                onClick={() => {
                  setEditingOpportunity(null);
                  setShowOpportunityModal(true);
                }}
              >
                <Plus size={16} />
              </button>
            </div>
          </div>
          <label className="searchbox rail-search">
            <Search size={15} />
            <input
              value={opportunitySearch}
              onChange={(event) => setOpportunitySearch(event.target.value)}
              placeholder={t("opportunities.search")}
            />
          </label>
          <div className="rail-list">
            {loadingList ? (
              <PageSkeleton label={t("opportunities.loadingList")} compact />
            ) : (
              filteredOpportunities.map((item) => (
                <div
                  key={item.id}
                  className={`rail-item${selectedId === item.id ? " active" : ""}`}
                  onClick={() => handleSelectOpportunity(item.id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      handleSelectOpportunity(item.id);
                    }
                  }}
                  role="button"
                  tabIndex={0}
                >
                  <div className="rail-dot" />
                  <div className="rail-copy">
                    <div className="rail-title">{item.title}</div>
                    <div className="rail-meta">
                      {item.department_name || "General"} | {item.pipeline_status}
                    </div>
                  </div>
                  <div className="rail-actions">
                    <span className="rail-count">{item.task_count}</span>
                    <button
                      className="icon-button tiny-icon-button"
                      type="button"
                      aria-label="Edit opportunity"
                      onClick={(event) => {
                        event.stopPropagation();
                        setEditingOpportunity(detail?.opportunity?.id === item.id ? detail.opportunity : item);
                        setShowOpportunityModal(true);
                      }}
                    >
                      <PencilLine size={14} />
                    </button>
                    <button
                      className="icon-button tiny-icon-button danger-tiny-button"
                      type="button"
                      aria-label="Delete opportunity"
                      onClick={(event) => {
                        event.stopPropagation();
                        handleDeleteOpportunity(item.id);
                      }}
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </aside>
        <div className="opportunity-main">
          <section className="panel reveal tasks-panel">
            <div className="panel-header">
              <div>
                <div className="panel-title">Project Tasks</div>
                <div className="panel-subtitle">{activeOpportunity?.title || t("opportunities.selectHint")}</div>
              </div>
              <div className="segmented">
                <button
                  type="button"
                  className={mode === "table" ? "active" : ""}
                  onClick={() => setMode("table")}
                >
                  {t("opportunities.table")}
                </button>
                <button
                  type="button"
                  className={mode === "schedule" ? "active" : ""}
                  onClick={() => setMode("schedule")}
                >
                  {t("opportunities.schedule")}
                </button>
              </div>
            </div>

            <div className="toolbar">
              <label className="select-field compact-filter">
                <span>{t("opportunities.stage")}</span>
                <select value={stageFilter} onChange={(event) => setStageFilter(event.target.value)}>
                  {stageOptions.map((item) => (
                    <option key={item} value={item}>
                      {item === "All Stages" ? t("opportunities.allStages") : item}
                    </option>
                  ))}
                </select>
              </label>
              <label className="select-field compact-filter">
                <span>{t("opportunities.status")}</span>
                <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
                  {taskStatuses.map((item) => (
                    <option key={item} value={item}>
                      {item === "All Statuses" ? t("opportunities.allStatuses") : item}
                    </option>
                  ))}
                </select>
              </label>
              <button
                className="primary-button"
                type="button"
                onClick={() => {
                  setShowTaskModal(true);
                }}
                disabled={!detail}
              >
                <Plus size={16} />
                {t("opportunities.newTask")}
              </button>
            </div>

            {loadingDetail ? (
              <PageSkeleton label={t("opportunities.loadingDetail")} compact />
            ) : mode === "table" ? (
              <div className="project-tasks-body">
                <TaskTable
                  rows={pagedTasks}
                  onStatusChange={handleStatusChange}
                  statuses={bootstrap?.task_statuses}
                  onTaskSelect={onEditTask}
                  onEditTask={onEditTask}
                />
                <div className="table-footer">
                  <span>
                    {t("opportunities.showing", {
                      from: pagedTasks.length ? (page - 1) * pageSize + 1 : 0,
                      to: Math.min(page * pageSize, filteredTasks.length),
                      total: filteredTasks.length,
                    })}
                  </span>
                  <div className="pager">
                    <button type="button" disabled={page <= 1} onClick={() => setPage((value) => value - 1)}>
                      {t("opportunities.previous")}
                    </button>
                    <button
                      type="button"
                      disabled={page >= pageCount}
                      onClick={() => setPage((value) => value + 1)}
                    >
                      {t("opportunities.next")}
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div className="project-tasks-body">
                <TimelineView
                  timeline={timeline}
                  onBarClick={onEditTask}
                  onRangeCommit={handleTimelineRangeCommit}
                />
              </div>
            )}
          </section>
        </div>
      </div>

      <Modal
        open={showOpportunityModal}
        title={editingOpportunity ? t("opportunities.edit") : t("opportunities.create")}
        onClose={() => {
          setShowOpportunityModal(false);
          setEditingOpportunity(null);
        }}
      >
        <OpportunityForm
          bootstrap={bootstrap}
          initialData={editingOpportunity}
          onCancel={() => {
            setShowOpportunityModal(false);
            setEditingOpportunity(null);
          }}
          onSubmit={handleCreateOpportunity}
        />
      </Modal>

      <Modal open={showTaskModal} title={t("task.form.create")} onClose={() => setShowTaskModal(false)}>
        <TaskForm
          bootstrap={bootstrap}
          stageNames={formStageNames}
          stageStatuses={formStageStatuses}
          onCancel={() => setShowTaskModal(false)}
          onSubmit={handleSubmitTask}
        />
      </Modal>
    </section>
  );
}

function TaskBoardView({ bootstrap, onNotice, onError, onEditTask, taskRefreshTick }) {
  const { t } = useI18n();
  const statuses = bootstrap?.task_statuses || [];
  const [picFilter, setPicFilter] = useState("All PICs");
  const [search, setSearch] = useState("");
  const [columns, setColumns] = useState({});
  const [counts, setCounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [visibleCounts, setVisibleCounts] = useState({});
  const deferredSearch = useDeferredValue(search);

  useEffect(() => {
    if (!statuses.length) {
      return;
    }
    loadBoard(5);
  }, [statuses.join("|"), picFilter, deferredSearch, taskRefreshTick]);

  async function loadBoard(limit) {
    setLoading(true);
    try {
      const payload = await api.getTaskBoard({
        pic: picFilter === "All PICs" ? "" : picFilter,
        search: deferredSearch,
        limit: String(limit),
      });
      setColumns(payload.items_by_status);
      setCounts(payload.counts_by_status);
      const nextVisible = {};
      Object.keys(payload.items_by_status).forEach((status) => {
        nextVisible[status] = payload.items_by_status[status].length;
      });
      setVisibleCounts(nextVisible);
      setError("");
    } catch (err) {
      setError(err.message);
      onError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleLoadMore(status) {
    const nextLimit = (visibleCounts[status] || 0) + 5;
    try {
      const payload = await api.getTaskBoard({
        status,
        pic: picFilter === "All PICs" ? "" : picFilter,
        search: deferredSearch,
        limit: String(nextLimit),
      });
      setColumns((current) => ({
        ...current,
        [status]: payload.items_by_status[status] || [],
      }));
      setCounts((current) => ({
        ...current,
        [status]: payload.counts_by_status[status] || current[status] || 0,
      }));
      setVisibleCounts((current) => ({
        ...current,
        [status]: payload.items_by_status[status]?.length || nextLimit,
      }));
    } catch (err) {
      onError(err.message);
    }
  }

  async function handleStatusChange(taskId, manualStatus) {
    try {
      await api.updateTaskStatus(taskId, manualStatus);
      onNotice(t("task.moved", { status: manualStatus }));
      await loadBoard(5);
    } catch (err) {
      onError(err.message);
    }
  }

  return (
    <section className="page-layout task-board-page">
      {error && !Object.keys(columns).length ? (
        <InlineState tone="error" title={t("taskboard.unavailable")} body={error} />
      ) : null}
      <div className="board-sticky">
        <div className="board-header reveal">
          <div>
            <div className="section-eyebrow">{t("taskboard.title")}</div>
            <h2>{t("taskboard.kanban")}</h2>
          </div>
          <button
            className="primary-button"
            type="button"
            onClick={() => onNotice(t("taskboard.newTaskHint"))}
          >
            <Plus size={16} />
            {t("opportunities.newTask")}
          </button>
        </div>
        <div className="toolbar reveal board-toolbar">
          <label className="searchbox wide">
            <Search size={16} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("taskboard.search")}
            />
          </label>
          <label className="select-field">
            <span>{t("taskboard.pic")}</span>
            <select value={picFilter} onChange={(event) => setPicFilter(event.target.value)}>
              <option value="All PICs">{t("taskboard.allPics")}</option>
              {(bootstrap?.task_pics || []).map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {loading ? (
        <PageSkeleton label={t("taskboard.loading")} />
      ) : (
        <div className="board-grid">
          {statuses.map((status) => {
            const items = columns[status] || [];
            const total = counts[status] || 0;
            return (
              <section key={status} className="board-column reveal">
                <header className="board-column-header">
                  <div className="board-column-title">
                    <span className={`status-dot ${statusClass(status)}`} />
                    <h3>{status}</h3>
                    <span className="count-pill subtle">{total}</span>
                  </div>
                </header>
                <div className="board-card-stack">
                  {items.map((task) => (
                    <article
                      key={task.id}
                      className="task-card clickable"
                      onClick={() => onEditTask(task)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          onEditTask(task);
                        }
                      }}
                      role="button"
                      tabIndex={0}
                    >
                      <div className="task-card-top">
                        <div className="task-card-chip">{task.stage_name || "General"}</div>
                        <button
                          className="icon-button tiny-icon-button"
                          type="button"
                          aria-label="Edit task"
                          onClick={(event) => {
                            event.stopPropagation();
                            onEditTask(task);
                          }}
                        >
                          <PencilLine size={14} />
                        </button>
                      </div>
                      <h4>{task.title}</h4>
                      <p>{task.opportunity_title}</p>
                      <div className="task-card-meta">
                        <Avatar name={task.pic_name || task.owner_name || "?"} small />
                        <span>{task.priority}</span>
                        <span>{formatFriendlyDate(task.end_date || task.deadline)}</span>
                      </div>
                      <select
                        className={`status-select ${statusClass(task.manual_status)}`}
                        value={task.manual_status}
                        onClick={(event) => event.stopPropagation()}
                        onChange={(event) => handleStatusChange(task.id, event.target.value)}
                      >
                        {(bootstrap?.task_statuses || []).map((item) => (
                          <option key={item} value={item}>
                            {item}
                          </option>
                        ))}
                      </select>
                    </article>
                  ))}
                  {!items.length ? (
                    <InlineState title={t("taskboard.noTasks")} body={t("taskboard.noTasksBody")} compact />
                  ) : null}
                </div>
                {items.length < total ? (
                  <button className="load-more" type="button" onClick={() => handleLoadMore(status)}>
                    {t("taskboard.loadMore")}
                  </button>
                ) : null}
              </section>
            );
          })}
        </div>
      )}
    </section>
  );
}

function SettingsView({ bootstrap, onNotice, onError, onBootstrapChange }) {
  const { t } = useI18n();
  const [masterData, setMasterData] = useState(null);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let isActive = true;
    setLoading(true);
    Promise.all([api.getMasterData(), api.getUsers()])
      .then(([masterPayload, usersPayload]) => {
        if (isActive) {
          setMasterData(masterPayload);
          setUsers(usersPayload);
          setError("");
        }
      })
      .catch((err) => {
        if (isActive) {
          setError(err.message);
          onError(err.message);
        }
      })
      .finally(() => {
        if (isActive) {
          setLoading(false);
        }
      });
    return () => {
      isActive = false;
    };
  }, []);

  async function syncMasterData(nextData, message) {
    setMasterData((current) => (typeof nextData === "function" ? nextData(current) : nextData));
    await onBootstrapChange({ silent: true });
    onNotice(message);
  }

  async function syncUsers(nextData, message) {
    setUsers((current) => (typeof nextData === "function" ? nextData(current) : nextData));
    await onBootstrapChange({ silent: true });
    onNotice(message);
  }

  return (
    <section className="page-layout">
      {error && !masterData ? (
        <InlineState tone="error" title={t("settings.unavailable")} body={error} />
      ) : null}
      <div className="settings-hero reveal">
        <div>
          <div className="section-eyebrow">{t("settings.heroEyebrow")}</div>
          <h2>{t("settings.heroTitle")}</h2>
          <p>{t("settings.heroBody")}</p>
        </div>
      </div>

      <div className="settings-grid">
        {loading ? (
          <PageSkeleton label={t("settings.loading")} />
        ) : (
          MASTER_CATEGORY_META.map((category) => (
            <MasterDataPanel
              key={category.key}
              title={t(category.titleKey)}
              subtitle={t(category.subtitleKey)}
              category={category.key}
              items={masterData?.[category.key] || []}
              onChange={syncMasterData}
              onError={onError}
            />
          ))
        )}
        <UserMasterPanel items={users} onChange={syncUsers} onError={onError} />
      </div>
    </section>
  );
}

function MasterDataPanel({ title, subtitle, category, items, onChange, onError }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editingValue, setEditingValue] = useState("");
  const [working, setWorking] = useState(false);
  async function handleCreate(event) {
    event.preventDefault();
    if (!draft.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.createMasterValue(category, { value: draft });
      setDraft("");
      await onChange((current) => ({ ...current, [category]: payload.items }), `${title} ${t("common.updated").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleSave(itemId) {
    if (!editingValue.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.updateMasterValue(category, itemId, { value: editingValue });
      setEditingId(null);
      setEditingValue("");
      await onChange((current) => ({ ...current, [category]: payload.items }), `${title} ${t("common.saved").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleDeactivate(itemId) {
    setWorking(true);
    try {
      const payload = await api.deactivateMasterValue(category, itemId);
      await onChange((current) => ({ ...current, [category]: payload.items }), `${title} ${t("common.deleted").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  return (
    <Panel title={title} subtitle={subtitle}>
      <form className="master-create-row" onSubmit={handleCreate}>
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={t("master.addValue")}
        />
        <button className="primary-button" type="submit" disabled={working}>
          <Plus size={15} />
          {t("common.add")}
        </button>
      </form>
      <div className="master-table">
        {items.map((item) => {
          const editing = editingId === item.id;
          return (
            <div key={item.id} className={`master-row${!item.is_active ? " inactive" : ""}`}>
              <div className="master-value-cell">
                {editing ? (
                  <input value={editingValue} onChange={(event) => setEditingValue(event.target.value)} />
                ) : (
                  <>
                    <strong>{item.value}</strong>
                    <span>{item.is_active ? t("common.active") : t("common.inactive")}</span>
                  </>
                )}
              </div>
              <div className="master-actions">
                {editing ? (
                  <button className="soft-button" type="button" onClick={() => handleSave(item.id)} disabled={working}>
                    <Save size={15} />
                    {t("common.save")}
                  </button>
                ) : (
                  <button
                    className="ghost-button"
                    type="button"
                    onClick={() => {
                      setEditingId(item.id);
                      setEditingValue(item.value);
                    }}
                    disabled={working}
                  >
                    <PencilLine size={15} />
                    {t("common.rename")}
                  </button>
                )}
                {editing ? (
                  <button
                    className="ghost-button"
                    type="button"
                    onClick={() => {
                      setEditingId(null);
                      setEditingValue("");
                    }}
                  >
                    <RefreshCcw size={15} />
                    {t("common.cancel")}
                  </button>
                ) : (
                  <button
                    className="ghost-button danger-button"
                    type="button"
                    onClick={() => handleDeactivate(item.id)}
                    disabled={working || !item.is_active}
                  >
                    <Power size={15} />
                    {t("common.delete")}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

function UserMasterPanel({ items, onChange, onError }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editingValue, setEditingValue] = useState("");
  const [working, setWorking] = useState(false);
  async function handleCreate(event) {
    event.preventDefault();
    if (!draft.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.createUser({ value: draft });
      setDraft("");
      await onChange(payload.items, `${t("master.users")} ${t("common.updated").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleSave(userId) {
    if (!editingValue.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.updateUser(userId, { value: editingValue });
      setEditingId(null);
      setEditingValue("");
      await onChange(payload.items, `${t("master.users")} ${t("common.saved").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleDeactivate(userId) {
    setWorking(true);
    try {
      const payload = await api.deactivateUser(userId);
      await onChange(payload.items, `${t("master.users")} ${t("common.deleted").toLowerCase()}.`);
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  return (
    <Panel title={t("master.users")} subtitle={t("master.usersSub")}>
      <form className="master-create-row" onSubmit={handleCreate}>
        <input
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={t("master.addUser")}
        />
        <button className="primary-button" type="submit" disabled={working}>
          <Plus size={15} />
          {t("common.add")}
        </button>
      </form>
      <div className="master-table">
        {items.map((user) => {
          const editing = editingId === user.id;
          return (
            <div key={user.id} className={`master-row${!user.is_active ? " inactive" : ""}`}>
              <div className="master-value-cell user-master-cell">
                <div className="user-master-avatar">
                  <Avatar name={user.display_name} />
                </div>
                <div className="user-master-copy">
                  {editing ? (
                    <input value={editingValue} onChange={(event) => setEditingValue(event.target.value)} />
                  ) : (
                    <>
                      <strong>{user.display_name}</strong>
                      <span>{user.email || (user.is_active ? t("common.active") : t("common.inactive"))}</span>
                    </>
                  )}
                </div>
              </div>
              <div className="master-actions">
                {editing ? (
                  <button className="soft-button" type="button" onClick={() => handleSave(user.id)} disabled={working}>
                    <Save size={15} />
                    {t("common.save")}
                  </button>
                ) : (
                  <button
                    className="ghost-button"
                    type="button"
                    onClick={() => {
                      setEditingId(user.id);
                      setEditingValue(user.display_name);
                    }}
                    disabled={working}
                  >
                    <PencilLine size={15} />
                    {t("common.rename")}
                  </button>
                )}
                {editing ? (
                  <button
                    className="ghost-button"
                    type="button"
                    onClick={() => {
                      setEditingId(null);
                      setEditingValue("");
                    }}
                  >
                    <RefreshCcw size={15} />
                    {t("common.cancel")}
                  </button>
                ) : (
                  <button
                    className="ghost-button danger-button"
                    type="button"
                    onClick={() => handleDeactivate(user.id)}
                    disabled={working || !user.is_active}
                  >
                    <Power size={15} />
                    {t("common.delete")}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

function Panel({ title, subtitle, actionLabel, children }) {
  return (
    <section className="panel reveal">
      <div className="panel-header">
        <div>
          <div className="panel-title">{title}</div>
          {subtitle ? <div className="panel-subtitle">{subtitle}</div> : null}
        </div>
        {actionLabel ? <button className="ghost-button" type="button">{actionLabel}</button> : null}
      </div>
      {children}
    </section>
  );
}

function MetricCard({ icon: Icon, label, value, accent, onClick }) {
  return (
    <article
      className={`metric-card${accent ? ` ${accent}` : ""}${onClick ? " interactive" : ""} reveal`}
      role={onClick ? "button" : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={
        onClick
          ? (event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                onClick();
              }
            }
          : undefined
      }
    >
      <div className="metric-icon">
        <Icon size={18} />
      </div>
      <div className="metric-content">
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </article>
  );
}

function MetricSlot({ label, value }) {
  return (
    <div className="metric-slot">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function TaskList({ tasks, emptyMessage, onTaskSelect }) {
  if (!tasks?.length) {
    return <InlineState title="Nothing here" body={emptyMessage} compact />;
  }
  return (
    <div className="task-list">
      {tasks.map((task) => (
        <div
          key={task.id}
          className={`task-list-item${onTaskSelect ? " clickable" : ""}`}
          onClick={onTaskSelect ? () => onTaskSelect(task) : undefined}
          onKeyDown={
            onTaskSelect
              ? (event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onTaskSelect(task);
                  }
                }
              : undefined
          }
          role={onTaskSelect ? "button" : undefined}
          tabIndex={onTaskSelect ? 0 : undefined}
        >
          <div>
            <strong>{task.title}</strong>
            <p>{task.opportunity_title || task.stage_label}</p>
          </div>
          <div className="task-list-actions">
            <div className={`health-pill ${healthClass(task.health_status)}`}>{task.health_status}</div>
            {onTaskSelect ? (
              <button
                className="icon-button tiny-icon-button"
                type="button"
                aria-label="Edit task"
                onClick={(event) => {
                  event.stopPropagation();
                  onTaskSelect(task);
                }}
              >
                <PencilLine size={14} />
              </button>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  );
}

function TaskTable({ rows, statuses = [], onStatusChange, compact = false, onTaskSelect, onEditTask }) {
  const { t } = useI18n();
  if (!rows?.length) {
    return <InlineState title={t("common.noTasksFound")} body={t("common.noTasksFoundBody")} compact />;
  }
  return (
    <div className={`task-table${compact ? " compact" : ""}${onEditTask || onTaskSelect ? " with-actions" : ""}`}>
      <div className="task-table-head">
        <span>{t("task.table.name")}</span>
        <span>{t("task.table.assignee")}</span>
        <span>{t("task.table.stage")}</span>
        <span>{t("task.table.pairStatus")}</span>
        <span>{t("task.table.priority")}</span>
        <span>{t("task.table.status")}</span>
        <span>{t("task.table.endDate")}</span>
        {onEditTask || onTaskSelect ? <span /> : null}
      </div>
      {rows.map((task) => (
        <div
          key={task.id}
          className={`task-table-row${onTaskSelect ? " clickable" : ""}`}
          onClick={onTaskSelect ? () => onTaskSelect(task) : undefined}
          onKeyDown={
            onTaskSelect
              ? (event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onTaskSelect(task);
                  }
                }
              : undefined
          }
          role={onTaskSelect ? "button" : undefined}
          tabIndex={onTaskSelect ? 0 : undefined}
        >
          <div className="task-primary-cell">
            <strong>{task.title}</strong>
          </div>
          <div className="assignee-cell">
            <Avatar name={task.pic_name || task.owner_name || "?"} small />
            <span>{task.pic_name || task.owner_name || "Unassigned"}</span>
          </div>
          <div>{task.stage_name || "-"}</div>
          <div>{task.stage_status || "-"}</div>
          <div>
            <span className={`priority-pill ${priorityClass(task.priority)}`}>{task.priority}</span>
          </div>
          <div>
            {onStatusChange ? (
              <select
                className={`status-select ${statusClass(task.manual_status)}`}
                value={task.manual_status}
                onClick={(event) => event.stopPropagation()}
                onChange={(event) => onStatusChange(task.id, event.target.value)}
              >
                {statuses.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            ) : (
              <span className={`status-badge ${statusClass(task.manual_status)}`}>{task.manual_status}</span>
            )}
          </div>
          <div>{formatFriendlyDate(task.end_date || task.deadline)}</div>
          {onEditTask || onTaskSelect ? (
            <div className="task-row-actions">
              <button
                className="icon-button tiny-icon-button"
                type="button"
                aria-label="Edit task"
                onClick={(event) => {
                  event.stopPropagation();
                  (onEditTask || onTaskSelect)?.(task);
                }}
              >
                <PencilLine size={14} />
              </button>
            </div>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function TimelineView({ timeline, onBarClick, onRangeCommit }) {
  const { t } = useI18n();
  if (!timeline.rows.length) {
    return <InlineState title={t("task.noSchedule")} body={t("task.noScheduleBody")} compact />;
  }
  return (
    <div className="timeline-wrap">
      {timeline.todayPct !== null ? (
        <div
          className="timeline-today-marker"
          style={{ "--today-pct": timeline.todayPct }}
          aria-label="Current day marker"
        />
      ) : null}
      <div className="timeline-header-grid">
        <div>{t("task.table.oppTasks")}</div>
        <div className="timeline-months">
          {timeline.months.map((month) => (
            <div
              key={month.key}
              className="timeline-month"
              style={{ width: `${month.widthPct}%` }}
            >
              <strong>{month.label}</strong>
              <span>{month.range}</span>
            </div>
          ))}
        </div>
      </div>
      {timeline.rows.map((row) => (
        <div key={row.id} className="timeline-row">
          <div className="timeline-label">
            <span className="timeline-line" />
            <div>
              <strong>{row.label}</strong>
              <p>{row.subtitle}</p>
            </div>
          </div>
          <div className="timeline-track">
            {timeline.boundaries.map((boundary) => (
              <span
                key={boundary.key}
                className="timeline-boundary"
                style={{ left: `${boundary.pct}%` }}
                aria-hidden="true"
              />
            ))}
            <TimelineBar
              row={row}
              baseDate={timeline.baseDate}
              finishDate={timeline.finishDate}
              onBarClick={onBarClick}
              onRangeCommit={onRangeCommit}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

function TimelineBar({ row, baseDate, finishDate, onBarClick, onRangeCommit }) {
  const trackRef = useRef(null);
  const dragStateRef = useRef(null);
  const draftRef = useRef({ startPct: row.startPct, widthPct: row.widthPct });
  const suppressClickRef = useRef(false);
  const [draft, setDraft] = useState({ startPct: row.startPct, widthPct: row.widthPct });

  useEffect(() => {
    const nextDraft = { startPct: row.startPct, widthPct: row.widthPct };
    draftRef.current = nextDraft;
    setDraft(nextDraft);
  }, [row.startPct, row.widthPct]);

  useEffect(() => {
    return () => {
      if (dragStateRef.current?.cleanup) {
        dragStateRef.current.cleanup();
      }
    };
  }, []);

  function beginResize(edge, event) {
    event.preventDefault();
    event.stopPropagation();
    const trackWidth = trackRef.current?.parentElement?.getBoundingClientRect().width || 1;
    const origin = { startPct: draft.startPct, widthPct: draft.widthPct };
    const minWidth = 7;
    let hasMoved = false;

    const handleMove = (moveEvent) => {
      const deltaPct = ((moveEvent.clientX - event.clientX) / trackWidth) * 100;
      if (Math.abs(moveEvent.clientX - event.clientX) > 2) {
        hasMoved = true;
      }
      if (edge === "left") {
        const nextStart = clamp(origin.startPct + deltaPct, 0, origin.startPct + origin.widthPct - minWidth);
        const nextWidth = origin.widthPct + (origin.startPct - nextStart);
        const nextDraft = { startPct: nextStart, widthPct: nextWidth };
        draftRef.current = nextDraft;
        setDraft(nextDraft);
      } else {
        const nextWidth = clamp(origin.widthPct + deltaPct, minWidth, 100 - origin.startPct);
        const nextDraft = { startPct: origin.startPct, widthPct: nextWidth };
        draftRef.current = nextDraft;
        setDraft(nextDraft);
      }
    };

    const handleUp = async () => {
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", handleUp);
      dragStateRef.current = null;
      if (hasMoved) {
        suppressClickRef.current = true;
        window.setTimeout(() => {
          suppressClickRef.current = false;
        }, 180);
      }
      const finalDraft = draftRef.current;
      const startDate = percentToTimelineStartDate(baseDate, finishDate, finalDraft.startPct);
      const endDate = percentToTimelineEndDate(baseDate, finishDate, finalDraft.startPct + finalDraft.widthPct);
      if (startDate !== formatDateInput(row.startDate) || endDate !== formatDateInput(row.endDate)) {
        try {
          await onRangeCommit?.(row.task, { start_date: startDate, end_date: endDate, deadline: endDate });
        } catch {
          draftRef.current = { startPct: row.startPct, widthPct: row.widthPct };
          setDraft({ startPct: row.startPct, widthPct: row.widthPct });
        }
      }
    };

    window.addEventListener("mousemove", handleMove);
    window.addEventListener("mouseup", handleUp);
    dragStateRef.current = {
      cleanup() {
        window.removeEventListener("mousemove", handleMove);
        window.removeEventListener("mouseup", handleUp);
      },
    };
  }

  return (
    <button
      ref={trackRef}
      type="button"
      className={`timeline-pill ${statusClass(row.status)}`}
      style={{ left: `${draft.startPct}%`, width: `${draft.widthPct}%` }}
      onClick={() => {
        if (suppressClickRef.current) {
          return;
        }
        onBarClick?.(row.task);
      }}
    >
      <span className="timeline-handle left" onMouseDown={(event) => beginResize("left", event)} />
      <span>{row.caption}</span>
      <span>{row.progress}%</span>
      <span className="timeline-handle right" onMouseDown={(event) => beginResize("right", event)} />
    </button>
  );
}

function OpportunityForm({ bootstrap, initialData, onCancel, onSubmit }) {
  const { t } = useI18n();
  const [form, setForm] = useState({
    title: initialData?.title || "",
    department_name: initialData?.department_name || "",
    external_pic_name: initialData?.external_pic_name || "",
    pipeline_status: initialData?.pipeline_status || bootstrap?.pipeline_statuses?.[0] || "",
    priority_stage: initialData?.priority_stage || bootstrap?.priority_stages?.[0] || "",
    detail: initialData?.detail || "",
  });
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setForm({
      title: initialData?.title || "",
      department_name: initialData?.department_name || "",
      external_pic_name: initialData?.external_pic_name || "",
      pipeline_status: initialData?.pipeline_status || bootstrap?.pipeline_statuses?.[0] || "",
      priority_stage: initialData?.priority_stage || bootstrap?.priority_stages?.[0] || "",
      detail: initialData?.detail || "",
    });
  }, [initialData, bootstrap]);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(form);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="form-grid" onSubmit={handleSubmit}>
      <Field label={t("opportunities.formTitle")}>
        <input
          required
          value={form.title}
          onChange={(event) => setForm({ ...form, title: event.target.value })}
        />
      </Field>
      <Field label={t("opportunities.department")}>
        <input
          value={form.department_name}
          onChange={(event) => setForm({ ...form, department_name: event.target.value })}
        />
      </Field>
      <Field label={t("opportunities.externalPic")}>
        <input
          value={form.external_pic_name}
          onChange={(event) => setForm({ ...form, external_pic_name: event.target.value })}
        />
      </Field>
      <Field label={t("opportunities.pipeline")}>
        <select
          value={form.pipeline_status}
          onChange={(event) => setForm({ ...form, pipeline_status: event.target.value })}
        >
          {(bootstrap?.pipeline_statuses || []).map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("opportunities.priorityStage")}>
        <select
          value={form.priority_stage}
          onChange={(event) => setForm({ ...form, priority_stage: event.target.value })}
        >
          {(bootstrap?.priority_stages || []).map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("opportunities.detail")} full>
        <textarea
          rows="4"
          value={form.detail}
          onChange={(event) => setForm({ ...form, detail: event.target.value })}
        />
      </Field>
      <FormActions submitting={submitting} onCancel={onCancel} />
    </form>
  );
}

function StageForm({ bootstrap, onCancel, onSubmit }) {
  const [form, setForm] = useState({
    stage_name: bootstrap?.priority_stages?.[0] || "",
    stage_status: bootstrap?.pipeline_statuses?.[0] || "",
    description: "",
  });
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(form);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="form-grid" onSubmit={handleSubmit}>
      <Field label="Stage">
        <select
          value={form.stage_name}
          onChange={(event) => setForm({ ...form, stage_name: event.target.value })}
        >
          {(bootstrap?.priority_stages || []).map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Status">
        <select
          value={form.stage_status}
          onChange={(event) => setForm({ ...form, stage_status: event.target.value })}
        >
          {(bootstrap?.pipeline_statuses || []).map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Description" full>
        <textarea
          rows="4"
          value={form.description}
          onChange={(event) => setForm({ ...form, description: event.target.value })}
        />
      </Field>
      <FormActions submitting={submitting} onCancel={onCancel} />
    </form>
  );
}

function TaskForm({ bootstrap, stageNames = [], stageStatuses = [], initialData = null, onCancel, onSubmit }) {
  const { t } = useI18n();
  const [form, setForm] = useState(buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses));
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    setForm(buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses));
  }, [initialData, bootstrap, stageNames, stageStatuses]);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(form);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="form-grid" onSubmit={handleSubmit}>
      <Field label={t("task.form.stage")}>
        <select
          required
          value={form.stage_name}
          onChange={(event) => setForm({ ...form, stage_name: event.target.value })}
        >
          {stageNames.map((stageName) => (
            <option key={stageName} value={stageName}>
              {stageName}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("task.form.pairStatus")}>
        <select
          required
          value={form.stage_status}
          onChange={(event) => setForm({ ...form, stage_status: event.target.value })}
        >
          {stageStatuses.map((stageStatus) => (
            <option key={stageStatus} value={stageStatus}>
              {stageStatus}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("task.form.title")}>
        <input
          required
          value={form.title}
          onChange={(event) => setForm({ ...form, title: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.owner")}>
        <input
          value={form.owner_name}
          onChange={(event) => setForm({ ...form, owner_name: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.pic")}>
        <input
          value={form.pic_name}
          onChange={(event) => setForm({ ...form, pic_name: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.status")}>
        <select
          value={form.manual_status}
          onChange={(event) => setForm({ ...form, manual_status: event.target.value })}
        >
          {(bootstrap?.task_statuses || []).map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("task.form.priority")}>
        <select
          value={form.priority}
          onChange={(event) => setForm({ ...form, priority: event.target.value })}
        >
          {TASK_PRIORITIES.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </Field>
      <Field label={t("task.form.startDate")}>
        <input
          type="date"
          value={form.start_date}
          onChange={(event) => setForm({ ...form, start_date: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.endDate")}>
        <input
          type="date"
          value={form.end_date}
          onChange={(event) => setForm({ ...form, end_date: event.target.value, deadline: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.nextAction")}>
        <input
          value={form.next_action}
          onChange={(event) => setForm({ ...form, next_action: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.description")} full>
        <textarea
          rows="3"
          value={form.description}
          onChange={(event) => setForm({ ...form, description: event.target.value })}
        />
      </Field>
      <Field label={t("task.form.latestUpdate")} full>
        <textarea
          rows="3"
          value={form.latest_update_summary}
          onChange={(event) => setForm({ ...form, latest_update_summary: event.target.value })}
        />
      </Field>
      <FormActions submitting={submitting} onCancel={onCancel} />
    </form>
  );
}

function FormActions({ submitting, onCancel }) {
  const { t } = useI18n();
  return (
    <div className="form-actions full">
      <button className="ghost-button" type="button" onClick={onCancel}>
        {t("common.cancel")}
      </button>
      <button className="primary-button" type="submit" disabled={submitting}>
        {submitting ? `${t("common.save")}...` : t("common.save")}
      </button>
    </div>
  );
}

function Modal({ open, title, onClose, children }) {
  if (!open) {
    return null;
  }
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="section-eyebrow">Ellie Web</div>
            <h3>{title}</h3>
          </div>
          <button className="icon-button" type="button" onClick={onClose} aria-label="Close modal">
            <CheckCircle2 size={16} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

function Field({ label, children, full = false }) {
  return (
    <label className={`form-field${full ? " full" : ""}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}

function ChipList({ items }) {
  return (
    <div className="chip-list">
      {items.map((item) => (
        <span key={item} className="chip">
          {item}
        </span>
      ))}
    </div>
  );
}

function AvatarStack({ names }) {
  return (
    <div className="avatar-stack">
      {names.map((name, index) => (
        <div key={`${name}-${index}`} className="avatar-ring" title={name}>
          {initials(name)}
        </div>
      ))}
    </div>
  );
}

function Avatar({ name, small = false }) {
  return <div className={`avatar${small ? " small" : ""}`}>{initials(name)}</div>;
}

function InlineState({ title, body, tone, compact = false }) {
  return (
    <div className={`inline-state${tone ? ` ${tone}` : ""}${compact ? " compact" : ""}`}>
      <div className="inline-state-title">{title}</div>
      <div className="inline-state-body">{body}</div>
    </div>
  );
}

function PageSkeleton({ label, compact = false }) {
  return (
    <div className={`page-loader${compact ? " compact" : ""}`}>
      <LoaderCircle className="spin" size={26} />
      <span>{label}</span>
    </div>
  );
}

function buildTimeline(detail) {
  if (!detail?.tasks?.length) {
    return { months: [], rows: [], boundaries: [], todayPct: null, baseDate: null, finishDate: null };
  }
  const datedTasks = detail.tasks
    .map((task) => {
      const parsedEnd = parseDate(task.end_date || task.deadline);
      if (!parsedEnd) {
        return null;
      }
      const parsedStart = parseDate(task.start_date) || addDays(parsedEnd, -timelineSpan(task.manual_status));
      return { ...task, parsedStart, parsedEnd };
    })
    .filter(Boolean);
  if (!datedTasks.length) {
    return { months: [], rows: [], boundaries: [], todayPct: null, baseDate: null, finishDate: null };
  }
  const today = new Date();
  const minDate = datedTasks.reduce(
    (current, task) => (current && current < task.parsedStart ? current : task.parsedStart),
    null,
  ) || startOfMonth(today);
  const maxDate = datedTasks.reduce(
    (current, task) => (current && current > task.parsedEnd ? current : task.parsedEnd),
    null,
  ) || addDays(startOfMonth(today), 120);
  const base = startOfMonth(addDays(minDate, -15));
  const finish = addDays(endOfMonth(maxDate), 21);
  const totalSpanDays = inclusiveDaySpan(base, finish);

  const months = [];
  const boundaries = [];
  const cursor = new Date(base);
  while (cursor <= finish && months.length < 6) {
    const monthStart = startOfMonth(cursor);
    const monthEnd = endOfMonth(cursor);
    const clippedStart = monthStart < base ? base : monthStart;
    const clippedEnd = monthEnd > finish ? finish : monthEnd;
    const startPct = (differenceInDays(base, clippedStart) / totalSpanDays) * 100;
    const widthPct = (inclusiveDaySpan(clippedStart, clippedEnd) / totalSpanDays) * 100;
    months.push({
      key: `${monthStart.getFullYear()}-${monthStart.getMonth()}`,
      label: monthStart.toLocaleDateString(undefined, { month: "long" }),
      range: `${String(monthStart.getDate()).padStart(2, "0")} - ${String(
        monthEnd.getDate(),
      ).padStart(2, "0")}`,
      startPct,
      widthPct,
    });
    const nextMonth = startOfMonth(addDays(monthEnd, 1));
    if (nextMonth < finish) {
      boundaries.push({
        key: `${nextMonth.getFullYear()}-${nextMonth.getMonth()}`,
        pct: (differenceInDays(base, nextMonth) / totalSpanDays) * 100,
      });
    }
    cursor.setMonth(cursor.getMonth() + 1);
  }

  const rows = datedTasks
    .sort((left, right) => left.parsedEnd - right.parsedEnd)
    .map((task) => {
    const start = task.parsedStart;
    const end = task.parsedEnd;
    const progress = task.manual_status === "Completed" ? 100 : task.manual_status === "In Progress" ? 60 : 20;
    const startPct = (differenceInDays(base, start) / totalSpanDays) * 100;
    const widthPct = Math.max(9, (inclusiveDaySpan(start, end) / totalSpanDays) * 100);
    return {
      id: task.id,
      label: `${task.stage_name || "General"} | ${task.stage_status || "Open"}`,
      subtitle: `${task.pic_name || task.owner_name || "Unassigned"} | ${formatFriendlyDate(task.end_date || task.deadline)}`,
      caption: task.title,
      progress,
      status: task.manual_status || "Not Started",
      startPct,
      widthPct,
      startDate: task.parsedStart.toISOString(),
      endDate: task.parsedEnd.toISOString(),
      task,
    };
  });

  const todayStart = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const todayPct =
    todayStart >= base && todayStart <= finish
      ? (differenceInDays(base, todayStart) / totalSpanDays) * 100
      : null;

  return {
    months,
    rows,
    boundaries,
    todayPct,
    baseDate: base.toISOString(),
    finishDate: finish.toISOString(),
  };
}

function buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses) {
  return {
    stage_name: initialData?.stage_name || stageNames?.[0] || "",
    stage_status: initialData?.stage_status || stageStatuses?.[0] || "",
    title: initialData?.title || "",
    owner_name: initialData?.owner_name || "",
    pic_name: initialData?.pic_name || bootstrap?.task_pics?.[0] || "",
    manual_status: initialData?.manual_status || bootstrap?.task_statuses?.[0] || "Not Started",
    start_date: formatDateInput(initialData?.start_date),
    end_date: formatDateInput(initialData?.end_date || initialData?.deadline),
    deadline: formatDateInput(initialData?.end_date || initialData?.deadline),
    next_action: initialData?.next_action || "",
    description: initialData?.description || "",
    priority: initialData?.priority || TASK_PRIORITIES[1],
    latest_update_summary: initialData?.latest_update_summary || "",
  };
}

function buildTaskUpdatePayload(task, patch = {}) {
  const nextEndDate = patch.end_date ?? formatDateInput(task.end_date || task.deadline);
  return {
    opportunity_id: task.opportunity_id,
    stage_name: patch.stage_name ?? task.stage_name ?? "",
    stage_status: patch.stage_status ?? task.stage_status ?? "",
    title: patch.title ?? task.title ?? "",
    owner_name: patch.owner_name ?? task.owner_name ?? "",
    pic_name: patch.pic_name ?? task.pic_name ?? "",
    manual_status: patch.manual_status ?? task.manual_status ?? "Not Started",
    start_date: patch.start_date ?? formatDateInput(task.start_date),
    end_date: nextEndDate,
    deadline: patch.deadline ?? nextEndDate,
    next_action: patch.next_action ?? task.next_action ?? "",
    description: patch.description ?? task.description ?? "",
    priority: patch.priority ?? task.priority ?? TASK_PRIORITIES[1],
    latest_update_summary: patch.latest_update_summary ?? task.latest_update_summary ?? "",
  };
}

function uniqueValues(items) {
  return Array.from(new Set(items.filter(Boolean)));
}

function timelineSpan(status) {
  if (status === "Completed") {
    return 6;
  }
  if (status === "In Progress") {
    return 10;
  }
  if (status === "Blocked") {
    return 12;
  }
  return 8;
}

function parseDate(value) {
  if (!value) {
    return null;
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed;
}

function startOfMonth(date) {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function endOfMonth(date) {
  return new Date(date.getFullYear(), date.getMonth() + 1, 0);
}

function addDays(date, amount) {
  const next = new Date(date);
  next.setDate(next.getDate() + amount);
  return next;
}

function differenceInDays(start, end) {
  const oneDay = 24 * 60 * 60 * 1000;
  return Math.round((end.getTime() - start.getTime()) / oneDay);
}

function inclusiveDaySpan(start, end) {
  return Math.max(1, differenceInDays(start, addDays(end, 1)));
}

function useI18n() {
  return useContext(I18nContext);
}

function translate(language, key, params = {}) {
  const template = I18N[language]?.[key] || I18N.en[key] || key;
  return Object.entries(params).reduce(
    (value, [paramKey, paramValue]) => value.replaceAll(`{${paramKey}}`, String(paramValue)),
    template,
  );
}

function initials(name) {
  return (name || "?")
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

function formatFriendlyDate(value) {
  if (!value) {
    return "No deadline";
  }
  const parsed = parseDate(value);
  if (!parsed) {
    return value;
  }
  return parsed.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function formatDateInput(value) {
  if (!value) {
    return "";
  }
  const parsed = parseDate(value);
  if (!parsed) {
    return "";
  }
  return parsed.toISOString().slice(0, 10);
}

function percentToTimelineStartDate(baseDate, finishDate, percent) {
  const start = parseDate(baseDate);
  const end = parseDate(finishDate);
  if (!start || !end) {
    return "";
  }
  const totalDays = inclusiveDaySpan(start, end);
  const offset = Math.min(totalDays - 1, Math.round((clamp(percent, 0, 100) / 100) * totalDays));
  return addDays(start, offset).toISOString().slice(0, 10);
}

function percentToTimelineEndDate(baseDate, finishDate, percent) {
  const start = parseDate(baseDate);
  const end = parseDate(finishDate);
  if (!start || !end) {
    return "";
  }
  const totalDays = inclusiveDaySpan(start, end);
  const boundaryOffset = Math.round((clamp(percent, 0, 100) / 100) * totalDays);
  return addDays(start, Math.max(0, boundaryOffset - 1)).toISOString().slice(0, 10);
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function statusClass(value) {
  return (value || "unknown").toLowerCase().replace(/\s+/g, "-");
}

function priorityClass(value) {
  return (value || "normal").toLowerCase();
}

function healthClass(value) {
  return (value || "neutral").toLowerCase().replace(/\s+/g, "-");
}

function computeTaskHealth(manualStatus, deadline) {
  if (manualStatus === "Completed") {
    return "Completed";
  }
  if (!deadline) {
    return "No Deadline";
  }
  const parsed = parseDate(deadline);
  if (!parsed) {
    return "No Deadline";
  }
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  parsed.setHours(0, 0, 0, 0);
  const diffDays = differenceInDays(today, parsed);
  if (diffDays < 0) {
    return "Delayed";
  }
  if (diffDays <= 7) {
    return "Due Soon";
  }
  return "On Track";
}
