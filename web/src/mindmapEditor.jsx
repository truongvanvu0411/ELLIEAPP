import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Background,
  BaseEdge,
  Controls,
  EdgeLabelRenderer,
  getBezierPath,
  Handle,
  MarkerType,
  Position,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { hierarchy, tree as buildTree } from "d3-hierarchy";
import {
  Brain,
  ChevronLeft,
  ChevronRight,
  GitBranch,
  ListTodo,
  LoaderCircle,
  Maximize2,
  Plus,
  Redo2,
  Sparkles,
  Trash2,
  Undo2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api } from "./api";

const NODE_WIDTH = 220;
const ROOT_WIDTH = 260;
const NODE_HEIGHT = 128;
const ROOT_HEIGHT = 136;
const H_GAP = 360;
const V_GAP = 132;
const VIEW_CENTER = { x: 0, y: 0 };
const HISTORY_LIMIT = 10;
const KIND_OPTIONS = [
  "root",
  "topic",
  "goal",
  "metric",
  "assumption",
  "decision",
  "strategy",
  "plan",
  "action",
  "question",
  "risk",
  "fallback",
  "timeline",
  "owner",
  "customer",
  "opportunity",
  "certainty",
  "stage",
  "task",
  "subtask",
  "note",
];
const SIDE_OPTIONS = ["left", "right"];
const BRANCH_COLORS = ["#1D5AA6", "#F4B024", "#FF6D00", "#D92535", "#3EA971", "#7B88F0"];
const SMART_CREATE_STAKEHOLDER_TYPES = [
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

const DEFAULT_CONVERTED_TASK = {
  title: "",
  stage_name: "",
  stage_status: "",
  owner_name: "",
  pic_name: "",
  manual_status: "Not Started",
  priority: "Normal",
  start_date: "",
  deadline: "",
  date_reason: "",
  planning_anchor: "",
  next_action: "",
  description: "",
  latest_update_summary: "",
  subtasks: [],
};

function countPreviewItems(items = []) {
  let count = 0;
  function walk(list) {
    list.forEach((item) => {
      count += 1;
      if (Array.isArray(item?.children) && item.children.length) {
        walk(item.children);
      }
    });
  }
  walk(items);
  return count;
}

function collectPreviewKeys(items = []) {
  const keys = new Set();
  function walk(list) {
    list.forEach((item) => {
      if (item?.key) {
        keys.add(item.key);
      }
      if (Array.isArray(item?.children) && item.children.length) {
        walk(item.children);
      }
    });
  }
  walk(items);
  return keys;
}

function removePreviewItemAtPath(items = [], path = []) {
  if (!path.length) {
    return { items, removedItem: null };
  }
  const [index, ...rest] = path;
  if (index < 0 || index >= items.length) {
    return { items, removedItem: null };
  }
  if (!rest.length) {
    return {
      items: items.filter((_, itemIndex) => itemIndex !== index),
      removedItem: items[index],
    };
  }
  const target = items[index];
  const childResult = removePreviewItemAtPath(target?.children || [], rest);
  if (!childResult.removedItem) {
    return { items, removedItem: null };
  }
  return {
    items: items.map((item, itemIndex) =>
      itemIndex === index
        ? {
            ...item,
            children: childResult.items,
          }
        : item,
    ),
    removedItem: childResult.removedItem,
  };
}

function prettifyBreakdownKey(key) {
  const labels = {
    target_revenue: "Target revenue",
    target_window: "Target window",
    selling_window: "Commercial window",
    revenue_start: "Revenue start",
    revenue_window: "Revenue window",
    monthly_target: "Monthly target (revenue months)",
  };
  return labels[key] || key.replaceAll("_", " ");
}

function SmartCreateTargetBreakdown({ breakdown = {} }) {
  const patterns = breakdown?.patterns && typeof breakdown.patterns === "object" ? breakdown.patterns : null;
  const baseEntries = Object.entries(breakdown || {}).filter(
    ([key, value]) => key !== "patterns" && !Array.isArray(value) && key !== "warning",
  );
  const commercialMonths = Array.isArray(breakdown?.commercial_months) ? breakdown.commercial_months : [];
  const revenueMonths = Array.isArray(breakdown?.revenue_months) ? breakdown.revenue_months : [];
  return (
    <>
      <div className="mindmap-smart-metrics">
        {baseEntries.map(([key, value]) => (
          <div key={key} className="mindmap-smart-metric">
            <span>{prettifyBreakdownKey(key)}</span>
            <strong>{value || "-"}</strong>
          </div>
        ))}
      </div>
      {breakdown?.warning ? <div className="mindmap-smart-warning">{breakdown.warning}</div> : null}
      {commercialMonths.length || revenueMonths.length ? (
        <div className="mindmap-smart-month-groups">
          {commercialMonths.length ? (
            <div className="mindmap-smart-month-group">
              <div className="mindmap-smart-month-title">Commercial timeline</div>
              <div className="mindmap-smart-month-list">
                {commercialMonths.map((item) => (
                  <span key={`commercial-${item}`} className="mindmap-smart-month-chip">
                    {item}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
          {revenueMonths.length ? (
            <div className="mindmap-smart-month-group">
              <div className="mindmap-smart-month-title">Revenue-bearing months</div>
              <div className="mindmap-smart-month-list">
                {revenueMonths.map((item) => (
                  <span key={`revenue-${item}`} className="mindmap-smart-month-chip revenue">
                    {item}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
      {patterns ? (
        <div className="mindmap-smart-patterns">
          {patterns.only_onsite ? (
            <div className="mindmap-smart-pattern-card">
              <div className="mindmap-smart-pattern-title">{patterns.only_onsite.title || "Only onsite"}</div>
              <strong>{patterns.only_onsite.mm || "-"}</strong>
              <span>{patterns.only_onsite.amount || "-"}</span>
              {patterns.only_onsite.note ? <small>{patterns.only_onsite.note}</small> : null}
            </div>
          ) : null}
          {patterns.only_offshore ? (
            <div className="mindmap-smart-pattern-card">
              <div className="mindmap-smart-pattern-title">{patterns.only_offshore.title || "Only offshore"}</div>
              <strong>{patterns.only_offshore.mm || "-"}</strong>
              <span>{patterns.only_offshore.amount || "-"}</span>
              {patterns.only_offshore.note ? <small>{patterns.only_offshore.note}</small> : null}
            </div>
          ) : null}
          {patterns.combined ? (
            <div className="mindmap-smart-pattern-card mindmap-smart-pattern-card-combined">
              <div className="mindmap-smart-pattern-title">{patterns.combined.title || "Combine onsite - offshore"}</div>
              <strong>Onsite: {patterns.combined.onsite_mm || "-"}</strong>
              <span>{patterns.combined.onsite_amount || "-"}</span>
              <strong>Offshore: {patterns.combined.offshore_mm || "-"}</strong>
              <span>{patterns.combined.offshore_amount || "-"}</span>
              {patterns.combined.note ? <small>{patterns.combined.note}</small> : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </>
  );
}

function SmartCreatePreviewRow({ title, subtitle, details = [], onDelete, ariaLabel }) {
  return (
    <div className="mindmap-ai-preview-item">
      {typeof onDelete === "function" ? (
        <div className="mindmap-ai-preview-rail">
          <button className="mindmap-inline-delete" type="button" onClick={onDelete} aria-label={ariaLabel}>
            ×
          </button>
        </div>
      ) : null}
      <div className="mindmap-ai-preview-content">
        <strong>{title}</strong>
        {subtitle ? <span className="mindmap-ai-preview-subtitle">{subtitle}</span> : null}
        {details.filter(Boolean).length ? (
          <div className="mindmap-ai-preview-details">
            {details.filter(Boolean).map((detail, index) => (
              <span key={`${title || "detail"}-${index}`}>{detail}</span>
            ))}
          </div>
        ) : null}
      </div>
    </div>
  );
}

function SmartCreatePreviewTree({ items = [], level = 0, path = [], onDeleteItem }) {
  if (!items.length) {
    return null;
  }
  return (
    <div className={`mindmap-smart-tree mindmap-smart-tree-level-${Math.min(level, 4)}`}>
      {items.map((item, index) => (
        <div key={`${item.key || item.text || "node"}-${level}-${index}`} className="mindmap-smart-tree-item">
          <div className="mindmap-smart-tree-card">
            {typeof onDeleteItem === "function" ? (
              <button
                className="mindmap-inline-delete"
                type="button"
                onClick={() => onDeleteItem([...path, index])}
                aria-label={`Delete preview item ${item.text || "node"}`}
              >
                ×
              </button>
            ) : null}
            <strong>{item.text}</strong>
            {item.note ? <span>{item.note}</span> : null}
            <div className="mindmap-smart-tree-meta">
              {item.kind ? <small>{item.kind}</small> : null}
              {item.metadata?.owner_name ? <small>{item.metadata.owner_name}</small> : null}
              {item.metadata?.time_window ? <small>{item.metadata.time_window}</small> : null}
              {item.metadata?.expected_outcome ? <small>{item.metadata.expected_outcome}</small> : null}
              {item.metadata?.condition_label ? <small>{item.metadata.condition_label}</small> : null}
            </div>
          </div>
          {item.children?.length ? (
            <SmartCreatePreviewTree items={item.children} level={level + 1} path={[...path, index]} onDeleteItem={onDeleteItem} />
          ) : null}
        </div>
      ))}
    </div>
  );
}

function createNode(partial = {}) {
  return {
    id: partial.id || `node-${crypto.randomUUID()}`,
    parentId: partial.parentId ?? null,
    text: partial.text || "New topic",
    note: partial.note || "",
    kind: partial.kind || "topic",
    side: partial.side || "right",
    order: Number.isFinite(Number(partial.order)) ? Number(partial.order) : 0,
    collapsed: Boolean(partial.collapsed),
    width: Number(partial.width || 0) || NODE_WIDTH,
    offsetX: Number.isFinite(Number(partial.offsetX)) ? Number(partial.offsetX) : 0,
    offsetY: Number.isFinite(Number(partial.offsetY)) ? Number(partial.offsetY) : 0,
    metadata: partial.metadata && typeof partial.metadata === "object" ? { ...partial.metadata } : {},
  };
}

function createDefaultDocument(title = "Mindmap") {
  const rootId = `root-${crypto.randomUUID()}`;
  return {
    rootNodeId: rootId,
    nodes: [
      createNode({
        id: rootId,
        parentId: null,
        text: title,
        kind: "root",
        side: "right",
        order: 0,
        collapsed: false,
        width: ROOT_WIDTH,
      }),
    ],
    relations: [],
  };
}

function normalizeOrders(document) {
  const groups = new Map();
  document.nodes.forEach((node) => {
    const key = node.parentId || "__root__";
    if (!groups.has(key)) {
      groups.set(key, []);
    }
    groups.get(key).push(node);
  });
  const nextNodes = document.nodes.map((node) => ({ ...node }));
  groups.forEach((items) => {
    items
      .slice()
      .sort((a, b) => Number(a.order || 0) - Number(b.order || 0))
      .forEach((node, index) => {
        const match = nextNodes.find((item) => item.id === node.id);
        if (match) {
          match.order = index;
        }
      });
  });
  return { ...document, nodes: nextNodes };
}

function normalizeDocument(input, title = "Mindmap") {
  const fallback = createDefaultDocument(title);
  if (!input || !Array.isArray(input.nodes)) {
    return fallback;
  }
  const seen = new Set();
  const nodes = input.nodes
    .map((node, index) => createNode({ ...node, order: node?.order ?? index }))
    .filter((node) => {
      if (!node.id || seen.has(node.id)) {
        return false;
      }
      seen.add(node.id);
      return true;
    });
  let rootNodeId = input.rootNodeId;
  if (!rootNodeId || !nodes.some((node) => node.id === rootNodeId)) {
    const legacyRoot = nodes.find((node) => !node.parentId) || null;
    rootNodeId = legacyRoot?.id || fallback.rootNodeId;
  }
  if (!nodes.some((node) => node.id === rootNodeId)) {
    nodes.unshift(fallback.nodes[0]);
    rootNodeId = fallback.rootNodeId;
  }
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const fixedNodes = nodes.map((node) => {
    const nextNode = { ...node };
    if (node.id === rootNodeId) {
      nextNode.parentId = null;
      nextNode.kind = "root";
      nextNode.width = Number(node.width || ROOT_WIDTH) || ROOT_WIDTH;
    } else if (node.parentId && !byId.has(node.parentId)) {
      nextNode.parentId = rootNodeId;
    } else if (!node.parentId) {
      nextNode.parentId = rootNodeId;
    }
    return nextNode;
  });
  const relations = Array.isArray(input.relations)
    ? input.relations
        .filter((relation) => relation?.sourceId && relation?.targetId && relation.sourceId !== relation.targetId)
      .map((relation) => ({
          id: relation.id || `relation-${crypto.randomUUID()}`,
          sourceId: relation.sourceId,
          targetId: relation.targetId,
          label: relation.label || "",
          type: relation.type || "",
        }))
        .filter(
          (relation, index, array) =>
            array.findIndex(
              (item) =>
                item.sourceId === relation.sourceId &&
                item.targetId === relation.targetId &&
                item.label === relation.label,
            ) === index,
        )
    : [];
  return normalizeOrders({ rootNodeId, nodes: fixedNodes, relations });
}

function buildNodeMap(document) {
  return new Map(document.nodes.map((node) => [node.id, node]));
}

function buildChildrenMap(document) {
  const map = new Map();
  document.nodes.forEach((node) => {
    const key = node.parentId || "__root__";
    if (!map.has(key)) {
      map.set(key, []);
    }
    map.get(key).push(node);
  });
  map.forEach((items) => items.sort((a, b) => Number(a.order || 0) - Number(b.order || 0)));
  return map;
}

function collectDescendants(document, nodeId) {
  const childrenMap = buildChildrenMap(document);
  const descendants = new Set();
  const queue = [...(childrenMap.get(nodeId) || [])];
  while (queue.length) {
    const next = queue.shift();
    descendants.add(next.id);
    queue.push(...(childrenMap.get(next.id) || []));
  }
  return descendants;
}

function computeVisibleNodeIds(document) {
  const nodeMap = buildNodeMap(document);
  const childrenMap = buildChildrenMap(document);
  const visible = new Set();
  const queue = [document.rootNodeId];
  while (queue.length) {
    const nextId = queue.shift();
    if (!nextId || visible.has(nextId)) {
      continue;
    }
    visible.add(nextId);
    const node = nodeMap.get(nextId);
    if (!node || node.collapsed) {
      continue;
    }
    (childrenMap.get(nextId) || []).forEach((child) => queue.push(child.id));
  }
  return visible;
}

function buildOutline(document) {
  const nodeMap = buildNodeMap(document);
  const childrenMap = buildChildrenMap(document);
  function visit(nodeId) {
    const node = nodeMap.get(nodeId);
    if (!node) {
      return null;
    }
    return {
      node,
      children: (childrenMap.get(nodeId) || []).map((child) => visit(child.id)).filter(Boolean),
    };
  }
  return visit(document.rootNodeId);
}

function buildTreeBranch(document, side) {
  const nodeMap = buildNodeMap(document);
  const childrenMap = buildChildrenMap(document);
  const root = nodeMap.get(document.rootNodeId);
  if (!root) {
    return [];
  }
  function visit(node) {
    if (node.collapsed) {
      return { ...node, children: [] };
    }
    return {
      ...node,
      children: (childrenMap.get(node.id) || []).map((child) => visit(child)),
    };
  }
  const sideChildren = (childrenMap.get(document.rootNodeId) || []).filter((child) => (child.side || "right") === side);
  if (!sideChildren.length) {
    return [];
  }
  const pseudoRoot = {
    id: `pseudo-${side}`,
    text: side,
    children: sideChildren.map((child) => visit(child)),
  };
  const layout = buildTree().nodeSize([V_GAP, H_GAP]);
  const hierarchyRoot = hierarchy(pseudoRoot, (node) => node.children || []);
  layout(hierarchyRoot);
  return hierarchyRoot.descendants().filter((item) => item.data.id !== pseudoRoot.id);
}

function getNodeWidth(node) {
  if (!node) {
    return NODE_WIDTH;
  }
  if (node.kind === "root") {
    return Number(node.width || ROOT_WIDTH) || ROOT_WIDTH;
  }
  return Number(node.width || NODE_WIDTH) || NODE_WIDTH;
}

function getNodeHeight(node) {
  return node?.kind === "root" ? ROOT_HEIGHT : NODE_HEIGHT;
}

function getNodeCenter(node, position) {
  return {
    x: position.x + getNodeWidth(node) / 2,
    y: position.y + getNodeHeight(node) / 2,
  };
}

function buildBranchColorMap(document) {
  const childrenMap = buildChildrenMap(document);
  const colorMap = new Map([[document.rootNodeId, BRANCH_COLORS[0]]]);

  function assignBranch(nodeId, color) {
    colorMap.set(nodeId, color);
    (childrenMap.get(nodeId) || []).forEach((child) => assignBranch(child.id, color));
  }

  (childrenMap.get(document.rootNodeId) || []).forEach((child, index) => {
    assignBranch(child.id, BRANCH_COLORS[index % BRANCH_COLORS.length]);
  });

  return colorMap;
}

function readNodeOffset(nodeMap, nodeId, transientOffsets = null) {
  const transient = transientOffsets?.[nodeId];
  if (transient) {
    return {
      x: Number(transient.offsetX || 0),
      y: Number(transient.offsetY || 0),
    };
  }
  const node = nodeMap.get(nodeId);
  return {
    x: Number(node?.offsetX || 0),
    y: Number(node?.offsetY || 0),
  };
}

function getOffsetTotals(nodeMap, nodeId, transientOffsets = null) {
  let current = nodeMap.get(nodeId);
  let offsetX = 0;
  let offsetY = 0;
  while (current) {
    const nextOffset = readNodeOffset(nodeMap, current.id, transientOffsets);
    offsetX += nextOffset.x;
    offsetY += nextOffset.y;
    current = current.parentId ? nodeMap.get(current.parentId) : null;
  }
  return { x: offsetX, y: offsetY };
}

function calculateNodeOffsetPatch(document, nodeId, position, basePositions, transientOffsets = null) {
  const nodeMap = buildNodeMap(document);
  const node = nodeMap.get(nodeId);
  if (!node || node.kind === "root") {
    return { offsetX: 0, offsetY: 0 };
  }
  const base = basePositions.get(nodeId) || VIEW_CENTER;
  const inherited = node.parentId ? getOffsetTotals(nodeMap, node.parentId, transientOffsets) : { x: 0, y: 0 };
  return {
    offsetX: Math.round(position.x - base.x - inherited.x),
    offsetY: Math.round(position.y - base.y - inherited.y),
  };
}

function buildFlowGraph(document, selectedNodeId, editingNodeId, editingField, editingRelationId, connectSourceId, transientOffsets = null) {
  const nodeMap = buildNodeMap(document);
  const visibleNodeIds = computeVisibleNodeIds(document);
  const root = nodeMap.get(document.rootNodeId);
  if (!root) {
    return { nodes: [], edges: [], positions: new Map(), basePositions: new Map() };
  }
  const basePositions = new Map();
  const positions = new Map();
  basePositions.set(root.id, {
    x: VIEW_CENTER.x - getNodeWidth(root) / 2,
    y: VIEW_CENTER.y - getNodeHeight(root) / 2,
  });
  buildTreeBranch(document, "left").forEach((entry) => {
    const nodeWidth = getNodeWidth(entry.data);
    const nodeHeight = getNodeHeight(entry.data);
    basePositions.set(entry.data.id, {
      x: VIEW_CENTER.x - entry.y - nodeWidth / 2,
      y: VIEW_CENTER.y + entry.x - nodeHeight / 2,
    });
  });
  buildTreeBranch(document, "right").forEach((entry) => {
    const nodeWidth = getNodeWidth(entry.data);
    const nodeHeight = getNodeHeight(entry.data);
    basePositions.set(entry.data.id, {
      x: VIEW_CENTER.x + entry.y - nodeWidth / 2,
      y: VIEW_CENTER.y + entry.x - nodeHeight / 2,
    });
  });
  visibleNodeIds.forEach((nodeId) => {
    const base = basePositions.get(nodeId) || VIEW_CENTER;
    const offset = getOffsetTotals(nodeMap, nodeId, transientOffsets);
    positions.set(nodeId, {
      x: base.x + offset.x,
      y: base.y + offset.y,
    });
  });

  const childrenMap = buildChildrenMap(document);
  const branchColorMap = buildBranchColorMap(document);
  const flowNodes = [...visibleNodeIds].map((nodeId) => {
    const node = nodeMap.get(nodeId);
    const position = positions.get(nodeId) || VIEW_CENTER;
    return {
      id: node.id,
      type: "mindmap",
      position,
      draggable: node.kind !== "root",
      data: {
        node,
        isEditing: editingNodeId === node.id,
        editingField: editingNodeId === node.id ? editingField : null,
        selected: selectedNodeId === node.id,
        connectSourceId,
        branchColor: branchColorMap.get(node.id) || BRANCH_COLORS[0],
      },
    };
  });

  const flowEdges = [];
  document.nodes.forEach((node) => {
    if (!node.parentId || !visibleNodeIds.has(node.id) || !visibleNodeIds.has(node.parentId)) {
      return;
    }
    flowEdges.push({
      id: `tree-${node.parentId}-${node.id}`,
      source: node.parentId,
      target: node.id,
      sourceHandle: (node.side || "right") === "left" ? "source-left" : "source-right",
      targetHandle: (node.side || "right") === "left" ? "target-right" : "target-left",
      type: "mindmapBranch",
      data: {
        color: branchColorMap.get(node.id) || "rgba(92, 96, 232, 0.48)",
      },
      selectable: false,
      zIndex: 0,
    });
  });
  document.relations.forEach((relation) => {
    if (!visibleNodeIds.has(relation.sourceId) || !visibleNodeIds.has(relation.targetId)) {
      return;
    }
    const sourcePoint = positions.get(relation.sourceId) || VIEW_CENTER;
    const targetPoint = positions.get(relation.targetId) || VIEW_CENTER;
    const goesRight = sourcePoint.x <= targetPoint.x;
    flowEdges.push({
      id: relation.id,
      source: relation.sourceId,
      target: relation.targetId,
      sourceHandle: goesRight ? "source-right" : "source-left",
      targetHandle: goesRight ? "target-left" : "target-right",
      type: "mindmapRelation",
      data: {
        label: relation.label || "relation",
        isEditing: editingRelationId === relation.id,
        color: "rgba(243, 169, 59, 0.92)",
      },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        width: 14,
        height: 14,
        color: "rgba(243, 169, 59, 0.92)",
      },
      zIndex: 1,
    });
  });
  return { nodes: flowNodes, edges: flowEdges, positions, basePositions };
}

function updateNode(document, nodeId, patch) {
  return normalizeOrders({
    ...document,
    nodes: document.nodes.map((node) => (node.id === nodeId ? createNode({ ...node, ...patch }) : node)),
  });
}

function addChild(document, parentId, patch = {}) {
  const parent = document.nodes.find((node) => node.id === parentId);
  if (!parent) {
    return document;
  }
  const siblings = document.nodes.filter((node) => node.parentId === parentId);
  const side = patch.side || parent.side || "right";
  const nextNode = createNode({
    parentId,
    side,
    order: siblings.length,
    kind: patch.kind || "topic",
    text: patch.text || "New topic",
    note: patch.note || "",
  });
  return normalizeOrders({ ...document, nodes: [...document.nodes, nextNode] });
}

function addSibling(document, nodeId) {
  const node = document.nodes.find((item) => item.id === nodeId);
  if (!node || !node.parentId) {
    return document;
  }
  return addChild(document, node.parentId, { side: node.side, kind: node.kind });
}

function updateRelation(document, relationId, patch = {}) {
  return {
    ...document,
    relations: document.relations.map((relation) =>
      relation.id === relationId
        ? {
            ...relation,
            ...patch,
          }
        : relation,
    ),
  };
}

function cloneSnapshot(document, viewport) {
  return {
    document: JSON.parse(JSON.stringify(document)),
    viewport: { ...(viewport || { x: 0, y: 0, zoom: 1 }) },
  };
}

function createRootOnlyDocument(document, fallbackTitle = "Mindmap") {
  const root =
    document?.nodes?.find((node) => node.id === document.rootNodeId) ||
    createDefaultDocument(fallbackTitle).nodes[0];
  return normalizeDocument(
    {
      rootNodeId: root.id,
      nodes: [
        createNode({
          ...root,
          parentId: null,
          kind: "root",
          side: root.side || "right",
          order: 0,
          collapsed: false,
          offsetX: 0,
          offsetY: 0,
        }),
      ],
      relations: [],
    },
    root.text || fallbackTitle,
  );
}

function outdentNode(document, nodeId) {
  const nodeMap = buildNodeMap(document);
  const node = nodeMap.get(nodeId);
  if (!node || !node.parentId) {
    return document;
  }
  const parent = nodeMap.get(node.parentId);
  if (!parent || !parent.parentId) {
    return document;
  }
  const siblings = document.nodes.filter((item) => item.parentId === parent.parentId);
  return normalizeOrders({
    ...document,
    nodes: document.nodes.map((item) =>
      item.id === nodeId
        ? createNode({
            ...item,
            parentId: parent.parentId,
            side: item.side || parent.side,
            order: siblings.length,
          })
        : item,
    ),
  });
}

function removeNode(document, nodeId) {
  if (nodeId === document.rootNodeId) {
    return document;
  }
  const descendants = collectDescendants(document, nodeId);
  descendants.add(nodeId);
  return normalizeOrders({
    ...document,
    nodes: document.nodes.filter((node) => !descendants.has(node.id)),
    relations: document.relations.filter(
      (relation) => !descendants.has(relation.sourceId) && !descendants.has(relation.targetId),
    ),
  });
}

function toggleCollapse(document, nodeId) {
  return updateNode(document, nodeId, {
    collapsed: !document.nodes.find((node) => node.id === nodeId)?.collapsed,
  });
}

function addRelation(document, sourceId, targetId, label = "") {
  if (!sourceId || !targetId || sourceId === targetId) {
    return document;
  }
  if (document.relations.some((relation) => relation.sourceId === sourceId && relation.targetId === targetId)) {
    return document;
  }
  return {
    ...document,
    relations: [...document.relations, { id: `relation-${crypto.randomUUID()}`, sourceId, targetId, label, type: "" }],
  };
}

function appendGeneratedItems(document, parentId, items) {
  let next = document;
  const rootId = document.rootNodeId;
  let rootRightCount = next.nodes.filter((node) => node.parentId === rootId && (node.side || "right") === "right").length;
  let rootLeftCount = next.nodes.filter((node) => node.parentId === rootId && (node.side || "right") === "left").length;

  const keyMap = new Map();

  function insertNode(currentParentId, item, inheritedSide = "right") {
    const parent = next.nodes.find((node) => node.id === currentParentId);
    if (!parent || !item?.text) {
      return null;
    }
    let side = item.side || inheritedSide || parent.side || "right";
    if (currentParentId === rootId) {
      if (!item.side) {
        side = rootRightCount <= rootLeftCount ? "right" : "left";
      }
      if (side === "right") {
        rootRightCount += 1;
      } else {
        rootLeftCount += 1;
      }
    }
    const siblings = next.nodes.filter((node) => node.parentId === currentParentId);
    const newNode = createNode({
      parentId: currentParentId,
      side,
      order: siblings.length,
      kind: item.kind || "topic",
      text: item.text || "New topic",
      note: item.note || "",
      metadata: item.metadata || {},
    });
    next = normalizeOrders({ ...next, nodes: [...next.nodes, newNode] });
    if (item.key) {
      keyMap.set(item.key, newNode.id);
    }
    (item.children || []).forEach((child) => insertNode(newNode.id, child, side));
    return newNode.id;
  }

  items.forEach((item) => insertNode(parentId, item, parentId === rootId ? "right" : next.nodes.find((node) => node.id === parentId)?.side || "right"));
  return { document: next, keyMap };
}

function appendGeneratedPreview(document, parentId, preview) {
  const result = appendGeneratedItems(document, parentId, preview?.items || []);
  let next = result.document;
  (preview?.relations || []).forEach((relation) => {
    const sourceId = result.keyMap.get(relation.source_key);
    const targetId = result.keyMap.get(relation.target_key);
    if (!sourceId || !targetId || sourceId === targetId) {
      return;
    }
    if (next.relations.some((item) => item.sourceId === sourceId && item.targetId === targetId && item.label === (relation.label || ""))) {
      return;
    }
    next = {
      ...next,
      relations: [
        ...next.relations,
        {
          id: `relation-${crypto.randomUUID()}`,
          sourceId,
          targetId,
          label: relation.label || "",
          type: relation.type || "",
        },
      ],
    };
  });
  return next;
}

function removeRelation(document, relationId) {
  return {
    ...document,
    relations: document.relations.filter((relation) => relation.id !== relationId),
  };
}

function getSubtreeText(document, nodeId) {
  const nodeMap = buildNodeMap(document);
  const childrenMap = buildChildrenMap(document);
  const lines = [];
  function walk(nextId, depth) {
    const node = nodeMap.get(nextId);
    if (!node) {
      return;
    }
    lines.push(`${"  ".repeat(depth)}- ${node.text}${node.note ? `: ${node.note}` : ""}`);
    (childrenMap.get(nextId) || []).forEach((child) => walk(child.id, depth + 1));
  }
  walk(nodeId, 0);
  return lines.join("\n");
}

function applyManualNodeOffset(document, nodeId, position, basePositions) {
  const nodeMap = buildNodeMap(document);
  const node = nodeMap.get(nodeId);
  if (!node || node.kind === "root") {
    return document;
  }
  const inherited = node.parentId ? getOffsetTotals(nodeMap, node.parentId) : { x: 0, y: 0 };
  const base = basePositions.get(nodeId) || VIEW_CENTER;
  const nextOffsetX = Math.round(position.x - base.x - inherited.x);
  const nextOffsetY = Math.round(position.y - base.y - inherited.y);
  return updateNode(document, nodeId, {
    offsetX: nextOffsetX,
    offsetY: nextOffsetY,
  });
}

function getSaveStatusLabel(status) {
  if (status === "saving") {
    return "Saving...";
  }
  if (status === "error") {
    return "Save failed";
  }
  return "Saved";
}

function formatUpdatedAt(value) {
  if (!value) {
    return "";
  }
  try {
    return new Date(value).toLocaleString();
  } catch {
    return "";
  }
}

function formatDateInput(value) {
  if (!value) {
    return "";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }
  const year = parsed.getFullYear();
  const month = `${parsed.getMonth() + 1}`.padStart(2, "0");
  const day = `${parsed.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function normalizeSmartCreateStakeholder(item = {}) {
  return {
    id: Number.isFinite(Number(item?.id)) ? Number(item.id) : null,
    person_name: item?.person_name || "",
    stakeholder_type: item?.stakeholder_type || "AM",
    party_type: item?.party_type || "Nội bộ",
    role_title: item?.role_title || "",
    responsibility: item?.responsibility || "",
    involvement_stage: item?.involvement_stage || "",
    action_deadline: formatDateInput(item?.action_deadline),
    note: item?.note || "",
  };
}

function buildSmartCreateForm(entityType, detail, meta) {
  if (entityType !== "opportunity") {
    return {
      target_revenue: "",
      target_quarter: "",
      fiscal_year: "",
      target_start_date: "",
      target_end_date: "",
      contract_lead_time_days: 14,
      delivery_prep_days: 14,
      onsite_unit_price: 900000,
      offshore_unit_price: 450000,
      sales_model_preference: "Cả hai",
      customer_need_type: "Chưa rõ",
      delivery_mode: "Chưa rõ",
      planning_notes: "",
      planning_questions: "",
      stakeholders: [],
      context_title: meta.entityName || meta.title || "Mindmap",
    };
  }
  const opportunity = detail?.opportunity || {};
  return {
    target_revenue: opportunity.planning_target_revenue || opportunity.expected_revenue || "",
    target_quarter: opportunity.planning_target_quarter || "",
    fiscal_year: opportunity.planning_fiscal_year || "",
    target_start_date: formatDateInput(opportunity.planning_target_start_date),
    target_end_date: formatDateInput(opportunity.planning_target_end_date),
    contract_lead_time_days: opportunity.contract_lead_time_days ?? 14,
    delivery_prep_days: opportunity.delivery_prep_days ?? 14,
    onsite_unit_price: opportunity.onsite_unit_price ?? 900000,
    offshore_unit_price: opportunity.offshore_unit_price ?? 450000,
    sales_model_preference: opportunity.sales_model_preference || "Cả hai",
    customer_need_type: opportunity.customer_need_type || "Chưa rõ",
    delivery_mode: opportunity.delivery_mode || "Chưa rõ",
    planning_notes: opportunity.planning_assumptions || opportunity.forecast_note || opportunity.detail || "",
    planning_questions: opportunity.planning_questions || "",
    stakeholders: Array.isArray(opportunity.stakeholders) ? opportunity.stakeholders.map((item) => normalizeSmartCreateStakeholder(item)) : [],
    context_title: opportunity.title || meta.entityName || meta.title || "Opportunity",
  };
}

function createSmartCreateStakeholder() {
  return normalizeSmartCreateStakeholder();
}

function formatNumberLabel(value) {
  const numeric = Number(value || 0);
  return Number.isFinite(numeric) ? numeric.toLocaleString("en-US") : `${value || ""}`;
}

function normalizeConvertedSubtask(item = {}) {
  return {
    title: item?.title || "",
    pic_name: item?.pic_name || "",
    deadline: formatDateInput(item?.deadline),
    note: item?.note || "",
  };
}

function normalizeConvertedTask(item = {}) {
  return {
    ...DEFAULT_CONVERTED_TASK,
    title: item?.title || "",
    stage_name: item?.stage_name || "",
    stage_status: item?.stage_status || "",
    owner_name: item?.owner_name || "",
    pic_name: item?.pic_name || "",
    manual_status: item?.manual_status || "Not Started",
    priority: item?.priority || "Normal",
    start_date: formatDateInput(item?.start_date),
    deadline: formatDateInput(item?.deadline),
    date_reason: item?.date_reason || "",
    planning_anchor: item?.planning_anchor || "",
    next_action: item?.next_action || "",
    description: item?.description || "",
    latest_update_summary: item?.latest_update_summary || "",
    subtasks: Array.isArray(item?.subtasks) ? item.subtasks.map((subtask) => normalizeConvertedSubtask(subtask)) : [],
  };
}

function MindmapBranchEdge({ id, sourceX, sourceY, targetX, targetY, data }) {
  const color = data?.color || "rgba(92, 96, 232, 0.48)";
  const goesLeft = targetX < sourceX;
  const deltaX = Math.abs(targetX - sourceX);
  const curve = Math.min(132, Math.max(56, deltaX * 0.34));
  const shoulder = Math.min(34, Math.max(18, deltaX * 0.12));
  const path = [
    `M ${sourceX} ${sourceY}`,
    `L ${sourceX + (goesLeft ? -shoulder : shoulder)} ${sourceY}`,
    `C ${sourceX + (goesLeft ? -curve : curve)} ${sourceY}, ${targetX + (goesLeft ? curve : -curve)} ${targetY}, ${targetX} ${targetY}`,
  ].join(" ");
  return (
    <BaseEdge
      id={id}
      path={path}
      style={{
        stroke: color,
        strokeWidth: 3,
        strokeLinecap: "round",
        strokeLinejoin: "round",
      }}
    />
  );
}

function MindmapRelationEdge({ id, sourceX, sourceY, targetX, targetY, markerEnd, data }) {
  const [edgePath, labelX, labelY] = getBezierPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
  });
  const color = data?.color || "rgba(243, 169, 59, 0.92)";
  const [draftLabel, setDraftLabel] = useState(data?.label || "");

  useEffect(() => {
    setDraftLabel(data?.label || "");
  }, [data?.label, data?.isEditing]);

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        markerEnd={markerEnd}
        style={{
          stroke: color,
          strokeWidth: 2,
          strokeDasharray: "8 6",
          strokeLinecap: "round",
        }}
      />
      <EdgeLabelRenderer>
        <div
          className={`mindmap-relation-label${data?.isEditing ? " editing" : ""}`}
          style={{
            transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
          }}
          onDoubleClick={(event) => {
            event.stopPropagation();
            data?.onStartEdit?.(id);
          }}
        >
          {data?.isEditing ? (
            <input
              className="mindmap-relation-input nodrag"
              value={draftLabel}
              autoFocus
              onPointerDown={(event) => event.stopPropagation()}
              onClick={(event) => event.stopPropagation()}
              onChange={(event) => setDraftLabel(event.target.value)}
              onBlur={() => data?.onCommit?.(id, draftLabel)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  data?.onCommit?.(id, draftLabel);
                }
                if (event.key === "Escape") {
                  event.preventDefault();
                  setDraftLabel(data?.label || "");
                  data?.onCancel?.();
                }
              }}
            />
          ) : (
            <span>{data?.label || "relation"}</span>
          )}
        </div>
      </EdgeLabelRenderer>
    </>
  );
}

function MindmapNodeView({ id, data }) {
  const { node, isEditing, editingField, selected, connectSourceId, branchColor } = data;
  const [draftTitle, setDraftTitle] = useState(node.text);
  const [draftContent, setDraftContent] = useState(node.note || "");

  useEffect(() => {
    setDraftTitle(node.text);
    setDraftContent(node.note || "");
  }, [node.text, node.note, isEditing, editingField]);

  return (
    <div
      className={`mindmap-editor-node kind-${node.kind}${selected ? " selected" : ""}${connectSourceId === id ? " linking" : ""}`}
      style={{ width: `${node.width || NODE_WIDTH}px`, "--branch-color": branchColor }}
    >
      <Handle type="target" id="target-left" position={Position.Left} isConnectable={false} className="mindmap-handle left" />
      <Handle type="target" id="target-right" position={Position.Right} isConnectable={false} className="mindmap-handle right" />
      <Handle type="source" id="source-left" position={Position.Left} isConnectable={false} className="mindmap-handle left" />
      <Handle type="source" id="source-right" position={Position.Right} isConnectable={false} className="mindmap-handle right" />
      <div
        className="mindmap-node-surface"
        onClick={() => data.onSelect?.(id)}
        title={[
          node.metadata?.owner_name ? `Người phụ trách: ${node.metadata.owner_name}` : "",
          node.metadata?.time_window ? `Thời gian: ${node.metadata.time_window}` : "",
          node.metadata?.expected_outcome ? `Kết quả: ${node.metadata.expected_outcome}` : "",
          node.note || "",
        ]
          .filter(Boolean)
          .join("\n")}
      >
        {isEditing && editingField === "title" ? (
          <input
            className="mindmap-node-inline-input nodrag"
            value={draftTitle}
            autoFocus
            onPointerDown={(event) => event.stopPropagation()}
            onClick={(event) => event.stopPropagation()}
            onChange={(event) => setDraftTitle(event.target.value)}
            onBlur={() => data.onCommitField?.(id, "title", draftTitle)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                data.onCommitField?.(id, "title", draftTitle);
              }
              if (event.key === "Escape") {
                event.preventDefault();
                data.onCancelEdit?.();
              }
            }}
          />
        ) : (
          <div
            className="mindmap-node-label"
            onDoubleClick={(event) => {
              event.stopPropagation();
              data.onStartEdit?.(id, "title");
            }}
          >
            {node.text}
          </div>
        )}
        {isEditing && editingField === "content" ? (
          <textarea
            className="mindmap-node-inline-textarea nodrag"
            value={draftContent}
            autoFocus
            rows={3}
            onPointerDown={(event) => event.stopPropagation()}
            onClick={(event) => event.stopPropagation()}
            onChange={(event) => setDraftContent(event.target.value)}
            onBlur={() => data.onCommitField?.(id, "content", draftContent)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                data.onCancelEdit?.();
              }
            }}
          />
        ) : (
          <div
            className={`mindmap-node-note${node.note ? "" : " is-empty"}`}
            onDoubleClick={(event) => {
              event.stopPropagation();
              data.onStartEdit?.(id, "content");
            }}
          >
            {node.note || "Thêm nội dung"}
          </div>
        )}
      </div>
    </div>
  );
}

const nodeTypes = {
  mindmap: MindmapNodeView,
};

const edgeTypes = {
  mindmapBranch: MindmapBranchEdge,
  mindmapRelation: MindmapRelationEdge,
};

function MindmapOutline({ item, selectedNodeId, onSelect }) {
  if (!item) {
    return null;
  }
  return (
    <div className="mindmap-outline-node">
      <button
        type="button"
        className={`mindmap-outline-item${selectedNodeId === item.node.id ? " active" : ""}`}
        onClick={() => onSelect(item.node.id)}
      >
        <span className={`outline-kind-dot ${item.node.kind}`} />
        <span>{item.node.text}</span>
      </button>
      {item.children?.length ? (
        <div className="mindmap-outline-children">
          {item.children.map((child) => (
            <MindmapOutline key={child.node.id} item={child} selectedNodeId={selectedNodeId} onSelect={onSelect} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function MindmapPreviewCard({ entityType, entityId, to, title = "Mindmap" }) {
  const [summary, setSummary] = useState({ nodes: 0, relations: 0, updatedAt: "" });

  useEffect(() => {
    let isActive = true;
    if (!entityId) {
      setSummary({ nodes: 0, relations: 0, updatedAt: "" });
      return () => {
        isActive = false;
      };
    }
    api
      .getMindmap(entityType, entityId)
      .then((payload) => {
        if (!isActive) {
          return;
        }
        const document = normalizeDocument(payload.document, payload.title);
        setSummary({
          nodes: document.nodes.length,
          relations: document.relations.length,
          updatedAt: payload.updated_at || "",
        });
      })
      .catch(() => {
        if (isActive) {
          setSummary({ nodes: 0, relations: 0, updatedAt: "" });
        }
      });
    return () => {
      isActive = false;
    };
  }, [entityId, entityType]);

  return (
    <div className="mindmap-preview-card">
      <div className="mindmap-preview-copy">
        <div className="mindmap-preview-title">{title}</div>
        <div className="mindmap-preview-meta">
          <span>{summary.nodes} nodes</span>
          <span>{summary.relations} relations</span>
          <span>{summary.updatedAt ? `Updated ${formatUpdatedAt(summary.updatedAt)}` : "No edits yet"}</span>
        </div>
      </div>
      <Link className="primary-button" to={to}>
        Open Mindmap
      </Link>
    </div>
  );
}

function MindmapEditorInner({ entityType, entityId, navigateBackTo, onNotice, onError }) {
  const navigate = useNavigate();
  const [meta, setMeta] = useState({ title: "Mindmap", entityName: "" });
  const [entityDetail, setEntityDetail] = useState(null);
  const [documentState, setDocumentState] = useState(() => createDefaultDocument("Mindmap"));
  const [viewportState, setViewportState] = useState({ x: 0, y: 0, zoom: 1 });
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [editingNodeId, setEditingNodeId] = useState(null);
  const [editingField, setEditingField] = useState(null);
  const [editingRelationId, setEditingRelationId] = useState(null);
  const [connectSourceId, setConnectSourceId] = useState("");
  const [transientOffsets, setTransientOffsets] = useState({});
  const [outlineOpen, setOutlineOpen] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saveStatus, setSaveStatus] = useState("saved");
  const [lastSavedAt, setLastSavedAt] = useState("");
  const [aiWorking, setAiWorking] = useState(false);
  const [aiProgress, setAiProgress] = useState({ kind: "", value: 0 });
  const [aiPreview, setAiPreview] = useState(null);
  const [aiActionDialogOpen, setAiActionDialogOpen] = useState(false);
  const [aiActionMode, setAiActionMode] = useState("");
  const [undoStack, setUndoStack] = useState([]);
  const [redoStack, setRedoStack] = useState([]);
  const [confirmDialog, setConfirmDialog] = useState(null);
  const [smartCreateDialogOpen, setSmartCreateDialogOpen] = useState(false);
  const [smartCreateLoading, setSmartCreateLoading] = useState(false);
  const [smartCreateStep, setSmartCreateStep] = useState("setup");
  const [smartCreateForm, setSmartCreateForm] = useState(() => buildSmartCreateForm(entityType, null, { title: "Mindmap", entityName: "" }));
  const [convertTasksDialogOpen, setConvertTasksDialogOpen] = useState(false);
  const [convertTasksLoading, setConvertTasksLoading] = useState(false);
  const [convertTasksApplying, setConvertTasksApplying] = useState(false);
  const [convertTasksPreview, setConvertTasksPreview] = useState(null);
  const [taskDrafts, setTaskDrafts] = useState([]);
  const [taskDraftErrors, setTaskDraftErrors] = useState({});
  const [pendingAutoFit, setPendingAutoFit] = useState("");
  const [flowInstance, setFlowInstance] = useState(null);
  const saveTimerRef = useRef(null);
  const snapshotRef = useRef("");
  const readyRef = useRef(false);
  const documentRef = useRef(documentState);
  const viewportRef = useRef(viewportState);
  const aiRequestRef = useRef(null);
  const onErrorRef = useRef(onError);
  const onNoticeRef = useRef(onNotice);

  useEffect(() => {
    onErrorRef.current = onError;
  }, [onError]);

  useEffect(() => {
    onNoticeRef.current = onNotice;
  }, [onNotice]);

  useEffect(() => () => aiRequestRef.current?.controller?.abort(), []);

  useEffect(() => {
    if (!aiWorking || !aiProgress.kind) {
      return undefined;
    }
    const timer = window.setInterval(() => {
      setAiProgress((current) => {
        if (!current.kind) {
          return current;
        }
        const nextValue =
          current.value < 18
            ? current.value + 6
            : current.value < 42
              ? current.value + 5
              : current.value < 68
                ? current.value + 4
                : current.value < 84
                  ? current.value + 2
                  : current.value < 93
                    ? current.value + 1
                    : current.value;
        return nextValue === current.value ? current : { ...current, value: Math.min(nextValue, 93) };
      });
    }, 420);
    return () => window.clearInterval(timer);
  }, [aiWorking, aiProgress.kind]);

  useEffect(() => {
    documentRef.current = documentState;
  }, [documentState]);

  useEffect(() => {
    viewportRef.current = viewportState;
  }, [viewportState]);

  useEffect(() => {
    let isActive = true;
    setLoading(true);
    Promise.all([
      api.getMindmap(entityType, entityId),
      entityType === "customer" ? api.getCustomer(entityId) : api.getOpportunity(entityId),
    ])
      .then(([payload, detail]) => {
        if (!isActive) {
          return;
        }
        const document = normalizeDocument(payload.document, payload.title);
        setDocumentState(document);
        documentRef.current = document;
        setTransientOffsets({});
        setViewportState(payload.viewport || { x: 0, y: 0, zoom: 1 });
        viewportRef.current = payload.viewport || { x: 0, y: 0, zoom: 1 };
        setSelectedNodeId(document.rootNodeId);
        setEditingNodeId(null);
        setEditingField(null);
        setEditingRelationId(null);
        setUndoStack([]);
        setRedoStack([]);
        setAiPreview(null);
        setAiActionMode("");
        setAiActionDialogOpen(false);
        setSmartCreateDialogOpen(false);
        setConvertTasksDialogOpen(false);
        setMeta({
          title: payload.title || document.nodes.find((node) => node.id === document.rootNodeId)?.text || "Mindmap",
          entityName:
            entityType === "customer"
              ? detail.customer?.name || "Customer"
              : detail.opportunity?.title || "Opportunity",
        });
        setEntityDetail(detail);
        setSmartCreateForm(
          buildSmartCreateForm(entityType, detail, {
            title: payload.title || document.nodes.find((node) => node.id === document.rootNodeId)?.text || "Mindmap",
            entityName:
              entityType === "customer"
                ? detail.customer?.name || "Customer"
                : detail.opportunity?.title || "Opportunity",
          }),
        );
        setLastSavedAt(payload.updated_at || "");
        snapshotRef.current = JSON.stringify({
          title: payload.title || document.nodes.find((node) => node.id === document.rootNodeId)?.text || "Mindmap",
          document,
          viewport: payload.viewport || { x: 0, y: 0, zoom: 1 },
        });
        setError("");
      })
      .catch((err) => {
        if (isActive) {
          setError(err.message);
          onErrorRef.current?.(err.message);
        }
      })
      .finally(() => {
        if (isActive) {
          setLoading(false);
          readyRef.current = true;
        }
      });
    return () => {
      isActive = false;
    };
  }, [entityType, entityId]);

  useEffect(() => {
    if (!flowInstance || loading) {
      return;
    }
    const timer = window.setTimeout(() => {
      if (viewportState?.zoom) {
        flowInstance.setViewport(viewportState, { duration: 0 });
      } else {
        flowInstance.fitView({ duration: 160, padding: 0.24 });
      }
    }, 20);
    return () => window.clearTimeout(timer);
  }, [flowInstance, loading, viewportState]);

  useEffect(() => {
    if (!readyRef.current || loading) {
      return;
    }
    const nextSnapshot = JSON.stringify({
      title: meta.title,
      document: documentState,
      viewport: viewportState,
    });
    if (nextSnapshot === snapshotRef.current) {
      setSaveStatus("saved");
      return;
    }
    if (saveTimerRef.current) {
      window.clearTimeout(saveTimerRef.current);
    }
    setSaveStatus("saving");
    saveTimerRef.current = window.setTimeout(async () => {
      try {
        const payload = await api.saveMindmap(entityType, entityId, {
          title: meta.title,
          document: documentState,
          viewport: viewportState,
        });
        snapshotRef.current = JSON.stringify({
          title: payload.title || meta.title,
          document: payload.document || documentState,
          viewport: payload.viewport || viewportState,
        });
        setSaveStatus("saved");
        setLastSavedAt(payload.updated_at || new Date().toISOString());
      } catch (err) {
        setSaveStatus("error");
        onErrorRef.current?.(err.message);
      }
    }, 700);
    return () => {
      if (saveTimerRef.current) {
        window.clearTimeout(saveTimerRef.current);
      }
    };
  }, [documentState, viewportState, meta.title, entityType, entityId, loading]);

  const resetAiActionState = useCallback(() => {
    setAiPreview(null);
    setAiActionMode("");
    setAiActionDialogOpen(false);
    setAiWorking(false);
    setAiProgress({ kind: "", value: 0 });
  }, []);

  const resetSmartCreateState = useCallback(
    (options = {}) => {
      const preserveForm = options.preserveForm === true;
      setSmartCreateDialogOpen(false);
      setSmartCreateLoading(false);
      setSmartCreateStep("setup");
      setAiWorking(false);
      setAiProgress({ kind: "", value: 0 });
      setAiPreview((current) => (current?.type === "smart-create" ? null : current));
      if (!preserveForm) {
        setSmartCreateForm(buildSmartCreateForm(entityType, entityDetail, meta));
      }
    },
    [entityDetail, entityType, meta],
  );

  const resetConvertTasksState = useCallback(() => {
    setConvertTasksDialogOpen(false);
    setConvertTasksLoading(false);
    setConvertTasksApplying(false);
    setConvertTasksPreview(null);
    setTaskDrafts([]);
    setTaskDraftErrors({});
    setAiWorking(false);
    setAiProgress({ kind: "", value: 0 });
  }, []);

  const startAiProgress = useCallback((kind) => {
    setAiProgress({ kind, value: 8 });
  }, []);

  const finishAiProgress = useCallback(() => {
    setAiProgress((current) => (current.kind ? { ...current, value: 100 } : current));
  }, []);

  const beginAiRequest = useCallback((kind) => {
    const controller = new AbortController();
    const token = `${kind}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    aiRequestRef.current = { kind, controller, token };
    return aiRequestRef.current;
  }, []);

  const clearAiRequest = useCallback((token) => {
    if (!aiRequestRef.current) {
      return;
    }
    if (!token || aiRequestRef.current.token === token) {
      aiRequestRef.current = null;
    }
  }, []);

  const applyDocumentMutation = useCallback(
    (updater, options = {}) => {
      const previousDocument = documentRef.current;
      const nextDocument = normalizeDocument(
        typeof updater === "function" ? updater(previousDocument) : updater,
        meta.title,
      );
      if (JSON.stringify(previousDocument) === JSON.stringify(nextDocument)) {
        return previousDocument;
      }
      if (options.history !== false) {
        const snapshot = cloneSnapshot(previousDocument, viewportRef.current);
        setUndoStack((current) => [...current.slice(-(HISTORY_LIMIT - 1)), snapshot]);
        setRedoStack([]);
      }
      documentRef.current = nextDocument;
      setDocumentState(nextDocument);
      if (typeof options.after === "function") {
        options.after(nextDocument, previousDocument);
      }
      return nextDocument;
    },
    [meta.title],
  );

  const restoreSnapshot = useCallback(
    (snapshot) => {
      if (!snapshot?.document) {
        return;
      }
      const nextDocument = normalizeDocument(snapshot.document, meta.title);
      const nextViewport = snapshot.viewport || { x: 0, y: 0, zoom: 1 };
      documentRef.current = nextDocument;
      viewportRef.current = nextViewport;
      setDocumentState(nextDocument);
      setViewportState(nextViewport);
      setTransientOffsets({});
      setSelectedNodeId(nextDocument.rootNodeId);
      setEditingNodeId(null);
      setEditingField(null);
      setEditingRelationId(null);
      setConnectSourceId("");
      setPendingAutoFit("");
      window.setTimeout(() => {
        flowInstance?.setViewport(nextViewport, { duration: 140 });
      }, 10);
    },
    [flowInstance, meta.title],
  );

  const performUndo = useCallback(() => {
    if (!undoStack.length) {
      onNoticeRef.current?.("Hết số lần để undo rồi.");
      return;
    }
    const previous = undoStack[undoStack.length - 1];
    setUndoStack((current) => current.slice(0, -1));
    setRedoStack((current) => [...current.slice(-(HISTORY_LIMIT - 1)), cloneSnapshot(documentRef.current, viewportRef.current)]);
    restoreSnapshot(previous);
  }, [restoreSnapshot, undoStack]);

  const performRedo = useCallback(() => {
    if (!redoStack.length) {
      onNoticeRef.current?.("Không còn bước nào để quay lại.");
      return;
    }
    const next = redoStack[redoStack.length - 1];
    setRedoStack((current) => current.slice(0, -1));
    setUndoStack((current) => [...current.slice(-(HISTORY_LIMIT - 1)), cloneSnapshot(documentRef.current, viewportRef.current)]);
    restoreSnapshot(next);
  }, [redoStack, restoreSnapshot]);

  const selectedNode = useMemo(
    () => documentState.nodes.find((node) => node.id === selectedNodeId) || null,
    [documentState.nodes, selectedNodeId],
  );

  const outlineTree = useMemo(() => buildOutline(documentState), [documentState]);
  const graph = useMemo(
    () => buildFlowGraph(documentState, selectedNodeId, editingNodeId, editingField, editingRelationId, connectSourceId, transientOffsets),
    [documentState, selectedNodeId, editingNodeId, editingField, editingRelationId, connectSourceId, transientOffsets],
  );

  useEffect(() => {
    if (!flowInstance || !pendingAutoFit) {
      return;
    }
    const timer = window.setTimeout(() => {
      flowInstance.fitView({ duration: 280, padding: pendingAutoFit === "smart-create" ? 0.34 : 0.28 });
      window.setTimeout(() => {
        setViewportState(flowInstance.getViewport());
        setPendingAutoFit("");
      }, 340);
    }, 30);
    return () => window.clearTimeout(timer);
  }, [flowInstance, graph.nodes.length, pendingAutoFit]);

  const flowNodes = useMemo(
    () =>
      graph.nodes.map((node) => ({
        ...node,
        dragHandle: ".mindmap-node-surface",
        data: {
          ...node.data,
          onSelect: (nodeId) => {
            if (connectSourceId && connectSourceId !== nodeId) {
              applyDocumentMutation((current) => addRelation(current, connectSourceId, nodeId));
              setConnectSourceId("");
              return;
            }
            setSelectedNodeId(nodeId);
            setEditingNodeId(null);
            setEditingField(null);
            setEditingRelationId(null);
          },
          onStartEdit: (nodeId, field = "title") => {
            setSelectedNodeId(nodeId);
            setEditingNodeId(nodeId);
            setEditingField(field);
            setEditingRelationId(null);
          },
          onCommitField: (nodeId, field, value) => {
            const patch = field === "content" ? { note: value.trim() } : { text: value.trim() || "Untitled" };
            applyDocumentMutation((current) => updateNode(current, nodeId, patch));
            setEditingNodeId(null);
            setEditingField(null);
          },
          onCancelEdit: () => {
            setEditingNodeId(null);
            setEditingField(null);
          },
          onAddChild: (nodeId) => {
            applyDocumentMutation((current) => {
              const next = addChild(current, nodeId, { side: "right" });
              const created = next.nodes[next.nodes.length - 1];
              if (created) {
                setSelectedNodeId(created.id);
                setEditingNodeId(null);
                setEditingField(null);
              }
              return next;
            });
          },
          onAddSibling: (nodeId) => {
            applyDocumentMutation((current) => {
              const next = addSibling(current, nodeId);
              const source = current.nodes.find((item) => item.id === nodeId);
              const created = next.nodes.find(
                (item) =>
                  !current.nodes.some((currentNode) => currentNode.id === item.id) &&
                  item.parentId === source?.parentId,
              );
              if (created) {
                setSelectedNodeId(created.id);
                setEditingNodeId(null);
                setEditingField(null);
              }
              return next;
            });
          },
          onToggleCollapse: (nodeId) => applyDocumentMutation((current) => toggleCollapse(current, nodeId)),
        },
      })),
    [graph.nodes, connectSourceId, applyDocumentMutation],
  );

  const flowEdges = useMemo(
    () =>
      graph.edges.map((edge) => ({
        ...edge,
        data: {
          ...edge.data,
          onStartEdit: (relationId) => {
            setEditingRelationId(relationId);
            setEditingNodeId(null);
            setEditingField(null);
          },
          onCommit: (relationId, label) => {
            applyDocumentMutation((current) => updateRelation(current, relationId, { label: (label || "").trim() }));
            setEditingRelationId(null);
          },
          onCancel: () => setEditingRelationId(null),
        },
      })),
    [graph.edges, applyDocumentMutation],
  );

  const nodeOptions = useMemo(
    () => documentState.nodes.filter((node) => node.id !== selectedNodeId),
    [documentState.nodes, selectedNodeId],
  );

  useEffect(() => {
    function handleKey(event) {
      const targetTag = event.target?.tagName?.toLowerCase();
      const isTyping = ["input", "textarea", "select"].includes(targetTag) || event.target?.isContentEditable;
      if (isTyping) {
        return;
      }
      if (event.ctrlKey && event.key.toLowerCase() === "z" && !event.shiftKey) {
        event.preventDefault();
        performUndo();
        return;
      }
      if ((event.ctrlKey && event.key.toLowerCase() === "y") || (event.ctrlKey && event.shiftKey && event.key.toLowerCase() === "z")) {
        event.preventDefault();
        performRedo();
        return;
      }
      if (!selectedNodeId) {
        return;
      }
      if (event.key === "Tab" && !event.shiftKey) {
        event.preventDefault();
        applyDocumentMutation((current) => {
          const next = addChild(current, selectedNodeId, { side: "right" });
          const created = next.nodes[next.nodes.length - 1];
          if (created) {
            setSelectedNodeId(created.id);
            setEditingNodeId(null);
            setEditingField(null);
          }
          return next;
        });
      } else if (event.key === "Enter") {
        event.preventDefault();
        if (editingNodeId === selectedNodeId) {
          return;
        }
        applyDocumentMutation((current) => {
          const next = addSibling(current, selectedNodeId);
          const source = current.nodes.find((item) => item.id === selectedNodeId);
          const created = next.nodes.find(
            (item) =>
              !current.nodes.some((currentNode) => currentNode.id === item.id) &&
              item.parentId === source?.parentId,
          );
          if (created) {
            setSelectedNodeId(created.id);
            setEditingNodeId(null);
            setEditingField(null);
          }
          return next;
        });
      } else if (event.key === "Tab" && event.shiftKey) {
        event.preventDefault();
        applyDocumentMutation((current) => {
          const next = addChild(current, selectedNodeId, { side: "left" });
          const created = next.nodes[next.nodes.length - 1];
          if (created) {
            setSelectedNodeId(created.id);
            setEditingNodeId(null);
            setEditingField(null);
          }
          return next;
        });
      } else if (event.ctrlKey && event.key === "[") {
        event.preventDefault();
        applyDocumentMutation((current) => outdentNode(current, selectedNodeId));
      } else if (event.key === "Delete" || event.key === "Backspace") {
        event.preventDefault();
        applyDocumentMutation((current) => removeNode(current, selectedNodeId));
        setSelectedNodeId(documentState.rootNodeId);
        setEditingNodeId(null);
        setEditingField(null);
      } else if (event.key.toLowerCase() === "f") {
        event.preventDefault();
        flowInstance?.fitView({ duration: 180, padding: 0.24 });
      } else if (event.key === "F2") {
        event.preventDefault();
        setEditingNodeId(selectedNodeId);
        setEditingField("title");
      }
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [selectedNodeId, editingNodeId, flowInstance, documentState.rootNodeId, applyDocumentMutation, performRedo, performUndo]);

  const handleNodeDragStop = useCallback(
    (_event, node) => {
      const patch =
        transientOffsets[node.id] || calculateNodeOffsetPatch(documentState, node.id, node.position, graph.basePositions, transientOffsets);
      applyDocumentMutation((current) => updateNode(current, node.id, patch));
      setTransientOffsets((current) => {
        if (!(node.id in current)) {
          return current;
        }
        const next = { ...current };
        delete next[node.id];
        return next;
      });
    },
    [documentState, graph.basePositions, transientOffsets, applyDocumentMutation],
  );

  const handleNodeDrag = useCallback(
    (_event, node) => {
      const patch = calculateNodeOffsetPatch(documentState, node.id, node.position, graph.basePositions, transientOffsets);
      setTransientOffsets((current) => {
        const previous = current[node.id];
        if (previous && previous.offsetX === patch.offsetX && previous.offsetY === patch.offsetY) {
          return current;
        }
        return {
          ...current,
          [node.id]: patch,
        };
      });
    },
    [documentState, graph.basePositions, transientOffsets],
  );

  const openSmartCreateWizard = useCallback(() => {
    setSmartCreateDialogOpen(true);
    setAiPreview(null);
    setSmartCreateStep("setup");
    setSmartCreateLoading(false);
    setAiProgress({ kind: "", value: 0 });
    setSmartCreateForm(buildSmartCreateForm(entityType, entityDetail, meta));
  }, [entityDetail, entityType, meta]);

  function getAiProgressMeta(kind, mode = "") {
    if (kind === "smart-create") {
      return {
        title: "Ellie đang phác mindmap cho mục tiêu doanh thu",
        description: "AI đang gom revenue target, contract timing, stakeholder và action plan thành các branch khả dụng.",
      };
    }
    if (kind === "convert-tasks") {
      return {
        title: "Đang phân tích mindmap để tách task cụ thể",
        description: "AI đang đọc các nhánh hành động, stakeholder và timeline để đề xuất task phù hợp với cơ hội này.",
      };
    }
    if (mode === "expand") {
      return {
        title: "Đang mở rộng nhánh đang chọn",
        description: "AI đang tạo thêm các node con hợp lý cho đúng ngữ cảnh hiện tại.",
      };
    }
    if (mode === "polish") {
      return {
        title: "Đang polish nội dung node",
        description: "AI đang chỉnh lại title và content để nhánh rõ ý, gọn và dễ đọc hơn.",
      };
    }
    return {
      title: "Đang tóm tắt nội dung nhánh",
      description: "AI đang gom ý chính từ subtree để tạo phần content ngắn gọn hơn.",
    };
  }

  function renderAiLoading(kind, mode = "") {
    const progressMeta = getAiProgressMeta(kind, mode);
    const progressValue = Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)));
    return (
      <div className="mindmap-smart-create-loading">
        <div className="mindmap-loading-orbit" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <div className="mindmap-loading-copy">
          <strong>{progressMeta.title}</strong>
          <span>{progressMeta.description}</span>
        </div>
        <div className="mindmap-loading-progress">
          <strong>{`${progressValue}%`}</strong>
          <span>Tiến trình ước lượng để bạn dễ theo dõi khi AI đang xử lý.</span>
        </div>
        <div className="mindmap-loading-track" aria-hidden="true">
          <div className="mindmap-loading-fill" style={{ width: `${Math.max(progressValue, 10)}%` }} />
        </div>
      </div>
    );
  }

  function getAiProgressSteps(kind, mode = "") {
    if (kind === "smart-create") {
      return [
        "Đang đọc dữ liệu cơ hội và mindmap hiện tại",
        "Đang phân tích target, timeline và stakeholder",
        "Đang suy luận các nhánh chiến lược phù hợp",
        "Đang sắp xếp preview để bạn review",
      ];
    }
    if (kind === "convert-tasks") {
      return [
        "Đang quét các nhánh hành động có thể convert",
        "Đang tách task và subtask từ mindmap",
        "Đang gán owner, stage và milestone phù hợp",
        "Đang dựng preview task để bạn confirm",
      ];
    }
    if (mode === "expand") {
      return [
        "Đang đọc node và ngữ cảnh xung quanh",
        "Đang suy luận các node con phù hợp",
        "Đang tinh gọn nhánh để dễ áp dụng",
        "Đang chuẩn bị preview mở rộng",
      ];
    }
    if (mode === "polish") {
      return [
        "Đang đọc title và content hiện tại",
        "Đang làm rõ ý chính và cách diễn đạt",
        "Đang polish câu chữ cho gọn hơn",
        "Đang chuẩn bị preview trước khi apply",
      ];
    }
    return [
      "Đang đọc toàn bộ subtree đang chọn",
      "Đang gom các ý quan trọng",
      "Đang viết lại bản tóm tắt ngắn gọn",
      "Đang chuẩn bị preview trước khi apply",
    ];
  }

  function renderAiLoadingWithSteps(kind, mode = "") {
    const progressMeta = getAiProgressMeta(kind, mode);
    const progressSteps = getAiProgressSteps(kind, mode);
    const progressValue = Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)));
    const activeStepIndex = Math.min(progressSteps.length - 1, Math.floor((progressValue / 100) * progressSteps.length));
    return (
      <div className="mindmap-smart-create-loading">
        <div className="mindmap-loading-orbit" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <div className="mindmap-loading-copy">
          <strong>{progressMeta.title}</strong>
          <span>{progressMeta.description}</span>
        </div>
        <div className="mindmap-loading-progress">
          <strong>{`${progressValue}%`}</strong>
          <span>Tiến trình ước lượng để bạn dễ theo dõi khi AI đang xử lý.</span>
        </div>
        <div className="mindmap-loading-step-list">
          {progressSteps.map((step, index) => (
            <div
              key={`${kind || mode}-step-${index}`}
              className={`mindmap-loading-step ${index <= activeStepIndex ? "active" : ""} ${index === activeStepIndex ? "current" : ""}`}
            >
              <span className="mindmap-loading-step-dot" aria-hidden="true" />
              <span>{step}</span>
            </div>
          ))}
        </div>
        <div className="mindmap-loading-track" aria-hidden="true">
          <div className="mindmap-loading-fill" style={{ width: `${Math.max(progressValue, 10)}%` }} />
        </div>
      </div>
    );
  }

  function renderAiStepTracker(kind, mode = "") {
    const progressSteps = getAiProgressSteps(kind, mode);
    const progressValue = Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)));
    const activeStepIndex = Math.min(progressSteps.length - 1, Math.floor((progressValue / 100) * progressSteps.length));
    return (
      <div className="mindmap-loading-step-list">
        {progressSteps.map((step, index) => (
          <div
            key={`${kind || mode}-tracker-step-${index}`}
            className={`mindmap-loading-step ${index <= activeStepIndex ? "active" : ""} ${index === activeStepIndex ? "current" : ""}`}
          >
            <span className="mindmap-loading-step-dot" aria-hidden="true" />
            <span>{step}</span>
          </div>
        ))}
      </div>
    );
  }

  async function handleAiExpand() {
    if (!selectedNode) {
      return;
    }
    resetAiActionState();
    const requestState = beginAiRequest("expand");
    setAiActionMode("expand");
    setAiActionDialogOpen(true);
    setAiPreview(null);
    setAiWorking(true);
    startAiProgress("expand");
    try {
      const payload = await api.aiExpandMindmap(
        entityType,
        entityId,
        {
          node_text: selectedNode.text,
          node_note: selectedNode.note || "",
          max_children: 5,
        },
        { signal: requestState.controller.signal },
      );
      if (aiRequestRef.current?.token !== requestState.token) {
        return;
      }
      setAiPreview({ type: "expand", items: payload.items || [] });
      finishAiProgress();
    } catch (err) {
      if (requestState.controller.signal.aborted) {
        return;
      }
      onErrorRef.current?.(err.message);
    } finally {
      if (aiRequestRef.current?.token === requestState.token) {
        clearAiRequest(requestState.token);
        setAiWorking(false);
      }
    }
  }

  async function handleAiSmartCreate() {
    const hasMapContent =
      (documentRef.current?.nodes?.length || 0) > 1 || (documentRef.current?.relations?.length || 0) > 0;
    if (hasMapContent) {
      setConfirmDialog({ kind: "smart-create-reset" });
      return;
    }
    openSmartCreateWizard();
  }

  function updateSmartCreateStakeholder(index, key, value) {
    setSmartCreateForm((current) => ({
      ...current,
      stakeholders: (current.stakeholders || []).map((item, itemIndex) =>
        itemIndex === index
          ? {
              ...item,
              [key]: value,
            }
          : item,
      ),
    }));
  }

  function addSmartCreateStakeholder() {
    setSmartCreateForm((current) => ({
      ...current,
      stakeholders: [...(current.stakeholders || []), createSmartCreateStakeholder()],
    }));
  }

  function removeSmartCreateStakeholder(index) {
    setSmartCreateForm((current) => ({
      ...current,
      stakeholders: (current.stakeholders || []).filter((_, itemIndex) => itemIndex !== index),
    }));
  }

  function removeSmartCreateAssumption(index) {
    setAiPreview((current) =>
      current?.type === "smart-create"
        ? {
            ...current,
            assumptions: (current.assumptions || []).filter((_, itemIndex) => itemIndex !== index),
          }
        : current,
    );
  }

  function removeSmartCreateStakeholderPlan(index) {
    setAiPreview((current) =>
      current?.type === "smart-create"
        ? {
            ...current,
            stakeholder_plan: (current.stakeholder_plan || []).filter((_, itemIndex) => itemIndex !== index),
          }
        : current,
    );
  }

  function removeSmartCreateRelation(index) {
    setAiPreview((current) =>
      current?.type === "smart-create"
        ? {
            ...current,
            relations: (current.relations || []).filter((_, itemIndex) => itemIndex !== index),
          }
        : current,
    );
  }

  function removeSmartCreatePreviewItem(path) {
    setAiPreview((current) => {
      if (current?.type !== "smart-create") {
        return current;
      }
      const result = removePreviewItemAtPath(current.items || [], path);
      if (!result.removedItem) {
        return current;
      }
      const removedKeys = collectPreviewKeys([result.removedItem]);
      return {
        ...current,
        items: result.items,
        relations: (current.relations || []).filter(
          (relation) => !removedKeys.has(relation.source_key) && !removedKeys.has(relation.target_key),
        ),
      };
    });
  }

  async function runSmartCreateGeneration() {
    setSmartCreateLoading(true);
    setAiPreview(null);
    setAiWorking(true);
    const requestState = beginAiRequest("smart-create");
    startAiProgress("smart-create");
    try {
      const sanitizedStakeholders = (smartCreateForm.stakeholders || []).map((item) => normalizeSmartCreateStakeholder(item));
      const payload = await api.aiSmartCreateMindmap(
        entityType,
        entityId,
        {
          max_branches: 6,
          ...smartCreateForm,
          stakeholders: sanitizedStakeholders,
        },
        { signal: requestState.controller.signal },
      );
      if (aiRequestRef.current?.token !== requestState.token) {
        return;
      }
      setAiPreview({
        type: "smart-create",
        title: payload.title || "",
        summary: payload.summary || "",
        assumptions: payload.assumptions || [],
        target_breakdown: payload.target_breakdown || {},
        stakeholder_plan: payload.stakeholder_plan || [],
        items: payload.items || [],
        relations: payload.relations || [],
        stats: payload.stats || {},
      });
      finishAiProgress();
      setSmartCreateStep("preview");
    } catch (err) {
      if (requestState.controller.signal.aborted) {
        return;
      }
      onErrorRef.current?.(err.message);
    } finally {
      if (aiRequestRef.current?.token === requestState.token) {
        clearAiRequest(requestState.token);
        setSmartCreateLoading(false);
        setAiWorking(false);
      }
    }
  }

  async function handleAiPolish() {
    if (!selectedNode) {
      return;
    }
    resetAiActionState();
    const requestState = beginAiRequest("polish");
    setAiActionMode("polish");
    setAiActionDialogOpen(true);
    setAiPreview(null);
    setAiWorking(true);
    startAiProgress("polish");
    try {
      const payload = await api.aiPolishMindmap(
        entityType,
        entityId,
        {
          node_text: selectedNode.text,
          node_note: selectedNode.note || "",
        },
        { signal: requestState.controller.signal },
      );
      if (aiRequestRef.current?.token !== requestState.token) {
        return;
      }
      setAiPreview({
        type: "polish",
        text: payload.text || selectedNode.text,
        note: payload.note || selectedNode.note || "",
      });
      finishAiProgress();
    } catch (err) {
      if (requestState.controller.signal.aborted) {
        return;
      }
      onErrorRef.current?.(err.message);
    } finally {
      if (aiRequestRef.current?.token === requestState.token) {
        clearAiRequest(requestState.token);
        setAiWorking(false);
      }
    }
  }

  async function handleAiSummarize() {
    if (!selectedNode) {
      return;
    }
    resetAiActionState();
    const requestState = beginAiRequest("summarize");
    setAiActionMode("summarize");
    setAiActionDialogOpen(true);
    setAiPreview(null);
    setAiWorking(true);
    startAiProgress("summarize");
    try {
      const payload = await api.aiSummarize(
        {
          text: getSubtreeText(documentState, selectedNode.id),
          context: `${meta.entityName} mindmap subtree summary`,
        },
        { signal: requestState.controller.signal },
      );
      if (aiRequestRef.current?.token !== requestState.token) {
        return;
      }
      setAiPreview({ type: "summarize", note: payload.result || "" });
      finishAiProgress();
    } catch (err) {
      if (requestState.controller.signal.aborted) {
        return;
      }
      onErrorRef.current?.(err.message);
    } finally {
      if (aiRequestRef.current?.token === requestState.token) {
        clearAiRequest(requestState.token);
        setAiWorking(false);
      }
    }
  }

  async function handleConvertTasks() {
    if (entityType !== "opportunity") {
      onNoticeRef.current?.("Tính năng này hiện chỉ hỗ trợ Opportunity Mindmap.");
      return;
    }
    resetConvertTasksState();
    setConvertTasksDialogOpen(true);
    setConvertTasksLoading(true);
    setAiWorking(true);
    const requestState = beginAiRequest("convert-tasks");
    startAiProgress("convert-tasks");
    try {
      const payload = await api.aiConvertMindmapTasks(
        entityType,
        entityId,
        {},
        { signal: requestState.controller.signal },
      );
      if (aiRequestRef.current?.token !== requestState.token) {
        return;
      }
      setConvertTasksPreview(payload);
      setTaskDrafts((payload.tasks || []).map((task) => normalizeConvertedTask(task)));
      setTaskDraftErrors({});
      finishAiProgress();
    } catch (err) {
      if (requestState.controller.signal.aborted) {
        return;
      }
      onErrorRef.current?.(err.message);
      setConvertTasksDialogOpen(false);
    } finally {
      if (aiRequestRef.current?.token === requestState.token) {
        clearAiRequest(requestState.token);
        setConvertTasksLoading(false);
        setAiWorking(false);
      }
    }
  }

  function applyAiPreview() {
    if (!aiPreview) {
      return;
    }
    if (aiPreview.type === "expand") {
      if (!(aiPreview.items || []).length) {
        onNoticeRef.current?.("Khong con nhanh nao de ap dung.");
        return;
      }
      if (!selectedNode) {
        return;
      }
      applyDocumentMutation((current) => {
        return appendGeneratedPreview(current, selectedNode.id, {
          items: aiPreview.items || [],
          relations: aiPreview.relations || [],
        });
      });
    } else if (aiPreview.type === "smart-create") {
      if (!(aiPreview.items || []).length) {
        onNoticeRef.current?.("Khong con nhanh nao de ap dung.");
        return;
      }
      applyDocumentMutation((current) => {
        const next = appendGeneratedPreview(current, current.rootNodeId, aiPreview);
        return next;
      });
      setSelectedNodeId(documentState.rootNodeId);
      setEditingNodeId(null);
      setPendingAutoFit("smart-create");
    } else if (aiPreview.type === "polish") {
      if (!selectedNode) {
        return;
      }
      applyDocumentMutation((current) =>
        updateNode(current, selectedNode.id, {
          text: aiPreview.text || selectedNode.text,
          note: aiPreview.note ?? selectedNode.note,
        }),
      );
    } else if (aiPreview.type === "summarize") {
      if (!selectedNode) {
        return;
      }
      applyDocumentMutation((current) =>
        updateNode(current, selectedNode.id, {
          note: aiPreview.note || selectedNode.note || "",
        }),
      );
    }
    resetAiActionState();
    if (aiPreview.type === "smart-create") {
      resetSmartCreateState({ preserveForm: true });
    }
    onNoticeRef.current?.("Mindmap AI result applied.");
  }

  function dismissAiActionDialog() {
    if (aiWorking) {
      setConfirmDialog({ kind: "cancel-ai-action" });
      return;
    }
    resetAiActionState();
  }

  function dismissSmartCreateDialog() {
    if (smartCreateLoading) {
      setConfirmDialog({ kind: "cancel-smart-create" });
      return;
    }
    resetSmartCreateState();
  }

  function dismissConvertTasksDialog() {
    if (convertTasksLoading) {
      setConfirmDialog({ kind: "cancel-convert-tasks" });
      return;
    }
    if (convertTasksApplying) {
      onNoticeRef.current?.("Đang tạo công việc, vui lòng chờ hoàn tất.");
      return;
    }
    resetConvertTasksState();
  }

  async function applyConvertedTasks() {
    if (!taskDrafts.length) {
      onNoticeRef.current?.("Chưa có task nào để tạo.");
      return;
    }
    setConvertTasksApplying(true);
    setTaskDraftErrors({});
    const nextErrors = {};
    let createdCount = 0;
    for (let index = 0; index < taskDrafts.length; index += 1) {
      const task = normalizeConvertedTask(taskDrafts[index]);
      try {
        await api.createTask({
          opportunity_id: entityId,
          stage_name: task.stage_name,
          stage_status: task.stage_status,
          title: task.title,
          owner_name: task.owner_name,
          pic_name: task.pic_name,
          manual_status: task.manual_status,
          start_date: task.start_date || null,
          deadline: task.deadline || null,
          end_date: task.deadline || null,
          next_action: task.next_action,
          description: task.description,
          priority: task.priority,
          latest_update_summary: task.latest_update_summary,
          subtasks: (task.subtasks || [])
            .map((subtask) => normalizeConvertedSubtask(subtask))
            .filter((subtask) => subtask.title),
        });
        createdCount += 1;
      } catch (err) {
        nextErrors[index] = err.message;
      }
    }
    setTaskDraftErrors(nextErrors);
    setConvertTasksApplying(false);
    if (createdCount) {
      onNoticeRef.current?.(`Đã tạo ${createdCount} công việc từ mindmap.`);
      try {
        const detail = await api.getOpportunity(entityId);
        setEntityDetail(detail);
      } catch (err) {
        onErrorRef.current?.(err.message);
      }
    }
    if (!Object.keys(nextErrors).length) {
      resetConvertTasksState();
    }
  }

  function handleConfirmDialogAction() {
    const currentKind = confirmDialog?.kind;
    setConfirmDialog(null);
    if (currentKind === "cancel-ai-action") {
      aiRequestRef.current?.controller?.abort();
      clearAiRequest();
      resetAiActionState();
      return;
    }
    if (currentKind === "cancel-smart-create") {
      aiRequestRef.current?.controller?.abort();
      clearAiRequest();
      resetSmartCreateState();
      return;
    }
    if (currentKind === "cancel-convert-tasks") {
      aiRequestRef.current?.controller?.abort();
      clearAiRequest();
      resetConvertTasksState();
      return;
    }
    if (currentKind === "smart-create-reset") {
      const rootOnly = createRootOnlyDocument(documentRef.current, meta.title);
      documentRef.current = rootOnly;
      viewportRef.current = { x: 0, y: 0, zoom: 1 };
      setDocumentState(rootOnly);
      setViewportState({ x: 0, y: 0, zoom: 1 });
      setTransientOffsets({});
      setUndoStack([]);
      setRedoStack([]);
      setSelectedNodeId(rootOnly.rootNodeId);
      setEditingNodeId(null);
      setEditingField(null);
      setEditingRelationId(null);
      setConnectSourceId("");
      setPendingAutoFit("smart-create");
      openSmartCreateWizard();
    }
  }

  function updateTaskDraft(index, key, value) {
    setTaskDrafts((current) =>
      current.map((task, taskIndex) =>
        taskIndex === index
          ? {
              ...task,
              [key]: value,
            }
          : task,
      ),
    );
  }

  function removeTaskDraft(index) {
    setTaskDrafts((current) => current.filter((_, taskIndex) => taskIndex !== index));
    setTaskDraftErrors((current) => {
      const nextErrors = {};
      Object.entries(current || {}).forEach(([key, value]) => {
        const numericKey = Number(key);
        if (numericKey < index) {
          nextErrors[numericKey] = value;
        } else if (numericKey > index) {
          nextErrors[numericKey - 1] = value;
        }
      });
      return nextErrors;
    });
  }

  function updateTaskDraftSubtask(taskIndex, subtaskIndex, key, value) {
    setTaskDrafts((current) =>
      current.map((task, currentTaskIndex) =>
        currentTaskIndex === taskIndex
          ? {
              ...task,
              subtasks: (task.subtasks || []).map((subtask, currentSubtaskIndex) =>
                currentSubtaskIndex === subtaskIndex
                  ? {
                      ...subtask,
                      [key]: value,
                    }
                  : subtask,
              ),
            }
          : task,
      ),
    );
  }

  function addTaskDraftSubtask(taskIndex) {
    setTaskDrafts((current) =>
      current.map((task, currentTaskIndex) =>
        currentTaskIndex === taskIndex
          ? {
              ...task,
              subtasks: [...(task.subtasks || []), normalizeConvertedSubtask({})],
            }
          : task,
      ),
    );
  }

  function removeTaskDraftSubtask(taskIndex, subtaskIndex) {
    setTaskDrafts((current) =>
      current.map((task, currentTaskIndex) =>
        currentTaskIndex === taskIndex
          ? {
              ...task,
              subtasks: (task.subtasks || []).filter((_, currentSubtaskIndex) => currentSubtaskIndex !== subtaskIndex),
            }
          : task,
      ),
    );
  }

  if (loading) {
    return (
      <div className="mindmap-editor-empty">
        <LoaderCircle className="spin" size={22} />
        <span>Loading mindmap editor...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="mindmap-editor-empty error">
        <strong>Mindmap unavailable</strong>
        <span>{error}</span>
      </div>
    );
  }

  return (
    <div className="mindmap-editor-page">
      <div className="mindmap-editor-topbar">
        <div className="mindmap-editor-heading">
          <button className="ghost-button" type="button" onClick={() => navigate(navigateBackTo)}>
            <ChevronLeft size={16} />
            Back
          </button>
          <div>
            <div className="section-eyebrow">{entityType === "customer" ? "Customer" : "Opportunity"} Mindmap</div>
            <h2>{meta.entityName || meta.title}</h2>
            <p>{getSaveStatusLabel(saveStatus)}{lastSavedAt ? ` · ${formatUpdatedAt(lastSavedAt)}` : ""}</p>
          </div>
        </div>
        <div className="mindmap-editor-topbar-actions">
          <button className="ghost-button" type="button" onClick={() => setOutlineOpen((current) => !current)}>
            {outlineOpen ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
            Outline
          </button>
          <button className="ghost-button" type="button" onClick={() => flowInstance?.zoomIn({ duration: 120 })}>
            <ZoomIn size={16} />
          </button>
          <button className="ghost-button" type="button" onClick={() => flowInstance?.zoomOut({ duration: 120 })}>
            <ZoomOut size={16} />
          </button>
          <button className="ghost-button" type="button" onClick={() => flowInstance?.fitView({ duration: 180, padding: 0.24 })}>
            <Maximize2 size={16} />
            Fit
          </button>
        </div>
      </div>

      <div className={`mindmap-editor-shell without-inspector${outlineOpen ? "" : " outline-closed"}`}>
        {outlineOpen ? (
          <aside className="mindmap-outline-panel">
            <div className="mindmap-side-title">Outline</div>
            <MindmapOutline item={outlineTree} selectedNodeId={selectedNodeId} onSelect={setSelectedNodeId} />
          </aside>
        ) : null}

        <div className="mindmap-canvas-shell">
          <div className="mindmap-canvas-toolbar">
            <button className="ghost-button icon-only" type="button" onClick={performUndo} title="Undo (Ctrl+Z)">
              <Undo2 size={16} />
            </button>
            <button className="ghost-button icon-only" type="button" onClick={performRedo} title="Redo (Ctrl+Shift+Z)">
              <Redo2 size={16} />
            </button>
            <button
              className="soft-button"
              type="button"
              onClick={() => {
                applyDocumentMutation((current) => {
                  const next = addChild(current, selectedNodeId || current.rootNodeId, { side: "right" });
                  const created = next.nodes[next.nodes.length - 1];
                  if (created) {
                    setSelectedNodeId(created.id);
                    setEditingNodeId(null);
                    setEditingField(null);
                  }
                  return next;
                });
              }}
            >
              <Plus size={16} />
              Child
            </button>
            <button
              className="ghost-button"
              type="button"
              onClick={() => {
                applyDocumentMutation((current) => {
                  const sourceId = selectedNodeId || current.rootNodeId;
                  const next = addSibling(current, sourceId);
                  const created = next.nodes.find((node) => !current.nodes.some((currentNode) => currentNode.id === node.id));
                  if (created) {
                    setSelectedNodeId(created.id);
                    setEditingNodeId(null);
                    setEditingField(null);
                  }
                  return next;
                });
              }}
              disabled={!selectedNode || selectedNode.kind === "root"}
            >
              <GitBranch size={16} />
              Sibling
            </button>
            <button
              className="ghost-button"
              type="button"
              onClick={() => setConnectSourceId(selectedNodeId || "")}
              disabled={!selectedNode || selectedNode.kind === "root"}
            >
              Link
            </button>
            <button className="ghost-button" type="button" onClick={handleAiSmartCreate} disabled={aiWorking}>
              <Sparkles size={16} />
              Smart create
            </button>
            {entityType === "opportunity" ? (
              <button className="ghost-button" type="button" onClick={handleConvertTasks} disabled={aiWorking}>
                <ListTodo size={16} />
                Convert to tasks
              </button>
            ) : null}
            <button className="ghost-button" type="button" onClick={handleAiExpand} disabled={!selectedNode || aiWorking}>
              <Sparkles size={16} />
              AI expand
            </button>
            <button className="ghost-button" type="button" onClick={handleAiPolish} disabled={!selectedNode || aiWorking}>
              <Brain size={16} />
              Polish
            </button>
            <button className="ghost-button" type="button" onClick={handleAiSummarize} disabled={!selectedNode || aiWorking}>
              <Sparkles size={16} />
              Summarize
            </button>
          </div>
          <div className="mindmap-flow-wrap">
            <ReactFlow
              nodeTypes={nodeTypes}
              nodes={flowNodes}
              edges={flowEdges}
              fitView
              nodesDraggable
              nodesConnectable={false}
              elementsSelectable
              onInit={setFlowInstance}
              onNodeClick={(_event, node) => {
                if (connectSourceId && connectSourceId !== node.id) {
                  applyDocumentMutation((current) => addRelation(current, connectSourceId, node.id));
                  setConnectSourceId("");
                  return;
                }
                setSelectedNodeId(node.id);
                setEditingNodeId(null);
                setEditingField(null);
                setEditingRelationId(null);
              }}
              onNodeDoubleClick={(_event, node) => {
                setSelectedNodeId(node.id);
                setEditingNodeId(node.id);
                setEditingField("title");
                setEditingRelationId(null);
              }}
              onPaneClick={() => {
                setSelectedNodeId(null);
                setEditingNodeId(null);
                setEditingField(null);
                setEditingRelationId(null);
                setConnectSourceId("");
              }}
              onNodeDrag={handleNodeDrag}
              onNodeDragStop={handleNodeDragStop}
              onMoveEnd={(_event, viewport) => setViewportState(viewport)}
              edgeTypes={edgeTypes}
              minZoom={0.2}
              maxZoom={1.6}
              defaultViewport={viewportState}
            >
              <Background gap={28} size={1.2} color="rgba(92, 96, 232, 0.08)" />
              <MiniMap pannable zoomable nodeStrokeColor="#5C60E8" nodeColor="#FCFBFF" maskColor="rgba(92, 96, 232, 0.08)" />
              <Controls showInteractive={false} />
            </ReactFlow>
          </div>
        </div>
      </div>
      {aiActionDialogOpen ? (
        <div className="mindmap-modal-backdrop" onClick={dismissAiActionDialog}>
          <div className="mindmap-smart-create-modal mindmap-ai-action-modal" onClick={(event) => event.stopPropagation()}>
            <div className="mindmap-smart-create-header">
              <div>
                <div className="mindmap-side-title">AI Action</div>
                <h3>
                  {aiActionMode === "expand"
                    ? "AI Expand cho nhánh đang chọn"
                    : aiActionMode === "polish"
                      ? "AI Polish cho node đang chọn"
                      : "AI Summarize cho nhánh đang chọn"}
                </h3>
                <p>
                  {selectedNode
                    ? `Áp dụng trực tiếp cho nhánh "${selectedNode.text}" sau khi bạn review preview này.`
                    : "Chọn một node trước khi dùng AI action."}
                </p>
              </div>
              <button className="ghost-button" type="button" onClick={dismissAiActionDialog}>
                Dismiss
              </button>
            </div>
            {aiWorking ? renderAiStepTracker(aiActionMode, aiActionMode) : null}
            {aiWorking ? (
              <div className="mindmap-smart-create-loading">
                <div className="mindmap-loading-orbit" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
                <div className="mindmap-loading-copy">
                  <strong>
                    {aiActionMode === "expand"
                      ? "Đang mở rộng nhánh đang chọn"
                      : aiActionMode === "polish"
                        ? "Đang polish nội dung node"
                        : "Đang tóm tắt nội dung nhánh"}
                  </strong>
                  <span>
                    {aiActionMode === "expand"
                      ? "AI đang tạo thêm các node con hợp lý cho đúng ngữ cảnh hiện tại."
                      : aiActionMode === "polish"
                        ? "AI đang chỉnh lại title và content để nhánh rõ ý, gọn hơn."
                        : "AI đang gom ý chính từ subtree để tạo phần content ngắn gọn hơn."}
                  </span>
                </div>
                <div className="mindmap-loading-progress">
                  <strong>{`${Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)))}%`}</strong>
                  <span>Tiến trình ước lượng để bạn dễ theo dõi khi AI đang xử lý.</span>
                </div>
                <div className="mindmap-loading-step-list">
                  {getAiProgressSteps(aiActionMode, aiActionMode).map((step, index) => {
                    const progressValue = Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)));
                    const activeStepIndex = Math.min(3, Math.floor((progressValue / 100) * 4));
                    return (
                      <div
                        key={`ai-action-step-${index}`}
                        className={`mindmap-loading-step ${index <= activeStepIndex ? "active" : ""} ${index === activeStepIndex ? "current" : ""}`}
                      >
                        <span className="mindmap-loading-step-dot" aria-hidden="true" />
                        <span>{step}</span>
                      </div>
                    );
                  })}
                </div>
                <div className="mindmap-loading-track" aria-hidden="true">
                  <div
                    className="mindmap-loading-fill"
                    style={{ width: `${Math.max(10, Math.min(100, Math.round(aiProgress.value || 0)))}%` }}
                  />
                </div>
              </div>
            ) : aiPreview ? (
              <div className="mindmap-smart-create-body">
                {aiPreview.type === "expand" ? (
                  <>
                    <div className="mindmap-smart-section">
                      <div className="mindmap-box-title">Nhánh con AI đề xuất</div>
                      <SmartCreatePreviewTree items={aiPreview.items || []} />
                    </div>
                  </>
                ) : aiPreview.type === "polish" ? (
                  <div className="mindmap-smart-section">
                    <div className="mindmap-box-title">Preview sau khi polish</div>
                    <div className="mindmap-ai-preview-list">
                      <div className="mindmap-ai-preview-item">
                        <div>
                          <strong>{aiPreview.text || "-"}</strong>
                          <span>{aiPreview.note || "Chưa có content"}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="mindmap-smart-section">
                    <div className="mindmap-box-title">Content sau khi summarize</div>
                    <div className="mindmap-ai-preview-list">
                      <div className="mindmap-ai-preview-item">
                        <div>
                          <strong>{selectedNode?.text || "Node đang chọn"}</strong>
                          <span>{aiPreview.note || "Chưa có content"}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}
                <div className="mindmap-ai-preview-actions">
                  <button className="primary-button" type="button" onClick={applyAiPreview}>
                    Apply
                  </button>
                  <button className="ghost-button" type="button" onClick={dismissAiActionDialog}>
                    Dismiss
                  </button>
                </div>
              </div>
            ) : (
              <div className="mindmap-empty-inline">Chưa có preview AI cho action này.</div>
            )}
          </div>
        </div>
      ) : null}
      {smartCreateDialogOpen ? (
        <div className="mindmap-modal-backdrop" onClick={dismissSmartCreateDialog}>
          <div className="mindmap-smart-create-modal" onClick={(event) => event.stopPropagation()}>
            <div className="mindmap-smart-create-header">
              <div>
                <div className="mindmap-side-title">Smart Create</div>
                <h3>AI draft cho mindmap doanh thu</h3>
                <p>
                  {smartCreateLoading
                    ? "Đang tổng hợp context cơ hội và chuẩn bị cấu trúc map..."
                    : "Xem trước toàn bộ branch AI đề xuất trước khi áp dụng vào mindmap."}
                </p>
              </div>
              <button className="ghost-button" type="button" onClick={dismissSmartCreateDialog}>
                Dismiss
              </button>
            </div>
            {smartCreateLoading ? renderAiStepTracker("smart-create") : null}
            {smartCreateLoading ? (
              <div className="mindmap-smart-create-loading">
                <div className="mindmap-loading-orbit" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
                <div className="mindmap-loading-copy">
                  <strong>Ellie đang phác mindmap cho mục tiêu doanh thu</strong>
                  <span>AI đang gom revenue target, contract timing, stakeholder và action plan thành các branch khả dụng.</span>
                </div>
                <div className="mindmap-loading-progress">
                  <strong>{`${Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)))}%`}</strong>
                  <span>Tiến trình ước lượng để bạn dễ theo dõi khi AI đang xử lý.</span>
                </div>
                <div className="mindmap-loading-track" aria-hidden="true">
                  <div
                    className="mindmap-loading-fill"
                    style={{ width: `${Math.max(10, Math.min(100, Math.round(aiProgress.value || 0)))}%` }}
                  />
                </div>
              </div>
            ) : (
              <div className="mindmap-smart-create-body">
                {smartCreateStep === "setup" ? (
                  <>
                    <div className="mindmap-smart-create-copy">
                      <strong>{smartCreateForm.context_title}</strong>
                      <span>Thiết lập target, timeline và người liên quan trước khi AI dựng strategy mindmap.</span>
                    </div>
                    <div className="mindmap-smart-grid">
                      <label className="subtask-field">
                        <span>Doanh thu mục tiêu</span>
                        <input
                          value={smartCreateForm.target_revenue}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, target_revenue: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Quý mục tiêu</span>
                        <input
                          value={smartCreateForm.target_quarter}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, target_quarter: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Năm tài chính</span>
                        <input
                          value={smartCreateForm.fiscal_year}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, fiscal_year: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Từ ngày mục tiêu</span>
                        <input
                          type="date"
                          value={smartCreateForm.target_start_date}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, target_start_date: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Đến ngày mục tiêu</span>
                        <input
                          type="date"
                          value={smartCreateForm.target_end_date}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, target_end_date: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Lead time hợp đồng (ngày)</span>
                        <input
                          type="number"
                          min="0"
                          value={smartCreateForm.contract_lead_time_days}
                          onChange={(event) =>
                            setSmartCreateForm((current) => ({ ...current, contract_lead_time_days: event.target.value }))
                          }
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Chuẩn bị delivery (ngày)</span>
                        <input
                          type="number"
                          min="0"
                          value={smartCreateForm.delivery_prep_days}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, delivery_prep_days: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Đơn giá onsite</span>
                        <input
                          type="number"
                          min="0"
                          value={smartCreateForm.onsite_unit_price}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, onsite_unit_price: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Đơn giá offshore</span>
                        <input
                          type="number"
                          min="0"
                          value={smartCreateForm.offshore_unit_price}
                          onChange={(event) =>
                            setSmartCreateForm((current) => ({ ...current, offshore_unit_price: event.target.value }))
                          }
                        />
                      </label>
                      <label className="subtask-field">
                        <span>Mô hình bán ưu tiên</span>
                        <select
                          value={smartCreateForm.sales_model_preference}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, sales_model_preference: event.target.value }))}
                        >
                          {["T&M", "Fixed cost", "Cả hai"].map((item) => (
                            <option key={item} value={item}>
                              {item}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="subtask-field">
                        <span>Loại nhu cầu khách</span>
                        <select
                          value={smartCreateForm.customer_need_type}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, customer_need_type: event.target.value }))}
                        >
                          {["要件定義 / requirements", "Phát triển", "Bảo trì", "PoC / demo", "Chưa rõ"].map((item) => (
                            <option key={item} value={item}>
                              {item}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="subtask-field">
                        <span>Khả năng delivery</span>
                        <select
                          value={smartCreateForm.delivery_mode}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, delivery_mode: event.target.value }))}
                        >
                          {["Chỉ onsite", "Onsite + offshore", "Chưa rõ"].map((item) => (
                            <option key={item} value={item}>
                              {item}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="subtask-field full">
                        <span>Giả định thương mại</span>
                        <textarea
                          rows="3"
                          value={smartCreateForm.planning_notes}
                          onChange={(event) => setSmartCreateForm((current) => ({ ...current, planning_notes: event.target.value }))}
                        />
                      </label>
                      <label className="subtask-field full">
                        <span>Thông tin cần xác minh</span>
                        <textarea
                          rows="3"
                          value={smartCreateForm.planning_questions}
                          onChange={(event) =>
                            setSmartCreateForm((current) => ({ ...current, planning_questions: event.target.value }))
                          }
                        />
                      </label>
                    </div>
                    <div className="mindmap-smart-section">
                      <div className="mindmap-box-title">Người liên quan sẽ đưa vào prompt</div>
                      {(smartCreateForm.stakeholders || []).length ? (
                        <div className="mindmap-smart-stakeholder-editor">
                          {smartCreateForm.stakeholders.map((item, index) => (
                            <div key={`${item.person_name || "stakeholder"}-${index}`} className="mindmap-smart-stakeholder-card">
                              <label className="subtask-field">
                                <span>Tên</span>
                                <input
                                  value={item.person_name || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "person_name", event.target.value)}
                                />
                              </label>
                              <label className="subtask-field">
                                <span>Loại</span>
                                <select
                                  value={item.stakeholder_type || "AM"}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "stakeholder_type", event.target.value)}
                                >
                                  {SMART_CREATE_STAKEHOLDER_TYPES.map((option) => (
                                    <option key={option} value={option}>
                                      {option}
                                    </option>
                                  ))}
                                </select>
                              </label>
                              <label className="subtask-field">
                                <span>Vai trò trong cơ hội</span>
                                <input
                                  value={item.role_title || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "role_title", event.target.value)}
                                />
                              </label>
                              <label className="subtask-field">
                                <span>Giai đoạn tham gia</span>
                                <input
                                  value={item.involvement_stage || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "involvement_stage", event.target.value)}
                                />
                              </label>
                              <label className="subtask-field">
                                <span>Mốc hành động</span>
                                <input
                                  type="date"
                                  value={item.action_deadline || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "action_deadline", event.target.value)}
                                />
                              </label>
                              <label className="subtask-field full">
                                <span>Trách nhiệm chính</span>
                                <textarea
                                  rows="2"
                                  value={item.responsibility || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "responsibility", event.target.value)}
                                />
                              </label>
                              <label className="subtask-field full">
                                <span>Ghi chú / kết quả mong đợi</span>
                                <textarea
                                  rows="2"
                                  value={item.note || ""}
                                  onChange={(event) => updateSmartCreateStakeholder(index, "note", event.target.value)}
                                />
                              </label>
                              <div className="mindmap-smart-stakeholder-actions">
                                <button className="ghost-button" type="button" onClick={() => removeSmartCreateStakeholder(index)}>
                                  Xóa
                                </button>
                              </div>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="mindmap-empty-inline">Chưa có stakeholder. Bạn có thể thêm nhanh ngay tại đây trước khi generate.</div>
                      )}
                      <button className="soft-button" type="button" onClick={addSmartCreateStakeholder}>
                        Thêm người liên quan
                      </button>
                    </div>
                    <div className="mindmap-ai-preview-actions">
                      <button className="primary-button" type="button" onClick={runSmartCreateGeneration}>
                        Tạo strategy mindmap
                      </button>
                      <button className="ghost-button" type="button" onClick={dismissSmartCreateDialog}>
                        Dismiss
                      </button>
                    </div>
                  </>
                ) : aiPreview?.type === "smart-create" ? (
                  <>
                    {aiPreview.title ? <div className="mindmap-smart-create-title">{aiPreview.title}</div> : null}
                    {aiPreview.summary ? (
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Tóm tắt chiến lược</div>
                        <p className="mindmap-smart-summary">{aiPreview.summary}</p>
                      </div>
                    ) : null}
                    {aiPreview.assumptions?.length ? (
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Giả định AI đang dùng</div>
                        <ul className="mindmap-smart-bullets">
                          {aiPreview.assumptions.map((item, index) => (
                            <li key={`assumption-${index}`} className="mindmap-smart-bullet-item">
                              <span>{item}</span>
                              <button
                                className="mindmap-inline-delete"
                                type="button"
                                onClick={() => removeSmartCreateAssumption(index)}
                                aria-label={`Delete assumption ${index + 1}`}
                              >
                                ×
                              </button>
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                    {aiPreview.target_breakdown ? (
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Mục tiêu theo tháng</div>
                        <SmartCreateTargetBreakdown breakdown={aiPreview.target_breakdown} />
                      </div>
                    ) : null}
                    {aiPreview.stakeholder_plan?.length ? (
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Ai làm gì, khi nào</div>
                        <div className="mindmap-ai-preview-list">
                          {aiPreview.stakeholder_plan.map((item, index) => (
                            <SmartCreatePreviewRow
                              key={`stakeholder-plan-${index}`}
                              title={item.person_name || item.role_title || "Người phụ trách"}
                              subtitle={item.role_title || ""}
                              details={[item.responsibility, item.time_window, item.expected_outcome]}
                              onDelete={() => removeSmartCreateStakeholderPlan(index)}
                              ariaLabel={`Delete stakeholder plan ${index + 1}`}
                            />
                          ))}
                        </div>
                      </div>
                    ) : null}
                    {aiPreview.stats ? (
                      <div className="mindmap-smart-stats">
                        <span>{formatNumberLabel(aiPreview.stats.total_node_count)} nodes</span>
                        <span>{formatNumberLabel(aiPreview.stats.top_level_count)} nhánh chính</span>
                        <span>{formatNumberLabel(aiPreview.stats.max_depth)} tầng</span>
                        <span>{formatNumberLabel(aiPreview.stats.relation_count)} connector logic</span>
                      </div>
                    ) : null}
                    <div className="mindmap-smart-section">
                      <div className="mindmap-box-title">Cây mindmap preview</div>
                      <SmartCreatePreviewTree items={aiPreview.items || []} onDeleteItem={removeSmartCreatePreviewItem} />
                    </div>
                    {aiPreview.relations?.length ? (
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Connector logic preview</div>
                        <div className="mindmap-ai-preview-list">
                          {aiPreview.relations.map((relation, index) => (
                            <SmartCreatePreviewRow
                              key={`smart-relation-${index}`}
                              title={relation.label || relation.type || "relation"}
                              subtitle={`${relation.source_key} → ${relation.target_key}`}
                              details={relation.type ? [`Loại connector: ${relation.type}`] : []}
                              onDelete={() => removeSmartCreateRelation(index)}
                              ariaLabel={`Delete relation ${index + 1}`}
                            />
                          ))}
                        </div>
                      </div>
                    ) : null}
                    <div className="mindmap-ai-preview-actions">
                      <button className="primary-button" type="button" onClick={applyAiPreview}>
                        Apply
                      </button>
                      <button className="soft-button" type="button" onClick={() => setSmartCreateStep("setup")}>
                        Back to edit inputs
                      </button>
                      <button className="ghost-button" type="button" onClick={dismissSmartCreateDialog}>
                        Dismiss
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="mindmap-empty-inline">Chưa có dữ liệu preview từ AI.</div>
                )}
              </div>
            )}
          </div>
        </div>
      ) : null}
      {convertTasksDialogOpen ? (
        <div className="mindmap-modal-backdrop" onClick={dismissConvertTasksDialog}>
          <div className="mindmap-smart-create-modal mindmap-ai-action-modal" onClick={(event) => event.stopPropagation()}>
            <div className="mindmap-smart-create-header">
              <div>
                <div className="mindmap-side-title">Convert To Tasks</div>
                <h3>Chuyển mindmap thành công việc</h3>
                <p>Xem trước các task AI đề xuất, chỉnh lại nếu cần rồi mới tạo vào cơ hội hiện tại.</p>
              </div>
              <button className="ghost-button" type="button" onClick={dismissConvertTasksDialog}>
                Dismiss
              </button>
            </div>
            {convertTasksLoading ? renderAiStepTracker("convert-tasks") : null}
            {convertTasksLoading ? (
              <div className="mindmap-smart-create-loading">
                <div className="mindmap-loading-orbit" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
                <div className="mindmap-loading-copy">
                  <strong>Đang phân tích mindmap để tách task cụ thể</strong>
                  <span>AI đang đọc các nhánh hành động, stakeholder và timeline để đề xuất task phù hợp với cơ hội này.</span>
                </div>
                <div className="mindmap-loading-progress">
                  <strong>{`${Math.max(0, Math.min(100, Math.round(aiProgress.value || 0)))}%`}</strong>
                  <span>Tiến trình ước lượng để bạn dễ theo dõi khi AI đang xử lý.</span>
                </div>
                <div className="mindmap-loading-track" aria-hidden="true">
                  <div
                    className="mindmap-loading-fill"
                    style={{ width: `${Math.max(10, Math.min(100, Math.round(aiProgress.value || 0)))}%` }}
                  />
                </div>
              </div>
            ) : convertTasksPreview ? (
              <div className="mindmap-smart-create-body">
                {convertTasksPreview.summary ? (
                  <div className="mindmap-smart-section">
                    <div className="mindmap-box-title">Tóm tắt</div>
                    <p className="mindmap-smart-summary">{convertTasksPreview.summary}</p>
                  </div>
                ) : null}
                {convertTasksPreview.stats ? (
                  <div className="mindmap-smart-stats">
                    <span>{`${convertTasksPreview.stats.task_count || taskDrafts.length} task draft`}</span>
                    <span>{`${convertTasksPreview.stats.actionable_candidates || 0} nhánh hành động`}</span>
                    <span>{`${convertTasksPreview.stats.context_only_nodes || 0} nhánh context`}</span>
                  </div>
                ) : (
                  <div className="mindmap-smart-stats">
                    <span>{`${taskDrafts.length} task draft`}</span>
                  </div>
                )}
                {Array.isArray(convertTasksPreview?.stats?.skipped_labels) && convertTasksPreview.stats.skipped_labels.length ? (
                  <div className="mindmap-smart-warning">
                    {`Nhánh chỉ dùng làm context: ${convertTasksPreview.stats.skipped_labels.join(", ")}`}
                  </div>
                ) : null}
                <div className="mindmap-task-draft-list">
                  {taskDrafts.map((task, index) => (
                    <div key={`task-draft-${index}`} className="mindmap-task-draft-card">
                      <div className="mindmap-task-draft-header">
                        <div className="mindmap-task-draft-heading">
                          <strong>Task {index + 1}</strong>
                          {taskDraftErrors[index] ? <span className="mindmap-task-error">{taskDraftErrors[index]}</span> : null}
                        </div>
                        <button
                          className="ghost-icon-button"
                          type="button"
                          onClick={() => removeTaskDraft(index)}
                          aria-label={`Delete task draft ${index + 1}`}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                      <div className="mindmap-smart-grid">
                        <label className="subtask-field full">
                          <span>Tiêu đề</span>
                          <input value={task.title} onChange={(event) => updateTaskDraft(index, "title", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Stage</span>
                          <select value={task.stage_name} onChange={(event) => updateTaskDraft(index, "stage_name", event.target.value)}>
                            {(convertTasksPreview.stage_options || []).map((option) => (
                              <option key={`${option.stage_name}-${option.stage_status}`} value={option.stage_name}>
                                {option.stage_name}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="subtask-field">
                          <span>Stage status</span>
                          <input value={task.stage_status} onChange={(event) => updateTaskDraft(index, "stage_status", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Owner</span>
                          <input value={task.owner_name} onChange={(event) => updateTaskDraft(index, "owner_name", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>PIC</span>
                          <input value={task.pic_name} onChange={(event) => updateTaskDraft(index, "pic_name", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Trạng thái</span>
                          <input value={task.manual_status} onChange={(event) => updateTaskDraft(index, "manual_status", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Ưu tiên</span>
                          <input value={task.priority} onChange={(event) => updateTaskDraft(index, "priority", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Ngày bắt đầu</span>
                          <input type="date" value={task.start_date} onChange={(event) => updateTaskDraft(index, "start_date", event.target.value)} />
                        </label>
                        <label className="subtask-field">
                          <span>Deadline</span>
                          <input type="date" value={task.deadline} onChange={(event) => updateTaskDraft(index, "deadline", event.target.value)} />
                        </label>
                        {(task.deadline || task.date_reason || task.planning_anchor) ? (
                          <div className="mindmap-task-date-reason">
                            {task.deadline ? <strong>{`Deadline: ${task.deadline}`}</strong> : null}
                            {task.planning_anchor ? <span>{`Mốc bám theo: ${task.planning_anchor}`}</span> : null}
                            {task.date_reason ? <small>{task.date_reason}</small> : null}
                          </div>
                        ) : null}
                        <label className="subtask-field full">
                          <span>Next action</span>
                          <textarea rows="2" value={task.next_action} onChange={(event) => updateTaskDraft(index, "next_action", event.target.value)} />
                        </label>
                        <label className="subtask-field full">
                          <span>Mô tả</span>
                          <textarea rows="3" value={task.description} onChange={(event) => updateTaskDraft(index, "description", event.target.value)} />
                        </label>
                        <label className="subtask-field full">
                          <span>Tóm tắt cập nhật</span>
                          <textarea rows="2" value={task.latest_update_summary} onChange={(event) => updateTaskDraft(index, "latest_update_summary", event.target.value)} />
                        </label>
                      </div>
                      <div className="mindmap-smart-section">
                        <div className="mindmap-box-title">Subtasks</div>
                        {(task.subtasks || []).length ? (
                          <div className="mindmap-task-subtask-list">
                            {task.subtasks.map((subtask, subtaskIndex) => (
                              <div key={`subtask-${index}-${subtaskIndex}`} className="mindmap-task-subtask-card">
                                <label className="subtask-field full">
                                  <span>Tiêu đề</span>
                                  <input
                                    value={subtask.title}
                                    onChange={(event) => updateTaskDraftSubtask(index, subtaskIndex, "title", event.target.value)}
                                  />
                                </label>
                                <label className="subtask-field">
                                  <span>PIC</span>
                                  <input
                                    value={subtask.pic_name}
                                    onChange={(event) => updateTaskDraftSubtask(index, subtaskIndex, "pic_name", event.target.value)}
                                  />
                                </label>
                                <label className="subtask-field">
                                  <span>Deadline</span>
                                  <input
                                    type="date"
                                    value={subtask.deadline}
                                    onChange={(event) => updateTaskDraftSubtask(index, subtaskIndex, "deadline", event.target.value)}
                                  />
                                </label>
                                <label className="subtask-field full">
                                  <span>Ghi chú</span>
                                  <textarea
                                    rows="2"
                                    value={subtask.note}
                                    onChange={(event) => updateTaskDraftSubtask(index, subtaskIndex, "note", event.target.value)}
                                  />
                                </label>
                                <div className="mindmap-smart-stakeholder-actions">
                                  <button className="ghost-button" type="button" onClick={() => removeTaskDraftSubtask(index, subtaskIndex)}>
                                    Xóa subtask
                                  </button>
                                </div>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="mindmap-empty-inline">Chưa có subtask nào trong draft này.</div>
                        )}
                        <button className="soft-button" type="button" onClick={() => addTaskDraftSubtask(index)}>
                          Thêm subtask
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
                <div className="mindmap-ai-preview-actions">
                  <button className="primary-button" type="button" onClick={applyConvertedTasks} disabled={convertTasksApplying}>
                    {convertTasksApplying ? "Đang tạo task..." : "Tạo công việc"}
                  </button>
                  <button className="ghost-button" type="button" onClick={dismissConvertTasksDialog}>
                    Dismiss
                  </button>
                </div>
              </div>
            ) : (
              <div className="mindmap-empty-inline">Chưa có task preview từ AI.</div>
            )}
          </div>
        </div>
      ) : null}
      {confirmDialog ? (
        <div className="mindmap-modal-backdrop" onClick={() => setConfirmDialog(null)}>
          <div className="mindmap-smart-create-modal mindmap-confirm-modal" onClick={(event) => event.stopPropagation()}>
            <div className="mindmap-smart-create-header">
              <div>
                <div className="mindmap-side-title">Xác nhận</div>
                <h3>
                  {confirmDialog.kind === "smart-create-reset"
                    ? "Tạo mới hoàn toàn mindmap?"
                    : "Hủy quá trình AI hiện tại?"}
                </h3>
                <p>
                  {confirmDialog.kind === "smart-create-reset"
                    ? "Thao tác này sẽ xóa toàn bộ node và connector hiện tại, giữ lại root rồi tạo lại từ đầu."
                    : "Nếu xác nhận, quá trình AI đang chạy sẽ bị dừng ngay và kết quả chưa hoàn tất sẽ bị bỏ qua."}
                </p>
              </div>
            </div>
            <div className="mindmap-ai-preview-actions">
              <button className="primary-button" type="button" onClick={handleConfirmDialogAction}>
                OK
              </button>
              <button className="ghost-button" type="button" onClick={() => setConfirmDialog(null)}>
                Hủy
              </button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function MindmapEditorPage({ entityType, onNotice, onError }) {
  const params = useParams();
  const entityId = Number(entityType === "customer" ? params.customerId : params.opportunityId);
  const navigateBackTo = entityType === "customer" ? "/customers" : "/opportunities";

  if (!Number.isFinite(entityId) || entityId <= 0) {
    return (
      <div className="mindmap-editor-empty error">
        <strong>Invalid mindmap route</strong>
        <Link className="ghost-button" to={navigateBackTo}>
          Back
        </Link>
      </div>
    );
  }

  return (
    <ReactFlowProvider>
      <MindmapEditorInner
        entityType={entityType}
        entityId={entityId}
        navigateBackTo={navigateBackTo}
        onNotice={onNotice}
        onError={onError}
      />
    </ReactFlowProvider>
  );
}
