import {
  createContext,
  startTransition,
  useContext,
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  BriefcaseBusiness,
  Building2,
  CalendarDays,
  Clock3,
  Grid2X2,
  LayoutDashboard,
  LoaderCircle,
  PencilLine,
  Paperclip,
  Plus,
  Power,
  RefreshCcw,
  Search,
  Save,
  Settings,
  Upload,
  Download,
  Target,
  Trash2,
  X,
} from "lucide-react";
import { api } from "./api";
import {
  AIAssistPanel,
  ForecastDashboardPanel,
  ForecastImportPanel,
  SearchablePersonField,
} from "./extensionComponents";
import { MindmapEditorPage, MindmapPreviewCard } from "./mindmapEditor";

const NAV_ITEMS = [
  { to: "/dashboard", labelKey: "nav.dashboard", icon: LayoutDashboard },
  { to: "/customers", labelKey: "nav.customers", icon: Building2 },
  { to: "/opportunities", labelKey: "nav.opportunities", icon: BriefcaseBusiness },
  { to: "/task-board", labelKey: "nav.taskBoard", icon: Grid2X2 },
  { to: "/settings", labelKey: "nav.settings", icon: Settings },
];

const TASK_PRIORITIES = ["Low", "Normal", "High", "Critical"];
const STAKEHOLDER_TYPES = [
  "AM",
  "Delivery Lead",
  "SE",
  "Manager",
  "Decision Maker",
  "Influencer",
  "External PIC",
  "Support",
  "Khác",
];
const STAKEHOLDER_PARTIES = ["Nội bộ", "Khách hàng"];
const SALES_MODEL_OPTIONS = ["T&M", "Fixed cost", "Cả hai"];
const CUSTOMER_NEED_OPTIONS = ["要件定義 / requirements", "Phát triển", "Bảo trì", "PoC / demo", "Chưa rõ"];
const DELIVERY_MODE_OPTIONS = ["Chỉ onsite", "Onsite + offshore", "Chưa rõ"];
const MASTER_CATEGORY_META = [
  { key: "task_status", titleKey: "master.taskStatuses", subtitleKey: "master.taskStatusesSub" },
  { key: "pipeline_status", titleKey: "master.pipelineStatuses", subtitleKey: "master.pipelineStatusesSub" },
  { key: "priority_stage", titleKey: "master.priorityStages", subtitleKey: "master.priorityStagesSub" },
];
const OPENAI_PLANNING_MODELS = ["gpt-5-mini", "gpt-5.4", "gpt-5.4-pro"];
const OPENAI_TEXT_MODELS = ["gpt-5-mini", "gpt-5.4", "gpt-5.4-pro"];
const GEMINI_PLANNING_MODELS = ["gemini-2.5-flash", "gemini-2.5-pro"];
const GEMINI_TEXT_MODELS = ["gemini-2.5-flash-lite", "gemini-2.5-flash"];

const I18N = {
  vi: {
    "nav.dashboard": "Tổng quan",
    "nav.customers": "Khách hàng",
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
    "customers.title": "Khách hàng",
    "customers.subtitle": "Quản lý folder cha của cơ hội. Một khách hàng có thể chứa nhiều cơ hội.",
    "customers.loading": "Đang tải khách hàng...",
    "customers.empty": "Chưa có khách hàng",
    "customers.emptyBody": "Tạo khách hàng trước rồi gắn cơ hội vào đúng folder cha.",
    "customers.create": "Thêm khách hàng",
    "customers.name": "Tên khách hàng",
    "customers.note": "Ghi chú",
    "customers.opportunityCount": "{count} cơ hội",
    "customers.updated": "Đã cập nhật khách hàng.",
    "customers.created": "Đã tạo khách hàng.",
    "customers.deleted": "Đã xóa khách hàng.",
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
    "opportunities.customer": "Khách hàng",
    "opportunities.department": "Phòng ban",
    "opportunities.externalPic": "PIC bên ngoài",
    "opportunities.pipeline": "Pipeline",
    "opportunities.priorityStage": "Giai đoạn ưu tiên",
    "opportunities.expectedRevenue": "Doanh thu dự kiến",
    "opportunities.targetStartTime": "Target start time",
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
    "common.attachments": "Tệp đính kèm",
    "common.attachmentsHint": "Upload file liên quan trực tiếp trong record này.",
    "common.uploadFile": "Upload file",
    "common.noAttachments": "Chưa có file đính kèm",
    "common.uploadAfterSave": "Lưu record trước rồi upload file đính kèm.",
    "common.loading": "Đang tải...",
    "common.updated": "Đã cập nhật",
    "common.saved": "Đã lưu",
    "common.deleted": "Đã xóa",
    "common.noTasksFound": "Không tìm thấy công việc",
    "common.noTasksFoundBody": "Hãy đổi bộ lọc hoặc tạo công việc mới.",
    "common.nothingHere": "Chưa có gì",
    "modal.close": "Đóng popup",
    "modal.unsavedTitle": "Bạn có thay đổi chưa lưu",
    "modal.unsavedBody": "Bạn muốn lưu thông tin đang chỉnh sửa trước khi đóng popup không?",
    "modal.continueEditing": "Tiếp tục sửa",
    "modal.discardChanges": "Không lưu",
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
    "task.form.subtasks": "Subtasks",
    "task.form.subtasksHint": "Chia nhỏ task lớn thành các đầu việc đơn giản để bám tiến độ.",
    "task.form.addSubtask": "Thêm subtask",
    "task.form.subtaskName": "Tên subtask",
    "task.form.subtaskPic": "PIC subtask",
    "task.form.subtaskDeadline": "Deadline subtask",
    "task.form.subtaskNote": "Note subtask",
    "task.form.removeSubtask": "Xóa subtask",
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
    "nav.customers": "Customers",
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
    "customers.title": "Customers",
    "customers.subtitle": "Manage the parent folder above opportunities. One customer can own many opportunities.",
    "customers.loading": "Loading customers...",
    "customers.empty": "No customers yet",
    "customers.emptyBody": "Create a customer first, then attach opportunities to it.",
    "customers.create": "New Customer",
    "customers.name": "Customer name",
    "customers.note": "Note",
    "customers.opportunityCount": "{count} opportunities",
    "customers.updated": "Customer updated.",
    "customers.created": "Customer created.",
    "customers.deleted": "Customer deleted.",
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
    "opportunities.customer": "Customer",
    "opportunities.department": "Department",
    "opportunities.externalPic": "External PIC",
    "opportunities.pipeline": "Pipeline",
    "opportunities.priorityStage": "Priority stage",
    "opportunities.expectedRevenue": "Expected revenue",
    "opportunities.targetStartTime": "Target start time",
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
    "common.attachments": "Attachments",
    "common.attachmentsHint": "Upload files directly on this record.",
    "common.uploadFile": "Upload file",
    "common.noAttachments": "No attachments yet",
    "common.uploadAfterSave": "Save the record first, then upload attachments.",
    "common.loading": "Loading...",
    "common.updated": "Updated",
    "common.saved": "Saved",
    "common.deleted": "Deleted",
    "common.noTasksFound": "No tasks found",
    "common.noTasksFoundBody": "Adjust your filters or create a fresh task.",
    "common.nothingHere": "Nothing here",
    "modal.close": "Close popup",
    "modal.unsavedTitle": "You have unsaved changes",
    "modal.unsavedBody": "Do you want to save your edits before closing this popup?",
    "modal.continueEditing": "Continue editing",
    "modal.discardChanges": "Don't save",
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
    "task.form.subtasks": "Subtasks",
    "task.form.subtasksHint": "Break a large task into smaller follow-up items.",
    "task.form.addSubtask": "Add subtask",
    "task.form.subtaskName": "Subtask name",
    "task.form.subtaskPic": "Subtask PIC",
    "task.form.subtaskDeadline": "Subtask deadline",
    "task.form.subtaskNote": "Subtask note",
    "task.form.removeSubtask": "Remove subtask",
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
  const [taskEditorDirty, setTaskEditorDirty] = useState(false);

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
      const [detail, taskDetail] = await Promise.all([
        api.getOpportunity(task.opportunity_id),
        api.getTask(task.id),
      ]);
      setTaskEditor({
        task: taskDetail,
        stageNames: uniqueValues([
          ...(bootstrap?.priority_stages || []),
          ...(detail?.stages || []).map((stage) => stage.stage_name),
          taskDetail.stage_name,
        ]),
        stageStatuses: uniqueValues([
          ...(bootstrap?.pipeline_statuses || []),
          ...(detail?.stages || []).map((stage) => stage.stage_status),
          taskDetail.stage_status,
        ]),
      });
    } catch (err) {
      pushToast(err.message, "error");
    }
  }

  function closeTaskEditor() {
    setTaskEditorDirty(false);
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

  async function handleDeleteTask(task, options = {}) {
    if (!task?.id) {
      return;
    }
    const { confirmMessage = "Delete this task?", successMessage = "Task deleted.", closeEditor = false } = options;
    if (!window.confirm(confirmMessage)) {
      return;
    }
    try {
      await api.deleteTask(task.id);
      if (closeEditor) {
        closeTaskEditor();
      }
      setTaskRefreshTick((value) => value + 1);
      pushToast(successMessage, "success");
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
                  bootstrap={bootstrap}
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onEditTask={openTaskEditor}
                  taskRefreshTick={taskRefreshTick}
                />
              }
            />
            <Route
              path="/customers/:customerId/mindmap"
              element={
                <MindmapEditorPage
                  entityType="customer"
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                />
              }
            />
            <Route
              path="/customers"
              element={
                <CustomersView
                  bootstrap={bootstrap}
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
                  onBootstrapChange={loadBootstrap}
                />
              }
            />
            <Route
              path="/opportunities/:opportunityId/mindmap"
              element={
                <MindmapEditorPage
                  entityType="opportunity"
                  onNotice={(message) => pushToast(message, "info")}
                  onError={(message) => pushToast(message, "error")}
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

        <Modal
          open={Boolean(taskEditor.task)}
          title={t("task.details")}
          onClose={closeTaskEditor}
          dirty={taskEditorDirty}
          formId="task-editor-form"
        >
        {({ requestClose }) => (
          <TaskForm
            formId="task-editor-form"
            bootstrap={bootstrap}
            stageNames={taskEditor.stageNames}
            stageStatuses={taskEditor.stageStatuses}
            initialData={taskEditor.task}
            onDirtyChange={setTaskEditorDirty}
            onCancel={requestClose}
            onDelete={taskEditor.task ? () => handleDeleteTask(taskEditor.task, { closeEditor: true }) : null}
            onSubmit={handleTaskEditorSubmit}
          />
        )}
      </Modal>
      </div>
    </I18nContext.Provider>
  );
}

function DashboardView({ bootstrap, onNotice, onError, onEditTask, taskRefreshTick }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [forecast, setForecast] = useState(null);
  const [kpiModal, setKpiModal] = useState(null);
  const [showOpportunityModal, setShowOpportunityModal] = useState(false);
  const [editingOpportunity, setEditingOpportunity] = useState(null);
  const [opportunityFormDirty, setOpportunityFormDirty] = useState(false);
  const [forecastFilters, setForecastFilters] = useState({
    member: "",
    customer_id: "",
    certainty: "",
    rev_type: "",
    keyword: "",
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadDashboardSummary() {
    const payload = await api.getDashboard();
    setData(payload);
    setError("");
    return payload;
  }

  async function loadForecastPanel(filters = forecastFilters) {
    const payload = await api.getForecastDashboard(filters);
    setForecast(payload);
    return payload;
  }

  useEffect(() => {
    let isActive = true;
    setLoading(true);
    loadDashboardSummary()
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

  useEffect(() => {
    let active = true;
    loadForecastPanel(forecastFilters)
      .then((payload) => {
        if (active) {
          setForecast(payload);
        }
      })
      .catch((err) => {
        if (active) {
          onError(err.message);
        }
      });
    return () => {
      active = false;
    };
  }, [forecastFilters]);

  const forecastCustomers = useMemo(() => {
    const source = data?.opportunities || [];
    const seen = new Map();
    source.forEach((item) => {
      if (!item.customer_id || !item.customer_name) {
        return;
      }
      if (!seen.has(item.customer_id)) {
        seen.set(item.customer_id, { id: item.customer_id, name: item.customer_name });
      }
    });
    return Array.from(seen.values()).sort((a, b) => a.name.localeCompare(b.name));
  }, [data]);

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
  const allTasks = metrics.all_tasks || [];
  const recentTasks = metrics.recent_tasks || [];
  const overdueTasks = metrics.overdue_tasks || [];
  const dueSoonTasks = metrics.due_soon_tasks || [];

  async function refreshDashboardPanels() {
    await Promise.all([loadDashboardSummary(), loadForecastPanel()]);
  }

  async function openOpportunityEditor(opportunityOrId) {
    const opportunityId =
      typeof opportunityOrId === "number"
        ? opportunityOrId
        : Number(opportunityOrId?.opportunity_id || opportunityOrId?.id || 0);
    if (!opportunityId) {
      onNotice("Forecast row nay chua duoc linked voi co hoi.");
      return;
    }
    try {
      const payload = await api.getOpportunity(opportunityId);
      setEditingOpportunity(payload.opportunity);
      setShowOpportunityModal(true);
    } catch (err) {
      onError(err.message);
    }
  }

  async function handleSaveOpportunity(formData) {
    if (!editingOpportunity?.id) {
      return;
    }
    try {
      await api.updateOpportunity(editingOpportunity.id, formData);
      setOpportunityFormDirty(false);
      setShowOpportunityModal(false);
      setEditingOpportunity(null);
      await refreshDashboardPanels();
      onNotice(t("opportunities.updated"));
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
      setOpportunityFormDirty(false);
      setShowOpportunityModal(false);
      setEditingOpportunity(null);
      await refreshDashboardPanels();
      onNotice(t("opportunities.deleted"));
    } catch (err) {
      onError(err.message);
    }
  }

  function closeOpportunityModal() {
    setOpportunityFormDirty(false);
    setShowOpportunityModal(false);
    setEditingOpportunity(null);
  }

  function openKpiModal(type) {
    if (type === "opportunities") {
      setKpiModal({
        title: t("dashboard.opportunities"),
        body: (
          <OpportunityMiniList
            items={data.opportunities || []}
            emptyMessage={t("common.nothingHere")}
            onSelect={(item) => {
              setKpiModal(null);
              openOpportunityEditor(item.id);
            }}
          />
        ),
      });
      return;
    }
    const map = {
      tasks: { title: t("dashboard.tasks"), items: allTasks },
      overdue: { title: t("dashboard.overdueTitle"), items: overdueTasks },
      dueSoon: { title: t("dashboard.dueSoonTitle"), items: dueSoonTasks },
      recent: { title: t("dashboard.recentTitle"), items: recentTasks },
    };
    const modal = map[type];
    if (!modal) {
      return;
    }
    setKpiModal({
      title: modal.title,
      body: (
        <TaskList
          tasks={modal.items}
          emptyMessage={t("common.nothingHere")}
          onTaskSelect={(task) => {
            setKpiModal(null);
            onEditTask(task);
          }}
        />
      ),
    });
  }

  return (
    <section className="page-layout dashboard-page">
      <section className="metric-row">
        <MetricCard
          icon={BriefcaseBusiness}
          label={t("dashboard.opportunities")}
          value={metrics.opportunity_count}
          onClick={() => openKpiModal("opportunities")}
        />
        <MetricCard
          icon={Target}
          label={t("dashboard.tasks")}
          value={metrics.task_count}
          onClick={() => openKpiModal("tasks")}
        />
        <MetricCard
          icon={Clock3}
          label={t("dashboard.overdue")}
          value={metrics.overdue_count}
          accent="danger"
          onClick={() => openKpiModal("overdue")}
        />
        <MetricCard
          icon={CalendarDays}
          label={t("dashboard.dueSoon")}
          value={metrics.due_soon_count}
          accent="warning"
          onClick={() => openKpiModal("dueSoon")}
        />
      </section>

      <Panel title="Forecast Dashboard" subtitle="Target / Actual / Expected / Gap in VND" className="dashboard-forecast-panel">
        <ForecastDashboardPanel
          data={forecast || data.forecast}
          filters={forecastFilters}
          customers={forecastCustomers}
          onFilterChange={(patch) => setForecastFilters((current) => ({ ...current, ...patch }))}
          onRecordSelect={(row) => openOpportunityEditor(row)}
        />
      </Panel>

      <Modal open={Boolean(kpiModal)} title={kpiModal?.title || ""} onClose={() => setKpiModal(null)}>
        <div className="kpi-modal-body">
          {kpiModal?.body || <InlineState title={t("dashboard.empty")} body={t("common.nothingHere")} compact />}
        </div>
      </Modal>
      <Modal
        open={showOpportunityModal}
        title={editingOpportunity ? t("opportunities.edit") : t("opportunities.create")}
        onClose={closeOpportunityModal}
        dirty={opportunityFormDirty}
        formId="dashboard-opportunity-form"
      >
        {({ requestClose }) => (
          <OpportunityForm
            formId="dashboard-opportunity-form"
            bootstrap={bootstrap}
            initialData={editingOpportunity}
            onDirtyChange={setOpportunityFormDirty}
            onCancel={requestClose}
            onDelete={editingOpportunity?.id ? () => handleDeleteOpportunity(editingOpportunity.id) : null}
            onSubmit={handleSaveOpportunity}
          />
        )}
      </Modal>
    </section>
  );
}

function CustomerOpportunityTable({ opportunities = [], onSelect, onEdit }) {
  if (!opportunities.length) {
    return <InlineState title="Chua co co hoi lien quan" body="Khach hang nay hien chua co co hoi nao." compact />;
  }

  return (
    <div className="customer-opportunity-table">
      <div className="customer-opportunity-table-head">
        <span>Co hoi</span>
        <span>Pipeline</span>
        <span>Uu tien</span>
        <span>Certainty</span>
        <span>Expected</span>
        <span />
      </div>
      <div className="customer-opportunity-table-body">
        {opportunities.map((item) => {
          const expectedRevenue =
            Number(item.expected_revenue || 0) ||
            Number(item.expected_revenue_onsite || 0) + Number(item.expected_revenue_offshore || 0);
          return (
            <div key={item.id} className="customer-opportunity-table-row">
              <strong title={item.title}>{item.title}</strong>
              <span title={item.pipeline_status || "-"}>{item.pipeline_status || "-"}</span>
              <span title={item.priority_stage || "-"}>{item.priority_stage || "-"}</span>
              <span title={item.forecast_certainty || "-"}>{item.forecast_certainty || "-"}</span>
              <span title={expectedRevenue ? formatExpectedRevenue(expectedRevenue) : "-"}>
                {expectedRevenue ? formatExpectedRevenue(expectedRevenue) : "-"}
              </span>
              <div className="customer-opportunity-table-actions">
                <button
                  type="button"
                  className="icon-button tiny-icon-button"
                  onClick={() => onEdit?.(item)}
                  aria-label={`Edit opportunity ${item.title}`}
                >
                  <PencilLine size={14} />
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function CustomersView({ bootstrap, onNotice, onError, onBootstrapChange }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [customers, setCustomers] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [forecastDetail, setForecastDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState({ name: "", note: "" });
  const [editingId, setEditingId] = useState(null);
  const [editingValue, setEditingValue] = useState({ name: "", note: "" });
  const [showOpportunityModal, setShowOpportunityModal] = useState(false);
  const [editingOpportunity, setEditingOpportunity] = useState(null);
  const [opportunityFormDirty, setOpportunityFormDirty] = useState(false);
  const [working, setWorking] = useState(false);

  useEffect(() => {
    let isActive = true;
    setLoading(true);
    api
      .getCustomers()
      .then((payload) => {
        if (isActive) {
          setCustomers(payload);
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
  }, [onError]);

  useEffect(() => {
    if (!selectedId && customers[0]?.id) {
      setSelectedId(customers[0].id);
    }
  }, [customers, selectedId]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    api.getCustomer(selectedId).then(setDetail).catch((err) => onError(err.message));
  }, [selectedId]);

  async function syncCustomers(items, message) {
    setCustomers(items);
    await onBootstrapChange({ silent: true });
    onNotice(message);
  }

  async function handleCreate(event) {
    event.preventDefault();
    if (!draft.name.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.createCustomer(draft);
      setDraft({ name: "", note: "" });
      await syncCustomers(payload.items, t("customers.created"));
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleSave(customerId) {
    if (!editingValue.name.trim()) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.updateCustomer(customerId, editingValue);
      setEditingId(null);
      setEditingValue({ name: "", note: "" });
      await syncCustomers(payload.items, t("customers.updated"));
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function handleDelete(customerId) {
    setWorking(true);
    try {
      const payload = await api.deleteCustomer(customerId);
      await syncCustomers(payload.items, t("customers.deleted"));
    } catch (err) {
      onError(err.message);
    } finally {
      setWorking(false);
    }
  }

  async function openOpportunityEditor(opportunityId) {
    try {
      const payload = await api.getOpportunity(opportunityId);
      setEditingOpportunity(payload.opportunity);
      setShowOpportunityModal(true);
    } catch (err) {
      onError(err.message);
    }
  }

  async function refreshCustomerPanels() {
    const list = await api.getCustomers();
    setCustomers(list);
    if (selectedId) {
      const payload = await api.getCustomer(selectedId);
      setDetail(payload);
    }
    await onBootstrapChange({ silent: true });
  }

  async function handleSaveOpportunity(formData) {
    if (!editingOpportunity?.id) {
      return;
    }
    try {
      await api.updateOpportunity(editingOpportunity.id, formData);
      setOpportunityFormDirty(false);
      setShowOpportunityModal(false);
      setEditingOpportunity(null);
      await refreshCustomerPanels();
      onNotice(t("opportunities.updated"));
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
      setOpportunityFormDirty(false);
      setShowOpportunityModal(false);
      setEditingOpportunity(null);
      await refreshCustomerPanels();
      onNotice(t("opportunities.deleted"));
    } catch (err) {
      onError(err.message);
    }
  }

  function closeOpportunityModal() {
    setOpportunityFormDirty(false);
    setShowOpportunityModal(false);
    setEditingOpportunity(null);
  }

  return (
    <section className="page-layout customer-page">
      {error && !customers.length ? (
        <InlineState tone="error" title={t("customers.title")} body={error} />
      ) : null}
      <Panel title={t("customers.title")} subtitle={t("customers.subtitle")}>
        <form className="customer-create-grid" onSubmit={handleCreate}>
          <input
            value={draft.name}
            onChange={(event) => setDraft((current) => ({ ...current, name: event.target.value }))}
            placeholder={t("customers.name")}
          />
          <input
            value={draft.note}
            onChange={(event) => setDraft((current) => ({ ...current, note: event.target.value }))}
            placeholder={t("customers.note")}
          />
          <button className="primary-button" type="submit" disabled={working}>
            <Plus size={15} />
            {t("customers.create")}
          </button>
        </form>
      </Panel>

      <div className="split-grid customer-detail-grid">
        <Panel title={t("customers.title")} subtitle={t("customers.emptyBody")} className="customer-list-panel">
          {loading ? (
            <PageSkeleton label={t("customers.loading")} compact />
          ) : customers.length ? (
            <div className="customer-list">
            {customers.map((customer) => {
              const editing = editingId === customer.id;
              return (
                <div key={customer.id} className={`customer-row${selectedId === customer.id ? " active" : ""}`} onClick={() => setSelectedId(customer.id)}>
                  <div className="customer-row-main">
                    {editing ? (
                      <div className="customer-edit-grid">
                        <input
                          value={editingValue.name}
                          onChange={(event) =>
                            setEditingValue((current) => ({ ...current, name: event.target.value }))
                          }
                        />
                        <input
                          value={editingValue.note}
                          onChange={(event) =>
                            setEditingValue((current) => ({ ...current, note: event.target.value }))
                          }
                        />
                      </div>
                    ) : (
                      <>
                        <div className="customer-row-title">{customer.name}</div>
                        <div className="customer-row-meta">
                          {t("customers.opportunityCount", { count: customer.opportunity_count || 0 })}
                          {customer.note ? ` | ${customer.note}` : ""}
                        </div>
                      </>
                    )}
                  </div>
                  <div className="master-actions">
                    {editing ? (
                      <>
                        <button className="soft-button" type="button" onClick={() => handleSave(customer.id)} disabled={working}>
                          <Save size={15} />
                          {t("common.save")}
                        </button>
                        <button
                          className="ghost-button"
                          type="button"
                          onClick={() => {
                            setEditingId(null);
                            setEditingValue({ name: "", note: "" });
                          }}
                        >
                          <RefreshCcw size={15} />
                          {t("common.cancel")}
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          className="ghost-button"
                          type="button"
                          onClick={() => {
                            setEditingId(customer.id);
                            setEditingValue({ name: customer.name || "", note: customer.note || "" });
                          }}
                          disabled={working}
                        >
                          <PencilLine size={15} />
                          {t("common.rename")}
                        </button>
                        <button
                          className="ghost-button danger-button"
                          type="button"
                          onClick={() => handleDelete(customer.id)}
                          disabled={working}
                        >
                          <Trash2 size={15} />
                          {t("common.delete")}
                        </button>
                      </>
                    )}
                  </div>
                </div>
              );
            })}
            </div>
          ) : (
            <InlineState title={t("customers.empty")} body={t("customers.emptyBody")} compact />
          )}
        </Panel>

        <div className="customer-detail-stack">
          <Panel
            title={detail?.customer?.name || "Co hoi lien quan"}
            subtitle={detail?.customer?.note || "Chon khach hang de xem danh sach co hoi lien quan."}
            className="customer-opportunities-panel"
          >
            {detail ? (
              <CustomerOpportunityTable
                opportunities={detail.opportunities || []}
                onSelect={(item) => navigate(`/opportunities?selected=${item.id}`)}
                onEdit={(item) => openOpportunityEditor(item.id)}
              />
            ) : (
              <InlineState title="No customer selected" body="Choose a customer to inspect linked opportunities." compact />
            )}
          </Panel>
          <Panel title="Customer Mindmap" subtitle="Open the full editor for account planning, relations, and AI expansion.">
            {selectedId ? (
              <MindmapPreviewCard
                entityType="customer"
                entityId={selectedId}
                title="Customer mindmap"
                to={`/customers/${selectedId}/mindmap`}
              />
            ) : (
              <InlineState title="No customer selected" body="Choose a customer to open its mindmap." compact />
            )}
          </Panel>
        </div>
      </div>
      <Modal
        open={showOpportunityModal}
        title={editingOpportunity ? t("opportunities.edit") : t("opportunities.create")}
        onClose={closeOpportunityModal}
        dirty={opportunityFormDirty}
        formId="customer-opportunity-form"
      >
        {({ requestClose }) => (
          <OpportunityForm
            formId="customer-opportunity-form"
            bootstrap={bootstrap}
            initialData={editingOpportunity}
            onDirtyChange={setOpportunityFormDirty}
            onCancel={requestClose}
            onDelete={editingOpportunity?.id ? () => handleDeleteOpportunity(editingOpportunity.id) : null}
            onSubmit={handleSaveOpportunity}
          />
        )}
      </Modal>
    </section>
  );
}

function OpportunitiesView({ bootstrap, onNotice, onError, onEditTask, onTaskPatch, taskRefreshTick }) {
  const { t } = useI18n();
  const location = useLocation();
  const [opportunities, setOpportunities] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [forecastDetail, setForecastDetail] = useState(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState("table");
  const [opportunitySearch, setOpportunitySearch] = useState("");
  const [customerFilter, setCustomerFilter] = useState("");
  const [stageFilter, setStageFilter] = useState("All Stages");
  const [statusFilter, setStatusFilter] = useState("All Statuses");
  const [page, setPage] = useState(1);
  const [showOpportunityModal, setShowOpportunityModal] = useState(false);
  const [editingOpportunity, setEditingOpportunity] = useState(null);
  const [opportunityFormDirty, setOpportunityFormDirty] = useState(false);
  const [showTaskModal, setShowTaskModal] = useState(false);
  const [taskFormDirty, setTaskFormDirty] = useState(false);
  const deferredOpportunitySearch = useDeferredValue(opportunitySearch);
  const selectedQueryId = useMemo(() => {
    const params = new URLSearchParams(location.search);
    const raw = params.get("selected");
    if (!raw) {
      return null;
    }
    const parsed = Number(raw);
    return Number.isFinite(parsed) ? parsed : null;
  }, [location.search]);

  useEffect(() => {
    loadOpportunities(selectedQueryId || undefined);
  }, [taskRefreshTick, selectedQueryId]);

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
        setForecastDetail(null);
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
      setDetail(null);
      setForecastDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const [payload, forecastPayload] = await Promise.all([
        api.getOpportunity(opportunityId),
        api.getForecastOpportunity(opportunityId),
      ]);
      setDetail(payload);
      setForecastDetail(forecastPayload);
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
        setOpportunityFormDirty(false);
        setEditingOpportunity(null);
        setShowOpportunityModal(false);
        await loadOpportunities(payload.opportunity.id);
        onNotice(t("opportunities.updated"));
      } else {
        const payload = await api.createOpportunity(formData);
        setOpportunityFormDirty(false);
        setShowOpportunityModal(false);
        setEditingOpportunity(null);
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
        setForecastDetail(null);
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
      setTaskFormDirty(false);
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

  function closeOpportunityModal() {
    setOpportunityFormDirty(false);
    setShowOpportunityModal(false);
    setEditingOpportunity(null);
  }

  function closeTaskModal() {
    setTaskFormDirty(false);
    setShowTaskModal(false);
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

  async function handleDeleteTaskInline(task) {
    if (!task?.id) {
      return;
    }
    if (!window.confirm("Delete this task?")) {
      return;
    }
    try {
      await api.deleteTask(task.id);
      await loadDetail(selectedId);
      onNotice("Task deleted.");
    } catch (err) {
      onError(err.message);
    }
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
  const customerOptions = useMemo(
    () =>
      Array.from(
        new Map(
          opportunities
            .filter((item) => item.customer_id && item.customer_name)
            .map((item) => [item.customer_id, { id: item.customer_id, name: item.customer_name }]),
        ).values(),
      ).sort((a, b) => a.name.localeCompare(b.name)),
    [opportunities],
  );
  const filteredOpportunities = opportunities.filter((item) => {
    const text = deferredOpportunitySearch.trim().toLowerCase();
    const matchesCustomer = !customerFilter || String(item.customer_id || "") === customerFilter;
    const matchesText =
      !text ||
      [item.title, item.customer_name, item.department_name, item.external_pic_name, item.pipeline_status]
      .filter(Boolean)
      .some((value) => value.toLowerCase().includes(text));
    return matchesCustomer && matchesText;
  });
  const stageOptions = useMemo(
    () => ["All Stages", ...(detail?.stages || []).map((stage) => stage.stage_name)],
    [detail?.stages],
  );
  const taskStatuses = useMemo(
    () => ["All Statuses", ...(bootstrap?.task_statuses || [])],
    [bootstrap?.task_statuses],
  );
  const formStageNames = useMemo(
    () =>
      Array.from(
        new Set([...(bootstrap?.priority_stages || []), ...(detail?.stages || []).map((stage) => stage.stage_name)]),
      ),
    [bootstrap?.priority_stages, detail?.stages],
  );
  const formStageStatuses = useMemo(
    () =>
      Array.from(
        new Set([...(bootstrap?.pipeline_statuses || []), ...(detail?.stages || []).map((stage) => stage.stage_status)]),
      ),
    [bootstrap?.pipeline_statuses, detail?.stages],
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
          <div className="rail-filters">
            <label className="searchbox rail-search">
              <Search size={15} />
              <input
                value={opportunitySearch}
                onChange={(event) => setOpportunitySearch(event.target.value)}
                placeholder={t("opportunities.search")}
              />
            </label>
            <label className="select-field compact-filter rail-filter-select">
              <span>{t("opportunities.customer")}</span>
              <select value={customerFilter} onChange={(event) => setCustomerFilter(event.target.value)}>
                <option value="">Tat ca khach hang</option>
                {customerOptions.map((item) => (
                  <option key={item.id} value={String(item.id)}>
                    {item.name}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="rail-list">
            {loadingList ? (
              <PageSkeleton label={t("opportunities.loadingList")} compact />
            ) : !filteredOpportunities.length ? (
              <InlineState title={t("common.nothingHere")} body={t("opportunities.selectHint")} compact />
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
                      {item.customer_name || item.department_name || "General"} | {item.pipeline_status}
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
          <section className={`panel reveal tasks-panel ${mode === "schedule" ? "schedule-mode" : "table-mode"}`}>
            <div className="panel-header">
              <div>
                <div className="panel-title">Project Tasks</div>
                <div className="panel-subtitle">{activeOpportunity?.title || t("opportunities.selectHint")}</div>
                {activeOpportunity?.expected_revenue || activeOpportunity?.target_start_time ? (
                  <div className="panel-subtitle">
                    {activeOpportunity?.expected_revenue
                      ? `${t("opportunities.expectedRevenue")}: ${formatExpectedRevenue(activeOpportunity.expected_revenue)}`
                      : ""}
                    {activeOpportunity?.expected_revenue && activeOpportunity?.target_start_time ? " | " : ""}
                    {activeOpportunity?.target_start_time
                      ? `${t("opportunities.targetStartTime")}: ${formatFriendlyDate(activeOpportunity.target_start_time)}`
                      : ""}
                  </div>
                ) : null}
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
                  onDeleteTask={handleDeleteTaskInline}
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
          {activeOpportunity ? (
            <Panel title="Opportunity Mindmap" subtitle="Open the dedicated editor for planning, task trees, and AI-assisted expansion.">
              <MindmapPreviewCard
                entityType="opportunity"
                entityId={selectedId}
                title="Opportunity mindmap"
                to={`/opportunities/${selectedId}/mindmap`}
              />
            </Panel>
          ) : null}
        </div>
      </div>

      <Modal
        open={showOpportunityModal}
        title={editingOpportunity ? t("opportunities.edit") : t("opportunities.create")}
        onClose={closeOpportunityModal}
        dirty={opportunityFormDirty}
        formId="opportunity-form"
      >
        {({ requestClose }) => (
          <OpportunityForm
            formId="opportunity-form"
            bootstrap={bootstrap}
            initialData={editingOpportunity}
            onDirtyChange={setOpportunityFormDirty}
            onCancel={requestClose}
            onSubmit={handleCreateOpportunity}
          />
        )}
      </Modal>

      <Modal
        open={showTaskModal}
        title={t("task.form.create")}
        onClose={closeTaskModal}
        dirty={taskFormDirty}
        formId="task-create-form"
      >
        {({ requestClose }) => (
          <TaskForm
            formId="task-create-form"
            bootstrap={bootstrap}
            stageNames={formStageNames}
            stageStatuses={formStageStatuses}
            onDirtyChange={setTaskFormDirty}
            onCancel={requestClose}
            onSubmit={handleSubmitTask}
          />
        )}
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
  const [aiSettings, setAiSettings] = useState(bootstrap?.ai_settings || null);
  const [systemSettings, setSystemSettings] = useState(bootstrap?.system_settings || null);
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

  const visibleMasterData = useMemo(() => {
    if (!masterData) {
      return null;
    }
    return Object.fromEntries(
      Object.entries(masterData).map(([category, items]) => [category, (items || []).filter((item) => item.is_active !== false)]),
    );
  }, [masterData]);

  const visibleUsers = useMemo(() => users.filter((user) => user.is_active !== false), [users]);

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

  async function handleForecastImported(result) {
    const [masterPayload, usersPayload] = await Promise.all([api.getMasterData(), api.getUsers()]);
    setMasterData(masterPayload);
    setUsers(usersPayload);
    await onBootstrapChange({ silent: true });
    onNotice(
      `Đã thay thế workspace: ${result.customers_created || 0} khách hàng, ${result.opportunities_created || 0} cơ hội, ${result.created_count || 0} dòng forecast.`,
    );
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
              items={visibleMasterData?.[category.key] || []}
              onChange={syncMasterData}
              onError={onError}
            />
          ))
        )}
        <UserMasterPanel items={visibleUsers} onChange={syncUsers} onError={onError} />
        <Panel title="Forecast Import" subtitle="Preview workbook thật rồi thay thế toàn bộ workspace bằng dữ liệu từ một sheet member">
          <ForecastImportPanel onImported={handleForecastImported} />
        </Panel>
        <Panel title="System Settings" subtitle="Chuẩn hóa tỉ giá mặc định để quy đổi JPY và VND trong toàn app">
          <SystemSettingsPanel
            initialValue={systemSettings || bootstrap?.system_settings}
            onSaved={async (nextSettings) => {
              setSystemSettings(nextSettings);
              await onBootstrapChange({ silent: true });
              onNotice("System settings updated.");
            }}
            onError={onError}
          />
        </Panel>
        <Panel title="AI Services" subtitle="Chọn dịch vụ AI đang dùng, cấu hình API key và model tương ứng ngay tại một chỗ">
          <AISettingsPanel
            initialValue={aiSettings || bootstrap?.ai_settings}
            onSaved={async (nextSettings) => {
              setAiSettings(nextSettings);
              await onBootstrapChange({ silent: true });
              onNotice("AI services updated.");
            }}
            onError={onError}
          />
        </Panel>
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
            <div key={item.id} className="master-row">
              <div className="master-value-cell">
                {editing ? (
                  <input value={editingValue} onChange={(event) => setEditingValue(event.target.value)} />
                ) : (
                  <>
                    <strong>{item.value}</strong>
                    <span>{t("common.active")}</span>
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
                    disabled={working}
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
            <div key={user.id} className="master-row">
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
                      <span>{user.email || t("common.active")}</span>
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
                    disabled={working}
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

function AISettingsPanel({ initialValue, onSaved, onError }) {
  const [form, setForm] = useState({
    ai_enabled: Boolean(initialValue?.ai_enabled),
    ai_provider: initialValue?.ai_provider || "gemini",
    openai_api_key: "",
    gemini_api_key: "",
    openai_reasoning_level: initialValue?.openai_reasoning_level || "medium",
    openai_planning_model: initialValue?.openai_planning_model || OPENAI_PLANNING_MODELS[0],
    openai_text_model: initialValue?.openai_text_model || OPENAI_TEXT_MODELS[0],
    gemini_planning_model: initialValue?.gemini_planning_model || GEMINI_PLANNING_MODELS[0],
    gemini_text_model: initialValue?.gemini_text_model || GEMINI_TEXT_MODELS[0],
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setForm({
      ai_enabled: Boolean(initialValue?.ai_enabled),
      ai_provider: initialValue?.ai_provider || "gemini",
      openai_api_key: "",
      gemini_api_key: "",
      openai_reasoning_level: initialValue?.openai_reasoning_level || "medium",
      openai_planning_model: initialValue?.openai_planning_model || OPENAI_PLANNING_MODELS[0],
      openai_text_model: initialValue?.openai_text_model || OPENAI_TEXT_MODELS[0],
      gemini_planning_model: initialValue?.gemini_planning_model || GEMINI_PLANNING_MODELS[0],
      gemini_text_model: initialValue?.gemini_text_model || GEMINI_TEXT_MODELS[0],
    });
  }, [initialValue]);

  function updateField(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSave(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = await api.updateAiSettings(form);
      await onSaved(payload);
    } catch (err) {
      onError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const activeProviderMissingKey =
    form.ai_provider === "openai" ? !initialValue?.has_openai_api_key && !form.openai_api_key.trim() : !initialValue?.has_gemini_api_key && !form.gemini_api_key.trim();

  return (
    <form className="form-grid compact-form" onSubmit={handleSave}>
      <Field label="AI enabled">
        <select value={form.ai_enabled ? "1" : "0"} onChange={(event) => updateField("ai_enabled", event.target.value === "1")}>
          <option value="1">Enabled</option>
          <option value="0">Disabled</option>
        </select>
      </Field>
      <Field label="How it works" full>
        <div className="inline-note">Choose one active service with the radio button. Every AI feature in the app will use that service and its models.</div>
      </Field>
      <div className="ai-services-stack full">
        <section className={`ai-service-card${form.ai_provider === "openai" ? " is-active" : ""}`}>
          <div className="ai-service-card-header">
            <label className="ai-service-radio">
              <input
                type="radio"
                name="ai-provider"
                value="openai"
                checked={form.ai_provider === "openai"}
                onChange={(event) => updateField("ai_provider", event.target.value)}
              />
              <div className="ai-service-copy">
                <strong>OpenAI</strong>
                <span>Use OpenAI for every AI action in the app.</span>
              </div>
            </label>
            <span className={`ai-service-status ${initialValue?.has_openai_api_key ? "configured" : "missing"}`}>
              {initialValue?.has_openai_api_key ? initialValue?.openai_api_key_masked || "Configured" : "Missing API key"}
            </span>
          </div>
          <div className="form-grid compact-form ai-service-fields">
            <Field label="OpenAI API key" full>
              <input
                type="password"
                value={form.openai_api_key}
                placeholder={initialValue?.has_openai_api_key ? initialValue.openai_api_key_masked || "Configured" : "sk-..."}
                onChange={(event) => updateField("openai_api_key", event.target.value)}
              />
            </Field>
            <Field label="Planning model">
              <select value={form.openai_planning_model} onChange={(event) => updateField("openai_planning_model", event.target.value)}>
                {OPENAI_PLANNING_MODELS.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Text model">
              <select value={form.openai_text_model} onChange={(event) => updateField("openai_text_model", event.target.value)}>
                {OPENAI_TEXT_MODELS.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Reasoning">
              <select value={form.openai_reasoning_level} onChange={(event) => updateField("openai_reasoning_level", event.target.value)}>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
              </select>
            </Field>
            <Field label="Used for" full>
              <div className="inline-note">Planning model powers Smart create and Convert to tasks. Text model powers Expand, Polish, Summarize, and related text actions.</div>
            </Field>
          </div>
        </section>

        <section className={`ai-service-card${form.ai_provider === "gemini" ? " is-active" : ""}`}>
          <div className="ai-service-card-header">
            <label className="ai-service-radio">
              <input
                type="radio"
                name="ai-provider"
                value="gemini"
                checked={form.ai_provider === "gemini"}
                onChange={(event) => updateField("ai_provider", event.target.value)}
              />
              <div className="ai-service-copy">
                <strong>Gemini</strong>
                <span>Use Gemini for every AI action in the app.</span>
              </div>
            </label>
            <span className={`ai-service-status ${initialValue?.has_gemini_api_key ? "configured" : "missing"}`}>
              {initialValue?.has_gemini_api_key ? initialValue?.gemini_api_key_masked || "Configured" : "Missing API key"}
            </span>
          </div>
          <div className="form-grid compact-form ai-service-fields">
            <Field label="Gemini API key" full>
              <input
                type="password"
                value={form.gemini_api_key}
                placeholder={initialValue?.has_gemini_api_key ? initialValue.gemini_api_key_masked || "Configured" : "AIza..."}
                onChange={(event) => updateField("gemini_api_key", event.target.value)}
              />
            </Field>
            <Field label="Planning model">
              <select value={form.gemini_planning_model} onChange={(event) => updateField("gemini_planning_model", event.target.value)}>
                {GEMINI_PLANNING_MODELS.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Text model">
              <select value={form.gemini_text_model} onChange={(event) => updateField("gemini_text_model", event.target.value)}>
                {GEMINI_TEXT_MODELS.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Used for" full>
              <div className="inline-note">Planning model powers Smart create and Convert to tasks. Text model powers Expand, Polish, Summarize, and related text actions.</div>
            </Field>
          </div>
        </section>
      </div>
      {form.ai_enabled && activeProviderMissingKey ? (
        <div className="inline-error full">The active AI service is missing an API key. Add the key or switch the radio button to the configured service before using AI.</div>
      ) : null}
      <div className="form-actions full">
        <button className="primary-button" type="submit" disabled={saving}>
          <Save size={15} />
          Save AI services
        </button>
      </div>
    </form>
  );
}

function SystemSettingsPanel({ initialValue, onSaved, onError }) {
  const [form, setForm] = useState({
    jpy_vnd_rate: safeExchangeRate(initialValue?.jpy_vnd_rate || DEFAULT_JPY_VND_RATE),
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setForm({
      jpy_vnd_rate: safeExchangeRate(initialValue?.jpy_vnd_rate || DEFAULT_JPY_VND_RATE),
    });
  }, [initialValue]);

  async function handleSave(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = await api.updateSystemSettings({
        jpy_vnd_rate: safeExchangeRate(form.jpy_vnd_rate),
      });
      await onSaved(payload);
    } catch (err) {
      onError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="form-grid compact-form" onSubmit={handleSave}>
      <Field label="JPY -> VND rate">
        <input
          type="number"
          min="0.01"
          step="0.01"
          value={form.jpy_vnd_rate}
          onChange={(event) => setForm({ jpy_vnd_rate: event.target.value })}
        />
      </Field>
      <Field label="Default rule" full>
        <div className="inline-note">Every 1 JPY will be converted using this rate. Default: 165 VND.</div>
      </Field>
      <div className="form-actions full">
        <button className="primary-button" type="submit" disabled={saving}>
          <Save size={15} />
          Save system settings
        </button>
      </div>
    </form>
  );
}

function Panel({ title, subtitle, actionLabel, children, className = "" }) {
  const resolvedSubtitle =
    title === "System Settings"
      ? "Set the default JPY to VND exchange rate used across the app."
      : title === "AI Services"
        ? "Choose the active AI service, then configure its API key and models in one place."
        : subtitle;
  return (
    <section className={`panel reveal ${className}`.trim()}>
      <div className="panel-header">
        <div>
          <div className="panel-title">{title}</div>
          {resolvedSubtitle ? <div className="panel-subtitle">{resolvedSubtitle}</div> : null}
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

function OpportunityMiniList({ items, emptyMessage, onSelect }) {
  if (!items?.length) {
    return <InlineState title="Nothing here" body={emptyMessage} compact />;
  }
  return (
    <div className="task-list opportunity-mini-list">
      {items.map((item) => (
        <div
          key={item.id}
          className={`task-list-item${onSelect ? " clickable" : ""}`}
          onClick={onSelect ? () => onSelect(item) : undefined}
          onKeyDown={
            onSelect
              ? (event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onSelect(item);
                  }
                }
              : undefined
          }
          role={onSelect ? "button" : undefined}
          tabIndex={onSelect ? 0 : undefined}
        >
          <div>
            <strong>{item.title}</strong>
            <p>{item.customer_name || item.department_name || "-"}</p>
          </div>
          <div className="task-list-actions">
            <div className="health-pill on-track">{item.pipeline_status || "-"}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

function TaskTable({ rows, statuses = [], onStatusChange, compact = false, onTaskSelect, onEditTask, onDeleteTask }) {
  const { t } = useI18n();
  if (!rows?.length) {
    return <InlineState title={t("common.noTasksFound")} body={t("common.noTasksFoundBody")} compact />;
  }
  return (
    <div
      className={`task-table${compact ? " compact" : ""}${onEditTask || onTaskSelect || onDeleteTask ? " with-actions" : ""}`}
    >
      <div className="task-table-head">
        <span>{t("task.table.name")}</span>
        <span>{t("task.table.assignee")}</span>
        <span>{t("task.table.stage")}</span>
        <span>{t("task.table.pairStatus")}</span>
        <span>{t("task.table.priority")}</span>
        <span>{t("task.table.status")}</span>
        <span>{t("task.table.endDate")}</span>
        {onEditTask || onTaskSelect || onDeleteTask ? <span /> : null}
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
          {onEditTask || onTaskSelect || onDeleteTask ? (
            <div className="task-row-actions">
              {onEditTask || onTaskSelect ? (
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
              ) : null}
              {onDeleteTask ? (
                <button
                  className="icon-button tiny-icon-button danger-tiny-button"
                  type="button"
                  aria-label="Delete task"
                  title="Delete task"
                  onClick={(event) => {
                    event.stopPropagation();
                    onDeleteTask(task);
                  }}
                >
                  <Trash2 size={14} />
                </button>
              ) : null}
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
              <div className="timeline-month-weeks">
                {month.weeks.map((week) => (
                  <div key={week.key} className="timeline-week">
                    <span>{week.label}</span>
                  </div>
                ))}
              </div>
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
                className={`timeline-boundary${boundary.tone ? ` ${boundary.tone}` : ""}`}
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
  const draftRef = useRef(buildDraftFromRow(row));
  const suppressClickRef = useRef(false);
  const [draft, setDraft] = useState(buildDraftFromRow(row));

  useEffect(() => {
    const nextDraft = buildDraftFromRow(row);
    draftRef.current = nextDraft;
    setDraft(nextDraft);
  }, [row.startSlot, row.endSlot, row.startPct, row.widthPct, row.slotPct]);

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
    const trackRect = trackRef.current?.closest(".timeline-track")?.getBoundingClientRect();
    const trackWidth = trackRect?.width || 1;
    const origin = { ...draftRef.current };
    const timelineStart = parseDate(baseDate);
    const timelineEnd = parseDate(finishDate);
    const totalSlots = timelineStart && timelineEnd ? inclusiveDaySpan(timelineStart, timelineEnd) : Math.max(1, Math.round(100 / row.slotPct));
    const slotWidth = trackWidth / totalSlots;
    const trackLeft = trackRect?.left || 0;
    const originBoundaryPx =
      edge === "left"
        ? trackLeft + origin.startSlot * slotWidth
        : trackLeft + (origin.endSlot + 1) * slotWidth;
    const pointerAnchorOffsetPx = event.clientX - originBoundaryPx;
    let hasMoved = false;

    const computeDraftAtClientX = (clientX) => {
      const adjustedBoundaryPx = clientX - pointerAnchorOffsetPx;
      const boundarySlotsRaw = (adjustedBoundaryPx - trackLeft) / slotWidth;
      if (edge === "left") {
        const nextStartSlot = clamp(Math.round(boundarySlotsRaw), 0, origin.endSlot);
        return {
          draft: buildDraftFromSlots(nextStartSlot, origin.endSlot, row.slotPct),
          deltaPx: clientX - event.clientX,
          boundarySlotsRaw,
          snappedSlot: nextStartSlot,
        };
      }
      const nextEndSlot = clamp(Math.round(boundarySlotsRaw) - 1, origin.startSlot, totalSlots - 1);
      return {
        draft: buildDraftFromSlots(origin.startSlot, nextEndSlot, row.slotPct),
        deltaPx: clientX - event.clientX,
        boundarySlotsRaw,
        snappedSlot: nextEndSlot,
      };
    };

    const handleMove = (moveEvent) => {
      if (Math.abs(moveEvent.clientX - event.clientX) > 2) {
        hasMoved = true;
      }
      const nextResult = computeDraftAtClientX(moveEvent.clientX);
      draftRef.current = nextResult.draft;
      setDraft(nextResult.draft);
    };

    const handleUp = async (upEvent) => {
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", handleUp);
      dragStateRef.current = null;
      const lastDraft = draftRef.current;
      setDraft(lastDraft);
      if (hasMoved) {
        suppressClickRef.current = true;
        window.setTimeout(() => {
          suppressClickRef.current = false;
        }, 180);
      }
      const finalDraft = lastDraft;
      const { startDate, endDate } = draftSlotsToTimelineRange(baseDate, finishDate, finalDraft);
      if (startDate !== formatDateInput(row.startDate) || endDate !== formatDateInput(row.endDate)) {
        try {
          await onRangeCommit?.(row.task, { start_date: startDate, end_date: endDate, deadline: endDate });
        } catch {
          const resetDraft = buildDraftFromRow(row);
          draftRef.current = resetDraft;
          setDraft(resetDraft);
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
      <span className="timeline-pill-text" title={row.fullCaption}>
        {row.caption}
      </span>
      <span className="timeline-handle right" onMouseDown={(event) => beginResize("right", event)} />
    </button>
  );
}

function buildDraftFromRow(row) {
  const startSlot = Number.isFinite(row.startSlot) ? row.startSlot : Math.round(row.startPct / row.slotPct);
  const endSlot = Number.isFinite(row.endSlot)
    ? row.endSlot
    : startSlot + Math.max(1, Math.round(row.widthPct / row.slotPct)) - 1;
  return buildDraftFromSlots(startSlot, endSlot, row.slotPct);
}

function buildDraftFromSlots(startSlot, endSlot, slotPct) {
  return {
    startSlot,
    endSlot,
    startPct: startSlot * slotPct,
    widthPct: (endSlot - startSlot + 1) * slotPct,
  };
}

function createEmptyStakeholder() {
  return {
    id: null,
    person_name: "",
    stakeholder_type: STAKEHOLDER_TYPES[0],
    party_type: STAKEHOLDER_PARTIES[0],
    role_title: "",
    responsibility: "",
    involvement_stage: "",
    action_deadline: "",
    note: "",
  };
}

function OpportunityForm({ bootstrap, initialData, onCancel, onSubmit, onDirtyChange, formId = "opportunity-form" }) {
  const { t } = useI18n();
  const [form, setForm] = useState(buildOpportunityFormState(initialData, bootstrap));
  const [submitting, setSubmitting] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const initialSnapshotRef = useRef(JSON.stringify(buildOpportunityFormState(initialData, bootstrap)));

  useEffect(() => {
    const nextForm = buildOpportunityFormState(initialData, bootstrap);
    initialSnapshotRef.current = JSON.stringify(nextForm);
    setForm(nextForm);
    setActiveTab("overview");
    onDirtyChange?.(false);
  }, [initialData, bootstrap, onDirtyChange]);

  useEffect(() => {
    onDirtyChange?.(JSON.stringify(form) !== initialSnapshotRef.current);
  }, [form, onDirtyChange]);

  function updateMoneyField(baseKey, nextValue) {
    setForm((current) => {
      const currency = normalizeMoneyCurrency(current.money_currency);
      const numericValue = roundMoneyNumber(nextValue);
      const nextJpy = currency === "JPY" ? numericValue : convertMoneyAmount(numericValue, "VND", "JPY", current.exchange_rate_jpy_vnd);
      const nextVnd = currency === "VND" ? numericValue : convertMoneyAmount(numericValue, "JPY", "VND", current.exchange_rate_jpy_vnd);
      return {
        ...current,
        [`${baseKey}_jpy`]: nextJpy,
        [`${baseKey}_vnd`]: nextVnd,
      };
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit({
        customer_id: form.customer_id ? Number(form.customer_id) : null,
        title: form.title,
        department_name: form.department_name,
        external_pic_name: form.external_pic_name,
        pipeline_status: form.pipeline_status,
        priority_stage: form.priority_stage,
        money_currency: normalizeMoneyCurrency(form.money_currency),
        exchange_rate_jpy_vnd: safeExchangeRate(form.exchange_rate_jpy_vnd),
        expected_revenue: formatMoneyValueForPayload(getOpportunityMoneyValue(form, "expected_revenue"), form.money_currency),
        expected_revenue_jpy: roundMoneyNumber(form.expected_revenue_jpy),
        expected_revenue_vnd: roundMoneyNumber(form.expected_revenue_vnd),
        target_start_time: form.target_start_time,
        forecast_certainty: form.forecast_certainty,
        contract_signing_date: form.contract_signing_date,
        target_contract_month: form.target_contract_month,
        expected_revenue_onsite: getOpportunityMoneyValue(form, "expected_revenue_onsite"),
        expected_revenue_onsite_jpy: roundMoneyNumber(form.expected_revenue_onsite_jpy),
        expected_revenue_onsite_vnd: roundMoneyNumber(form.expected_revenue_onsite_vnd),
        expected_revenue_offshore: getOpportunityMoneyValue(form, "expected_revenue_offshore"),
        expected_revenue_offshore_jpy: roundMoneyNumber(form.expected_revenue_offshore_jpy),
        expected_revenue_offshore_vnd: roundMoneyNumber(form.expected_revenue_offshore_vnd),
        actual_revenue_onsite: getOpportunityMoneyValue(form, "actual_revenue_onsite"),
        actual_revenue_onsite_jpy: roundMoneyNumber(form.actual_revenue_onsite_jpy),
        actual_revenue_onsite_vnd: roundMoneyNumber(form.actual_revenue_onsite_vnd),
        actual_revenue_offshore: getOpportunityMoneyValue(form, "actual_revenue_offshore"),
        actual_revenue_offshore_jpy: roundMoneyNumber(form.actual_revenue_offshore_jpy),
        actual_revenue_offshore_vnd: roundMoneyNumber(form.actual_revenue_offshore_vnd),
        forecast_note: form.forecast_note,
        planning_target_revenue: formatMoneyValueForPayload(getOpportunityMoneyValue(form, "planning_target_revenue"), form.money_currency),
        planning_target_revenue_jpy: roundMoneyNumber(form.planning_target_revenue_jpy),
        planning_target_revenue_vnd: roundMoneyNumber(form.planning_target_revenue_vnd),
        planning_target_quarter: form.planning_target_quarter,
        planning_fiscal_year: form.planning_fiscal_year,
        planning_target_start_date: form.planning_target_start_date,
        planning_target_end_date: form.planning_target_end_date,
        contract_lead_time_days: form.contract_lead_time_days ? Number(form.contract_lead_time_days) : 0,
        delivery_prep_days: form.delivery_prep_days ? Number(form.delivery_prep_days) : 0,
        onsite_unit_price: getOpportunityMoneyValue(form, "onsite_unit_price"),
        onsite_unit_price_jpy: roundMoneyNumber(form.onsite_unit_price_jpy),
        onsite_unit_price_vnd: roundMoneyNumber(form.onsite_unit_price_vnd),
        offshore_unit_price: getOpportunityMoneyValue(form, "offshore_unit_price"),
        offshore_unit_price_jpy: roundMoneyNumber(form.offshore_unit_price_jpy),
        offshore_unit_price_vnd: roundMoneyNumber(form.offshore_unit_price_vnd),
        sales_model_preference: form.sales_model_preference,
        customer_need_type: form.customer_need_type,
        delivery_mode: form.delivery_mode,
        planning_assumptions: form.planning_assumptions,
        planning_questions: form.planning_questions,
        detail: form.detail,
        stakeholders: (form.stakeholders || [])
          .map((item) => ({
            ...(item.id ? { id: item.id } : {}),
            person_name: item.person_name,
            stakeholder_type: item.stakeholder_type,
            party_type: item.party_type,
            role_title: item.role_title,
            responsibility: item.responsibility,
            involvement_stage: item.involvement_stage,
            action_deadline: item.action_deadline,
            note: item.note,
          }))
          .filter(
            (item) =>
              item.person_name ||
              item.role_title ||
              item.responsibility ||
              item.involvement_stage ||
              item.note,
          ),
      });
    } finally {
      setSubmitting(false);
    }
  }

  function updateStakeholder(index, patch) {
    setForm((current) => ({
      ...current,
      stakeholders: (current.stakeholders || []).map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...patch } : item,
      ),
    }));
  }

  function addStakeholder() {
    setForm((current) => ({
      ...current,
      stakeholders: [...(current.stakeholders || []), createEmptyStakeholder()],
    }));
  }

  function removeStakeholder(index) {
    setForm((current) => ({
      ...current,
      stakeholders: (current.stakeholders || []).filter((_, itemIndex) => itemIndex !== index),
    }));
  }

  return (
    <form id={formId} className="opportunity-form" onSubmit={handleSubmit}>
      <div className="opportunity-form-tabs">
        <div className="segmented opportunity-tabbar">
          <button type="button" className={activeTab === "overview" ? "active" : ""} onClick={() => setActiveTab("overview")}>
            {"\u0054h\u00f4ng tin c\u01a1 h\u1ed9i"}
          </button>
          <button type="button" className={activeTab === "planning" ? "active" : ""} onClick={() => setActiveTab("planning")}>
            {"M\u1ee5c ti\u00eau & Gi\u1ea3 \u0111\u1ecbnh"}
          </button>
          <button type="button" className={activeTab === "stakeholders" ? "active" : ""} onClick={() => setActiveTab("stakeholders")}>
            {"Ng\u01b0\u1eddi li\u00ean quan"}
          </button>
        </div>
      </div>

      <div className="opportunity-form-panel">
        {activeTab === "overview" ? (
          <div className="opportunity-tab-layout">
            <div className="opportunity-tab-copy">
              <h4>{"\u0054h\u00f4ng tin c\u01a1 h\u1ed9i"}</h4>
              <p>{"B\u1ed1i c\u1ea3nh v\u00e0 th\u00f4ng tin n\u1ec1n \u0111\u1ec3 x\u00e1c \u0111\u1ecbnh c\u01a1 h\u1ed9i n\u00e0y l\u00e0 g\u00ec tr\u01b0\u1edbc khi l\u1eadp k\u1ebf ho\u1ea1ch doanh thu."}</p>
            </div>
            <div className="form-grid opportunity-form-grid">
              <Field label={t("opportunities.formTitle")}>
                <input required value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} />
              </Field>
              <Field label={t("opportunities.customer")}>
                <select value={form.customer_id} onChange={(event) => setForm({ ...form, customer_id: event.target.value })}>
                  <option value="">-</option>
                  {(bootstrap?.customers || []).map((item) => (
                    <option key={item.id} value={String(item.id)}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={t("opportunities.department")}>
                <input value={form.department_name} onChange={(event) => setForm({ ...form, department_name: event.target.value })} />
              </Field>
              <Field label={t("opportunities.externalPic")}>
                <SearchablePersonField
                  role="pic"
                  value={form.external_pic_name}
                  onChange={(value) => setForm({ ...form, external_pic_name: value })}
                  placeholder={"T\u00ecm PIC ch\u00ednh..."}
                />
              </Field>
              <Field label={t("opportunities.pipeline")}>
                <select value={form.pipeline_status} onChange={(event) => setForm({ ...form, pipeline_status: event.target.value })}>
                  {(bootstrap?.pipeline_statuses || []).map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={t("opportunities.priorityStage")}>
                <select value={form.priority_stage} onChange={(event) => setForm({ ...form, priority_stage: event.target.value })}>
                  {(bootstrap?.priority_stages || []).map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Forecast certainty">
                <select value={form.forecast_certainty} onChange={(event) => setForm({ ...form, forecast_certainty: event.target.value })}>
                  <option value="">-</option>
                  {["Contract", "KT1", "KT2", "KT3", "TT", "Unseen"].map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={"M\u00f4 t\u1ea3 b\u1ed1i c\u1ea3nh"} full>
                <textarea rows="5" value={form.detail} onChange={(event) => setForm({ ...form, detail: event.target.value })} />
              </Field>
              <Field label={t("common.attachments")} full>
                <AttachmentPanel entityType="opportunity" entityId={initialData?.id || null} />
              </Field>
            </div>
          </div>
        ) : null}

        {activeTab === "planning" ? (
          <div className="opportunity-tab-layout">
            <div className="opportunity-tab-copy">
              <h4>{"M\u1ee5c ti\u00eau & Gi\u1ea3 \u0111\u1ecbnh"}</h4>
              <p>{"D\u1eef li\u1ec7u \u0111\u1ea7u v\u00e0o \u0111\u1ec3 AI l\u1eadp k\u1ebf ho\u1ea1ch: target doanh thu, timeline, m\u00f4 h\u00ecnh b\u00e1n v\u00e0 c\u00e1c gi\u1ea3 \u0111\u1ecbnh th\u01b0\u01a1ng m\u1ea1i."}</p>
            </div>
            <div className="money-switcher-card">
              <div>
                <strong>{"\u0110\u01a1n v\u1ecb ti\u1ec1n t\u1ec7"}</strong>
                <span>{`1 JPY = ${safeExchangeRate(form.exchange_rate_jpy_vnd).toLocaleString("en-US")} VND`}</span>
              </div>
              <div className="segmented money-currency-toggle">
                {MONEY_CURRENCIES.map((currency) => (
                  <button
                    key={currency}
                    type="button"
                    className={normalizeMoneyCurrency(form.money_currency) === currency ? "active" : ""}
                    onClick={() => setForm((current) => ({ ...current, money_currency: currency }))}
                  >
                    {currency}
                  </button>
                ))}
              </div>
            </div>
            <div className="form-grid opportunity-form-grid">
              <Field label={"Doanh thu m\u1ee5c ti\u00eau"}>
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "planning_target_revenue")}
                  onChange={(event) => updateMoneyField("planning_target_revenue", event.target.value)}
                />
              </Field>
              <Field label={"Doanh thu d\u1ef1 ki\u1ebfn hi\u1ec7n t\u1ea1i"}>
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "expected_revenue")}
                  onChange={(event) => updateMoneyField("expected_revenue", event.target.value)}
                />
              </Field>
              <Field label={"Qu\u00fd m\u1ee5c ti\u00eau"}>
                <input
                  placeholder={"V\u00ed d\u1ee5: Q3"}
                  value={form.planning_target_quarter}
                  onChange={(event) => setForm({ ...form, planning_target_quarter: event.target.value })}
                />
              </Field>
              <Field label={"N\u0103m t\u00e0i ch\u00ednh"}>
                <input
                  placeholder={"V\u00ed d\u1ee5: FY2026"}
                  value={form.planning_fiscal_year}
                  onChange={(event) => setForm({ ...form, planning_fiscal_year: event.target.value })}
                />
              </Field>
              <Field label={"T\u1eeb ng\u00e0y m\u1ee5c ti\u00eau"}>
                <input
                  type="date"
                  value={form.planning_target_start_date}
                  onChange={(event) => setForm({ ...form, planning_target_start_date: event.target.value })}
                />
              </Field>
              <Field label={"\u0110\u1ebfn ng\u00e0y m\u1ee5c ti\u00eau"}>
                <input
                  type="date"
                  value={form.planning_target_end_date}
                  onChange={(event) => setForm({ ...form, planning_target_end_date: event.target.value })}
                />
              </Field>
              <Field label={t("opportunities.targetStartTime")}>
                <input
                  type="date"
                  value={form.target_start_time}
                  onChange={(event) => setForm({ ...form, target_start_time: event.target.value })}
                />
              </Field>
              <Field label="Contract signing date">
                <input
                  type="date"
                  value={form.contract_signing_date}
                  onChange={(event) => setForm({ ...form, contract_signing_date: event.target.value })}
                />
              </Field>
              <Field label="Target contract month">
                <input
                  type="month"
                  value={form.target_contract_month}
                  onChange={(event) => setForm({ ...form, target_contract_month: event.target.value })}
                />
              </Field>
              <Field label={"Lead time h\u1ee3p \u0111\u1ed3ng (ng\u00e0y)"}>
                <input
                  type="number"
                  min="0"
                  value={form.contract_lead_time_days}
                  onChange={(event) => setForm({ ...form, contract_lead_time_days: event.target.value })}
                />
              </Field>
              <Field label={"Chu\u1ea9n b\u1ecb delivery (ng\u00e0y)"}>
                <input
                  type="number"
                  min="0"
                  value={form.delivery_prep_days}
                  onChange={(event) => setForm({ ...form, delivery_prep_days: event.target.value })}
                />
              </Field>
              <Field label={"M\u00f4 h\u00ecnh b\u00e1n \u01b0u ti\u00ean"}>
                <select value={form.sales_model_preference} onChange={(event) => setForm({ ...form, sales_model_preference: event.target.value })}>
                  <option value="">-</option>
                  {SALES_MODEL_OPTIONS.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={"Lo\u1ea1i nhu c\u1ea7u kh\u00e1ch h\u00e0ng"}>
                <select value={form.customer_need_type} onChange={(event) => setForm({ ...form, customer_need_type: event.target.value })}>
                  <option value="">-</option>
                  {CUSTOMER_NEED_OPTIONS.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={"Kh\u1ea3 n\u0103ng delivery"}>
                <select value={form.delivery_mode} onChange={(event) => setForm({ ...form, delivery_mode: event.target.value })}>
                  <option value="">-</option>
                  {DELIVERY_MODE_OPTIONS.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label={"\u0110\u01a1n gi\u00e1 onsite m\u1eb7c \u0111\u1ecbnh"}>
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "onsite_unit_price")}
                  onChange={(event) => updateMoneyField("onsite_unit_price", event.target.value)}
                />
              </Field>
              <Field label={"\u0110\u01a1n gi\u00e1 offshore m\u1eb7c \u0111\u1ecbnh"}>
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "offshore_unit_price")}
                  onChange={(event) => updateMoneyField("offshore_unit_price", event.target.value)}
                />
              </Field>
              <Field label="Expected onsite">
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "expected_revenue_onsite")}
                  onChange={(event) => updateMoneyField("expected_revenue_onsite", event.target.value)}
                />
              </Field>
              <Field label="Expected offshore">
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "expected_revenue_offshore")}
                  onChange={(event) => updateMoneyField("expected_revenue_offshore", event.target.value)}
                />
              </Field>
              <Field label="Actual onsite">
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "actual_revenue_onsite")}
                  onChange={(event) => updateMoneyField("actual_revenue_onsite", event.target.value)}
                />
              </Field>
              <Field label="Actual offshore">
                <input
                  type="number"
                  min="0"
                  value={getOpportunityMoneyValue(form, "actual_revenue_offshore")}
                  onChange={(event) => updateMoneyField("actual_revenue_offshore", event.target.value)}
                />
              </Field>
              <Field label={"Gi\u1ea3 \u0111\u1ecbnh th\u01b0\u01a1ng m\u1ea1i"} full>
                <textarea
                  rows="4"
                  value={form.planning_assumptions}
                  onChange={(event) => setForm({ ...form, planning_assumptions: event.target.value })}
                />
              </Field>
              <Field label={"Th\u00f4ng tin c\u1ea7n x\u00e1c minh"} full>
                <textarea
                  rows="4"
                  value={form.planning_questions}
                  onChange={(event) => setForm({ ...form, planning_questions: event.target.value })}
                />
              </Field>
              <Field label={"Ghi ch\u00fa forecast b\u1ed5 sung"} full>
                <textarea rows="3" value={form.forecast_note} onChange={(event) => setForm({ ...form, forecast_note: event.target.value })} />
              </Field>
            </div>
          </div>
        ) : null}

        {activeTab === "stakeholders" ? (
          <div className="opportunity-tab-layout">
            <div className="stakeholder-editor full">
              <div className="subtasks-header stakeholder-editor-header">
                <div>
                  <h4>{"Ng\u01b0\u1eddi li\u00ean quan"}</h4>
                  <p>{"Ph\u00e2n c\u00f4ng ai tham gia c\u01a1 h\u1ed9i n\u00e0y, ch\u1ecbu tr\u00e1ch nhi\u1ec7m g\u00ec v\u00e0 c\u1ea7n action v\u00e0o th\u1eddi \u0111i\u1ec3m n\u00e0o."}</p>
                </div>
                <button className="soft-button" type="button" onClick={addStakeholder}>
                  <Plus size={16} />
                  {"Th\u00eam ng\u01b0\u1eddi li\u00ean quan"}
                </button>
              </div>
              {form.stakeholders?.length ? (
                <div className="stakeholder-list">
                  {form.stakeholders.map((item, index) => (
                    <div key={item.id || `stakeholder-${index}`} className="stakeholder-card">
                      <div className="form-grid stakeholder-grid">
                        <Field label={"T\u00ean"}>
                          <SearchablePersonField
                            role={item.party_type === "Khách hàng" ? "pic" : "owner"}
                            value={item.person_name}
                            onChange={(value) => updateStakeholder(index, { person_name: value })}
                            placeholder={"T\u00ecm ng\u01b0\u1eddi..."}
                          />
                        </Field>
                        <Field label={"Lo\u1ea1i"}>
                          <select
                            value={item.stakeholder_type}
                            onChange={(event) => updateStakeholder(index, { stakeholder_type: event.target.value })}
                          >
                            {STAKEHOLDER_TYPES.map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        </Field>
                        <Field label={"Thu\u1ed9c b\u00ean"}>
                          <select value={item.party_type} onChange={(event) => updateStakeholder(index, { party_type: event.target.value })}>
                            {STAKEHOLDER_PARTIES.map((option) => (
                              <option key={option} value={option}>
                                {option}
                              </option>
                            ))}
                          </select>
                        </Field>
                        <Field label={"Vai tr\u00f2 trong c\u01a1 h\u1ed9i"}>
                          <input value={item.role_title} onChange={(event) => updateStakeholder(index, { role_title: event.target.value })} />
                        </Field>
                        <Field label={"Giai \u0111o\u1ea1n tham gia"}>
                          <input
                            value={item.involvement_stage}
                            onChange={(event) => updateStakeholder(index, { involvement_stage: event.target.value })}
                          />
                        </Field>
                        <Field label={"M\u1ed1c action"}>
                          <input
                            type="date"
                            value={item.action_deadline}
                            onChange={(event) => updateStakeholder(index, { action_deadline: event.target.value })}
                          />
                        </Field>
                        <Field label={"Tr\u00e1ch nhi\u1ec7m ch\u00ednh"} full>
                          <textarea
                            rows="2"
                            value={item.responsibility}
                            onChange={(event) => updateStakeholder(index, { responsibility: event.target.value })}
                          />
                        </Field>
                        <Field label={"Ghi ch\u00fa / k\u1ebft qu\u1ea3 mong \u0111\u1ee3i"} full>
                          <textarea rows="2" value={item.note} onChange={(event) => updateStakeholder(index, { note: event.target.value })} />
                        </Field>
                      </div>
                      <div className="subtask-actions">
                        <button className="ghost-button danger-button" type="button" onClick={() => removeStakeholder(index)}>
                          <Trash2 size={14} />
                          {"X\u00f3a"}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <InlineState
                  title={"Ch\u01b0a c\u00f3 ng\u01b0\u1eddi li\u00ean quan"}
                  body={"Th\u00eam AM, Delivery Lead, External PIC ho\u1eb7c ng\u01b0\u1eddi h\u1ed7 tr\u1ee3 \u0111\u1ec3 AI ph\u00e2n r\u00e3 ai l\u00e0m g\u00ec v\u00e0 l\u00e0m khi n\u00e0o."}
                  compact
                />
              )}
            </div>
          </div>
        ) : null}
      </div>

      <FormActions submitting={submitting} onCancel={onCancel} className="opportunity-form-actions" />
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

function TaskForm({
  bootstrap,
  stageNames = [],
  stageStatuses = [],
  initialData = null,
  onCancel,
  onDelete,
  onSubmit,
  onDirtyChange,
  formId = "task-form",
}) {
  const { t } = useI18n();
  const [form, setForm] = useState(buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses));
  const [submitting, setSubmitting] = useState(false);
  const initialSnapshotRef = useRef(
    JSON.stringify(buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses)),
  );

  useEffect(() => {
    const nextForm = buildTaskFormState(initialData, bootstrap, stageNames, stageStatuses);
    initialSnapshotRef.current = JSON.stringify(nextForm);
    setForm(nextForm);
    onDirtyChange?.(false);
  }, [initialData, bootstrap, stageNames, stageStatuses, onDirtyChange]);

  useEffect(() => {
    onDirtyChange?.(JSON.stringify(form) !== initialSnapshotRef.current);
  }, [form, onDirtyChange]);

  const subtasks = Array.isArray(form.subtasks) ? form.subtasks : [];

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await onSubmit(form);
    } finally {
      setSubmitting(false);
    }
  }

  function updateSubtask(index, patch) {
    setForm((current) => ({
      ...current,
      subtasks: (Array.isArray(current.subtasks) ? current.subtasks : []).map((subtask, itemIndex) =>
        itemIndex === index ? { ...subtask, ...patch } : subtask,
      ),
    }));
  }

  function addSubtask() {
    setForm((current) => ({
      ...current,
      subtasks: [...(Array.isArray(current.subtasks) ? current.subtasks : []), createEmptySubtask()],
    }));
  }

  function removeSubtask(index) {
    setForm((current) => ({
      ...current,
      subtasks: (Array.isArray(current.subtasks) ? current.subtasks : []).filter((_, itemIndex) => itemIndex !== index),
    }));
  }

  return (
    <form id={formId} className="form-grid" onSubmit={handleSubmit}>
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
        <SearchablePersonField
          role="owner"
          value={form.owner_name}
          onChange={(value) => setForm({ ...form, owner_name: value })}
          placeholder="Search owner..."
        />
      </Field>
      <Field label={t("task.form.pic")}>
        <SearchablePersonField
          role="pic"
          value={form.pic_name}
          onChange={(value) => setForm({ ...form, pic_name: value })}
          placeholder="Search PIC..."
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
      <Field label={t("task.form.subtasks")} full>
        <div className="subtasks-panel">
          <div className="subtasks-header">
            <p>{t("task.form.subtasksHint")}</p>
            <button className="soft-button" type="button" onClick={addSubtask}>
              <Plus size={16} />
              {t("task.form.addSubtask")}
            </button>
          </div>
          {subtasks.length ? (
            <div className="subtasks-list">
              {subtasks.map((subtask, index) => (
                <div key={subtask.id || `new-${index}`} className="subtask-card">
                  <div className="subtask-grid">
                    <label className="subtask-field">
                      <span>{t("task.form.subtaskName")}</span>
                      <input
                        value={subtask.title}
                        onChange={(event) => updateSubtask(index, { title: event.target.value })}
                      />
                    </label>
                    <label className="subtask-field">
                      <span>{t("task.form.subtaskPic")}</span>
                      <SearchablePersonField
                        role="pic"
                        value={subtask.pic_name}
                        onChange={(value) => updateSubtask(index, { pic_name: value })}
                        placeholder="Search PIC..."
                      />
                    </label>
                    <label className="subtask-field">
                      <span>{t("task.form.subtaskDeadline")}</span>
                      <input
                        type="date"
                        value={subtask.deadline}
                        onChange={(event) => updateSubtask(index, { deadline: event.target.value })}
                      />
                    </label>
                    <button
                      className="icon-button tiny-icon-button danger-tiny-button subtask-remove"
                      type="button"
                      onClick={() => removeSubtask(index)}
                      aria-label={t("task.form.removeSubtask")}
                      title={t("task.form.removeSubtask")}
                    >
                      <Trash2 size={14} />
                    </button>
                    <label className="subtask-field subtask-note">
                      <span>{t("task.form.subtaskNote")}</span>
                      <textarea
                        rows="2"
                        value={subtask.note}
                        onChange={(event) => updateSubtask(index, { note: event.target.value })}
                      />
                    </label>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="subtasks-empty">{t("task.form.subtasksHint")}</div>
          )}
        </div>
      </Field>
      <Field label={t("common.attachments")} full>
        <AttachmentPanel entityType="task" entityId={initialData?.id || null} />
      </Field>
      <FormActions submitting={submitting} onCancel={onCancel}>
        {initialData?.id && onDelete ? (
          <button className="ghost-button danger-button" type="button" onClick={onDelete}>
            <Trash2 size={15} />
            {t("common.delete")}
          </button>
        ) : null}
      </FormActions>
    </form>
  );
}

function FormActions({ submitting, onCancel, className = "", children = null }) {
  const { t } = useI18n();
  return (
    <div className={`form-actions full ${className}`.trim()}>
      {children ? <div className="form-actions-leading">{children}</div> : null}
      <div className="form-actions-trailing">
        <button className="ghost-button" type="button" onClick={onCancel}>
          {t("common.cancel")}
        </button>
        <button className="primary-button" type="submit" disabled={submitting}>
          {submitting ? `${t("common.save")}...` : t("common.save")}
        </button>
      </div>
    </div>
  );
}

function Modal({ open, title, onClose, children, dirty = false, formId = "" }) {
  const { t } = useI18n();
  const [showUnsavedConfirm, setShowUnsavedConfirm] = useState(false);

  useEffect(() => {
    if (!open) {
      setShowUnsavedConfirm(false);
    }
  }, [open]);

  function requestClose() {
    if (dirty) {
      setShowUnsavedConfirm(true);
      return;
    }
    onClose?.();
  }

  function handleSaveAndClose() {
    setShowUnsavedConfirm(false);
    if (!formId) {
      onClose?.();
      return;
    }
    const form = document.getElementById(formId);
    if (!form) {
      onClose?.();
      return;
    }
    form.requestSubmit();
  }

  if (!open) {
    return null;
  }
  return (
    <div className="modal-backdrop">
      <div className="modal-card" onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <div>
            <div className="section-eyebrow">Ellie Web</div>
            <h3>{title}</h3>
          </div>
          <button className="icon-button" type="button" onClick={requestClose} aria-label={t("modal.close")}>
            <X size={16} />
          </button>
        </div>
        {typeof children === "function" ? children({ requestClose }) : children}
        {showUnsavedConfirm ? (
          <div className="modal-confirm-backdrop" role="presentation">
            <div
              className="modal-confirm-card"
              role="alertdialog"
              aria-modal="true"
              aria-labelledby="modal-unsaved-title"
            >
              <h4 id="modal-unsaved-title">{t("modal.unsavedTitle")}</h4>
              <p>{t("modal.unsavedBody")}</p>
              <div className="modal-confirm-actions">
                <button className="ghost-button" type="button" onClick={() => setShowUnsavedConfirm(false)}>
                  {t("modal.continueEditing")}
                </button>
                <button
                  className="soft-button"
                  type="button"
                  onClick={() => {
                    setShowUnsavedConfirm(false);
                    onClose?.();
                  }}
                >
                  {t("modal.discardChanges")}
                </button>
                <button className="primary-button" type="button" onClick={handleSaveAndClose}>
                  {t("common.save")}
                </button>
              </div>
            </div>
          </div>
        ) : null}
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

function AttachmentPanel({ entityType, entityId }) {
  const { t } = useI18n();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(Boolean(entityId));
  const [working, setWorking] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    let isActive = true;
    if (!entityId) {
      setItems([]);
      setLoading(false);
      return () => {
        isActive = false;
      };
    }
    setLoading(true);
    api
      .getAttachments(entityType, entityId)
      .then((payload) => {
        if (isActive) {
          setItems(payload);
        }
      })
      .catch(() => {
        if (isActive) {
          setItems([]);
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
  }, [entityType, entityId]);

  async function handleUpload(event) {
    const file = event.target.files?.[0];
    if (!file || !entityId) {
      return;
    }
    setWorking(true);
    try {
      const payload = await api.uploadAttachment(entityType, entityId, file);
      setItems(payload.items || []);
    } finally {
      setWorking(false);
      event.target.value = "";
    }
  }

  async function handleDelete(attachmentId) {
    setWorking(true);
    try {
      await api.deleteAttachment(attachmentId);
      setItems((current) => current.filter((item) => item.id !== attachmentId));
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="attachments-panel">
      <div className="attachments-header">
        <div>
          <strong>{t("common.attachments")}</strong>
          <p>{entityId ? t("common.attachmentsHint") : t("common.uploadAfterSave")}</p>
        </div>
        <div className="attachments-actions">
          <input
            ref={inputRef}
            className="attachments-input"
            type="file"
            onChange={handleUpload}
            disabled={!entityId || working}
          />
          <button
            className="soft-button"
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={!entityId || working}
          >
            <Upload size={15} />
            {t("common.uploadFile")}
          </button>
        </div>
      </div>
      {loading ? (
        <div className="attachments-empty">{t("common.loading")}</div>
      ) : items.length ? (
        <div className="attachments-list">
          {items.map((item) => (
            <div key={item.id} className="attachment-row">
              <div className="attachment-copy">
                <span className="attachment-name">
                  <Paperclip size={14} />
                  {item.original_name}
                </span>
                <small>{formatFileSize(item.size_bytes)}</small>
              </div>
              <div className="master-actions">
                <a
                  className="ghost-button"
                  href={api.attachmentDownloadUrl(item.id)}
                  target="_blank"
                  rel="noreferrer"
                >
                  <Download size={15} />
                </a>
                <button
                  className="ghost-button danger-button"
                  type="button"
                  onClick={() => handleDelete(item.id)}
                  disabled={working}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="attachments-empty">{t("common.noAttachments")}</div>
      )}
    </div>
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
  const base = startOfMonth(minDate);
  const finish = endOfMonth(maxDate);

  const months = [];
  const boundaries = [];
  const monthStarts = buildTimelineMonthStarts(base, finish);
  const totalDays = inclusiveDaySpan(base, finish);
  const slotPct = 100 / totalDays;

  monthStarts.forEach((monthStart, monthIndex) => {
    const monthEnd = endOfMonth(monthStart);
    const startPct = dateToTimelinePercent(base, finish, monthStart, { align: "start" });
    const widthPct = inclusiveDaySpan(monthStart, monthEnd) * slotPct;
    const weeks = buildMonthWeekLayout(monthStart, monthEnd, base, finish, slotPct);
    months.push({
      key: `${monthStart.getFullYear()}-${monthStart.getMonth()}`,
      label: monthStart.toLocaleDateString(undefined, { month: "long" }),
      startPct,
      widthPct,
      weeks,
    });
    if (monthIndex > 0) {
      boundaries.push({
        key: `month-${monthIndex}`,
        pct: startPct,
        tone: "month",
      });
    }
    weeks.slice(1).forEach((week) => {
      boundaries.push({
        key: `week-${week.key}`,
        pct: week.startPct,
        tone: "week",
      });
    });
  });

  const rows = datedTasks.map((task) => {
      const start = task.parsedStart;
      const end = task.parsedEnd;
      const startSlot = dateToTimelineSlot(base, start);
      const endSlot = dateToTimelineSlot(base, end);
      const startPct = startSlot * slotPct;
      const widthPct = Math.max(slotPct, (endSlot - startSlot + 1) * slotPct);
      return {
        id: task.id,
        label: `${task.stage_name || "General"} | ${task.stage_status || "Open"}`,
        subtitle: `${task.pic_name || task.owner_name || "Unassigned"} | ${formatFriendlyDate(task.end_date || task.deadline)}`,
        caption: shortenTimelineCaption(task.title),
        fullCaption: task.title,
        status: task.manual_status || "Not Started",
        startSlot,
        endSlot,
        startPct,
        widthPct,
        slotPct,
        startDate: toDateInputValue(task.parsedStart),
        endDate: toDateInputValue(task.parsedEnd),
        task,
      };
    });

  const todayPct =
    today >= base && today <= finish
      ? dateToTimelinePercent(base, finish, today)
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

const DEFAULT_JPY_VND_RATE = 165;
const MONEY_CURRENCIES = ["JPY", "VND"];

function normalizeMoneyCurrency(value) {
  return String(value || "").toUpperCase() === "VND" ? "VND" : "JPY";
}

function safeExchangeRate(value) {
  const numeric = Number(value || DEFAULT_JPY_VND_RATE);
  if (!Number.isFinite(numeric) || numeric <= 0) {
    return DEFAULT_JPY_VND_RATE;
  }
  return Number(numeric.toFixed(2));
}

function roundMoneyNumber(value) {
  const numeric = Number(value || 0);
  if (!Number.isFinite(numeric)) {
    return 0;
  }
  return Number(numeric.toFixed(2));
}

function convertMoneyAmount(value, fromCurrency, toCurrency, exchangeRate) {
  const amount = roundMoneyNumber(value);
  if (!amount) {
    return 0;
  }
  const source = normalizeMoneyCurrency(fromCurrency);
  const target = normalizeMoneyCurrency(toCurrency);
  const rate = safeExchangeRate(exchangeRate);
  if (source === target) {
    return amount;
  }
  if (source === "JPY" && target === "VND") {
    return roundMoneyNumber(amount * rate);
  }
  if (source === "VND" && target === "JPY") {
    return roundMoneyNumber(amount / rate);
  }
  return amount;
}

function parseMoneyText(value, defaultCurrency = "JPY") {
  if (value === null || value === undefined || value === "") {
    return { amount: 0, currency: normalizeMoneyCurrency(defaultCurrency) };
  }
  if (typeof value === "number") {
    return { amount: roundMoneyNumber(value), currency: normalizeMoneyCurrency(defaultCurrency) };
  }
  const text = String(value || "").trim();
  if (!text) {
    return { amount: 0, currency: normalizeMoneyCurrency(defaultCurrency) };
  }
  const match = text.match(/^([+-]?[\d\s,]+(?:\.\d+)?)\s*([A-Za-z]{3})?$/);
  if (!match) {
    return { amount: roundMoneyNumber(text), currency: normalizeMoneyCurrency(defaultCurrency) };
  }
  return {
    amount: roundMoneyNumber(match[1].replace(/\s+/g, "").replace(/,/g, "")),
    currency: normalizeMoneyCurrency(match[2] || defaultCurrency),
  };
}

function resolveDualMoneyValue({
  jpyValue,
  vndValue,
  legacyValue,
  preferredCurrency = "JPY",
  legacyCurrency,
  exchangeRate = DEFAULT_JPY_VND_RATE,
}) {
  const normalizedRate = safeExchangeRate(exchangeRate);
  const directJpy = roundMoneyNumber(jpyValue);
  const directVnd = roundMoneyNumber(vndValue);
  if (directJpy || directVnd) {
    return {
      jpy: directJpy || convertMoneyAmount(directVnd, "VND", "JPY", normalizedRate),
      vnd: directVnd || convertMoneyAmount(directJpy, "JPY", "VND", normalizedRate),
    };
  }
  const parsed = parseMoneyText(legacyValue, legacyCurrency || preferredCurrency);
  if (!parsed.amount) {
    return { jpy: 0, vnd: 0 };
  }
  if (parsed.currency === "VND") {
    return {
      jpy: convertMoneyAmount(parsed.amount, "VND", "JPY", normalizedRate),
      vnd: parsed.amount,
    };
  }
  return {
    jpy: parsed.amount,
    vnd: convertMoneyAmount(parsed.amount, "JPY", "VND", normalizedRate),
  };
}

function getOpportunityMoneyValue(form, baseKey) {
  const suffix = normalizeMoneyCurrency(form.money_currency).toLowerCase();
  return roundMoneyNumber(form?.[`${baseKey}_${suffix}`] || 0);
}

function formatMoneyValueForPayload(value, currency) {
  const amount = roundMoneyNumber(value);
  if (!amount) {
    return "";
  }
  const formatted =
    Math.abs(amount - Math.round(amount)) < 0.000001
      ? Math.round(amount).toLocaleString("en-US")
      : amount.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
  return `${formatted} ${normalizeMoneyCurrency(currency)}`;
}

function buildOpportunityFormState(initialData, bootstrap) {
  const exchangeRate = safeExchangeRate(initialData?.exchange_rate_jpy_vnd || bootstrap?.system_settings?.jpy_vnd_rate || DEFAULT_JPY_VND_RATE);
  const moneyCurrency = normalizeMoneyCurrency(initialData?.money_currency || "JPY");
  const expectedCurrency = parseMoneyText(initialData?.expected_revenue, moneyCurrency).currency;
  const expectedTotal = resolveDualMoneyValue({
    jpyValue: initialData?.expected_revenue_jpy,
    vndValue: initialData?.expected_revenue_vnd,
    legacyValue: initialData?.expected_revenue,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  const planningTarget = resolveDualMoneyValue({
    jpyValue: initialData?.planning_target_revenue_jpy,
    vndValue: initialData?.planning_target_revenue_vnd,
    legacyValue: initialData?.planning_target_revenue,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  const expectedOnsite = resolveDualMoneyValue({
    jpyValue: initialData?.expected_revenue_onsite_jpy,
    vndValue: initialData?.expected_revenue_onsite_vnd,
    legacyValue: initialData?.expected_revenue_onsite,
    preferredCurrency: expectedCurrency,
    exchangeRate,
  });
  const expectedOffshore = resolveDualMoneyValue({
    jpyValue: initialData?.expected_revenue_offshore_jpy,
    vndValue: initialData?.expected_revenue_offshore_vnd,
    legacyValue: initialData?.expected_revenue_offshore,
    preferredCurrency: expectedCurrency,
    exchangeRate,
  });
  const actualOnsite = resolveDualMoneyValue({
    jpyValue: initialData?.actual_revenue_onsite_jpy,
    vndValue: initialData?.actual_revenue_onsite_vnd,
    legacyValue: initialData?.actual_revenue_onsite,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  const actualOffshore = resolveDualMoneyValue({
    jpyValue: initialData?.actual_revenue_offshore_jpy,
    vndValue: initialData?.actual_revenue_offshore_vnd,
    legacyValue: initialData?.actual_revenue_offshore,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  const onsiteUnitPrice = resolveDualMoneyValue({
    jpyValue: initialData?.onsite_unit_price_jpy,
    vndValue: initialData?.onsite_unit_price_vnd,
    legacyValue: initialData?.onsite_unit_price ?? 900000,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  const offshoreUnitPrice = resolveDualMoneyValue({
    jpyValue: initialData?.offshore_unit_price_jpy,
    vndValue: initialData?.offshore_unit_price_vnd,
    legacyValue: initialData?.offshore_unit_price ?? 450000,
    preferredCurrency: moneyCurrency,
    exchangeRate,
  });
  return {
    title: initialData?.title || "",
    customer_id: initialData?.customer_id ? String(initialData.customer_id) : "",
    department_name: initialData?.department_name || "",
    external_pic_name: initialData?.external_pic_name || "",
    pipeline_status: initialData?.pipeline_status || bootstrap?.pipeline_statuses?.[0] || "",
    priority_stage: initialData?.priority_stage || bootstrap?.priority_stages?.[0] || "",
    money_currency: moneyCurrency,
    exchange_rate_jpy_vnd: exchangeRate,
    expected_revenue_jpy: expectedTotal.jpy,
    expected_revenue_vnd: expectedTotal.vnd,
    target_start_time: formatDateInput(initialData?.target_start_time),
    forecast_certainty: initialData?.forecast_certainty || "",
    contract_signing_date: formatDateInput(initialData?.contract_signing_date),
    target_contract_month: initialData?.target_contract_month || "",
    expected_revenue_onsite_jpy: expectedOnsite.jpy,
    expected_revenue_onsite_vnd: expectedOnsite.vnd,
    expected_revenue_offshore_jpy: expectedOffshore.jpy,
    expected_revenue_offshore_vnd: expectedOffshore.vnd,
    actual_revenue_onsite_jpy: actualOnsite.jpy,
    actual_revenue_onsite_vnd: actualOnsite.vnd,
    actual_revenue_offshore_jpy: actualOffshore.jpy,
    actual_revenue_offshore_vnd: actualOffshore.vnd,
    forecast_note: initialData?.forecast_note || "",
    planning_target_revenue_jpy: planningTarget.jpy,
    planning_target_revenue_vnd: planningTarget.vnd,
    planning_target_quarter: initialData?.planning_target_quarter || "",
    planning_fiscal_year: initialData?.planning_fiscal_year || "",
    planning_target_start_date: formatDateInput(initialData?.planning_target_start_date),
    planning_target_end_date: formatDateInput(initialData?.planning_target_end_date),
    contract_lead_time_days: initialData?.contract_lead_time_days ?? 14,
    delivery_prep_days: initialData?.delivery_prep_days ?? 14,
    onsite_unit_price_jpy: onsiteUnitPrice.jpy,
    onsite_unit_price_vnd: onsiteUnitPrice.vnd,
    offshore_unit_price_jpy: offshoreUnitPrice.jpy,
    offshore_unit_price_vnd: offshoreUnitPrice.vnd,
    sales_model_preference: initialData?.sales_model_preference || "",
    customer_need_type: initialData?.customer_need_type || "",
    delivery_mode: initialData?.delivery_mode || "",
    planning_assumptions: initialData?.planning_assumptions || "",
    planning_questions: initialData?.planning_questions || "",
    stakeholders: (initialData?.stakeholders || []).length
      ? initialData.stakeholders.map((item) => ({
          id: item?.id ?? null,
          person_name: item?.person_name || "",
          stakeholder_type: item?.stakeholder_type || STAKEHOLDER_TYPES[0],
          party_type: item?.party_type || STAKEHOLDER_PARTIES[0],
          role_title: item?.role_title || "",
          responsibility: item?.responsibility || "",
          involvement_stage: item?.involvement_stage || "",
          action_deadline: formatDateInput(item?.action_deadline),
          note: item?.note || "",
        }))
      : initialData?.external_pic_name
        ? [
            {
              ...createEmptyStakeholder(),
              person_name: initialData.external_pic_name,
              stakeholder_type: "External PIC",
              party_type: "Khách hàng",
              role_title: "Đầu mối khách hàng",
            },
          ]
        : [],
    detail: initialData?.detail || "",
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
    subtasks: normalizeSubtasksForForm(initialData?.subtasks),
  };
}

function buildTaskUpdatePayload(task, patch = {}) {
  const nextEndDate = patch.end_date ?? formatDateInput(task.end_date || task.deadline);
  const subtasks = patch.subtasks ?? normalizeSubtasksForPayload(task.subtasks);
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
    ...(subtasks !== undefined ? { subtasks } : {}),
  };
}

function createEmptySubtask() {
  return {
    id: null,
    title: "",
    pic_name: "",
    deadline: "",
    note: "",
  };
}

function normalizeSubtasksForForm(subtasks) {
  return (subtasks || []).map((item) => ({
    id: item?.id ?? null,
    title: item?.title || "",
    pic_name: item?.pic_name || "",
    deadline: formatDateInput(item?.deadline),
    note: item?.note || "",
  }));
}

function normalizeSubtasksForPayload(subtasks) {
  if (subtasks === undefined) {
    return undefined;
  }
  return (subtasks || []).map((item) => ({
    ...(item?.id ? { id: item.id } : {}),
    title: item?.title || "",
    pic_name: item?.pic_name || "",
    deadline: formatDateInput(item?.deadline),
    note: item?.note || "",
  }));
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
  if (typeof value === "string") {
    const localDateMatch = value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (localDateMatch) {
      const [, year, month, day] = localDateMatch;
      return new Date(Number(year), Number(month) - 1, Number(day));
    }
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed;
}

function toDateInputValue(date) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) {
    return "";
  }
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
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
  if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return value;
  }
  const parsed = parseDate(value);
  if (!parsed) {
    return "";
  }
  return toDateInputValue(parsed);
}

function formatExpectedRevenue(value) {
  return formatExpectedRevenueInput(value) || value || "";
}

function formatFileSize(value) {
  const size = Number(value || 0);
  if (!size) {
    return "0 B";
  }
  if (size < 1024) {
    return `${size} B`;
  }
  if (size < 1024 * 1024) {
    return `${(size / 1024).toFixed(1)} KB`;
  }
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function formatExpectedRevenueInput(value) {
  const text = String(value || "").trim();
  if (!text) {
    return "";
  }
  const match = text.match(/^([+-]?[\d\s,]+(?:\.\d+)?)\s*([A-Za-z$€¥₫đĐ]{0,8})$/);
  if (!match) {
    return text;
  }
  let [, numberPart, currencyPart] = match;
  numberPart = numberPart.replace(/\s+/g, "").replace(/,/g, "");
  if ((numberPart.match(/\./g) || []).length > 1) {
    return text;
  }
  let sign = "";
  if (numberPart.startsWith("+") || numberPart.startsWith("-")) {
    sign = numberPart[0];
    numberPart = numberPart.slice(1);
  }
  if (!numberPart) {
    return text;
  }
  const [whole, fractional = ""] = numberPart.split(".");
  if (!/^\d+$/.test(whole) || (fractional && !/^\d+$/.test(fractional))) {
    return text;
  }
  const formattedWhole = Number.parseInt(whole, 10).toLocaleString("en-US");
  const normalized = `${sign}${formattedWhole}${fractional ? `.${fractional}` : ""}`;
  return `${normalized}${currencyPart ? ` ${currencyPart.toUpperCase()}` : ""}`;
}

function draftSlotsToTimelineRange(baseDate, finishDate, draft) {
  const start = parseDate(baseDate);
  const end = parseDate(finishDate);
  if (!start || !end) {
    return { startDate: "", endDate: "" };
  }
  const totalSlots = Math.max(1, inclusiveDaySpan(start, end));
  const startSlot = clamp(draft.startSlot, 0, totalSlots - 1);
  const endSlot = clamp(draft.endSlot, startSlot, totalSlots - 1);
  return {
    startDate: toDateInputValue(slotIndexToDate(start, startSlot)),
    endDate: toDateInputValue(slotIndexToDate(start, endSlot)),
  };
}

function percentToTimelineStartDate(baseDate, finishDate, percent) {
  const start = parseDate(baseDate);
  const end = parseDate(finishDate);
  if (!start || !end) {
    return "";
  }
  const slotIndex = percentToSlotIndex(percent, start, end);
  return toDateInputValue(slotIndexToDate(start, slotIndex));
}

function percentToTimelineEndDate(baseDate, finishDate, percent) {
  const start = parseDate(baseDate);
  const end = parseDate(finishDate);
  if (!start || !end) {
    return "";
  }
  const totalSlots = Math.max(1, inclusiveDaySpan(start, end));
  const slotPct = 100 / totalSlots;
  const normalized = clamp(percent - 0.0001, 0, 100);
  const slotIndex = Math.max(0, Math.ceil(normalized / slotPct) - 1);
  return toDateInputValue(slotIndexToDate(start, slotIndex));
}

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function buildTimelineMonthStarts(baseDate, finishDate) {
  const monthStarts = [];
  const cursor = startOfMonth(baseDate);
  while (cursor <= finishDate) {
    monthStarts.push(new Date(cursor));
    cursor.setMonth(cursor.getMonth() + 1);
  }
  return monthStarts;
}

function buildMonthWeekLayout(monthStart, monthEnd, baseDate, finishDate, slotPct) {
  const bucketStarts = [1, 8, 15, 22];
  return bucketStarts
    .map((startDay, index) => {
      if (startDay > monthEnd.getDate()) {
        return null;
      }
      const weekStart = new Date(monthStart.getFullYear(), monthStart.getMonth(), startDay);
      const nominalEnd = index < 3 ? startDay + 6 : monthEnd.getDate();
      const weekEnd = new Date(
        monthStart.getFullYear(),
        monthStart.getMonth(),
        Math.min(monthEnd.getDate(), nominalEnd),
      );
      return {
        key: `${monthStart.getFullYear()}-${monthStart.getMonth()}-w${index + 1}`,
        label: `Week ${index + 1}`,
        widthPct: inclusiveDaySpan(weekStart, weekEnd) * slotPct,
        startPct: dateToTimelinePercent(baseDate, finishDate, weekStart, { align: "start" }),
      };
    })
    .filter(Boolean);
}

function dateToTimelineSlot(baseDate, value) {
  return clamp(differenceInDays(baseDate, value), 0, Number.MAX_SAFE_INTEGER);
}

function dateToTimelinePercent(baseDate, finishDate, value, options = {}) {
  const totalDays = inclusiveDaySpan(baseDate, finishDate);
  if (!totalDays) {
    return null;
  }
  const slotIndex = dateToTimelineSlot(baseDate, value);
  const align = options.align || "center";
  const offset = align === "start" ? 0 : 0.5;
  return ((slotIndex + offset) / totalDays) * 100;
}

function percentToSlotIndex(percent, baseDate, finishDate) {
  const totalSlots = Math.max(1, inclusiveDaySpan(baseDate, finishDate));
  const slotPct = 100 / totalSlots;
  return clamp(Math.round(clamp(percent, 0, 100) / slotPct), 0, totalSlots);
}

function slotIndexToDate(baseDate, slotIndex) {
  const safeIndex = clamp(slotIndex, 0, Number.MAX_SAFE_INTEGER);
  return addDays(baseDate, safeIndex);
}

function shortenTimelineCaption(value) {
  const words = (value || "").trim().split(/\s+/).filter(Boolean);
  if (words.length <= 3) {
    return words.join(" ");
  }
  return `${words.slice(0, 3).join(" ")}...`;
}

function snapToSlot(value, slotPct) {
  if (!slotPct) {
    return value;
  }
  return Math.round(value / slotPct) * slotPct;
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
