import { useEffect, useMemo, useRef, useState } from "react";
import { Brain, GitBranch, LoaderCircle, Plus, Sparkles, Upload } from "lucide-react";
import { api } from "./api";

export function SearchablePersonField({ role = "pic", value, onChange, placeholder = "Search people..." }) {
  const [query, setQuery] = useState(value || "");
  const [options, setOptions] = useState([]);
  const [open, setOpen] = useState(false);
  const boxRef = useRef(null);

  useEffect(() => {
    setQuery(value || "");
  }, [value]);

  useEffect(() => {
    let active = true;
    const handle = window.setTimeout(() => {
      api.searchPeople(query, role).then((items) => {
        if (active) {
          setOptions(items);
        }
      }).catch(() => {
        if (active) {
          setOptions([]);
        }
      });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(handle);
    };
  }, [query, role]);

  useEffect(() => {
    function handlePointer(event) {
      if (!boxRef.current?.contains(event.target)) {
        setOpen(false);
      }
    }
    window.addEventListener("pointerdown", handlePointer);
    return () => window.removeEventListener("pointerdown", handlePointer);
  }, []);

  return (
    <div className="searchable-person" ref={boxRef}>
      <input
        value={query}
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          onChange(event.target.value);
          setOpen(true);
        }}
      />
      {open && options.length ? (
        <div className="person-dropdown">
          {options.map((option) => (
            <button
              key={`${option.user_type}-${option.id}`}
              type="button"
              className="person-option"
              onClick={() => {
                onChange(option.display_name);
                setQuery(option.display_name);
                setOpen(false);
              }}
            >
              <strong>{option.display_name}</strong>
              <span>{option.user_type === "external_pic" ? "External PIC" : "Internal"}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function AIAssistPanel({ context = "", getValue, onApply, onError }) {
  const [mode, setMode] = useState("polish");
  const [working, setWorking] = useState(false);
  const [preview, setPreview] = useState("");
  const actions = {
    polish: api.aiPolish,
    summarize: api.aiSummarize,
    nextAction: api.aiNextAction,
  };

  async function runAction(nextMode) {
    setMode(nextMode);
    setWorking(true);
    try {
      const payload = await actions[nextMode]({ text: getValue(), context });
      setPreview(payload.result || "");
    } catch (error) {
      onError?.(error.message);
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className="ai-assist-panel">
      <div className="ai-assist-actions">
        <button type="button" className="ghost-button" onClick={() => runAction("polish")} disabled={working}>
          <Sparkles size={15} />
          Polish
        </button>
        <button type="button" className="ghost-button" onClick={() => runAction("summarize")} disabled={working}>
          <Brain size={15} />
          Summarize
        </button>
        <button type="button" className="ghost-button" onClick={() => runAction("nextAction")} disabled={working}>
          <GitBranch size={15} />
          Next action
        </button>
      </div>
      {working ? (
        <div className="ai-assist-preview"><LoaderCircle className="spin" size={16} /> Generating...</div>
      ) : preview ? (
        <div className="ai-assist-preview">
          <div className="ai-assist-preview-copy">{preview}</div>
          <button type="button" className="soft-button" onClick={() => onApply(preview, mode)}>Apply</button>
        </div>
      ) : null}
    </div>
  );
}

function formatCurrency(value) {
  return Number(value || 0).toLocaleString("en-US");
}

function shortMonth(monthKey) {
  if (!monthKey) return "";
  const [year, month] = monthKey.split("-");
  return `${month}/${year.slice(-2)}`;
}

export function ForecastDashboardPanel({ data, filters, onFilterChange, customers = [], onRecordSelect }) {
  const series = data?.series || [];
  const [hoveredMonth, setHoveredMonth] = useState(null);
  const maxValue = useMemo(
    () => Math.max(1, ...series.flatMap((item) => [item.target, item.actual, item.expected].map((value) => Number(value || 0)))),
    [series],
  );

  return (
    <section className="forecast-panel">
      <div className="forecast-toolbar">
        <select value={filters.member} onChange={(event) => onFilterChange({ member: event.target.value })}>
          <option value="">All members</option>
          {(data?.members || []).map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
        <select value={filters.customer_id} onChange={(event) => onFilterChange({ customer_id: event.target.value })}>
          <option value="">All customers</option>
          {customers.map((item) => <option key={item.id} value={String(item.id)}>{item.name}</option>)}
        </select>
        <select value={filters.certainty} onChange={(event) => onFilterChange({ certainty: event.target.value })}>
          <option value="">All certainty</option>
          {["Contract", "KT1", "KT2", "KT3", "TT", "Unseen"].map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
        <select value={filters.rev_type} onChange={(event) => onFilterChange({ rev_type: event.target.value })}>
          <option value="">All rev type</option>
          {["Onsite", "Offshore"].map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
        <input
          value={filters.keyword}
          onChange={(event) => onFilterChange({ keyword: event.target.value })}
          placeholder="Search forecast..."
        />
      </div>

      <div className="forecast-metric-row">
        <div className="forecast-mini-card">
          <span>Onsite</span>
          <strong>{formatCurrency(data?.rev_split?.onsite)}</strong>
        </div>
        <div className="forecast-mini-card">
          <span>Offshore</span>
          <strong>{formatCurrency(data?.rev_split?.offshore)}</strong>
        </div>
        <div className="forecast-mini-card">
          <span>Total</span>
          <strong>{formatCurrency(data?.rev_split?.total)}</strong>
        </div>
      </div>

      <div className="forecast-certainty-grid">
        {Object.entries(data?.certainty_counts || {}).map(([key, value]) => (
          <div key={key} className="forecast-certainty-card">
            <span>{key}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>

      <div className="forecast-chart-legend">
        <div className="forecast-legend-item">
          <span className="forecast-legend-swatch target" />
          <span>Target</span>
        </div>
        <div className="forecast-legend-item">
          <span className="forecast-legend-swatch actual" />
          <span>Actual</span>
        </div>
        <div className="forecast-legend-item">
          <span className="forecast-legend-swatch expected" />
          <span>Expected</span>
        </div>
        <div className="forecast-legend-item">
          <span className="forecast-legend-swatch gap" />
          <span>Gap</span>
        </div>
      </div>

      <div className="forecast-chart-shell">
        <div
          className="forecast-chart-grid"
          style={{ gridTemplateColumns: `repeat(${Math.max(series.length, 1)}, minmax(84px, 1fr))` }}
        >
          {series.map((item) => (
            <div
              key={item.month_key}
              className="forecast-chart-col"
              onMouseEnter={() => setHoveredMonth(item.month_key)}
              onMouseLeave={() => setHoveredMonth((current) => (current === item.month_key ? null : current))}
            >
              {hoveredMonth === item.month_key ? (
                <div className="forecast-chart-tooltip">
                  <strong>{shortMonth(item.month_key)}</strong>
                  <span>Target: {formatCurrency(item.target)}</span>
                  <span>Actual: {formatCurrency(item.actual)}</span>
                  <span>Expected: {formatCurrency(item.expected)}</span>
                  <span>Gap: {formatCurrency(item.gap)}</span>
                </div>
              ) : null}
              <div className="forecast-chart-bars">
                <span className="bar target" style={{ height: `${(item.target / maxValue) * 100}%` }} />
                <span className="bar actual" style={{ height: `${(item.actual / maxValue) * 100}%` }} />
                <span className="bar expected" style={{ height: `${(item.expected / maxValue) * 100}%` }} />
                <span className={`bar gap ${item.gap < 0 ? "negative" : ""}`} style={{ height: `${(Math.abs(item.gap) / maxValue) * 100}%` }} />
              </div>
              <strong>{shortMonth(item.month_key)}</strong>
            </div>
          ))}
        </div>
      </div>

      <div className="forecast-table">
        <div className="forecast-table-head">
          <span>Project</span>
          <span>Customer</span>
          <span>Certainty</span>
          <span>Type</span>
          <span>Annual VND</span>
          <span>AM</span>
        </div>
        <div className="forecast-table-body">
          {(data?.records || []).map((row) => (
            <button key={row.id} type="button" className="forecast-table-row" onClick={() => onRecordSelect?.(row)}>
              <span>{row.project_name}</span>
              <span>{row.customer_name_cache || "-"}</span>
              <span>{row.certainty || "-"}</span>
              <span>{row.rev_type || "-"}</span>
              <span>{formatCurrency(row.annual_rev_vnd)}</span>
              <span>{row.am_name || "-"}</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

export function ForecastImportPanel({ onImported }) {
  const [file, setFile] = useState(null);
  const [sheetName, setSheetName] = useState("PTQAnh3");
  const [resetWorkspace, setResetWorkspace] = useState(true);
  const [preview, setPreview] = useState(null);
  const [working, setWorking] = useState(false);
  const featureDisabled = true;

  async function handlePreview() {
    if (!file || featureDisabled) return;
    setWorking(true);
    try {
      const payload = await api.previewForecastWorkbook(file, sheetName);
      setPreview(payload);
    } finally {
      setWorking(false);
    }
  }

  async function handleCommit() {
    if (!file || featureDisabled) return;
    setWorking(true);
    try {
      const payload = await api.commitForecastWorkbook(file, sheetName, resetWorkspace);
      setPreview(null);
      onImported?.(payload);
    } finally {
      setWorking(false);
    }
  }

  return (
    <section className={`forecast-import-panel${featureDisabled ? " is-disabled" : ""}`}>
      <div className="forecast-import-disabled-note">
        <strong>Temporarily unavailable</strong>
        <span>This feature is disabled for now, so all controls are shown in read-only mode.</span>
      </div>
      <div className="forecast-import-toolbar">
        <label className="ghost-button forecast-upload-button is-disabled" aria-disabled="true">
          <Upload size={15} />
          Choose workbook
          <input type="file" accept=".xlsx" disabled={featureDisabled} onChange={(event) => setFile(event.target.files?.[0] || null)} />
        </label>
        <div className="forecast-file-name">{file?.name || "No workbook selected"}</div>
        <input value={sheetName} disabled={featureDisabled} onChange={(event) => setSheetName(event.target.value)} placeholder="Sheet name" />
        <button type="button" className="ghost-button" onClick={handlePreview} disabled={featureDisabled || !file || working}>
          <Upload size={15} />
          Preview
        </button>
        <button type="button" className="primary-button" onClick={handleCommit} disabled={featureDisabled || !file || working}>
          <Upload size={15} />
          Replace workspace
        </button>
      </div>
      <label className="checkbox-row forecast-import-checkbox">
        <input
          type="checkbox"
          checked={resetWorkspace}
          disabled={featureDisabled}
          onChange={(event) => setResetWorkspace(event.target.checked)}
        />
        <span>Xóa toàn bộ dữ liệu hiện tại trước khi import workbook thật.</span>
      </label>
      {preview ? (
        <div className="forecast-import-preview">
          <strong>{preview.member_name} / {preview.sheet_name}</strong>
          <span>Rows: {preview.records_total}</span>
          <span>New: {preview.new_count}</span>
          <span>Update: {preview.update_count}</span>
          <span>Unmatched: {preview.unmatched_count}</span>
        </div>
      ) : null}
    </section>
  );
}

export function MindmapPanel({ entityType, entityId }) {
  const [graph, setGraph] = useState({ nodes: [], edges: [] });
  const [draft, setDraft] = useState({ label: "", node_type: "note" });
  const [linkSource, setLinkSource] = useState("");

  useEffect(() => {
    if (!entityId) return;
    api.getMindmap(entityType, entityId).then(setGraph).catch(() => setGraph({ nodes: [], edges: [] }));
  }, [entityType, entityId]);

  async function addNode() {
    if (!draft.label.trim()) return;
    const node = await api.createMindmapNode(entityType, entityId, {
      ...draft,
      x: 24 + graph.nodes.length * 18,
      y: 24 + graph.nodes.length * 24,
    });
    setGraph((current) => ({ ...current, nodes: [...current.nodes, node] }));
    setDraft({ label: "", node_type: "note" });
  }

  async function saveNode(nodeId, patch) {
    const node = await api.updateMindmapNode(nodeId, patch);
    setGraph((current) => ({ ...current, nodes: current.nodes.map((item) => item.id === nodeId ? node : item) }));
  }

  async function addEdge(targetId) {
    if (!linkSource || !targetId || Number(linkSource) === Number(targetId)) return;
    const edge = await api.createMindmapEdge(entityType, entityId, { source_node_id: Number(linkSource), target_node_id: Number(targetId) });
    setGraph((current) => ({ ...current, edges: [...current.edges, edge] }));
    setLinkSource("");
  }

  return (
    <section className="mindmap-panel">
      <div className="mindmap-toolbar">
        <input value={draft.label} onChange={(event) => setDraft((current) => ({ ...current, label: event.target.value }))} placeholder="New node" />
        <select value={draft.node_type} onChange={(event) => setDraft((current) => ({ ...current, node_type: event.target.value }))}>
          {["customer", "opportunity", "certainty", "stage", "task", "subtask", "note"].map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>
        <button type="button" className="ghost-button" onClick={addNode}>
          <Plus size={15} />
          Add node
        </button>
      </div>
      <div className="mindmap-canvas">
        <svg className="mindmap-edges" viewBox="0 0 800 420" preserveAspectRatio="none">
          {graph.edges.map((edge) => {
            const source = graph.nodes.find((node) => node.id === edge.source_node_id);
            const target = graph.nodes.find((node) => node.id === edge.target_node_id);
            if (!source || !target) return null;
            return (
              <line
                key={edge.id}
                x1={Number(source.x) + 70}
                y1={Number(source.y) + 24}
                x2={Number(target.x) + 70}
                y2={Number(target.y) + 24}
                stroke="currentColor"
                strokeWidth="2"
              />
            );
          })}
        </svg>
        {graph.nodes.map((node) => (
          <div key={node.id} className="mindmap-node" style={{ left: Number(node.x), top: Number(node.y) }}>
            <input value={node.label} onChange={(event) => saveNode(node.id, { label: event.target.value })} />
            <div className="mindmap-node-actions">
              <button type="button" className={linkSource === String(node.id) ? "soft-button" : "ghost-button"} onClick={() => setLinkSource(String(node.id))}>
                Link from
              </button>
              <button type="button" className="ghost-button" onClick={() => addEdge(node.id)}>Connect</button>
              <button type="button" className="ghost-button" onClick={() => api.deleteMindmapNode(node.id).then(() => setGraph((current) => ({ ...current, nodes: current.nodes.filter((item) => item.id !== node.id), edges: current.edges.filter((edge) => edge.source_node_id !== node.id && edge.target_node_id !== node.id) })))}>
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
