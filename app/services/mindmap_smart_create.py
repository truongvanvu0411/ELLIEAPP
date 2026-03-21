from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

from app.services.core import ValidationError, _clean

logger = logging.getLogger(__name__)


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", _clean(value).lower()).strip("-")
    return cleaned or uuid4().hex[:8]


def _format_money(service, value: Any, suffix: str = "VND") -> str:
    amount = service._coerce_number(value)
    return f"{int(round(amount)):,} {suffix}" if amount else f"0 {suffix}"


def _compact_units(value: float) -> str:
    if not value:
        return "0"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _format_mm(value: float) -> str:
    return f"{_compact_units(value)} mm"


def _format_date(service, value: str) -> str:
    parsed = service._coerce_date(value)
    if not parsed:
        return ""
    return parsed.strftime("%d/%m/%Y")


def _format_month_label(value: str) -> str:
    cleaned = _clean(value)
    if not cleaned:
        return ""
    parts = cleaned.split("/")
    if len(parts) == 2:
        return f"Tháng {parts[0]}/{parts[1]}"
    return cleaned


def _build_delivery_pattern_breakdown(
    service,
    planning: dict[str, Any],
    target_window_text: str,
    selling_window_text: str,
    monthly_target_text: str,
    *,
    target_currency: str,
) -> dict[str, Any]:
    commercial_months = [_format_month_label(item) for item in planning.get("commercial_month_labels", []) if _clean(item)]
    revenue_months = [_format_month_label(item) for item in planning.get("revenue_month_labels", []) if _clean(item)]
    revenue_start_text = _format_date(service, planning.get("revenue_start_date"))
    return {
        "target_revenue": _format_money(service, planning["target_revenue_value"], target_currency),
        "target_window": target_window_text,
        "selling_window": selling_window_text,
        "revenue_start": revenue_start_text or "-",
        "revenue_window": (
            f"{len(revenue_months)} tháng ghi nhận doanh thu"
            if revenue_months
            else "Chưa có tháng doanh thu hợp lệ trong kỳ này"
        ),
        "monthly_target": monthly_target_text,
        "commercial_months": commercial_months,
        "revenue_months": revenue_months,
        "warning": _clean(planning.get("revenue_warning")),
        "patterns": {
            "only_onsite": {
                "title": "Only onsite",
                "mm": f"{_format_mm(planning['only_onsite_mm'])} / tháng",
                "amount": f"{_format_money(service, planning['only_onsite_amount'], target_currency)} / tháng",
                "note": "Toàn bộ target tháng được gánh bởi onsite.",
            },
            "only_offshore": {
                "title": "Only offshore",
                "mm": f"{_format_mm(planning['only_offshore_mm'])} / tháng",
                "amount": f"{_format_money(service, planning['only_offshore_amount'], target_currency)} / tháng",
                "note": "Toàn bộ target tháng được gánh bởi offshore.",
            },
            "combined": {
                "title": "Combine onsite - offshore",
                "onsite_mm": f"{_format_mm(planning['combined_onsite_mm'])} / tháng",
                "onsite_amount": f"{_format_money(service, planning['combined_onsite_amount'], target_currency)} / tháng",
                "offshore_mm": f"{_format_mm(planning['combined_offshore_mm'])} / tháng",
                "offshore_amount": f"{_format_money(service, planning['combined_offshore_amount'], target_currency)} / tháng",
                "note": _clean(planning.get("combined_rationale")) or "Tách một phần onsite để giữ nhịp spec, phần còn lại đi offshore.",
            },
        },
    }


def _build_node(
    key: str,
    text: str,
    note: str,
    kind: str,
    side: str,
    *,
    owner_name: str = "",
    owner_role: str = "",
    due_hint: str = "",
    time_window: str = "",
    expected_outcome: str = "",
    condition_label: str = "",
    children: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "key": key,
        "text": text,
        "note": note,
        "kind": kind,
        "side": side,
        "metadata": {
            "owner_name": owner_name,
            "owner_role": owner_role,
            "due_hint": due_hint,
            "time_window": time_window,
            "expected_outcome": expected_outcome,
            "condition_label": condition_label,
        },
        "children": children or [],
    }


def _parse_json_payload(raw: str) -> dict[str, Any]:
    candidate = _clean(raw)
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", candidate, re.DOTALL | re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1)
    else:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = candidate[start : end + 1]
    return json.loads(candidate)


def _finalize_payload(service, payload: dict[str, Any], branch_count: int, fallback_stakeholders: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    items = payload.get("tree")
    if not isinstance(items, list):
        raise ValidationError("AI smart create returned an invalid tree.")
    normalized_items = [
        item
        for item in (service._normalize_ai_tree_item(item, fallback_side="right") for item in items[:branch_count])
        if item
    ]
    if not normalized_items:
        raise ValidationError("AI smart create returned no usable branches.")
    valid_keys = service._flatten_tree_keys(normalized_items)
    normalized_relations = service._normalize_ai_relations(payload.get("relations"), valid_keys)
    raw_breakdown = payload.get("target_breakdown") if isinstance(payload.get("target_breakdown"), dict) else {}
    target_breakdown = {
        str(key): (_clean(value) if isinstance(value, str) else value)
        for key, value in raw_breakdown.items()
    }
    stakeholder_plan = service._normalize_stakeholder_plan(payload.get("stakeholder_plan"))
    if not stakeholder_plan and fallback_stakeholders:
        stakeholder_plan = [
            {
                "person_name": _clean(item.get("person_name")),
                "role_title": _clean(item.get("role_title") or item.get("stakeholder_type")),
                "responsibility": _clean(item.get("responsibility")),
                "time_window": _clean(item.get("action_deadline") or item.get("involvement_stage")),
                "expected_outcome": _clean(item.get("note")),
            }
            for item in fallback_stakeholders[:8]
            if isinstance(item, dict)
        ]
    return {
        "title": _clean(payload.get("title")),
        "summary": _clean(payload.get("summary")),
        "assumptions": service._normalize_ai_string_list(payload.get("assumptions")),
        "target_breakdown": target_breakdown,
        "stakeholder_plan": stakeholder_plan,
        "items": normalized_items,
        "relations": normalized_relations,
        "stats": {
            "top_level_count": len(normalized_items),
            "total_node_count": len(valid_keys),
            "relation_count": len(normalized_relations),
            "max_depth": service._tree_depth(normalized_items),
        },
    }


def _choose_stakeholder(stakeholder_records: list[dict[str, Any]], *tokens: str, fallback_name: str, fallback_role: str) -> dict[str, str]:
    token_set = [token.lower() for token in tokens]
    for item in stakeholder_records:
        haystack = " ".join(
            [
                _clean(item.get("stakeholder_type")),
                _clean(item.get("role_title")),
                _clean(item.get("responsibility")),
                _clean(item.get("person_name")),
            ]
        ).lower()
        if any(token in haystack for token in token_set):
            return {
                "person_name": _clean(item.get("person_name")) or fallback_name,
                "role_title": _clean(item.get("role_title") or item.get("stakeholder_type")) or fallback_role,
                "responsibility": _clean(item.get("responsibility")),
                "time_window": _clean(item.get("action_deadline") or item.get("involvement_stage")),
                "expected_outcome": _clean(item.get("note")),
            }
    return {
        "person_name": fallback_name,
        "role_title": fallback_role,
        "responsibility": "",
        "time_window": "",
        "expected_outcome": "",
    }


def _build_generic_preview(service, target: str, entity_id: int) -> dict[str, Any]:
    with service.db.connection() as conn:
        context = service._entity_context(conn, target, entity_id)
    tree = [
        _build_node(
            "context",
            "Bối cảnh hiện tại",
            "Tóm tắt ngữ cảnh hiện có của entity.",
            "topic",
            "right",
            children=[
                _build_node(
                    "context-summary",
                    "Tóm tắt dữ liệu",
                    _clean(context)[:180] or "Đọc chi tiết entity để hiểu bối cảnh.",
                    "plan",
                    "right",
                    expected_outcome="Nắm được bức tranh hiện tại trước khi mở rộng map.",
                )
            ],
        ),
        _build_node(
            "actions",
            "Các hướng hành động tiếp theo",
            "Sinh sườn mindmap chung cho trường hợp chưa có planning context chi tiết.",
            "strategy",
            "left",
            children=[
                _build_node(
                    "actions-1",
                    "Làm rõ mục tiêu",
                    "Xác định mục tiêu cụ thể và kết quả mong đợi trước khi triển khai.",
                    "action",
                    "left",
                    expected_outcome="Có mục tiêu rõ ràng để dùng cho mindmap.",
                ),
                _build_node(
                    "actions-2",
                    "Xác minh thông tin còn thiếu",
                    "Liệt kê các câu hỏi mở cần giải đáp.",
                    "question",
                    "left",
                    expected_outcome="Bổ sung dữ liệu trước khi phát triển sâu hơn.",
                ),
            ],
        ),
        _build_node(
            "risks",
            "Rủi ro và fallback",
            "Luôn có một nhánh fallback ngay từ đầu.",
            "risk",
            "right",
            children=[
                _build_node(
                    "risks-1",
                    "Thiếu dữ liệu đầu vào",
                    "Nếu thông tin chưa đủ, ưu tiên hỏi lại thay vì giả định quá sâu.",
                    "fallback",
                    "right",
                    expected_outcome="Map vẫn usable mà không bịa fact.",
                )
            ],
        ),
    ]
    return _finalize_payload(
        service,
        {
            "title": f"Kế hoạch mindmap cho {target} {entity_id}",
            "summary": "Mindmap preview chung, dùng khi entity không phải opportunity hoặc chưa có planning context doanh thu.",
            "assumptions": ["Cần thêm planning context để tạo mindmap doanh thu sâu hơn."],
            "target_breakdown": {"goal": "Chưa có target revenue chi tiết."},
            "stakeholder_plan": [],
            "tree": tree,
            "relations": [],
        },
        4,
    )


def _build_default_stakeholder_plan(stakeholder_records: list[dict[str, Any]], am_owner: dict[str, str], delivery_owner: dict[str, str]) -> list[dict[str, str]]:
    plan: list[dict[str, str]] = []
    for item in stakeholder_records[:6]:
        plan.append(
            {
                "person_name": _clean(item.get("person_name")) or "Người phụ trách",
                "role_title": _clean(item.get("role_title") or item.get("stakeholder_type")) or "Role chưa rõ",
                "responsibility": _clean(item.get("responsibility")) or "Cần làm rõ trách nhiệm trong cơ hội.",
                "time_window": _clean(item.get("action_deadline") or item.get("involvement_stage")) or "Trong quý mục tiêu",
                "expected_outcome": _clean(item.get("note")) or "Tạo tiến triển thực chất cho cơ hội.",
            }
        )
    if not plan:
        plan.extend(
            [
                {
                    "person_name": am_owner["person_name"],
                    "role_title": am_owner["role_title"],
                    "responsibility": "Mở keyword, chốt meeting, dẫn dắt thương mại với khách.",
                    "time_window": "2 tuần đầu",
                    "expected_outcome": "Có scope sơ bộ và lịch follow-up rõ ràng.",
                },
                {
                    "person_name": delivery_owner["person_name"],
                    "role_title": delivery_owner["role_title"],
                    "responsibility": "Chuẩn bị capability deck, estimate sơ bộ, staffing mix.",
                    "time_window": "Trước proposal",
                    "expected_outcome": "Có cơ sở delivery để chốt mô hình bán.",
                },
            ]
        )
    return plan[:6]


def build_smart_create_preview(
    service,
    *,
    entity_type: str,
    entity_id: int,
    max_branches: int,
    target_revenue: str,
    target_quarter: str,
    fiscal_year: str,
    target_start_date: str,
    target_end_date: str,
    contract_lead_time_days: int | None,
    delivery_prep_days: int | None,
    onsite_unit_price: float | None,
    offshore_unit_price: float | None,
    sales_model_preference: str,
    customer_need_type: str,
    delivery_mode: str,
    planning_notes: str,
    planning_questions: str,
    stakeholders: list[dict[str, Any]] | None,
    ai_service,
) -> dict[str, Any]:
    target = service._validate_entity(entity_type)
    branch_count = max(4, min(int(max_branches or 7), 8))
    if target != "opportunity":
        return _build_generic_preview(service, target, entity_id)

    with service.db.connection() as conn:
        planning = service._build_smart_create_context(
            conn,
            entity_id,
            {
                "target_revenue": target_revenue,
                "target_quarter": target_quarter,
                "fiscal_year": fiscal_year,
                "target_start_date": target_start_date,
                "target_end_date": target_end_date,
                "contract_lead_time_days": contract_lead_time_days,
                "delivery_prep_days": delivery_prep_days,
                "onsite_unit_price": onsite_unit_price,
                "offshore_unit_price": offshore_unit_price,
                "sales_model_preference": sales_model_preference,
                "customer_need_type": customer_need_type,
                "delivery_mode": delivery_mode,
                "planning_notes": planning_notes,
                "planning_questions": planning_questions,
                "stakeholders": stakeholders,
            },
        )

    opportunity = planning["opportunity"]
    customer_name = _clean(opportunity.get("customer_name")) or "Khách hàng hiện tại"
    opportunity_title = _clean(opportunity.get("title")) or "Cơ hội chưa đặt tên"
    need_text = (_clean(planning["customer_need_type"]) or "").lower()
    sales_text = (_clean(planning["sales_model_preference"]) or "").lower()
    is_requirement_like = any(token in need_text for token in ("requirements", "requirement", "要件", "định nghĩa", "dinh nghia"))
    is_development_like = any(token in need_text for token in ("phát triển", "phat trien", "development", "dev"))
    is_maintenance_like = any(token in need_text for token in ("bảo trì", "bao tri", "maintenance", "vận hành", "van hanh"))
    prefers_tm = "t&m" in sales_text or "tm" in sales_text
    prefers_fixed = "fixed" in sales_text
    target_window_text = " - ".join(filter(None, [_format_date(service, planning["target_start_date"]), _format_date(service, planning["target_end_date"])]))
    target_window_text = target_window_text or planning["target_quarter"] or "Chưa xác định"
    selling_window_text = f"{planning['selling_days']} ngày bán thực tế (~{planning['selling_months']} tháng)"
    target_currency = _clean(planning.get("target_currency")).upper() or "JPY"
    pricing_currency = _clean(planning.get("pricing_currency")).upper() or target_currency
    revenue_month_labels = [item for item in planning.get("revenue_month_labels", []) if _clean(item)]
    active_monthly_target = planning["revenue_monthly_target"] if revenue_month_labels else 0.0
    monthly_target_text = _format_money(service, active_monthly_target, target_currency)
    revenue_start_text = _format_date(service, planning.get("revenue_start_date"))
    delivery_patterns = _build_delivery_pattern_breakdown(
        service,
        planning,
        target_window_text,
        selling_window_text,
        monthly_target_text,
        target_currency=target_currency,
    )
    stakeholder_records = [item for item in planning["stakeholders"] if isinstance(item, dict)]

    am_owner = _choose_stakeholder(stakeholder_records, "am", "account", fallback_name="AM TBD", fallback_role="AM")
    delivery_owner = _choose_stakeholder(stakeholder_records, "delivery", "tech", "se", fallback_name="Delivery Lead TBD", fallback_role="Delivery Lead")

    def default_assumptions() -> list[str]:
        assumptions = [
            f"Target cần đạt là {_format_money(service, planning['target_revenue_value'], target_currency)} trong khoảng {target_window_text}.",
            f"Selling window thực tế còn {selling_window_text} sau khi trừ {planning['contract_lead_time_days']} ngày thủ tục hợp đồng và {planning['delivery_prep_days']} ngày chuẩn bị delivery.",
            (
                f"Các tháng presales gồm {', '.join(_format_month_label(item) for item in planning.get('commercial_month_labels', []))}; doanh thu chỉ bắt đầu từ {revenue_start_text or 'tháng revenue đầu tiên'}."
                if planning.get("commercial_month_labels")
                else f"Doanh thu bắt đầu ghi nhận từ {revenue_start_text or 'tháng revenue đầu tiên'}."
            ),
            (
                f"Mức target tham chiếu là {monthly_target_text} trên các tháng có thể ghi nhận doanh thu."
                if planning.get("revenue_month_labels")
                else (planning.get("revenue_warning") or "Timeline hiện tại chưa còn tháng doanh thu hợp lệ.")
            ),
        ]
        if is_requirement_like:
            assumptions.append("Nhu cầu hiện tại nghiêng về 要件定義 / requirements, nên phương án mặc định ưu tiên onsite.")
        elif is_development_like:
            assumptions.append("Nhu cầu hiện tại nghiêng về phát triển, nên phương án mặc định ưu tiên mix onsite + offshore.")
        elif is_maintenance_like:
            assumptions.append("Nhu cầu hiện tại gần maintenance / vận hành, cần làm rõ phạm vi ổn định trước khi chốt staffing.")
        else:
            assumptions.append("Thông tin nhu cầu khách còn thiếu, AI phải sinh nhánh Cần xác minh thay vì bịa fact.")
        if prefers_tm and not prefers_fixed:
            assumptions.append("Mô hình bán hiện ưu tiên T&M.")
        elif prefers_fixed and not prefers_tm:
            assumptions.append("Mô hình bán hiện ưu tiên fixed cost nhưng phải kiểm chứng scope đủ rõ.")
        else:
            assumptions.append("Có thể cân nhắc cả T&M và fixed cost tùy độ rõ scope và khả năng staffing.")
        return assumptions[:6]

    def default_stakeholder_plan() -> list[dict[str, str]]:
        return _build_default_stakeholder_plan(stakeholder_records, am_owner, delivery_owner)

    def ai_brief() -> dict[str, Any]:
        brief_schema = {
            "name": "mindmap_smart_brief",
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "summary": {"type": "string"},
                    "assumptions": {"type": "array", "items": {"type": "string"}},
                    "action_focus": {"type": "array", "items": {"type": "string"}},
                    "validation_questions": {"type": "array", "items": {"type": "string"}},
                    "risk_focus": {"type": "array", "items": {"type": "string"}},
                    "stakeholder_plan": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "person_name": {"type": "string"},
                                "role_title": {"type": "string"},
                                "responsibility": {"type": "string"},
                                "time_window": {"type": "string"},
                                "expected_outcome": {"type": "string"},
                            },
                            "required": ["person_name", "role_title", "responsibility", "time_window", "expected_outcome"],
                        },
                    },
                },
                "required": ["summary", "assumptions", "action_focus", "validation_questions", "risk_focus", "stakeholder_plan"],
            },
        }
        forecast_lines = "\n".join(
            f"- {item.get('project_name') or opportunity_title} | {item.get('certainty') or '-'} | {item.get('rev_type') or '-'} | {_format_money(service, item.get('annual_rev_vnd'), 'VND')}"
            for item in planning["forecast_rows"][:6]
        ) or "- Chưa có forecast linked row."
        stakeholder_lines = "\n".join(
            f"- {item.get('person_name') or 'Chưa rõ'} | {item.get('role_title') or item.get('stakeholder_type') or '-'} | trách nhiệm: {item.get('responsibility') or '-'} | mốc: {item.get('action_deadline') or item.get('involvement_stage') or '-'}"
            for item in stakeholder_records[:6]
        ) or "- Chưa có stakeholder rõ ràng."
        prompt = (
            f"Cơ hội: {opportunity_title}\n"
            f"Khách hàng: {customer_name}\n"
            f"Pipeline: {opportunity.get('pipeline_status') or '-'} | Priority: {opportunity.get('priority_stage') or '-'} | Certainty: {opportunity.get('forecast_certainty') or '-'}\n"
            f"Target revenue: {_format_money(service, planning['target_revenue_value'], target_currency)}\n"
            f"Target window: {target_window_text}\n"
            f"Selling window: {selling_window_text}\n"
            f"Revenue starts from: {revenue_start_text or '-'}\n"
            f"Monthly target on revenue months: {monthly_target_text}\n"
            f"Onsite price: {_format_money(service, planning['onsite_unit_price'], pricing_currency)} | Offshore price: {_format_money(service, planning['offshore_unit_price'], pricing_currency)}\n"
            f"Only onsite: {_format_mm(planning['only_onsite_mm'])}/thang\n"
            f"Only offshore: {_format_mm(planning['only_offshore_mm'])}/thang\n"
            f"Combined de xuat: onsite {_format_mm(planning['combined_onsite_mm'])}/thang + offshore {_format_mm(planning['combined_offshore_mm'])}/thang\n"
            f"Sales model: {planning['sales_model_preference']}\n"
            f"Customer need: {planning['customer_need_type']}\n"
            f"Delivery mode: {planning['delivery_mode']}\n"
            f"Planning assumptions: {planning['planning_notes'] or '-'}\n"
            f"Questions to verify: {planning['planning_questions'] or '-'}\n"
            f"Stakeholders:\n{stakeholder_lines}\n"
            f"Forecast rows:\n{forecast_lines}\n\n"
            "Hãy trả về JSON cực gọn bằng tiếng Việt. "
            "Giữ nguyên tên riêng và thuật ngữ Nhật khi cần. "
            "Không tạo tree, chỉ tạo summary, assumptions ngắn, action_focus, validation_questions, risk_focus và stakeholder_plan. "
            "Mỗi mảng tối đa 5 item, mỗi item ngắn gọn, thực chiến, tránh lặp."
        )
        try:
            raw = ai_service._call_model(
                "Bạn là account planner thực chiến. Trả JSON gọn, tiếng Việt, không có prose ngoài JSON.",
                prompt,
                lane="planning",
                timeout_seconds=90,
                max_output_tokens=2200,
                reasoning_override="low",
                json_schema=brief_schema,
            )
            payload = _parse_json_payload(raw)
            return {
                "summary": _clean(payload.get("summary")),
                "assumptions": service._normalize_ai_string_list(payload.get("assumptions"), 6),
                "action_focus": service._normalize_ai_string_list(payload.get("action_focus"), 5),
                "validation_questions": service._normalize_ai_string_list(payload.get("validation_questions"), 5),
                "risk_focus": service._normalize_ai_string_list(payload.get("risk_focus"), 5),
                "stakeholder_plan": service._normalize_stakeholder_plan(payload.get("stakeholder_plan")),
            }
        except Exception as exc:
            logger.warning("Smart create AI brief fallback for opportunity %s: %s", entity_id, exc)
            return {
                "summary": (
                    f"Kế hoạch doanh thu cho {opportunity_title} tập trung vào {_format_money(service, planning['target_revenue_value'], target_currency)} "
                    f"trong {target_window_text}, bám selling window {selling_window_text}, doanh thu chỉ ghi nhận từ {revenue_start_text or 'mốc revenue phù hợp'}, "
                    "ưu tiên biến thông tin khách thành hành động thương mại và delivery cụ thể."
                ),
                "assumptions": default_assumptions(),
                "action_focus": [
                    "AM mở keyword với khách trong 2 tuần đầu để xác minh scope và decision path.",
                    "Delivery Lead chuẩn bị capability deck, estimate sơ bộ và staffing mix trước proposal.",
                    "Chốt một mốc proposal hoặc demonstration đủ cụ thể để khách nhìn thấy con đường thực hiện.",
                ],
                "validation_questions": [
                    "Khách đang cần requirements / 要件定義 hay development delivery thật sự?",
                    "Khách chấp nhận onsite only hay mix onsite + offshore?",
                    "Có thể chốt T&M trước rồi mở rộng scope sau hay cần fixed cost ngay từ đầu?",
                ],
                "risk_focus": [
                    "Thiếu scope rõ làm chậm proposal và trễ selling window.",
                    "Lead time hợp đồng ăn vào thời gian bán thực tế.",
                    "Không khóa được người phụ trách delivery đủ sớm sẽ làm deal mất tính khả thi.",
                ],
                "stakeholder_plan": default_stakeholder_plan(),
            }

    brief = ai_brief()
    assumptions = brief["assumptions"] or default_assumptions()
    stakeholder_plan = brief["stakeholder_plan"] or default_stakeholder_plan()
    action_focus = brief["action_focus"] or [
        "AM phải mở keyword và chốt discovery càng sớm càng tốt.",
        "Delivery Lead phải chuẩn bị tài liệu năng lực, estimate và staffing plan.",
        "Cần có một bước demo hoặc proposal để khách thấy đường thực hiện rõ ràng.",
    ]
    validation_questions = brief["validation_questions"] or [
        "Khách đang ưu tiên requirements hay development?",
        "Khách có chấp nhận offshore hay chỉ onsite?",
        "Ai là người quyết định model thương mại và timeline ký?",
    ]
    risk_focus = brief["risk_focus"] or [
        "Scope mơ hồ",
        "Lead time hợp đồng quá dài",
        "Chưa khóa được owner delivery",
    ]

    def build_month_nodes(side: str) -> list[dict[str, Any]]:
        month_plan = planning.get("month_plan") or []
        if not month_plan:
            return []

        commercial_focuses = [
            "Mở hearing, discovery và lấy thêm keyword từ khách.",
            "Làm rõ scope, estimate, demo hoặc proposal.",
            "Đàm phán mô hình thương mại, timeline và staffing.",
            "Khóa commercial path, chuẩn bị hợp đồng và delivery readiness.",
        ]
        revenue_focuses = [
            "Bắt đầu ghi nhận doanh thu, giữ cam kết start và chốt staffing thực tế.",
            "Ổn định delivery, giữ nhịp follow-up và bám doanh thu tháng.",
            "Mở rộng scope hoặc tăng manpower để bám target còn lại.",
            "Chốt phần doanh thu cuối kỳ và chuẩn bị bước tiếp theo.",
        ]

        month_nodes: list[dict[str, Any]] = []
        commercial_index = 0
        revenue_index = 0
        for month in month_plan[:6]:
            month_start = _format_date(service, month.get("start_date"))
            month_end = _format_date(service, month.get("end_date"))
            label = _format_month_label(month.get("label"))
            is_revenue_month = _clean(month.get("kind")) == "revenue"
            focus = (
                revenue_focuses[min(revenue_index, len(revenue_focuses) - 1)]
                if is_revenue_month
                else commercial_focuses[min(commercial_index, len(commercial_focuses) - 1)]
            )
            month_key = _clean(month.get("label")).replace("/", "") or uuid4().hex[:6]
            children = [
                _build_node(
                    f"timeline-month-{month_key}-action",
                    "Action trọng tâm",
                    focus,
                    "action",
                    side,
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    time_window=f"{month_start} - {month_end}",
                    expected_outcome=(
                        "Tạo tiến triển thương mại đủ rõ để mở tháng ghi nhận doanh thu."
                        if not is_revenue_month
                        else "Bám doanh thu tháng và giữ nhịp delivery/commercial."
                    ),
                )
            ]
            if is_revenue_month:
                children.insert(
                    0,
                    _build_node(
                        f"timeline-month-{month_key}-target",
                        "Target doanh thu tháng",
                        monthly_target_text,
                        "metric",
                        side,
                        owner_name=am_owner["person_name"],
                        owner_role=am_owner["role_title"],
                        time_window=label,
                        expected_outcome="Có mốc doanh thu cụ thể để bám trong tháng revenue-bearing.",
                    ),
                )
                revenue_index += 1
            else:
                children.insert(
                    0,
                    _build_node(
                        f"timeline-month-{month_key}-commercial",
                        "Mục tiêu thương mại tháng",
                        "Tháng này chưa ghi nhận doanh thu; ưu tiên discovery, proposal, xác minh scope hoặc chốt commercial path.",
                        "plan",
                        side,
                        owner_name=am_owner["person_name"],
                        owner_role=am_owner["role_title"],
                        time_window=label,
                        expected_outcome="Mở điều kiện để doanh thu có thể bắt đầu từ các tháng sau.",
                    ),
                )
                commercial_index += 1
            month_nodes.append(
                _build_node(
                    f"timeline-month-{month_key}",
                    label,
                    (
                        f"Giai đoạn revenue-bearing từ {month_start} đến {month_end}."
                        if is_revenue_month
                        else f"Giai đoạn pre-sales từ {month_start} đến {month_end}."
                    ),
                    "timeline",
                    side,
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    due_hint=month_end,
                    time_window=f"{month_start} - {month_end}",
                    expected_outcome=(
                        "Tháng này phải carry doanh thu thực tế."
                        if is_revenue_month
                        else "Tháng này tập trung chốt điều kiện để mở doanh thu."
                    ),
                    children=children,
                )
            )
        return month_nodes

    people_children = []
    for item in stakeholder_plan[:5]:
        person_name = item["person_name"] or "Người phụ trách TBD"
        role_title = item["role_title"] or "Vai trò TBD"
        responsibility = item["responsibility"] or "Cần làm rõ trách nhiệm trong cơ hội."
        time_window = item["time_window"] or "Trong quý mục tiêu"
        outcome = item["expected_outcome"] or "Tạo bước tiến cụ thể cho cơ hội."
        people_children.append(
            _build_node(
                f"stakeholder-{_slugify(person_name)}",
                person_name,
                responsibility,
                "owner",
                "left",
                owner_name=person_name,
                owner_role=role_title,
                due_hint=time_window,
                time_window=time_window,
                expected_outcome=outcome,
                children=[
                    _build_node(
                        f"stakeholder-{_slugify(person_name)}-responsibility",
                        "Trách nhiệm chính",
                        responsibility,
                        "action",
                        "left",
                        owner_name=person_name,
                        owner_role=role_title,
                        time_window=time_window,
                        expected_outcome=outcome,
                    ),
                    _build_node(
                        f"stakeholder-{_slugify(person_name)}-checkpoint",
                        "Kết quả cần có",
                        outcome,
                        "metric",
                        "left",
                        owner_name=person_name,
                        owner_role=role_title,
                        time_window=time_window,
                        expected_outcome="Có checkpoint để review tiến độ.",
                    ),
                ],
            )
        )
    if not people_children:
        people_children.append(
            _build_node(
                "stakeholder-gap",
                "Cần phân công người phụ trách",
                "Chưa có stakeholder đủ rõ, nên phải gán AM, Delivery Lead và đầu mối khách trước khi triển khai sâu.",
                "question",
                "left",
                owner_name=am_owner["person_name"],
                owner_role=am_owner["role_title"],
                time_window="Ngay trong 1 tuần đầu",
                expected_outcome="Có owner cho từng nhánh chính của cơ hội.",
            )
        )

    if is_requirement_like:
        need_strategy_children = [
            _build_node(
                "strategy-requirements",
                "Nếu nhu cầu là 要件定義 / requirements",
                "Ưu tiên onsite, discovery sâu và workshop với khách trước khi scale offshore.",
                "decision",
                "right",
                owner_name=am_owner["person_name"],
                owner_role=am_owner["role_title"],
                due_hint="Trong tháng đầu",
                time_window="2-4 tuần đầu",
                expected_outcome="Khóa scope ban đầu và xác định vai trò onsite.",
                condition_label="Bias onsite",
                children=[
                    _build_node(
                        "strategy-requirements-action-1",
                        "AM mở keyword và chốt workshop",
                        "Mở câu chuyện business, bối cảnh pain point và nhu cầu thực của khách.",
                        "action",
                        "right",
                        owner_name=am_owner["person_name"],
                        owner_role=am_owner["role_title"],
                        due_hint="2 tuần đầu",
                        time_window="Tuần 1-2",
                        expected_outcome="Có meeting với đúng người và danh sách câu hỏi xác minh.",
                    ),
                    _build_node(
                        "strategy-requirements-action-2",
                        "Delivery Lead chuẩn bị capability deck",
                        "Chuẩn bị tài liệu năng lực và cách tiếp cận phù hợp với yêu cầu onsite.",
                        "action",
                        "right",
                        owner_name=delivery_owner["person_name"],
                        owner_role=delivery_owner["role_title"],
                        due_hint="Trước workshop",
                        time_window="Tuần 1-2",
                        expected_outcome="Khách thấy năng lực delivery thực tế.",
                    ),
                ],
            )
        ]
    else:
        need_strategy_children = [
            _build_node(
                "strategy-development",
                "Nếu nhu cầu là phát triển / delivery thật",
                "Ưu tiên mix onsite để chốt scope và offshore để scale effort đạt target doanh thu.",
                "decision",
                "right",
                owner_name=am_owner["person_name"],
                owner_role=am_owner["role_title"],
                due_hint="Tháng đầu",
                time_window="2-4 tuần đầu",
                expected_outcome="Có phương án staffing và commercial model hợp lý.",
                condition_label="Bias mix onsite + offshore",
                children=[
                    _build_node(
                        "strategy-development-action-1",
                        "Làm demo / estimate / proposal",
                        "Cho khách thấy đường thực hiện rõ ràng và mốc triển khai khả thi.",
                        "action",
                        "right",
                        owner_name=delivery_owner["person_name"],
                        owner_role=delivery_owner["role_title"],
                        due_hint="Trước proposal",
                        time_window="Tháng 1-2",
                        expected_outcome="Khách có hình dung rõ để ra quyết định thương mại.",
                    ),
                    _build_node(
                        "strategy-development-action-2",
                        "Tách phần onsite và offshore",
                        "Làm rõ phần nào cần onsite, phần nào có thể giao offshore để tối ưu target.",
                        "action",
                        "right",
                        owner_name=delivery_owner["person_name"],
                        owner_role=delivery_owner["role_title"],
                        due_hint="Khi draft staffing",
                        time_window="Tháng 1-2",
                        expected_outcome="Có cost structure và staffing mix đủ chốt deal.",
                    ),
                ],
            )
        ]

    commercial_model_children = [
        _build_node(
            "commercial-model-tm",
            "Nếu đi theo T&M",
            "Phù hợp khi scope còn biến động nhưng khách chấp nhận bắt đầu theo manpower / month.",
            "plan",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Trước proposal",
            time_window="Tháng 1-2",
            expected_outcome="Có đề bài staffing và timeline rõ để chốt nhanh hơn.",
            condition_label="T&M",
        ),
        _build_node(
            "commercial-model-fixed",
            "Nếu đi theo fixed cost",
            "Chỉ nên chọn khi scope đủ rõ và delivery estimate đủ chắc.",
            "plan",
            "right",
            owner_name=delivery_owner["person_name"],
            owner_role=delivery_owner["role_title"],
            due_hint="Sau khi đủ scope",
            time_window="Tháng 2",
            expected_outcome="Không bán thiếu effort và tránh rủi ro margin.",
            condition_label="Fixed cost",
        ),
    ]

    verification_children = [
        _build_node(
            f"question-{index}",
            f"Cần xác minh {index}",
            question,
            "question",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Trước proposal",
            time_window="Trong tháng đầu",
            expected_outcome="Giảm giả định sai và tăng chất lượng proposal.",
        )
        for index, question in enumerate(validation_questions[:5], start=1)
    ]
    risk_children = [
        _build_node(
            f"risk-{index}",
            f"Rủi ro {index}",
            risk_text,
            "risk",
            "left",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Review hàng tuần",
            time_window="Toàn bộ selling window",
            expected_outcome="Có theo dõi để kích hoạt fallback sớm.",
            children=[
                _build_node(
                    f"risk-{index}-fallback",
                    "Fallback đi kèm",
                    "Nếu rủi ro xảy ra, chuyển sang package nhỏ hơn hoặc chốt phase trước để giữ doanh thu.",
                    "fallback",
                    "left",
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    time_window="Ngay khi rủi ro xuất hiện",
                    expected_outcome="Không để cơ hội trượt khỏi quý mục tiêu.",
                )
            ],
        )
        for index, risk_text in enumerate(risk_focus[:4], start=1)
    ]
    first_actions_children = [
        _build_node(
            f"first-action-{index}",
            f"Ưu tiên {index}",
            action_text,
            "action",
            "left",
            owner_name=am_owner["person_name"] if index <= 2 else delivery_owner["person_name"],
            owner_role=am_owner["role_title"] if index <= 2 else delivery_owner["role_title"],
            due_hint="2 tuần đầu",
            time_window="Tuần 1-2",
            expected_outcome="Tạo đủ chất liệu để proposal và decision path rõ ràng.",
        )
        for index, action_text in enumerate(action_focus[:4], start=1)
    ]
    if revenue_month_labels:
        goal_target_children = [
            _build_node(
                "goal-monthly",
                "Mức cần đạt trên các tháng revenue",
                monthly_target_text,
                "metric",
                "right",
                owner_name=am_owner["person_name"],
                owner_role=am_owner["role_title"],
                time_window=", ".join(_format_month_label(item) for item in revenue_month_labels[:4]),
                expected_outcome="Có mốc monthly target để lập kế hoạch bán trên các tháng thực sự ghi nhận doanh thu.",
                children=[
                    _build_node(
                        "goal-equivalent",
                        "Pattern staffing theo target tháng",
                        "So sánh 3 phương án: only onsite, only offshore và combine onsite-offshore trước khi chốt proposal.",
                        "metric",
                        "right",
                        owner_name=delivery_owner["person_name"],
                        owner_role=delivery_owner["role_title"],
                        time_window="Trước proposal",
                        expected_outcome="Biết mix staffing nào khả thi với target doanh thu từng tháng revenue.",
                        children=[
                            _build_node(
                                "goal-pattern-onsite",
                                "Only onsite",
                                f"{_format_mm(planning['only_onsite_mm'])}/tháng - {_format_money(service, planning['only_onsite_amount'], target_currency)}/tháng.",
                                "metric",
                                "right",
                                owner_name=delivery_owner["person_name"],
                                owner_role=delivery_owner["role_title"],
                                expected_outcome="Thấy rõ kịch bản chỉ bán onsite cần bao nhiêu mm mỗi tháng revenue.",
                            ),
                            _build_node(
                                "goal-pattern-offshore",
                                "Only offshore",
                                f"{_format_mm(planning['only_offshore_mm'])}/tháng - {_format_money(service, planning['only_offshore_amount'], target_currency)}/tháng.",
                                "metric",
                                "right",
                                owner_name=delivery_owner["person_name"],
                                owner_role=delivery_owner["role_title"],
                                expected_outcome="Thấy rõ kịch bản chỉ bán offshore cần bao nhiêu mm mỗi tháng revenue.",
                            ),
                            _build_node(
                                "goal-pattern-combined",
                                "Combine onsite - offshore",
                                (
                                    f"Onsite {_format_mm(planning['combined_onsite_mm'])}/tháng + "
                                    f"offshore {_format_mm(planning['combined_offshore_mm'])}/tháng. "
                                    f"{_clean(planning.get('combined_rationale'))}"
                                ),
                                "metric",
                                "right",
                                owner_name=delivery_owner["person_name"],
                                owner_role=delivery_owner["role_title"],
                                expected_outcome="Có baseline mix onsite-offshore hợp lý để đi vào proposal và staffing plan.",
                            ),
                        ],
                    )
                ],
            )
        ]
    else:
        goal_target_children = [
            _build_node(
                "goal-warning",
                "Timeline hiện tại chưa có tháng ghi nhận doanh thu",
                planning.get("revenue_warning") or "Lead time hợp đồng và chuẩn bị delivery đang ăn hết kỳ mục tiêu; cần tách phase hoặc kéo lại timeline.",
                "risk",
                "right",
                owner_name=am_owner["person_name"],
                owner_role=am_owner["role_title"],
                time_window=target_window_text,
                expected_outcome="Nhìn ra sớm việc kỳ hiện tại chưa thể ghi nhận doanh thu để xử lý bằng fallback phù hợp.",
                children=[
                    _build_node(
                        "goal-warning-fallback",
                        "Fallback theo phase",
                        "Chốt hearing/discovery/proposal trong kỳ này và dời revenue sang phase kế tiếp hoặc hạ target về mức khả thi hơn.",
                        "fallback",
                        "right",
                        owner_name=am_owner["person_name"],
                        owner_role=am_owner["role_title"],
                        time_window=target_window_text,
                        expected_outcome="Không ép forecast doanh thu lên các tháng chỉ mới pre-sales.",
                    )
                ],
            )
        ]

    tree = [
        _build_node(
            "goal",
            f"Mục tiêu doanh thu cho {opportunity_title}",
            f"Bám target {_format_money(service, planning['target_revenue_value'], target_currency)} trong {target_window_text}.",
            "goal",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint=planning["target_end_date"] or planning["target_quarter"],
            time_window=target_window_text,
            expected_outcome="Đạt hoặc tiệm cận target doanh thu đúng kỳ.",
            children=[
                _build_node(
                    "goal-target",
                    f"Target {_format_money(service, planning['target_revenue_value'], target_currency)}",
                    f"Selling window còn {selling_window_text}. Doanh thu chỉ bắt đầu ghi nhận từ {revenue_start_text or 'mốc revenue phù hợp'}.",
                    "metric",
                    "right",
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    time_window=target_window_text,
                    expected_outcome="Biết rõ mức doanh thu phải bám.",
                    children=goal_target_children,
                )
            ],
        ),
        _build_node(
            "strategy",
            "Chiến lược thương mại",
            "Phân nhánh theo nhu cầu khách, mô hình bán và khả năng delivery.",
            "strategy",
            "left",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Trong tháng đầu",
            time_window="Tháng 1-2",
            expected_outcome="Có đường đi thương mại rõ ràng, không brainstorm chung chung.",
            children=[
                *need_strategy_children,
                _build_node(
                    "strategy-model",
                    "Quyết định mô hình bán",
                    "Chọn T&M, fixed cost hoặc hybrid dựa trên độ rõ scope và mức chấp nhận của khách.",
                    "decision",
                    "right",
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    due_hint="Trước proposal",
                    time_window="Tháng 1-2",
                    expected_outcome="Khóa được đường thương mại chính trước khi trình khách.",
                    children=commercial_model_children,
                ),
            ],
        ),
        _build_node(
            "timeline",
            "Kế hoạch theo thời gian",
            "Đi từ discovery đến proposal, commercial close và delivery readiness.",
            "timeline",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint=planning["target_end_date"] or planning["target_quarter"],
            time_window=target_window_text,
            expected_outcome="Có milestone rõ để bám trong quý.",
            children=build_month_nodes("right")
            or [
                _build_node(
                    "timeline-phase-1",
                    "2 tuần đầu",
                    "Mở keyword, xác minh scope, người quyết định và commercial path.",
                    "timeline",
                    "right",
                    owner_name=am_owner["person_name"],
                    owner_role=am_owner["role_title"],
                    time_window="2 tuần đầu",
                    expected_outcome="Có discovery đủ sâu.",
                ),
                _build_node(
                    "timeline-phase-2",
                    "2-4 tuần tiếp theo",
                    "Chuẩn bị demo / estimate / proposal và chốt hướng deal.",
                    "timeline",
                    "right",
                    owner_name=delivery_owner["person_name"],
                    owner_role=delivery_owner["role_title"],
                    time_window="Tuần 3-4",
                    expected_outcome="Có proposal hoặc phương án commercial rõ ràng.",
                ),
            ],
        ),
        _build_node(
            "people",
            "Ai làm gì, khi nào",
            "Từng người liên quan cần có trách nhiệm, mốc thời gian và đầu ra mong đợi.",
            "owner",
            "left",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Review hàng tuần",
            time_window="Toàn bộ cơ hội",
            expected_outcome="Mọi người biết mình phải làm gì để đẩy cơ hội đi tiếp.",
            children=people_children,
        ),
        _build_node(
            "first-actions",
            "Chuỗi hành động ưu tiên",
            "Những việc phải làm ngay để không lãng phí selling window.",
            "plan",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="2 tuần đầu",
            time_window="Tuần 1-2",
            expected_outcome="Tạo tiến triển thực chất đủ để chuyển sang proposal/commercial.",
            children=first_actions_children,
        ),
        _build_node(
            "questions",
            "Điều cần xác minh với khách",
            "Nếu thiếu dữ liệu thì ưu tiên hỏi cho đúng, không bịa ra giả định quá chắc.",
            "question",
            "left",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Trước proposal",
            time_window="Tháng 1",
            expected_outcome="Giảm unknown trước khi commit solution và model bán.",
            children=verification_children,
        ),
        _build_node(
            "risks",
            "Rủi ro và fallback",
            "Nhìn trước các điểm chặn deal và chuẩn bị đường thoát.",
            "risk",
            "right",
            owner_name=am_owner["person_name"],
            owner_role=am_owner["role_title"],
            due_hint="Review hàng tuần",
            time_window="Toàn bộ quý",
            expected_outcome="Kích hoạt fallback sớm nếu điều kiện xấu đi.",
            children=risk_children,
        ),
    ][:branch_count]

    relations = [
        {"source_key": "questions", "target_key": "strategy-model", "type": "enables", "label": "Thông tin xác minh giúp chốt mô hình bán"},
        {"source_key": "first-actions", "target_key": "timeline", "type": "drives", "label": "Action 2 tuần đầu quyết định milestone phía sau"},
        {"source_key": "strategy-model", "target_key": "people", "type": "owned_by", "label": "Cần owner rõ cho từng nhánh thương mại"},
        {"source_key": "goal-monthly", "target_key": "strategy", "type": "drives", "label": "Monthly target quyết định cách bán"},
        {"source_key": "questions", "target_key": "risks", "type": "validates", "label": "Thiếu xác minh làm rủi ro tăng"},
        {
            "source_key": "strategy-development-action-1" if is_development_like or not is_requirement_like else "strategy-requirements-action-2",
            "target_key": "timeline",
            "type": "supports",
            "label": "Demo / deck tốt sẽ đẩy nhanh timeline",
        },
    ]

    payload = {
        "title": f"Kế hoạch doanh thu - {opportunity_title} / {customer_name}",
        "summary": brief["summary"]
        or (
            f"Lộ trình thực hiện cho {opportunity_title} tập trung vào target {_format_money(service, planning['target_revenue_value'], target_currency)}, "
            f"bám selling window {selling_window_text}, làm rõ ai làm gì và mốc nào cần chốt để đạt mục tiêu."
        ),
        "assumptions": assumptions,
        "target_breakdown": delivery_patterns,
        "stakeholder_plan": stakeholder_plan,
        "tree": tree,
        "relations": relations,
    }
    return _finalize_payload(service, payload, branch_count, fallback_stakeholders=planning["stakeholders"])
