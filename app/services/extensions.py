from __future__ import annotations

import json
import logging
import re
import shutil
import socket
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4
from urllib import error as urllib_error
from urllib import request as urllib_request

from app.constants import (
    DEFAULT_AI_PLANNING_MODEL,
    DEFAULT_AI_PROVIDER,
    DEFAULT_AI_TEXT_MODEL,
    AI_SETTING_KEYS,
    ATTACHMENTS_DIR,
    DEFAULT_JPY_VND_RATE,
    FORECAST_CERTAINTIES,
    MASTER_CATEGORY_PIPELINE_STATUS,
    MASTER_CATEGORY_PRIORITY_STAGE,
    MASTER_DEFAULTS,
    MINDMAP_NODE_TYPES,
    REV_TYPES,
    SYSTEM_SETTING_KEYS,
)
from app.database import DatabaseManager
from app.services.core import (
    MasterDataService,
    OpportunityService,
    UserService,
    ValidationError,
    _clean,
    _json_dumps,
    _json_loads,
    _load_workbook_resilient,
    _money_round,
    _normalize_expected_revenue,
    _normalize_month_key,
    _parse_deadline,
    _source_hash,
)
from app.services.mindmap_smart_create import build_smart_create_preview

logger = logging.getLogger(__name__)


def _extract_json_candidate(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        while lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char not in "[{":
            continue
        try:
            _, end = decoder.raw_decode(text[index:])
            return text[index : index + end]
        except json.JSONDecodeError:
            continue
    return text


def _load_json_loose(raw: str) -> Any:
    candidate = _extract_json_candidate(raw)
    if not candidate:
        raise json.JSONDecodeError("Empty JSON candidate", raw or "", 0)
    return json.loads(candidate)


def _normalize_model_text(value: str) -> str:
    text = _clean(value)
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1].strip()
    return text


def _extract_expand_suggestions(raw: str, limit: int) -> list[dict[str, str]]:
    suggestions: list[dict[str, str]] = []
    candidate = _extract_json_candidate(raw)
    object_chunks = re.findall(r"\{[^{}]*\}", candidate or raw or "", flags=re.DOTALL)
    for chunk in object_chunks:
        text_match = re.search(r'"text"\s*:\s*"([^"]+)"', chunk)
        if not text_match:
            continue
        note_match = re.search(r'"note"\s*:\s*"([^"]*)"', chunk)
        kind_match = re.search(r'"kind"\s*:\s*"([^"]*)"', chunk)
        text = _clean(text_match.group(1))
        if not text:
            continue
        suggestions.append(
            {
                "text": text,
                "note": _clean(note_match.group(1)) if note_match else "",
                "kind": _clean(kind_match.group(1)) if kind_match else "topic",
            }
        )
        if len(suggestions) >= limit:
            break
    return suggestions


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
    customers_created: int
    opportunities_created: int
    tasks_created: int


class AppSettingsService:
    DEFAULTS = {
        AI_SETTING_KEYS["enabled"]: "0",
        AI_SETTING_KEYS["provider"]: DEFAULT_AI_PROVIDER,
        AI_SETTING_KEYS["openai_api_key"]: "",
        AI_SETTING_KEYS["gemini_api_key"]: "",
        AI_SETTING_KEYS["openai_reasoning"]: "medium",
        AI_SETTING_KEYS["openai_planning_model"]: "gpt-5.4",
        AI_SETTING_KEYS["openai_text_model"]: "gpt-5-mini",
        AI_SETTING_KEYS["gemini_planning_model"]: DEFAULT_AI_PLANNING_MODEL,
        AI_SETTING_KEYS["gemini_text_model"]: DEFAULT_AI_TEXT_MODEL,
        SYSTEM_SETTING_KEYS["jpy_vnd_rate"]: str(DEFAULT_JPY_VND_RATE),
        SYSTEM_SETTING_KEYS["ai_provider"]: DEFAULT_AI_PROVIDER,
        SYSTEM_SETTING_KEYS["ai_default_planning_model"]: DEFAULT_AI_PLANNING_MODEL,
        SYSTEM_SETTING_KEYS["ai_default_text_model"]: DEFAULT_AI_TEXT_MODEL,
    }

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_many(self, keys: list[str]) -> dict[str, str]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT key, value FROM app_settings WHERE key IN ({','.join('?' for _ in keys)})",
                keys,
            ).fetchall()
        values = {row["key"]: row["value"] or "" for row in rows}
        return {key: values.get(key, self.DEFAULTS.get(key, "")) for key in keys}

    def get_many_raw(self, keys: list[str]) -> dict[str, str]:
        with self.db.connection() as conn:
            rows = conn.execute(
                f"SELECT key, value FROM app_settings WHERE key IN ({','.join('?' for _ in keys)})",
                keys,
            ).fetchall()
        return {row["key"]: row["value"] or "" for row in rows}

    def set_many(self, payload: dict[str, Any]) -> None:
        with self.db.connection() as conn:
            for key, value in payload.items():
                conn.execute(
                    """
                    INSERT INTO app_settings (key, value, updated_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = CURRENT_TIMESTAMP
                    """,
                    (key, "" if value is None else str(value)),
                )

    def get_ai_settings(self) -> dict[str, Any]:
        values = self.get_many(list(self.DEFAULTS.keys()))
        openai_api_key = values[AI_SETTING_KEYS["openai_api_key"]]
        gemini_api_key = values[AI_SETTING_KEYS["gemini_api_key"]]
        return {
            "ai_enabled": values[AI_SETTING_KEYS["enabled"]] == "1",
            "ai_provider": (_clean(values[AI_SETTING_KEYS["provider"]]) or DEFAULT_AI_PROVIDER).lower(),
            "has_openai_api_key": bool(openai_api_key),
            "openai_api_key_masked": f"{openai_api_key[:7]}...{openai_api_key[-4:]}"
            if len(openai_api_key) >= 12
            else ("Configured" if openai_api_key else ""),
            "has_gemini_api_key": bool(gemini_api_key),
            "gemini_api_key_masked": f"{gemini_api_key[:7]}...{gemini_api_key[-4:]}"
            if len(gemini_api_key) >= 12
            else ("Configured" if gemini_api_key else ""),
            "openai_reasoning_level": values[AI_SETTING_KEYS["openai_reasoning"]] or "medium",
            "openai_planning_model": _clean(values[AI_SETTING_KEYS["openai_planning_model"]]) or "gpt-5.4",
            "openai_text_model": _clean(values[AI_SETTING_KEYS["openai_text_model"]]) or "gpt-5-mini",
            "gemini_planning_model": _clean(values[AI_SETTING_KEYS["gemini_planning_model"]]) or DEFAULT_AI_PLANNING_MODEL,
            "gemini_text_model": _clean(values[AI_SETTING_KEYS["gemini_text_model"]]) or DEFAULT_AI_TEXT_MODEL,
        }

    def update_ai_settings(
        self,
        *,
        ai_enabled: bool,
        ai_provider: str,
        openai_api_key: str | None,
        gemini_api_key: str | None,
        openai_reasoning_level: str,
        openai_planning_model: str,
        openai_text_model: str,
        gemini_planning_model: str,
        gemini_text_model: str,
    ) -> dict[str, Any]:
        current = self.get_many(list(self.DEFAULTS.keys()))
        next_openai_api_key = _clean(openai_api_key) or current[AI_SETTING_KEYS["openai_api_key"]]
        next_gemini_api_key = _clean(gemini_api_key) or current[AI_SETTING_KEYS["gemini_api_key"]]
        provider = (_clean(ai_provider) or DEFAULT_AI_PROVIDER).lower()
        if provider not in {"openai", "gemini"}:
            raise ValidationError("Unsupported AI provider.")
        self.set_many(
            {
                AI_SETTING_KEYS["enabled"]: "1" if ai_enabled else "0",
                AI_SETTING_KEYS["provider"]: provider,
                AI_SETTING_KEYS["openai_api_key"]: next_openai_api_key,
                AI_SETTING_KEYS["gemini_api_key"]: next_gemini_api_key,
                AI_SETTING_KEYS["openai_reasoning"]: _clean(openai_reasoning_level) or "medium",
                AI_SETTING_KEYS["openai_planning_model"]: _clean(openai_planning_model) or "gpt-5.4",
                AI_SETTING_KEYS["openai_text_model"]: _clean(openai_text_model) or "gpt-5-mini",
                AI_SETTING_KEYS["gemini_planning_model"]: _clean(gemini_planning_model) or DEFAULT_AI_PLANNING_MODEL,
                AI_SETTING_KEYS["gemini_text_model"]: _clean(gemini_text_model) or DEFAULT_AI_TEXT_MODEL,
            }
        )
        return self.get_ai_settings()

    def get_system_settings(self) -> dict[str, Any]:
        values = self.get_many_raw([SYSTEM_SETTING_KEYS["jpy_vnd_rate"]])
        return {
            "jpy_vnd_rate": max(0.01, _money_round(values.get(SYSTEM_SETTING_KEYS["jpy_vnd_rate"]) or DEFAULT_JPY_VND_RATE)),
        }

    def update_system_settings(
        self,
        *,
        jpy_vnd_rate: float,
    ) -> dict[str, Any]:
        rate = max(0.01, _money_round(jpy_vnd_rate or DEFAULT_JPY_VND_RATE))
        self.set_many({SYSTEM_SETTING_KEYS["jpy_vnd_rate"]: rate})
        return self.get_system_settings()

    def get_exchange_rate(self) -> float:
        settings = self.get_system_settings()
        return max(0.01, _money_round(settings.get("jpy_vnd_rate") or DEFAULT_JPY_VND_RATE))

    def get_ai_runtime_settings(self) -> dict[str, str]:
        values = self.get_many_raw([*list(self.DEFAULTS.keys()), "openai_model"])
        legacy_openai_model = _clean(values.get("openai_model"))
        provider_value = _clean(values.get(AI_SETTING_KEYS["provider"])) or _clean(values.get(SYSTEM_SETTING_KEYS["ai_provider"]))
        if provider_value:
            provider = provider_value.lower()
        elif (legacy_openai_model or _clean(values.get(AI_SETTING_KEYS["openai_api_key"]))) and not _clean(
            values.get(AI_SETTING_KEYS["gemini_api_key"])
        ):
            provider = "openai"
        else:
            provider = DEFAULT_AI_PROVIDER
        if provider == "openai":
            planning_model = _clean(values.get(AI_SETTING_KEYS["openai_planning_model"])) or _clean(
                values.get(SYSTEM_SETTING_KEYS["ai_default_planning_model"])
            ) or legacy_openai_model or "gpt-5.4"
            text_model = _clean(values.get(AI_SETTING_KEYS["openai_text_model"])) or _clean(
                values.get(SYSTEM_SETTING_KEYS["ai_default_text_model"])
            ) or legacy_openai_model or "gpt-5-mini"
        else:
            planning_model = _clean(values.get(AI_SETTING_KEYS["gemini_planning_model"])) or _clean(
                values.get(SYSTEM_SETTING_KEYS["ai_default_planning_model"])
            ) or DEFAULT_AI_PLANNING_MODEL
            text_model = _clean(values.get(AI_SETTING_KEYS["gemini_text_model"])) or _clean(
                values.get(SYSTEM_SETTING_KEYS["ai_default_text_model"])
            ) or DEFAULT_AI_TEXT_MODEL
        return {
            "provider": provider,
            "planning_model": planning_model,
            "text_model": text_model,
            "openai_api_key": values[AI_SETTING_KEYS["openai_api_key"]],
            "gemini_api_key": values[AI_SETTING_KEYS["gemini_api_key"]],
            "openai_reasoning": values[AI_SETTING_KEYS["openai_reasoning"]] or "medium",
            "ai_enabled": values[AI_SETTING_KEYS["enabled"]],
        }

    def require_ai_credentials(self, *, provider: str) -> dict[str, str]:
        values = self.get_many(list(self.DEFAULTS.keys()))
        if values[AI_SETTING_KEYS["enabled"]] != "1":
            raise ValidationError("AI is disabled in settings.")
        provider_key = (_clean(provider) or DEFAULT_AI_PROVIDER).lower()
        if provider_key == "openai":
            api_key = values[AI_SETTING_KEYS["openai_api_key"]]
            if not api_key:
                raise ValidationError("OpenAI API key is not configured.")
            return {
                "provider": provider_key,
                "api_key": api_key,
                "reasoning": values[AI_SETTING_KEYS["openai_reasoning"]] or "medium",
            }
        if provider_key == "gemini":
            api_key = values[AI_SETTING_KEYS["gemini_api_key"]]
            if not api_key:
                raise ValidationError("Gemini API key is not configured.")
            return {
                "provider": provider_key,
                "api_key": api_key,
                "reasoning": values[AI_SETTING_KEYS["openai_reasoning"]] or "medium",
            }
        raise ValidationError("Unsupported AI provider.")


class AIService:
    def __init__(self, settings: AppSettingsService):
        self.settings = settings

    def _response_text_openai(self, payload: dict[str, Any]) -> str:
        if payload.get("output_text"):
            return str(payload["output_text"]).strip()
        parts: list[str] = []
        for item in payload.get("output", []) or []:
            for content in item.get("content", []) or []:
                if content.get("type") == "output_text" and content.get("text"):
                    parts.append(content["text"])
        return "\n".join(part.strip() for part in parts if part.strip()).strip()

    def _response_text_gemini(self, payload: dict[str, Any]) -> str:
        parts: list[str] = []
        for candidate in payload.get("candidates") or []:
            content = candidate.get("content") or {}
            for part in content.get("parts") or []:
                text = _clean(part.get("text"))
                if text:
                    parts.append(text)
        return "\n".join(parts).strip()

    def _resolve_runtime(self, lane: str) -> dict[str, str]:
        runtime = self.settings.get_ai_runtime_settings()
        return {
            "provider": (runtime.get("provider") or DEFAULT_AI_PROVIDER).lower(),
            "model": runtime.get("planning_model") if lane == "planning" else runtime.get("text_model"),
            "reasoning": runtime.get("openai_reasoning") or "medium",
        }

    def _call_openai(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: str,
        timeout_seconds: int = 60,
        max_output_tokens: int | None = None,
        reasoning_override: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        creds = self.settings.require_ai_credentials(provider="openai")
        body = {
            "model": model,
            "reasoning": {"effort": reasoning_override or creds["reasoning"]},
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": system_prompt}]},
                {"role": "user", "content": [{"type": "input_text", "text": user_prompt}]},
            ],
        }
        if json_schema:
            body["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": json_schema.get("name") or "structured_output",
                    "strict": True,
                    "schema": json_schema.get("schema") or {},
                }
            }
        if max_output_tokens:
            body["max_output_tokens"] = int(max_output_tokens)
        req = urllib_request.Request(
            "https://api.openai.com/v1/responses",
            data=_json_dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {creds['api_key']}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib_request.urlopen(req, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib_error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise ValidationError(f"OpenAI request failed: {detail or exc.reason}") from exc
        except urllib_error.URLError as exc:
            raise ValidationError(f"OpenAI request failed: {exc.reason}") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise ValidationError("OpenAI phản hồi quá chậm cho Smart Create. Hãy thử lại hoặc giảm bớt đầu vào.") from exc
        text = self._response_text_openai(payload)
        if not text:
            raise ValidationError("OpenAI returned an empty response.")
        return text

    def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        model: str,
        timeout_seconds: int = 60,
        max_output_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        creds = self.settings.require_ai_credentials(provider="gemini")
        instruction = system_prompt
        if json_schema:
            instruction = f"{system_prompt}\n\nReturn only valid JSON with no markdown fences or extra prose."
        body: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": instruction}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
        }
        generation_config: dict[str, Any] = {}
        if max_output_tokens:
            generation_config["maxOutputTokens"] = int(max_output_tokens)
        if json_schema:
            generation_config["responseMimeType"] = "application/json"
        if generation_config:
            body["generationConfig"] = generation_config
        req = urllib_request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={creds['api_key']}",
            data=_json_dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib_request.urlopen(req, timeout=timeout_seconds) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib_error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise ValidationError(f"Gemini request failed: {detail or exc.reason}") from exc
        except urllib_error.URLError as exc:
            raise ValidationError(f"Gemini request failed: {exc.reason}") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise ValidationError("Gemini request timed out.") from exc
        text = self._response_text_gemini(payload)
        if not text:
            raise ValidationError("Gemini returned an empty response.")
        return text

    def _call_model(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        lane: str = "text",
        timeout_seconds: int = 60,
        max_output_tokens: int | None = None,
        reasoning_override: str | None = None,
        json_schema: dict[str, Any] | None = None,
    ) -> str:
        runtime = self._resolve_runtime(lane)
        if runtime["provider"] == "gemini":
            return self._call_gemini(
                system_prompt,
                user_prompt,
                model=runtime["model"] or DEFAULT_AI_TEXT_MODEL,
                timeout_seconds=timeout_seconds,
                max_output_tokens=max_output_tokens,
                json_schema=json_schema,
            )
        return self._call_openai(
            system_prompt,
            user_prompt,
            model=runtime["model"] or "gpt-5.4",
            timeout_seconds=timeout_seconds,
            max_output_tokens=max_output_tokens,
            reasoning_override=reasoning_override,
            json_schema=json_schema,
        )

    def polish_text(self, text: str, context: str = "") -> str:
        clean_text = _clean(text)
        if not clean_text:
            raise ValidationError("Text is required for AI polish.")
        prompt = clean_text if not context else f"{context}\n\n{clean_text}"
        return self._call_model(
            "You polish business text for account management teams. Keep facts unchanged, improve clarity, structure, and tone, and respond with only the polished text.",
            prompt,
            lane="text",
        )

    def summarize_text(self, text: str, context: str = "") -> str:
        clean_text = _clean(text)
        if not clean_text:
            raise ValidationError("Text is required for AI summarize.")
        prompt = clean_text if not context else f"{context}\n\n{clean_text}"
        return self._call_model(
            "Summarize the provided project/account text into a concise, actionable summary for an internal workspace. Respond with plain text only.",
            prompt,
            lane="text",
        )

    def suggest_next_action(self, text: str, context: str = "") -> str:
        clean_text = _clean(text)
        if not clean_text:
            raise ValidationError("Text is required to suggest the next action.")
        prompt = clean_text if not context else f"{context}\n\n{clean_text}"
        return self._call_model(
            "Given project/account context, propose the next best action in 1-3 short sentences. Be concrete, realistic, and execution-focused. Respond with plain text only.",
            prompt,
            lane="text",
        )


class ForecastService:
    MONTH_LABELS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]
    QUARTER_LABELS = [("QI", ("Apr", "May", "Jun")), ("QII", ("Jul", "Aug", "Sep")), ("QIII", ("Oct", "Nov", "Dec")), ("QIV", ("Jan", "Feb", "Mar"))]

    def __init__(self, db: DatabaseManager):
        self.db = db
        self.users = UserService(db)
        self.opportunities = OpportunityService(db)
        self.master_data = MasterDataService(db)

    def _sheet_headers(self, sheet) -> dict[str, int]:
        headers: dict[str, int] = {}
        for column in range(1, sheet.max_column + 1):
            value = _clean(sheet.cell(row=14, column=column).value)
            if value:
                headers[value] = column
        return headers

    def _fiscal_start_year(self, sheet) -> int:
        for row_idx in range(15, sheet.max_row + 1):
            raw = sheet.cell(row=row_idx, column=21).value
            parsed = _parse_deadline(raw)
            if parsed:
                year = int(parsed[:4])
                month = int(parsed[5:7])
                return year if month >= 4 else year - 1
        today = date.today()
        return today.year if today.month >= 4 else today.year - 1

    def _month_key_map(self, fiscal_start_year: int) -> dict[str, str]:
        mapping: dict[str, str] = {}
        for month_label in self.MONTH_LABELS:
            month_number = datetime.strptime(month_label, "%b").month
            year = fiscal_start_year if month_number >= 4 else fiscal_start_year + 1
            mapping[month_label] = f"{year:04d}-{month_number:02d}"
        return mapping

    def _extract_member_name(self, sheet, sheet_name: str) -> str:
        plan_label = _clean(sheet["A2"].value or sheet["A1"].value)
        if plan_label:
            return re.sub(r"\s+Plan.*$", "", plan_label, flags=re.IGNORECASE).strip() or sheet_name
        return sheet_name

    def _read_target_monthly(self, sheet, member_name: str, month_key_map: dict[str, str]) -> dict[str, float]:
        quarter_values: dict[str, float] = {}
        for row_idx in range(1, 8):
            label = _clean(sheet.cell(row=row_idx, column=1).value)
            if label and member_name.lower() in label.lower() and "plan" in label.lower():
                quarter_values = {
                    "QI": _money_round(sheet.cell(row=row_idx, column=3).value),
                    "QII": _money_round(sheet.cell(row=row_idx, column=4).value),
                    "QIII": _money_round(sheet.cell(row=row_idx, column=5).value),
                    "QIV": _money_round(sheet.cell(row=row_idx, column=6).value),
                }
                break
        monthly: dict[str, float] = {}
        for quarter, month_labels in self.QUARTER_LABELS:
            per_month = _money_round(quarter_values.get(quarter, 0) / 3) if quarter_values.get(quarter) else 0.0
            for month_label in month_labels:
                monthly[month_key_map[month_label]] = per_month
        return monthly

    def _row_to_record(
        self,
        sheet_name: str,
        member_name: str,
        month_key_map: dict[str, str],
        row_idx: int,
        row_cells: dict[str, Any],
    ) -> dict[str, Any] | None:
        customer_name = _clean(row_cells.get("Customer"))
        project_name = _clean(row_cells.get("Project/ Opp Name"))
        certainty = _clean(row_cells.get("Certainty"))
        rev_type = _clean(row_cells.get("Rev Type")) or "-"
        if not any((customer_name, project_name, certainty, rev_type)):
            return None
        payload = {
            "sheet_name": sheet_name,
            "member_name": member_name,
            "source_row_ref": f"row:{row_idx}",
            "customer_name": customer_name,
            "project_name": project_name,
            "certainty": certainty,
            "win_rate_label": _clean(row_cells.get("Win rate")),
            "rev_type": rev_type if rev_type in REV_TYPES else rev_type,
            "project_type": _clean(row_cells.get("Project Type")),
            "account_type": _clean(row_cells.get("Account type")),
            "domain": _clean(row_cells.get("Domain")),
            "customer_type": _clean(row_cells.get("Customer type")),
            "detailed_status": _clean(row_cells.get("Detailed status\n(Chiến lược, kế hoạch tiếp cận khách hàng, kế hoạch sale từng pipeline)")),
            "techline": _clean(row_cells.get("Techline")),
            "am_name": _clean(row_cells.get("AM")),
            "sales_team": _clean(row_cells.get("Sales team")),
            "bj_name": _clean(row_cells.get("BJ")),
            "du_onsite_host": _clean(row_cells.get("DU Onsite host")),
            "du_name": _clean(row_cells.get("DU")),
            "du_group": _clean(row_cells.get("DU G")),
            "contract_signing_date": _parse_deadline(row_cells.get("Contract Signing Date")),
            "currency": _clean(row_cells.get("Currency")),
            "exchange_rate": _money_round(row_cells.get("Ex Rate")),
            "unit_price": _money_round(row_cells.get("Unit Price\n(w/ cust)")),
            "project_mm": _money_round(row_cells.get("Project MM")),
            "project_sales_volume": _money_round(row_cells.get("Project Sales Volume")),
            "annual_rev_jpy": _money_round(row_cells.get("Annual Rev JPY")),
            "annual_rev_vnd": _money_round(row_cells.get("Annual Rev VND")),
            "monthly_rev_vnd": {
                month_key_map[label]: _money_round(row_cells.get(f"{label} Rev VND"))
                for label in self.MONTH_LABELS
            },
            "monthly_rev_jpy": {
                month_key_map[label]: _money_round(row_cells.get(f"{label} Rev JPY"))
                for label in self.MONTH_LABELS
            },
        }
        payload["source_hash"] = _source_hash(payload)
        return payload

    def _parse_sheet(self, workbook_path: str | Path, sheet_name: str) -> tuple[str, list[dict[str, Any]], dict[str, float]]:
        source = Path(workbook_path)
        workbook = _load_workbook_resilient(source)
        if sheet_name not in workbook.sheetnames:
            raise ValidationError(f"Worksheet '{sheet_name}' not found.")
        sheet = workbook[sheet_name]
        headers = self._sheet_headers(sheet)
        required_headers = {
            "Customer", "Project/ Opp Name", "Certainty", "Win rate", "Rev Type",
            "Contract Signing Date", "Project Sales Volume", "Annual Rev VND", "AM", "Sales team",
        }
        missing = sorted(required_headers - set(headers))
        if missing:
            raise ValidationError(f"Forecast sheet is missing columns: {', '.join(missing)}")
        month_key_map = self._month_key_map(self._fiscal_start_year(sheet))
        member_name = self._extract_member_name(sheet, sheet_name)
        target_monthly = self._read_target_monthly(sheet, member_name, month_key_map)
        records: list[dict[str, Any]] = []
        for row_idx in range(15, sheet.max_row + 1):
            row_cells = {header: sheet.cell(row=row_idx, column=column).value for header, column in headers.items()}
            record = self._row_to_record(sheet_name, member_name, month_key_map, row_idx, row_cells)
            if record:
                records.append(record)
        return member_name, records, target_monthly

    def _find_existing_record(self, conn, record: dict[str, Any], *, customer_name: str = ""):
        query = """
            SELECT f.*
            FROM forecast_records f
            LEFT JOIN customers c ON c.id = f.customer_id
            WHERE f.sheet_name = ?
              AND f.project_name = ?
              AND COALESCE(f.certainty, '') = COALESCE(?, '')
              AND COALESCE(f.rev_type, '') = COALESCE(?, '')
              AND COALESCE(f.contract_signing_date, '') = COALESCE(?, '')
              AND f.archived_at IS NULL
        """
        params: list[Any] = [
            record["sheet_name"],
            record["project_name"],
            record["certainty"] or None,
            record["rev_type"] or None,
            record["contract_signing_date"] or None,
        ]
        if customer_name:
            query += " AND LOWER(COALESCE(c.name, '')) = LOWER(?)"
            params.append(customer_name)
        query += " ORDER BY f.id DESC LIMIT 1"
        return conn.execute(query, params).fetchone()

    def _find_customer_id(self, conn, customer_name: str) -> int | None:
        name = _clean(customer_name)
        if not name:
            return None
        existing = conn.execute(
            "SELECT id FROM customers WHERE name = ? AND archived_at IS NULL",
            (name,),
        ).fetchone()
        return int(existing["id"]) if existing else None

    def _ensure_customer_id(self, conn, customer_name: str) -> int | None:
        name = _clean(customer_name)
        if not name:
            return None
        existing_id = self._find_customer_id(conn, name)
        if existing_id:
            return existing_id
        cur = conn.execute(
            "INSERT INTO customers (name, updated_at) VALUES (?, CURRENT_TIMESTAMP)",
            (name,),
        )
        return int(cur.lastrowid)

    def _find_opportunity_id(self, conn, customer_id: int | None, project_name: str) -> int | None:
        clean_project = _clean(project_name)
        if not clean_project:
            return None
        if customer_id:
            row = conn.execute(
                """
                SELECT id
                FROM opportunities
                WHERE customer_id = ? AND LOWER(title) = LOWER(?) AND archived_at IS NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (customer_id, clean_project),
            ).fetchone()
            if row:
                return int(row["id"])
        row = conn.execute(
            "SELECT id FROM opportunities WHERE LOWER(title) = LOWER(?) AND archived_at IS NULL ORDER BY id DESC LIMIT 1",
            (clean_project,),
        ).fetchone()
        return int(row["id"]) if row else None

    def _ensure_forecast_pipeline_values(self, conn) -> None:
        existing_rows = conn.execute(
            """
            SELECT id, value, is_active
            FROM master_values
            WHERE category = ? AND archived_at IS NULL
            ORDER BY sort_order, id
            """,
            (MASTER_CATEGORY_PIPELINE_STATUS,),
        ).fetchall()
        existing = {row["value"]: dict(row) for row in existing_rows}
        next_order = (existing_rows[-1]["id"] if existing_rows else 0) + 1
        for value in FORECAST_CERTAINTIES:
            row = existing.get(value)
            if row:
                if not row["is_active"]:
                    conn.execute("UPDATE master_values SET is_active = 1 WHERE id = ?", (row["id"],))
                continue
            conn.execute(
                "INSERT INTO master_values (category, value, sort_order, is_active) VALUES (?, ?, ?, 1)",
                (MASTER_CATEGORY_PIPELINE_STATUS, value, next_order),
            )
            next_order += 1

    def _reset_workspace_data(self, conn) -> None:
        conn.execute("DELETE FROM subtasks")
        conn.execute("DELETE FROM task_updates")
        conn.execute("DELETE FROM attachments")
        conn.execute("DELETE FROM tasks")
        conn.execute("DELETE FROM phases")
        conn.execute("DELETE FROM forecast_records")
        conn.execute("DELETE FROM forecast_targets")
        conn.execute("DELETE FROM mindmaps")
        conn.execute("DELETE FROM mindmap_edges")
        conn.execute("DELETE FROM mindmap_nodes")
        conn.execute("DELETE FROM imports")
        conn.execute("DELETE FROM opportunities")
        conn.execute("DELETE FROM contacts")
        conn.execute("DELETE FROM customers")
        conn.execute("DELETE FROM users")
        conn.execute("DELETE FROM master_values")

        shutil.rmtree(ATTACHMENTS_DIR, ignore_errors=True)
        ATTACHMENTS_DIR.mkdir(parents=True, exist_ok=True)

        sort_order = 1
        for category, values in MASTER_DEFAULTS.items():
            for value in values:
                conn.execute(
                    "INSERT INTO master_values (category, value, sort_order, is_active) VALUES (?, ?, ?, 1)",
                    (category, value, sort_order),
                )
                sort_order += 1
        self._ensure_forecast_pipeline_values(conn)

    def _ensure_opportunity_from_record(self, conn, customer_id: int | None, record: dict[str, Any]) -> int | None:
        opportunity_id = self._find_opportunity_id(conn, customer_id, record["project_name"])
        if opportunity_id:
            return opportunity_id
        if not customer_id or not _clean(record["project_name"]):
            return None

        pipeline_status = record["certainty"] if record["certainty"] in (self.master_data.pipeline_statuses(include_inactive=True) or FORECAST_CERTAINTIES) else FORECAST_CERTAINTIES[0]
        priority_stage = (self.master_data.priority_stages(include_inactive=True) or MASTER_DEFAULTS[MASTER_CATEGORY_PRIORITY_STAGE])[0]
        detail = record["detailed_status"] or ""
        department_name = record["domain"] or record["account_type"] or record["sales_team"] or ""
        annual_vnd = _money_round(record["annual_rev_vnd"])
        expected_revenue = _normalize_expected_revenue(f"{int(annual_vnd):,} VND") if annual_vnd else ""
        target_start_time = record["contract_signing_date"] or ""
        target_contract_month = _normalize_month_key(record["contract_signing_date"])
        opportunity_id = self.opportunities.create_opportunity(
            title=record["project_name"],
            customer_id=customer_id,
            department_name=department_name,
            pipeline_status=pipeline_status,
            priority_stage=priority_stage,
            expected_revenue=expected_revenue,
            target_start_time=target_start_time,
            forecast_certainty=record["certainty"],
            contract_signing_date=record["contract_signing_date"] or "",
            target_contract_month=target_contract_month,
            forecast_note=detail,
            detail=detail,
            expected_revenue_onsite=annual_vnd if record["certainty"] == "KT1" and record["rev_type"] == "Onsite" else 0,
            expected_revenue_offshore=annual_vnd if record["certainty"] == "KT1" and record["rev_type"] == "Offshore" else 0,
            actual_revenue_onsite=annual_vnd if record["certainty"] == "Contract" and record["rev_type"] == "Onsite" else 0,
            actual_revenue_offshore=annual_vnd if record["certainty"] == "Contract" and record["rev_type"] == "Offshore" else 0,
            conn=conn,
        )
        return opportunity_id

    def _ensure_people_from_record(self, conn, record: dict[str, Any]) -> None:
        for value in (
            record["member_name"],
            record["am_name"],
            record["bj_name"],
            record["du_onsite_host"],
            record["du_name"],
        ):
            if _clean(value):
                self.users.ensure_user(value, conn=conn, user_type="internal", selectable_for_owner=True, selectable_for_pic=True)

    def _record_row_payload(self, record: dict[str, Any], *, customer_id: int | None, opportunity_id: int | None) -> dict[str, Any]:
        return {
            "customer_id": customer_id,
            "opportunity_id": opportunity_id,
            "member_name": record["member_name"],
            "sheet_name": record["sheet_name"],
            "source_row_ref": record["source_row_ref"],
            "project_name": record["project_name"],
            "certainty": record["certainty"] or None,
            "win_rate_label": record["win_rate_label"] or None,
            "rev_type": record["rev_type"] or None,
            "project_type": record["project_type"] or None,
            "account_type": record["account_type"] or None,
            "domain": record["domain"] or None,
            "customer_type": record["customer_type"] or None,
            "detailed_status": record["detailed_status"] or None,
            "techline": record["techline"] or None,
            "am_name": record["am_name"] or None,
            "sales_team": record["sales_team"] or None,
            "bj_name": record["bj_name"] or None,
            "du_onsite_host": record["du_onsite_host"] or None,
            "du_name": record["du_name"] or None,
            "du_group": record["du_group"] or None,
            "contract_signing_date": record["contract_signing_date"],
            "currency": record["currency"] or None,
            "exchange_rate": _money_round(record["exchange_rate"]),
            "unit_price": _money_round(record["unit_price"]),
            "project_mm": _money_round(record["project_mm"]),
            "project_sales_volume": _money_round(record["project_sales_volume"]),
            "annual_rev_jpy": _money_round(record["annual_rev_jpy"]),
            "annual_rev_vnd": _money_round(record["annual_rev_vnd"]),
            "monthly_rev_vnd_json": _json_dumps(record["monthly_rev_vnd"]),
            "monthly_rev_jpy_json": _json_dumps(record["monthly_rev_jpy"]),
            "source_hash": record["source_hash"],
            "baseline_payload_json": _json_dumps(record),
            "imported_snapshot_json": _json_dumps(record),
        }

    def _upsert_target_rows(self, conn, member_name: str, sheet_name: str, target_monthly: dict[str, float]) -> None:
        source_hash = _source_hash({"member_name": member_name, "sheet_name": sheet_name, "target_monthly": target_monthly})
        for month_key, target in target_monthly.items():
            conn.execute(
                """
                INSERT INTO forecast_targets (member_name, sheet_name, month_key, target_rev_vnd, source_hash, updated_at)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(member_name, sheet_name, month_key)
                DO UPDATE SET target_rev_vnd = excluded.target_rev_vnd, source_hash = excluded.source_hash, updated_at = CURRENT_TIMESTAMP
                """,
                (member_name, sheet_name, month_key, _money_round(target), source_hash),
            )

    def _sync_opportunity_rollup(self, conn, opportunity_id: int) -> None:
        rows = conn.execute(
            "SELECT certainty, rev_type, annual_rev_vnd FROM forecast_records WHERE opportunity_id = ? AND archived_at IS NULL",
            (opportunity_id,),
        ).fetchall()
        expected_onsite = 0.0
        expected_offshore = 0.0
        actual_onsite = 0.0
        actual_offshore = 0.0
        best_certainty = None
        certainty_rank = {"Contract": 0, "KT1": 1, "KT2": 2, "KT3": 3, "TT": 4, "Unseen": 5}
        for row in rows:
            certainty = _clean(row["certainty"])
            rev_type = _clean(row["rev_type"]) or "-"
            annual = _money_round(row["annual_rev_vnd"])
            if certainty == "Contract":
                if rev_type == "Onsite":
                    actual_onsite += annual
                elif rev_type == "Offshore":
                    actual_offshore += annual
            if certainty == "KT1":
                if rev_type == "Onsite":
                    expected_onsite += annual
                elif rev_type == "Offshore":
                    expected_offshore += annual
            if certainty and (best_certainty is None or certainty_rank.get(certainty, 999) < certainty_rank.get(best_certainty, 999)):
                best_certainty = certainty
        conn.execute(
            """
            UPDATE opportunities
            SET forecast_certainty = ?,
                expected_revenue_onsite = ?, expected_revenue_offshore = ?,
                actual_revenue_onsite = ?, actual_revenue_offshore = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (best_certainty, _money_round(expected_onsite), _money_round(expected_offshore), _money_round(actual_onsite), _money_round(actual_offshore), opportunity_id),
        )

    def preview_import(self, workbook_path: str | Path, sheet_name: str) -> ForecastImportPreview:
        member_name, records, target_monthly = self._parse_sheet(workbook_path, sheet_name)
        certainty_counts = {certainty: 0 for certainty in FORECAST_CERTAINTIES}
        new_count = 0
        update_count = 0
        unmatched_count = 0
        with self.db.connection() as conn:
            for record in records:
                certainty = record["certainty"] or "Unseen"
                certainty_counts[certainty] = certainty_counts.get(certainty, 0) + 1
                existing = self._find_existing_record(conn, record, customer_name=record["customer_name"])
                if existing:
                    update_count += 1
                else:
                    new_count += 1
                customer_id = self._find_customer_id(conn, record["customer_name"])
                opportunity_id = self._find_opportunity_id(conn, customer_id, record["project_name"])
                if not opportunity_id:
                    unmatched_count += 1
        return ForecastImportPreview(member_name, sheet_name, len(records), target_monthly, certainty_counts, new_count, update_count, 0, unmatched_count)

    def commit_import(self, workbook_path: str | Path, sheet_name: str, *, reset_workspace: bool = False) -> ForecastImportCommit:
        member_name, records, target_monthly = self._parse_sheet(workbook_path, sheet_name)
        created_count = 0
        updated_count = 0
        unmatched_count = 0
        customers_created = 0
        opportunities_created = 0
        touched_opportunities: set[int] = set()
        with self.db.connection() as conn:
            if reset_workspace:
                self._reset_workspace_data(conn)
            self._upsert_target_rows(conn, member_name, sheet_name, target_monthly)
            for record in records:
                existing_customer_id = self._find_customer_id(conn, record["customer_name"])
                customer_id = self._ensure_customer_id(conn, record["customer_name"])
                if customer_id and not existing_customer_id:
                    customers_created += 1
                self._ensure_people_from_record(conn, record)
                existing_opportunity_id = self._find_opportunity_id(conn, customer_id, record["project_name"])
                opportunity_id = self._ensure_opportunity_from_record(conn, customer_id, record)
                if not opportunity_id:
                    unmatched_count += 1
                elif not existing_opportunity_id:
                    opportunities_created += 1
                row_payload = self._record_row_payload(record, customer_id=customer_id, opportunity_id=opportunity_id)
                existing = self._find_existing_record(conn, record, customer_name=record["customer_name"])
                if existing:
                    baseline_before = _json_loads(existing["baseline_payload_json"], {})
                    diff_payload = {key: {"before": baseline_before.get(key), "after": record.get(key)} for key in record.keys() if baseline_before.get(key) != record.get(key)}
                    if existing["is_overridden"]:
                        conn.execute(
                            """
                            UPDATE forecast_records
                            SET customer_id = ?, opportunity_id = ?, imported_snapshot_json = ?, imported_diff_json = ?, source_hash = ?, updated_at = CURRENT_TIMESTAMP
                            WHERE id = ?
                            """,
                            (customer_id, opportunity_id, _json_dumps(record), _json_dumps(diff_payload), record["source_hash"], existing["id"]),
                        )
                    else:
                        conn.execute(
                            """
                            UPDATE forecast_records
                            SET customer_id = ?, opportunity_id = ?, member_name = ?, sheet_name = ?, source_row_ref = ?, project_name = ?,
                                certainty = ?, win_rate_label = ?, rev_type = ?, project_type = ?, account_type = ?, domain = ?, customer_type = ?,
                                detailed_status = ?, techline = ?, am_name = ?, sales_team = ?, bj_name = ?, du_onsite_host = ?, du_name = ?, du_group = ?,
                                contract_signing_date = ?, currency = ?, exchange_rate = ?, unit_price = ?, project_mm = ?, project_sales_volume = ?,
                                annual_rev_jpy = ?, annual_rev_vnd = ?, monthly_rev_vnd_json = ?, monthly_rev_jpy_json = ?,
                                source_hash = ?, baseline_payload_json = ?, imported_snapshot_json = ?, imported_diff_json = ?, updated_at = CURRENT_TIMESTAMP
                            WHERE id = ?
                            """,
                            (
                                row_payload["customer_id"], row_payload["opportunity_id"], row_payload["member_name"], row_payload["sheet_name"], row_payload["source_row_ref"], row_payload["project_name"],
                                row_payload["certainty"], row_payload["win_rate_label"], row_payload["rev_type"], row_payload["project_type"], row_payload["account_type"], row_payload["domain"], row_payload["customer_type"],
                                row_payload["detailed_status"], row_payload["techline"], row_payload["am_name"], row_payload["sales_team"], row_payload["bj_name"], row_payload["du_onsite_host"], row_payload["du_name"], row_payload["du_group"],
                                row_payload["contract_signing_date"], row_payload["currency"], row_payload["exchange_rate"], row_payload["unit_price"], row_payload["project_mm"], row_payload["project_sales_volume"],
                                row_payload["annual_rev_jpy"], row_payload["annual_rev_vnd"], row_payload["monthly_rev_vnd_json"], row_payload["monthly_rev_jpy_json"],
                                row_payload["source_hash"], row_payload["baseline_payload_json"], row_payload["imported_snapshot_json"], _json_dumps(diff_payload), existing["id"],
                            ),
                        )
                    updated_count += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO forecast_records (
                            customer_id, opportunity_id, member_name, sheet_name, source_row_ref, project_name,
                            certainty, win_rate_label, rev_type, project_type, account_type, domain, customer_type,
                            detailed_status, techline, am_name, sales_team, bj_name, du_onsite_host, du_name, du_group,
                            contract_signing_date, currency, exchange_rate, unit_price, project_mm, project_sales_volume,
                            annual_rev_jpy, annual_rev_vnd, monthly_rev_vnd_json, monthly_rev_jpy_json,
                            source_hash, baseline_payload_json, imported_snapshot_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row_payload["customer_id"], row_payload["opportunity_id"], row_payload["member_name"], row_payload["sheet_name"], row_payload["source_row_ref"], row_payload["project_name"],
                            row_payload["certainty"], row_payload["win_rate_label"], row_payload["rev_type"], row_payload["project_type"], row_payload["account_type"], row_payload["domain"], row_payload["customer_type"],
                            row_payload["detailed_status"], row_payload["techline"], row_payload["am_name"], row_payload["sales_team"], row_payload["bj_name"], row_payload["du_onsite_host"], row_payload["du_name"], row_payload["du_group"],
                            row_payload["contract_signing_date"], row_payload["currency"], row_payload["exchange_rate"], row_payload["unit_price"], row_payload["project_mm"], row_payload["project_sales_volume"],
                            row_payload["annual_rev_jpy"], row_payload["annual_rev_vnd"], row_payload["monthly_rev_vnd_json"], row_payload["monthly_rev_jpy_json"], row_payload["source_hash"], row_payload["baseline_payload_json"], row_payload["imported_snapshot_json"],
                        ),
                    )
                    created_count += 1
                if opportunity_id:
                    touched_opportunities.add(opportunity_id)
            for opportunity_id in touched_opportunities:
                self._sync_opportunity_rollup(conn, opportunity_id)
        return ForecastImportCommit(
            member_name,
            sheet_name,
            created_count,
            updated_count,
            0,
            unmatched_count,
            len(target_monthly),
            customers_created,
            opportunities_created,
            0,
        )

    def list_members(self) -> list[str]:
        with self.db.connection() as conn:
            rows = conn.execute("SELECT DISTINCT member_name FROM forecast_records WHERE archived_at IS NULL ORDER BY member_name COLLATE NOCASE").fetchall()
        return [row["member_name"] for row in rows if row["member_name"]]

    def list_forecast_records(
        self,
        *,
        member: str = "",
        customer_id: int | None = None,
        certainty: str = "",
        rev_type: str = "",
        month_key: str = "",
        project_type: str = "",
        keyword: str = "",
        opportunity_id: int | None = None,
    ) -> list[dict[str, Any]]:
        filters = ["f.archived_at IS NULL"]
        params: list[Any] = []
        if member:
            filters.append("f.member_name = ?")
            params.append(member)
        if customer_id:
            filters.append("f.customer_id = ?")
            params.append(customer_id)
        if certainty:
            filters.append("f.certainty = ?")
            params.append(certainty)
        if rev_type:
            filters.append("f.rev_type = ?")
            params.append(rev_type)
        if project_type:
            filters.append("f.project_type = ?")
            params.append(project_type)
        if opportunity_id:
            filters.append("f.opportunity_id = ?")
            params.append(opportunity_id)
        if month_key:
            filters.append("json_extract(f.monthly_rev_vnd_json, ?) IS NOT NULL")
            params.append(f"$.{month_key}")
        if keyword:
            pattern = f"%{keyword.lower()}%"
            filters.append("(LOWER(f.project_name) LIKE ? OR LOWER(COALESCE(cust.name, '')) LIKE ? OR LOWER(COALESCE(f.am_name, '')) LIKE ?)")
            params.extend([pattern, pattern, pattern])
        query = f"""
            SELECT f.*, cust.name AS customer_name_cache, o.title AS opportunity_title
            FROM forecast_records f
            LEFT JOIN customers cust ON cust.id = f.customer_id
            LEFT JOIN opportunities o ON o.id = f.opportunity_id
            WHERE {' AND '.join(filters)}
            ORDER BY f.member_name, cust.name, f.project_name
        """
        with self.db.connection() as conn:
            rows = conn.execute(query, params).fetchall()
        return [{**dict(row), "monthly_rev_vnd": _json_loads(row["monthly_rev_vnd_json"], {}), "monthly_rev_jpy": _json_loads(row["monthly_rev_jpy_json"], {})} for row in rows]

    def dashboard_summary(self, *, member: str = "", customer_id: int | None = None, certainty: str = "", rev_type: str = "", month_key: str = "", project_type: str = "", keyword: str = "") -> dict[str, Any]:
        records = self.list_forecast_records(member=member, customer_id=customer_id, certainty=certainty, rev_type=rev_type, month_key=month_key, project_type=project_type, keyword=keyword)
        with self.db.connection() as conn:
            target_filters = ["1 = 1"]
            target_params: list[Any] = []
            if member:
                target_filters.append("member_name = ?")
                target_params.append(member)
            target_rows = conn.execute(
                f"SELECT month_key, SUM(target_rev_vnd) AS total FROM forecast_targets WHERE {' AND '.join(target_filters)} GROUP BY month_key ORDER BY month_key",
                target_params,
            ).fetchall()
        target_by_month = {row["month_key"]: _money_round(row["total"]) for row in target_rows}
        actual_by_month: dict[str, float] = {}
        expected_by_month: dict[str, float] = {}
        onsite_total = 0.0
        offshore_total = 0.0
        certainty_counts = {key: 0 for key in FORECAST_CERTAINTIES}
        for record in records:
            certainty_key = record.get("certainty") or "Unseen"
            certainty_counts[certainty_key] = certainty_counts.get(certainty_key, 0) + 1
            if record.get("rev_type") == "Onsite":
                onsite_total += _money_round(record.get("annual_rev_vnd"))
            elif record.get("rev_type") == "Offshore":
                offshore_total += _money_round(record.get("annual_rev_vnd"))
            if certainty_key not in {"Contract", "KT1"}:
                continue
            bucket = actual_by_month if certainty_key == "Contract" else expected_by_month
            for month_label, amount in (record.get("monthly_rev_vnd") or {}).items():
                bucket[month_label] = _money_round(bucket.get(month_label, 0) + _money_round(amount))
        month_keys = sorted(set([*target_by_month.keys(), *actual_by_month.keys(), *expected_by_month.keys()]))
        series = []
        for key in month_keys:
            target_value = _money_round(target_by_month.get(key, 0))
            actual_value = _money_round(actual_by_month.get(key, 0))
            expected_value = _money_round(expected_by_month.get(key, 0))
            series.append({"month_key": key, "target": target_value, "actual": actual_value, "expected": expected_value, "gap": _money_round(target_value - (actual_value + expected_value))})
        return {
            "series": series,
            "certainty_counts": certainty_counts,
            "rev_split": {"onsite": _money_round(onsite_total), "offshore": _money_round(offshore_total), "total": _money_round(onsite_total + offshore_total)},
            "records": records,
            "members": self.list_members(),
        }

    def customer_summary(self, customer_id: int) -> dict[str, Any]:
        rows = self.list_forecast_records(customer_id=customer_id)
        monthly: dict[str, float] = {}
        certainty_counts = {key: 0 for key in FORECAST_CERTAINTIES}
        for row in rows:
            certainty_key = row.get("certainty") or "Unseen"
            certainty_counts[certainty_key] = certainty_counts.get(certainty_key, 0) + 1
            for month_key, amount in (row.get("monthly_rev_vnd") or {}).items():
                monthly[month_key] = _money_round(monthly.get(month_key, 0) + _money_round(amount))
        with self.db.connection() as conn:
            customer = conn.execute("SELECT id, name, note FROM customers WHERE id = ? AND archived_at IS NULL", (customer_id,)).fetchone()
            opportunities = conn.execute(
                """
                SELECT id, title, pipeline_status, priority_stage, forecast_certainty,
                    expected_revenue_onsite, expected_revenue_offshore,
                    actual_revenue_onsite, actual_revenue_offshore
                FROM opportunities
                WHERE customer_id = ? AND archived_at IS NULL
                ORDER BY updated_at DESC, id DESC
                """,
                (customer_id,),
            ).fetchall()
        if not customer:
            raise ValidationError("Customer not found.")
        return {"customer": dict(customer), "monthly_rev_vnd": monthly, "certainty_counts": certainty_counts, "opportunities": [dict(row) for row in opportunities], "forecast_rows": rows}

    def opportunity_summary(self, opportunity_id: int) -> dict[str, Any]:
        rows = self.list_forecast_records(opportunity_id=opportunity_id)
        monthly: dict[str, float] = {}
        for row in rows:
            for month_key, amount in (row.get("monthly_rev_vnd") or {}).items():
                monthly[month_key] = _money_round(monthly.get(month_key, 0) + _money_round(amount))
        return {"monthly_rev_vnd": monthly, "rows": rows}

    def update_record(self, record_id: int, *, certainty: str = "", rev_type: str = "", override_note: str = "", monthly_rev_vnd: dict[str, Any] | None = None, opportunity_id: int | None = None) -> dict[str, Any]:
        with self.db.connection() as conn:
            existing = conn.execute("SELECT * FROM forecast_records WHERE id = ? AND archived_at IS NULL", (record_id,)).fetchone()
            if not existing:
                raise ValidationError("Forecast record not found.")
            next_certainty = _clean(certainty) or existing["certainty"]
            next_rev_type = _clean(rev_type) or existing["rev_type"]
            next_monthly = monthly_rev_vnd or _json_loads(existing["monthly_rev_vnd_json"], {})
            next_opp_id = opportunity_id if opportunity_id not in (None, 0) else existing["opportunity_id"]
            conn.execute(
                """
                UPDATE forecast_records
                SET certainty = ?, rev_type = ?, monthly_rev_vnd_json = ?, override_note = ?, opportunity_id = ?, is_overridden = 1, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (next_certainty or None, next_rev_type or None, _json_dumps(next_monthly), _clean(override_note) or None, next_opp_id, record_id),
            )
            if next_opp_id:
                self._sync_opportunity_rollup(conn, int(next_opp_id))
            row = conn.execute(
                """
                SELECT f.*, cust.name AS customer_name_cache, o.title AS opportunity_title
                FROM forecast_records f
                LEFT JOIN customers cust ON cust.id = f.customer_id
                LEFT JOIN opportunities o ON o.id = f.opportunity_id
                WHERE f.id = ?
                """,
                (record_id,),
            ).fetchone()
        return {**dict(row), "monthly_rev_vnd": _json_loads(row["monthly_rev_vnd_json"], {}), "monthly_rev_jpy": _json_loads(row["monthly_rev_jpy_json"], {})}

    def promote_contract(self, record_id: int) -> dict[str, Any]:
        return self.update_record(record_id, certainty="Contract", override_note="Promoted to Contract in-app")


class MindmapService:
    VALID_ENTITY_TYPES = {"customer", "opportunity"}
    VALID_SIDES = {"left", "right"}
    DEFAULT_VIEWPORT = {"x": 0, "y": 0, "zoom": 1}

    def __init__(self, db: DatabaseManager):
        self.db = db

    def _validate_entity(self, entity_type: str) -> str:
        target = _clean(entity_type).lower()
        if target not in self.VALID_ENTITY_TYPES:
            raise ValidationError("Mindmap entity type is invalid.")
        return target

    def _entity_title(self, conn, entity_type: str, entity_id: int) -> str:
        if entity_type == "customer":
            row = conn.execute("SELECT name FROM customers WHERE id = ? AND archived_at IS NULL", (entity_id,)).fetchone()
            if row:
                return row["name"]
        if entity_type == "opportunity":
            row = conn.execute("SELECT title FROM opportunities WHERE id = ? AND archived_at IS NULL", (entity_id,)).fetchone()
            if row:
                return row["title"]
        return f"{entity_type.title()} {entity_id}"

    def _default_document(self, title: str) -> dict[str, Any]:
        root_id = f"root-{uuid4().hex[:10]}"
        return {
            "rootNodeId": root_id,
            "nodes": [
                {
                    "id": root_id,
                    "parentId": None,
                    "text": title,
                    "note": "",
                    "kind": "root",
                    "side": "right",
                    "order": 0,
                    "collapsed": False,
                    "width": 260,
                }
            ],
            "relations": [],
        }

    def _sanitize_node(self, node: dict[str, Any], *, root_id: str | None = None) -> dict[str, Any]:
        node_id = str(node.get("id") or f"node-{uuid4().hex[:10]}")
        parent_id = node.get("parentId")
        clean_kind = _clean(node.get("kind")) or "topic"
        if clean_kind not in MINDMAP_NODE_TYPES:
            clean_kind = "topic"
        clean_side = _clean(node.get("side")).lower() or "right"
        if clean_side not in self.VALID_SIDES:
            clean_side = "right"
        width = node.get("width") or 220
        try:
            width = int(width)
        except Exception:
            width = 220
        width = max(160, min(width, 360))
        order = node.get("order") or 0
        try:
            order = int(order)
        except Exception:
            order = 0
        offset_x = node.get("offsetX") or 0
        offset_y = node.get("offsetY") or 0
        try:
            offset_x = float(offset_x)
        except Exception:
            offset_x = 0.0
        try:
            offset_y = float(offset_y)
        except Exception:
            offset_y = 0.0
        raw_metadata = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
        metadata = {
            "owner_name": _clean(raw_metadata.get("owner_name")),
            "owner_role": _clean(raw_metadata.get("owner_role")),
            "due_hint": _clean(raw_metadata.get("due_hint")),
            "time_window": _clean(raw_metadata.get("time_window")),
            "expected_outcome": _clean(raw_metadata.get("expected_outcome")),
            "condition_label": _clean(raw_metadata.get("condition_label")),
            "side": clean_side,
        }
        is_root = root_id is not None and node_id == root_id
        return {
            "id": node_id,
            "parentId": None if is_root or parent_id in ("", None) else str(parent_id),
            "text": _clean(node.get("text")) or ("Central Topic" if is_root else "New node"),
            "note": _clean(node.get("note")),
            "kind": "root" if is_root else clean_kind,
            "side": clean_side,
            "order": order,
            "collapsed": bool(node.get("collapsed")),
            "width": width,
            "offsetX": offset_x,
            "offsetY": offset_y,
            "metadata": {key: value for key, value in metadata.items() if value},
        }

    def _sanitize_relation(self, relation: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(relation.get("id") or f"rel-{uuid4().hex[:10]}"),
            "sourceId": str(relation.get("sourceId") or ""),
            "targetId": str(relation.get("targetId") or ""),
            "label": _clean(relation.get("label")),
            "type": _clean(relation.get("type")),
        }

    def _validate_document(self, document: dict[str, Any], title: str) -> dict[str, Any]:
        if not isinstance(document, dict):
            document = {}
        root_id = str(document.get("rootNodeId") or "")
        raw_nodes = document.get("nodes") or []
        raw_relations = document.get("relations") or []
        if not root_id and raw_nodes:
            root_id = str(raw_nodes[0].get("id") or "")
        if not raw_nodes:
            return self._default_document(title)
        nodes = [self._sanitize_node(node, root_id=root_id) for node in raw_nodes]
        ids = [node["id"] for node in nodes]
        if len(ids) != len(set(ids)):
            raise ValidationError("Mindmap document contains duplicate node ids.")
        node_map = {node["id"]: node for node in nodes}
        if root_id not in node_map:
            raise ValidationError("Mindmap document root node is missing.")
        node_map[root_id]["parentId"] = None
        node_map[root_id]["kind"] = "root"
        for node in nodes:
            parent_id = node["parentId"]
            if parent_id and parent_id not in node_map:
                raise ValidationError("Mindmap document contains a node with an invalid parent.")
            if parent_id == node["id"]:
                raise ValidationError("Mindmap node cannot be its own parent.")
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node_id: str) -> None:
            if node_id in visited:
                return
            if node_id in visiting:
                raise ValidationError("Mindmap document contains a parent cycle.")
            visiting.add(node_id)
            parent_id = node_map[node_id]["parentId"]
            if parent_id:
                visit(parent_id)
            visiting.remove(node_id)
            visited.add(node_id)

        for node_id in node_map:
            visit(node_id)

        relations = [self._sanitize_relation(item) for item in raw_relations]
        valid_relations: list[dict[str, Any]] = []
        seen_relations: set[tuple[str, str]] = set()
        for relation in relations:
            source_id = relation["sourceId"]
            target_id = relation["targetId"]
            if not source_id or not target_id or source_id == target_id:
                continue
            if source_id not in node_map or target_id not in node_map:
                continue
            pair = (source_id, target_id)
            if pair in seen_relations:
                continue
            seen_relations.add(pair)
            valid_relations.append(relation)

        children: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
        for node in nodes:
            children[node["parentId"]].append(node)
        for siblings in children.values():
            siblings.sort(key=lambda item: (item["order"], item["text"].lower(), item["id"]))
            for index, item in enumerate(siblings):
                item["order"] = index

        return {
            "rootNodeId": root_id,
            "nodes": nodes,
            "relations": valid_relations,
        }

    def _legacy_to_document(self, conn, entity_type: str, entity_id: int, title: str) -> dict[str, Any]:
        nodes = conn.execute(
            "SELECT id, label, node_type, x, y, parent_id, sort_order, metadata_json FROM mindmap_nodes WHERE entity_type = ? AND entity_id = ? ORDER BY sort_order, id",
            (entity_type, entity_id),
        ).fetchall()
        edges = conn.execute(
            "SELECT id, source_node_id, target_node_id, label FROM mindmap_edges WHERE entity_type = ? AND entity_id = ? ORDER BY id",
            (entity_type, entity_id),
        ).fetchall()
        if not nodes:
            return self._default_document(title)

        root_row = next((row for row in nodes if row["parent_id"] is None), nodes[0])
        root_id = str(root_row["id"])
        root_x = float(root_row["x"] or 0)
        document_nodes: list[dict[str, Any]] = []
        for row in nodes:
            metadata = _json_loads(row["metadata_json"], {})
            side = _clean(metadata.get("side")).lower() if isinstance(metadata, dict) else ""
            if side not in self.VALID_SIDES:
                side = "left" if float(row["x"] or 0) < root_x else "right"
            document_nodes.append(
                self._sanitize_node(
                    {
                        "id": str(row["id"]),
                        "parentId": None if row["parent_id"] is None else str(row["parent_id"]),
                        "text": row["label"],
                        "note": metadata.get("note", "") if isinstance(metadata, dict) else "",
                        "kind": row["node_type"],
                        "side": side,
                        "order": row["sort_order"] or 0,
                        "collapsed": bool(metadata.get("collapsed")) if isinstance(metadata, dict) else False,
                        "width": metadata.get("width", 220) if isinstance(metadata, dict) else 220,
                    },
                    root_id=root_id,
                )
            )
        document = {
            "rootNodeId": root_id,
            "nodes": document_nodes,
            "relations": [
                self._sanitize_relation(
                    {
                        "id": str(edge["id"]),
                        "sourceId": str(edge["source_node_id"]),
                        "targetId": str(edge["target_node_id"]),
                        "label": edge["label"],
                    }
                )
                for edge in edges
            ],
        }
        root_node = next((item for item in document["nodes"] if item["id"] == root_id), None)
        if root_node:
            root_node["text"] = root_node["text"] or title
            root_node["kind"] = "root"
        return self._validate_document(document, title)

    def _persist_document(
        self,
        conn,
        entity_type: str,
        entity_id: int,
        title: str,
        document: dict[str, Any],
        viewport: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        clean_document = self._validate_document(document, title)
        clean_viewport = {
            "x": float((viewport or {}).get("x", self.DEFAULT_VIEWPORT["x"])),
            "y": float((viewport or {}).get("y", self.DEFAULT_VIEWPORT["y"])),
            "zoom": float((viewport or {}).get("zoom", self.DEFAULT_VIEWPORT["zoom"])),
        }
        conn.execute(
            """
            INSERT INTO mindmaps (entity_type, entity_id, title, document_json, viewport_json, version, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(entity_type, entity_id) DO UPDATE SET
                title = excluded.title,
                document_json = excluded.document_json,
                viewport_json = excluded.viewport_json,
                version = mindmaps.version + 1,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                entity_type,
                entity_id,
                title,
                _json_dumps(clean_document),
                _json_dumps(clean_viewport),
            ),
        )
        row = conn.execute(
            "SELECT id, entity_type, entity_id, title, document_json, viewport_json, version, updated_at FROM mindmaps WHERE entity_type = ? AND entity_id = ?",
            (entity_type, entity_id),
        ).fetchone()
        return {
            "id": row["id"],
            "entity_type": row["entity_type"],
            "entity_id": row["entity_id"],
            "title": row["title"],
            "document": _json_loads(row["document_json"], self._default_document(title)),
            "viewport": _json_loads(row["viewport_json"], dict(self.DEFAULT_VIEWPORT)),
            "version": row["version"],
            "updated_at": row["updated_at"],
        }

    def _ensure_document(self, conn, entity_type: str, entity_id: int) -> dict[str, Any]:
        title = self._entity_title(conn, entity_type, entity_id)
        row = conn.execute(
            "SELECT id, entity_type, entity_id, title, document_json, viewport_json, version, updated_at FROM mindmaps WHERE entity_type = ? AND entity_id = ?",
            (entity_type, entity_id),
        ).fetchone()
        if row:
            document = self._validate_document(_json_loads(row["document_json"], {}), title)
            viewport = _json_loads(row["viewport_json"], dict(self.DEFAULT_VIEWPORT))
            return {
                "id": row["id"],
                "entity_type": row["entity_type"],
                "entity_id": row["entity_id"],
                "title": row["title"] or title,
                "document": document,
                "viewport": viewport,
                "version": row["version"],
                "updated_at": row["updated_at"],
            }
        document = self._legacy_to_document(conn, entity_type, entity_id, title)
        return self._persist_document(conn, entity_type, entity_id, title, document, dict(self.DEFAULT_VIEWPORT))

    def list_graph(self, entity_type: str, entity_id: int) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        with self.db.connection() as conn:
            document_row = self._ensure_document(conn, target, entity_id)
        document = document_row["document"]
        compat_nodes = [
            {
                "id": node["id"],
                "entity_type": target,
                "entity_id": entity_id,
                "label": node["text"],
                "node_type": node["kind"],
                "x": 0,
                "y": 0,
                "parent_id": node["parentId"],
                "sort_order": node["order"],
                "metadata": {
                    "note": node["note"],
                    "side": node["side"],
                    "collapsed": node["collapsed"],
                    "width": node["width"],
                },
            }
            for node in document["nodes"]
        ]
        compat_edges = [
            {
                "id": relation["id"],
                "entity_type": target,
                "entity_id": entity_id,
                "source_node_id": relation["sourceId"],
                "target_node_id": relation["targetId"],
                "label": relation["label"],
            }
            for relation in document["relations"]
        ]
        return {
            "entity_type": target,
            "entity_id": entity_id,
            "title": document_row["title"],
            "document": document,
            "viewport": document_row["viewport"],
            "version": document_row["version"],
            "updated_at": document_row["updated_at"],
            "nodes": compat_nodes,
            "edges": compat_edges,
        }

    def save_document(
        self,
        entity_type: str,
        entity_id: int,
        *,
        title: str | None = None,
        document: dict[str, Any],
        viewport: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        logger.info(
            "Mindmap save_document request entity=%s:%s title=%s nodes=%s relations=%s",
            target,
            entity_id,
            _clean(title) or "",
            len((document or {}).get("nodes") or []),
            len((document or {}).get("relations") or []),
        )
        with self.db.connection() as conn:
            current = self._ensure_document(conn, target, entity_id)
            next_title = _clean(title) or current["title"]
            saved = self._persist_document(conn, target, entity_id, next_title, document, viewport or current["viewport"])
        logger.info(
            "Mindmap save_document persisted entity=%s:%s version=%s nodes=%s relations=%s",
            target,
            entity_id,
            saved["version"],
            len((saved["document"] or {}).get("nodes") or []),
            len((saved["document"] or {}).get("relations") or []),
        )
        return saved

    def _entity_context(self, conn, entity_type: str, entity_id: int) -> str:
        if entity_type == "customer":
            row = conn.execute(
                """
                SELECT c.name, c.note, COUNT(o.id) AS opportunity_count
                FROM customers c
                LEFT JOIN opportunities o ON o.customer_id = c.id AND o.archived_at IS NULL
                WHERE c.id = ? AND c.archived_at IS NULL
                GROUP BY c.id
                """,
                (entity_id,),
            ).fetchone()
            if row:
                return f"Customer: {row['name']}\nNote: {row['note'] or '-'}\nOpportunity count: {row['opportunity_count']}"
        if entity_type == "opportunity":
            row = conn.execute(
                """
                SELECT
                    o.title,
                    o.pipeline_status,
                    o.priority_stage,
                    o.detail,
                    c.name AS customer_name,
                    o.forecast_certainty,
                    o.target_start_time,
                    o.expected_revenue,
                    o.target_contract_month,
                    o.contract_signing_date,
                    o.expected_revenue_onsite,
                    o.expected_revenue_offshore,
                    o.actual_revenue_onsite,
                    o.actual_revenue_offshore,
                    o.forecast_note
                FROM opportunities o
                LEFT JOIN customers c ON c.id = o.customer_id
                WHERE o.id = ? AND o.archived_at IS NULL
                """,
                (entity_id,),
            ).fetchone()
            if row:
                forecast_rows = conn.execute(
                    """
                    SELECT project_name, certainty, rev_type, annual_rev_vnd, am_name, contract_signing_date
                    FROM forecast_records
                    WHERE opportunity_id = ? AND archived_at IS NULL
                    ORDER BY annual_rev_vnd DESC, id ASC
                    LIMIT 8
                    """,
                    (entity_id,),
                ).fetchall()
                forecast_summary = "\n".join(
                    f"- {record['project_name'] or row['title']} | {record['certainty'] or '-'} | {record['rev_type'] or '-'} | annual VND {int(record['annual_rev_vnd'] or 0):,} | AM {record['am_name'] or '-'} | contract {record['contract_signing_date'] or '-'}"
                    for record in forecast_rows
                ) or "- none"
                return (
                    f"Opportunity: {row['title']}\n"
                    f"Customer: {row['customer_name'] or '-'}\n"
                    f"Pipeline: {row['pipeline_status'] or '-'}\n"
                    f"Stage: {row['priority_stage'] or '-'}\n"
                    f"Forecast certainty: {row['forecast_certainty'] or '-'}\n"
                    f"Expected revenue: {row['expected_revenue'] or '-'}\n"
                    f"Target start time: {row['target_start_time'] or '-'}\n"
                    f"Target contract month: {row['target_contract_month'] or '-'}\n"
                    f"Contract signing date: {row['contract_signing_date'] or '-'}\n"
                    f"Expected onsite: {int(row['expected_revenue_onsite'] or 0):,}\n"
                    f"Expected offshore: {int(row['expected_revenue_offshore'] or 0):,}\n"
                    f"Actual onsite: {int(row['actual_revenue_onsite'] or 0):,}\n"
                    f"Actual offshore: {int(row['actual_revenue_offshore'] or 0):,}\n"
                    f"Forecast note: {row['forecast_note'] or '-'}\n"
                    f"Detail: {row['detail'] or '-'}\n"
                    f"Linked forecast rows:\n{forecast_summary}"
                )
        return f"{entity_type.title()} {entity_id}"

    def _normalize_ai_tree_item(self, item: Any, *, fallback_side: str = "right") -> dict[str, Any] | None:
        if not isinstance(item, dict):
            return None
        text = _clean(item.get("text") or item.get("title"))
        if not text:
            return None
        kind = _clean(item.get("kind")) or "topic"
        if kind not in MINDMAP_NODE_TYPES or kind == "root":
            kind = "topic"
        side = _clean(item.get("side")).lower() or fallback_side
        if side not in self.VALID_SIDES:
            side = fallback_side
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        clean_metadata = {
            "owner_name": _clean(metadata.get("owner_name")),
            "owner_role": _clean(metadata.get("owner_role")),
            "due_hint": _clean(metadata.get("due_hint")),
            "time_window": _clean(metadata.get("time_window")),
            "expected_outcome": _clean(metadata.get("expected_outcome")),
            "condition_label": _clean(metadata.get("condition_label")),
        }
        children = item.get("children") if isinstance(item.get("children"), list) else []
        normalized_children = [
            child
            for child in (self._normalize_ai_tree_item(child, fallback_side=side) for child in children[:6])
            if child
        ]
        return {
            "key": _clean(item.get("key")) or f"node-{uuid4().hex[:8]}",
            "text": text,
            "note": _clean(item.get("note")),
            "kind": kind,
            "side": side,
            "metadata": {key: value for key, value in clean_metadata.items() if value},
            "children": normalized_children,
        }

    def _normalize_ai_relations(self, relations: Any, valid_keys: set[str]) -> list[dict[str, Any]]:
        if not isinstance(relations, list):
            return []
        normalized: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        for item in relations[:32]:
            if not isinstance(item, dict):
                continue
            source_key = _clean(item.get("source_key") or item.get("sourceKey"))
            target_key = _clean(item.get("target_key") or item.get("targetKey"))
            if not source_key or not target_key or source_key == target_key:
                continue
            if source_key not in valid_keys or target_key not in valid_keys:
                continue
            relation_type = _clean(item.get("type")) or "depends_on"
            label = _clean(item.get("label")) or relation_type.replace("_", " ")
            signature = (source_key, target_key, label)
            if signature in seen:
                continue
            seen.add(signature)
            normalized.append(
                {
                    "source_key": source_key,
                    "target_key": target_key,
                    "type": relation_type,
                    "label": label,
                }
            )
        return normalized

    def _flatten_tree_keys(self, items: list[dict[str, Any]]) -> set[str]:
        keys: set[str] = set()

        def visit(nodes: list[dict[str, Any]]) -> None:
            for node in nodes:
                node_key = _clean(node.get("key"))
                if node_key:
                    keys.add(node_key)
                visit(node.get("children") or [])

        visit(items)
        return keys

    def _tree_depth(self, items: list[dict[str, Any]]) -> int:
        if not items:
            return 0

        def visit(nodes: list[dict[str, Any]], depth: int) -> int:
            max_depth = depth
            for node in nodes:
                children = node.get("children") or []
                if children:
                    max_depth = max(max_depth, visit(children, depth + 1))
            return max_depth

        return visit(items, 1)

    def _normalize_ai_string_list(self, items: Any, limit: int = 12) -> list[str]:
        if not isinstance(items, list):
            return []
        result: list[str] = []
        for item in items[:limit]:
            text = _clean(item)
            if text:
                result.append(text)
        return result

    def _normalize_stakeholder_plan(self, items: Any) -> list[dict[str, str]]:
        if not isinstance(items, list):
            return []
        normalized: list[dict[str, str]] = []
        for item in items[:12]:
            if not isinstance(item, dict):
                continue
            normalized.append(
                {
                    "person_name": _clean(item.get("person_name")),
                    "role_title": _clean(item.get("role_title")),
                    "responsibility": _clean(item.get("responsibility")),
                    "time_window": _clean(item.get("time_window")),
                    "expected_outcome": _clean(item.get("expected_outcome")),
                }
            )
        return normalized

    def _coerce_number(self, value: Any, default: float = 0.0) -> float:
        if value is None:
            return float(default)
        if isinstance(value, (int, float)):
            return float(value)
        raw = str(value).strip()
        if not raw:
            return float(default)
        cleaned = raw.replace(",", "").replace("JPY", "").replace("VND", "").replace("¥", "").strip()
        match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
        if not match:
            return float(default)
        try:
            return float(match.group(0))
        except ValueError:
            return float(default)

    def _coerce_date(self, value: Any) -> date | None:
        if not value:
            return None
        if isinstance(value, date):
            return value
        parsed = _parse_deadline(value)
        if not parsed:
            return None
        if isinstance(parsed, date):
            return parsed
        try:
            return datetime.strptime(str(parsed), "%Y-%m-%d").date()
        except ValueError:
            return None

    def _resolve_quarter_window(self, quarter: str, fiscal_year: str) -> tuple[date | None, date | None]:
        clean_quarter = (_clean(quarter) or "").upper()
        quarter_match = re.search(r"Q([1-4])", clean_quarter)
        if not quarter_match:
            return None, None
        year_text = _clean(fiscal_year) or clean_quarter
        year_match = re.search(r"(20\d{2})", year_text)
        year_value = int(year_match.group(1)) if year_match else datetime.now().year
        quarter_index = int(quarter_match.group(1))
        month_start = {1: 1, 2: 4, 3: 7, 4: 10}[quarter_index]
        start = date(year_value, month_start, 1)
        if month_start == 10:
            end = date(year_value, 12, 31)
        else:
            next_month = month_start + 3
            end = date(year_value, next_month, 1) - timedelta(days=1)
        return start, end

    def _build_smart_create_context(
        self,
        conn,
        entity_id: int,
        overrides: dict[str, Any],
    ) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT
                o.*,
                c.name AS customer_name
            FROM opportunities o
            LEFT JOIN customers c ON c.id = o.customer_id
            WHERE o.id = ? AND o.archived_at IS NULL
            """,
            (entity_id,),
        ).fetchone()
        if not row:
            raise ValidationError("Opportunity not found for smart create.")
        opportunity = dict(row)
        stakeholders = overrides.get("stakeholders")
        if stakeholders is None:
            stakeholders = [
                dict(item)
                for item in conn.execute(
                    """
                    SELECT
                        person_name,
                        stakeholder_type,
                        party_type,
                        role_title,
                        responsibility,
                        involvement_stage,
                        action_deadline,
                        note
                    FROM opportunity_stakeholders
                    WHERE opportunity_id = ?
                    ORDER BY sort_order ASC, id ASC
                    """,
                    (entity_id,),
                ).fetchall()
            ]
        else:
            stakeholders = [dict(item) for item in stakeholders if isinstance(item, dict)]
        forecast_rows = [
            dict(item)
            for item in conn.execute(
                """
                SELECT project_name, certainty, rev_type, annual_rev_vnd, annual_rev_jpy, exchange_rate, am_name, contract_signing_date
                FROM forecast_records
                WHERE opportunity_id = ? AND archived_at IS NULL
                ORDER BY annual_rev_vnd DESC, id ASC
                LIMIT 12
                """,
                (entity_id,),
            ).fetchall()
        ]

        target_revenue = _normalize_expected_revenue(
            overrides.get("target_revenue") or opportunity.get("planning_target_revenue") or opportunity.get("expected_revenue")
        )
        target_value = self._coerce_number(target_revenue)
        target_quarter = _clean(overrides.get("target_quarter")) or opportunity.get("planning_target_quarter") or ""
        fiscal_year = _clean(overrides.get("fiscal_year")) or opportunity.get("planning_fiscal_year") or ""
        start_date = self._coerce_date(overrides.get("target_start_date") or opportunity.get("planning_target_start_date"))
        end_date = self._coerce_date(overrides.get("target_end_date") or opportunity.get("planning_target_end_date"))
        if not (start_date and end_date) and target_quarter:
            quarter_start, quarter_end = self._resolve_quarter_window(target_quarter, fiscal_year)
            start_date = start_date or quarter_start
            end_date = end_date or quarter_end

        target_currency = "VND" if "VND" in target_revenue.upper() else ("JPY" if "JPY" in target_revenue.upper() else "")
        forecast_fx_candidates = []
        for row in forecast_rows:
            annual_vnd = self._coerce_number(row.get("annual_rev_vnd"))
            annual_jpy = self._coerce_number(row.get("annual_rev_jpy"))
            exchange_rate = self._coerce_number(row.get("exchange_rate"))
            if annual_vnd and annual_jpy:
                forecast_fx_candidates.append(annual_vnd / annual_jpy)
            elif exchange_rate:
                forecast_fx_candidates.append(exchange_rate)
        fallback_fx_rate = self._coerce_number(
            opportunity.get("exchange_rate_jpy_vnd"),
            AppSettingsService(self.db).get_exchange_rate(),
        )
        inferred_fx_rate = round(sum(forecast_fx_candidates) / len(forecast_fx_candidates), 2) if forecast_fx_candidates else fallback_fx_rate

        contract_lead_time_days = int(
            round(
                self._coerce_number(
                    overrides.get("contract_lead_time_days"),
                    opportunity.get("contract_lead_time_days") or 14,
                )
            )
        )
        delivery_prep_days = int(
            round(
                self._coerce_number(
                    overrides.get("delivery_prep_days"),
                    opportunity.get("delivery_prep_days") or 14,
                )
            )
        )
        onsite_unit_price = self._coerce_number(
            overrides.get("onsite_unit_price"),
            opportunity.get("onsite_unit_price") or 900000,
        )
        offshore_unit_price = self._coerce_number(
            overrides.get("offshore_unit_price"),
            opportunity.get("offshore_unit_price") or 450000,
        )
        sales_model_preference = (
            _clean(overrides.get("sales_model_preference"))
            or opportunity.get("sales_model_preference")
            or "Cả hai"
        )
        customer_need_type = (
            _clean(overrides.get("customer_need_type"))
            or opportunity.get("customer_need_type")
            or "Chưa rõ"
        )
        delivery_mode = (
            _clean(overrides.get("delivery_mode"))
            or opportunity.get("delivery_mode")
            or "Chưa rõ"
        )
        price_currency = "JPY" if target_currency == "VND" and max(onsite_unit_price, offshore_unit_price) < 10000000 else (target_currency or "JPY")
        effective_onsite_price = onsite_unit_price * inferred_fx_rate if price_currency == "JPY" and target_currency == "VND" else onsite_unit_price
        effective_offshore_price = offshore_unit_price * inferred_fx_rate if price_currency == "JPY" and target_currency == "VND" else offshore_unit_price
        planning_notes = _clean(overrides.get("planning_notes")) or opportunity.get("planning_assumptions") or ""
        planning_questions = _clean(overrides.get("planning_questions")) or opportunity.get("planning_questions") or ""

        if start_date and end_date and end_date < start_date:
            start_date, end_date = end_date, start_date

        def _month_start(value: date) -> date:
            return date(value.year, value.month, 1)

        def _month_end(value: date) -> date:
            next_month = date(value.year + 1, 1, 1) if value.month == 12 else date(value.year, value.month + 1, 1)
            return next_month - timedelta(days=1)

        def _first_day_of_next_month(value: date) -> date:
            return date(value.year + 1, 1, 1) if value.month == 12 else date(value.year, value.month + 1, 1)

        total_days = ((end_date - start_date).days + 1) if (start_date and end_date) else 0
        total_months = max(1.0, round(total_days / 30.0, 1)) if total_days else 0.0
        selling_days = max(0, total_days - contract_lead_time_days - delivery_prep_days)
        selling_months = max(0.5, round(selling_days / 30.0, 1)) if selling_days else 0.0

        ready_date = (
            start_date + timedelta(days=max(contract_lead_time_days, 0) + max(delivery_prep_days, 0))
            if start_date
            else None
        )
        revenue_start_date = _first_day_of_next_month(ready_date) if ready_date else None

        month_plan: list[dict[str, Any]] = []
        commercial_month_labels: list[str] = []
        revenue_month_labels: list[str] = []
        if start_date and end_date:
            cursor = _month_start(start_date)
            last_month = _month_start(end_date)
            while cursor <= last_month:
                current_label = cursor.strftime("%m/%Y")
                current_kind = "revenue" if revenue_start_date and cursor >= _month_start(revenue_start_date) else "commercial"
                month_plan.append(
                    {
                        "label": current_label,
                        "start_date": max(start_date, cursor).isoformat(),
                        "end_date": min(end_date, _month_end(cursor)).isoformat(),
                        "kind": current_kind,
                    }
                )
                if current_kind == "revenue":
                    revenue_month_labels.append(current_label)
                else:
                    commercial_month_labels.append(current_label)
                cursor = _first_day_of_next_month(cursor)

        revenue_month_count = len(revenue_month_labels)
        monthly_target = round(target_value / max(total_months or 1.0, 1.0), 2) if target_value else 0.0
        selling_monthly_target = round(target_value / max(selling_months or 1.0, 1.0), 2) if target_value else 0.0
        revenue_monthly_target = round(target_value / revenue_month_count, 2) if target_value and revenue_month_count else 0.0
        active_monthly_target = revenue_monthly_target if revenue_month_count else 0.0
        onsite_units = round(active_monthly_target / effective_onsite_price, 2) if effective_onsite_price and active_monthly_target else 0.0
        offshore_units = round(active_monthly_target / effective_offshore_price, 2) if effective_offshore_price and active_monthly_target else 0.0
        revenue_warning = (
            "Timeline hiện tại chưa còn tháng nào có thể ghi nhận doanh thu sau khi trừ lead time hợp đồng và thời gian chuẩn bị delivery."
            if target_value and not revenue_month_count
            else ""
        )

        need_text = (customer_need_type or "").lower()
        delivery_text = (delivery_mode or "").lower()
        planning_text = f"{planning_notes} {planning_questions}".lower()
        requirement_like = any(token in need_text or token in planning_text for token in ("requirements", "requirement", "要件", "xac minh spec", "confirm spec"))
        development_like = any(token in need_text for token in ("phat trien", "phát triển", "development", "dev"))
        maintenance_like = any(token in need_text for token in ("bao tri", "bảo trì", "maintenance", "van hanh", "vận hành"))
        onsite_only_delivery = any(token in delivery_text for token in ("onsite only", "chỉ onsite", "chi onsite"))
        supports_offshore = any(token in delivery_text for token in ("offshore", "hybrid", "onsite + offshore", "onsite+offshore"))

        def _round_half_step(value: float) -> float:
            if value <= 0:
                return 0.0
            if value < 0.5:
                return round(value, 2)
            return round(value * 2) / 2

        only_onsite_amount = round(onsite_units * effective_onsite_price, 2) if effective_onsite_price and onsite_units else active_monthly_target
        only_offshore_amount = round(offshore_units * effective_offshore_price, 2) if effective_offshore_price and offshore_units else active_monthly_target
        if onsite_only_delivery or not supports_offshore or not effective_offshore_price:
            combined_onsite_mm = onsite_units
            combined_offshore_mm = 0.0
            combined_rationale = "Delivery hiện tại thiên về onsite-only, nên phương án kết hợp tạm quy về onsite."
        else:
            if offshore_units <= 2:
                suggested_onsite_mm = 1.0 if requirement_like else 0.5
            elif offshore_units <= 6:
                suggested_onsite_mm = 1.5 if requirement_like else 1.0
            elif offshore_units <= 10:
                suggested_onsite_mm = 2.0 if requirement_like else 1.0
            else:
                onsite_ratio = 0.18 if requirement_like else (0.14 if maintenance_like else 0.12)
                suggested_onsite_mm = max(1.0, offshore_units * onsite_ratio)
            combined_onsite_mm = min(_round_half_step(suggested_onsite_mm), onsite_units or suggested_onsite_mm)
            if development_like and combined_onsite_mm > 0.5 and offshore_units <= 2:
                combined_onsite_mm = 0.5
            combined_rationale = (
                "Dự án nhỏ ưu tiên 1 onsite để chốt spec, phần còn lại offshore."
                if offshore_units <= 10
                else "Dự án lớn giữ onsite mỏng để bám spec, phần delivery chính đi bằng offshore."
            )
            if requirement_like:
                combined_rationale = "Nhu cầu thiên về requirements/xác minh spec nên onsite được tăng để giữ nhịp confirm với khách."
        combined_onsite_amount = round(combined_onsite_mm * effective_onsite_price, 2) if effective_onsite_price and combined_onsite_mm else 0.0
        remaining_combined_amount = max(0.0, active_monthly_target - combined_onsite_amount)
        combined_offshore_mm = (
            round(remaining_combined_amount / effective_offshore_price, 2)
            if effective_offshore_price and remaining_combined_amount
            else combined_offshore_mm
        )
        combined_offshore_amount = round(combined_offshore_mm * effective_offshore_price, 2) if effective_offshore_price and combined_offshore_mm else 0.0

        return {
            "opportunity": opportunity,
            "stakeholders": stakeholders,
            "forecast_rows": forecast_rows,
            "target_revenue": target_revenue,
            "target_revenue_value": target_value,
            "target_quarter": target_quarter,
            "fiscal_year": fiscal_year,
            "target_start_date": start_date.isoformat() if start_date else "",
            "target_end_date": end_date.isoformat() if end_date else "",
            "contract_lead_time_days": contract_lead_time_days,
            "delivery_prep_days": delivery_prep_days,
            "onsite_unit_price": onsite_unit_price,
            "offshore_unit_price": offshore_unit_price,
            "effective_onsite_unit_price": effective_onsite_price,
            "effective_offshore_unit_price": effective_offshore_price,
            "pricing_currency": price_currency,
            "target_currency": target_currency or "VND",
            "fx_rate": inferred_fx_rate,
            "sales_model_preference": sales_model_preference,
            "customer_need_type": customer_need_type,
            "delivery_mode": delivery_mode,
            "planning_notes": planning_notes,
            "planning_questions": planning_questions,
            "total_days": total_days,
            "total_months": total_months,
            "selling_days": selling_days,
            "selling_months": selling_months,
            "monthly_target": monthly_target,
            "selling_monthly_target": selling_monthly_target,
            "revenue_monthly_target": revenue_monthly_target,
            "month_plan": month_plan,
            "commercial_month_labels": commercial_month_labels,
            "revenue_month_labels": revenue_month_labels,
            "revenue_warning": revenue_warning,
            "ready_date": ready_date.isoformat() if ready_date else "",
            "revenue_start_date": revenue_start_date.isoformat() if revenue_start_date else "",
            "onsite_units": onsite_units,
            "offshore_units": offshore_units,
            "only_onsite_mm": onsite_units,
            "only_onsite_amount": only_onsite_amount,
            "only_offshore_mm": offshore_units,
            "only_offshore_amount": only_offshore_amount,
            "combined_onsite_mm": combined_onsite_mm,
            "combined_onsite_amount": combined_onsite_amount,
            "combined_offshore_mm": combined_offshore_mm,
            "combined_offshore_amount": combined_offshore_amount,
            "combined_rationale": combined_rationale,
        }

    def ai_expand(
        self,
        entity_type: str,
        entity_id: int,
        *,
        node_text: str,
        node_note: str = "",
        max_children: int = 5,
        ai_service: AIService,
    ) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        child_count = max(2, min(int(max_children or 5), 8))
        with self.db.connection() as conn:
            context = self._entity_context(conn, target, entity_id)
        expand_schema = {
            "name": "mindmap_expand",
            "schema": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "note": {"type": "string"},
                        "kind": {"type": "string"},
                    },
                    "required": ["text"],
                    "additionalProperties": False,
                },
            },
        }
        prompt = (
            f"{context}\n\nSelected node title: {node_text}\nSelected node note: {node_note or '-'}\n\n"
            f"Suggest {child_count} useful child topics for a mind map. "
            "Return strict JSON as an array. Each item must have: text, note, kind. "
            "Use kind values only from: topic, stage, task, certainty, note."
        )
        raw = ai_service._call_model(
            "You design concise, practical business mind maps. Return only valid JSON with no prose.",
            prompt,
            lane="text",
            json_schema=expand_schema,
        )
        try:
            payload = _load_json_loose(raw)
        except json.JSONDecodeError:
            payload = _extract_expand_suggestions(raw, child_count)
            if not payload:
                payload = []
                for line in raw.splitlines():
                    clean = _clean(line).lstrip("-0123456789. ")
                    if clean and clean not in {"```json", "```", "[", "]", "{", "}", ","} and not clean.startswith('"note":'):
                        payload.append({"text": clean, "note": "", "kind": "topic"})
        if isinstance(payload, dict):
            payload = payload.get("items") or payload.get("nodes") or []
        if not isinstance(payload, list):
            raise ValidationError("AI expand returned an invalid response.")
        suggestions: list[dict[str, Any]] = []
        for item in payload[:child_count]:
            if not isinstance(item, dict):
                continue
            text = _clean(item.get("text"))
            if not text:
                continue
            kind = _clean(item.get("kind")) or "topic"
            if kind not in MINDMAP_NODE_TYPES or kind == "root":
                kind = "topic"
            suggestions.append(
                {
                    "text": text,
                    "note": _clean(item.get("note")),
                    "kind": kind,
                }
            )
        if not suggestions:
            raise ValidationError("AI expand returned no usable child nodes.")
        return {"items": suggestions}

    def ai_polish(
        self,
        entity_type: str,
        entity_id: int,
        *,
        node_text: str,
        node_note: str = "",
        ai_service: AIService,
    ) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        with self.db.connection() as conn:
            context = self._entity_context(conn, target, entity_id)
        context_hint = _clean(context.splitlines()[0] if context else "")
        polished_text = _normalize_model_text(
            ai_service._call_model(
                "You polish a single mindmap node title. Keep it concise, specific, and actionable. "
                "Do not add new facts. Return only the rewritten title as one short line.",
                f"Entity context: {context_hint or entity_type}\nRewrite only the node title below.\nTitle: {node_text}",
                lane="text",
                max_output_tokens=120,
            )
        ) or _clean(node_text)
        polished_note = ""
        if _clean(node_note):
            polished_note = _normalize_model_text(
                ai_service._call_model(
                    "You polish a single mindmap node note. Keep the meaning, do not add new facts, and stay compact. "
                    "Return only the rewritten note in 1-3 short sentences or bullets.",
                    f"Entity context: {context_hint or entity_type}\nRewrite only the node note below.\nNote: {node_note}",
                    lane="text",
                    max_output_tokens=220,
                )
            ) or _clean(node_note)
        return {"text": polished_text, "note": polished_note}

    def ai_smart_create(
        self,
        entity_type: str,
        entity_id: int,
        *,
        max_branches: int = 6,
        target_revenue: str = "",
        target_quarter: str = "",
        fiscal_year: str = "",
        target_start_date: str = "",
        target_end_date: str = "",
        contract_lead_time_days: int | None = None,
        delivery_prep_days: int | None = None,
        onsite_unit_price: float | None = None,
        offshore_unit_price: float | None = None,
        sales_model_preference: str = "",
        customer_need_type: str = "",
        delivery_mode: str = "",
        planning_notes: str = "",
        planning_questions: str = "",
        stakeholders: list[dict[str, Any]] | None = None,
        ai_service: AIService,
    ) -> dict[str, Any]:
        return build_smart_create_preview(
            self,
            entity_type=entity_type,
            entity_id=entity_id,
            max_branches=max_branches,
            target_revenue=target_revenue,
            target_quarter=target_quarter,
            fiscal_year=fiscal_year,
            target_start_date=target_start_date,
            target_end_date=target_end_date,
            contract_lead_time_days=contract_lead_time_days,
            delivery_prep_days=delivery_prep_days,
            onsite_unit_price=onsite_unit_price,
            offshore_unit_price=offshore_unit_price,
            sales_model_preference=sales_model_preference,
            customer_need_type=customer_need_type,
            delivery_mode=delivery_mode,
            planning_notes=planning_notes,
            planning_questions=planning_questions,
            stakeholders=stakeholders,
            ai_service=ai_service,
        )
        target = self._validate_entity(entity_type)
        branch_count = max(3, min(int(max_branches or 6), 8))
        smart_create_schema = {
            "name": "mindmap_smart_create",
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "assumptions": {"type": "array", "items": {"type": "string"}},
                    "target_breakdown": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "target_revenue": {"type": "string"},
                            "target_window": {"type": "string"},
                            "selling_window": {"type": "string"},
                            "monthly_target": {"type": "string"},
                            "onsite_equivalent": {"type": "string"},
                            "offshore_equivalent": {"type": "string"},
                        },
                        "required": [
                            "target_revenue",
                            "target_window",
                            "selling_window",
                            "monthly_target",
                            "onsite_equivalent",
                            "offshore_equivalent",
                        ],
                    },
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
                            "required": [
                                "person_name",
                                "role_title",
                                "responsibility",
                                "time_window",
                                "expected_outcome",
                            ],
                        },
                    },
                    "tree": {"type": "array", "items": {"$ref": "#/$defs/node"}},
                    "relations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "source_key": {"type": "string"},
                                "target_key": {"type": "string"},
                                "type": {
                                    "type": "string",
                                    "enum": ["depends_on", "blocks", "enables", "validates", "fallback_for", "drives", "owned_by", "supports"],
                                },
                                "label": {"type": "string"},
                            },
                            "required": ["source_key", "target_key", "type", "label"],
                        },
                    },
                },
                "required": ["title", "summary", "assumptions", "target_breakdown", "stakeholder_plan", "tree", "relations"],
                "$defs": {
                    "node": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "key": {"type": "string"},
                            "text": {"type": "string"},
                            "note": {"type": "string"},
                            "kind": {
                                "type": "string",
                                "enum": ["goal", "metric", "assumption", "decision", "strategy", "plan", "action", "question", "risk", "fallback", "timeline", "owner", "topic"],
                            },
                            "side": {"type": "string", "enum": ["left", "right"]},
                            "metadata": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "owner_name": {"type": "string"},
                                    "owner_role": {"type": "string"},
                                    "due_hint": {"type": "string"},
                                    "time_window": {"type": "string"},
                                    "expected_outcome": {"type": "string"},
                                    "condition_label": {"type": "string"},
                                },
                                "required": ["owner_name", "owner_role", "due_hint", "time_window", "expected_outcome", "condition_label"],
                            },
                            "children": {"type": "array", "items": {"$ref": "#/$defs/node"}},
                        },
                        "required": ["key", "text", "note", "kind", "side", "metadata", "children"],
                    }
                },
            },
        }

        def parse_payload(raw: str) -> dict[str, Any]:
            candidate = _clean(raw)
            try:
                payload = json.loads(candidate)
            except json.JSONDecodeError as exc:
                fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", candidate, re.DOTALL | re.IGNORECASE)
                if fenced:
                    candidate = fenced.group(1)
                else:
                    start = candidate.find("{")
                    end = candidate.rfind("}")
                    if start != -1 and end != -1 and end > start:
                        candidate = candidate[start : end + 1]
                try:
                    payload = json.loads(candidate)
                except json.JSONDecodeError as inner_exc:
                    try:
                        Path("smart-create-invalid-response.txt").write_text(raw, encoding="utf-8")
                    except Exception:
                        pass
                    raise ValidationError("AI smart create returned invalid JSON.") from inner_exc
            if not isinstance(payload, dict):
                raise ValidationError("AI smart create returned an invalid structure.")
            return payload

        def finalize_payload(
            payload: dict[str, Any],
            *,
            fallback_side: str = "right",
            fallback_stakeholders: list[dict[str, Any]] | None = None,
        ) -> dict[str, Any]:
            items = payload.get("tree")
            if not isinstance(items, list):
                raise ValidationError("AI smart create returned an invalid tree.")
            normalized_items = [
                item
                for item in (self._normalize_ai_tree_item(item, fallback_side=fallback_side) for item in items[:branch_count])
                if item
            ]
            if not normalized_items:
                raise ValidationError("AI smart create returned no usable branches.")
            valid_keys = self._flatten_tree_keys(normalized_items)
            normalized_relations = self._normalize_ai_relations(payload.get("relations"), valid_keys)
            raw_breakdown = payload.get("target_breakdown") if isinstance(payload.get("target_breakdown"), dict) else {}
            target_breakdown = {
                str(key): (_clean(value) if isinstance(value, str) else value)
                for key, value in raw_breakdown.items()
            }
            stakeholder_plan = self._normalize_stakeholder_plan(payload.get("stakeholder_plan"))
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
                "assumptions": self._normalize_ai_string_list(payload.get("assumptions")),
                "target_breakdown": target_breakdown,
                "stakeholder_plan": stakeholder_plan,
                "items": normalized_items,
                "relations": normalized_relations,
                "stats": {
                    "top_level_count": len(normalized_items),
                    "total_node_count": len(valid_keys),
                    "relation_count": len(normalized_relations),
                    "max_depth": self._tree_depth(normalized_items),
                },
            }

        if target != "opportunity":
            with self.db.connection() as conn:
                context = self._entity_context(conn, target, entity_id)
            prompt = (
                f"{context}\n\n"
                "Hay tao mot mindmap planning bang tieng Viet co dau. Giu nguyen ten rieng va term dac thu khi can.\n"
                "Output phai la JSON duy nhat, khong co prose ngoai JSON.\n"
                f"Toi da {branch_count} nhanh top-level, nhung moi nhanh co the sau 3-4 tang neu hop ly.\n"
                "Schema JSON:\n"
                "{\n"
                '  "title": string,\n'
                '  "summary": string,\n'
                '  "assumptions": [string],\n'
                '  "target_breakdown": {"goal": string},\n'
                '  "stakeholder_plan": [],\n'
                '  "tree": [\n'
                '    {"key": string, "text": string, "note": string, "kind": "goal|metric|assumption|decision|strategy|plan|action|question|risk|fallback|timeline|owner|topic", "side": "left|right", "metadata": {"owner_name": string, "owner_role": string, "due_hint": string, "time_window": string, "expected_outcome": string, "condition_label": string}, "children": []}\n'
                "  ],\n"
                '  "relations": [{"source_key": string, "target_key": string, "type": "depends_on|blocks|enables|validates|fallback_for|drives|owned_by|supports", "label": string}]\n'
                "}\n"
            )
            raw = ai_service._call_model(
                "B?n l? tr? l? planning mindmap. Tr? v? JSON h?p l?. Ng?n ng? ch?nh l? ti?ng Vi?t.",
                prompt,
                lane="planning",
                timeout_seconds=120,
                max_output_tokens=2600,
                reasoning_override="low",
                json_schema=smart_create_schema,
            )
            return finalize_payload(parse_payload(raw))

        with self.db.connection() as conn:
            planning = self._build_smart_create_context(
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
        stakeholder_lines = "\n".join(
            f"- {item.get('person_name') or 'Ch?a r?'} | lo?i: {item.get('stakeholder_type') or '-'} | b?n: {item.get('party_type') or '-'} | vai tr?: {item.get('role_title') or '-'} | tr?ch nhi?m: {item.get('responsibility') or '-'} | giai ?o?n: {item.get('involvement_stage') or '-'} | m?c action: {item.get('action_deadline') or '-'} | ghi ch?: {item.get('note') or '-'}"
            for item in planning["stakeholders"]
        ) or "- Ch?a c? stakeholder r? r?ng. AI ph?i t?o nh?nh ph?n c?ng v? node c?n ph?n c?ng ng??i ph? tr?ch."
        forecast_lines = "\n".join(
            f"- {item.get('project_name') or opportunity.get('title')} | certainty {item.get('certainty') or '-'} | {item.get('rev_type') or '-'} | annual VND {int(item.get('annual_rev_vnd') or 0):,} | AM {item.get('am_name') or '-'} | contract {item.get('contract_signing_date') or '-'}"
            for item in planning["forecast_rows"]
        ) or "- Ch?a c? forecast row li?n k?t."

        prompt = (
            "B?n l? tr? l? planning th??ng m?i v? delivery th?c chi?n cho account manager.\n"
            "M?c ti?u c?a b?n l? t?o m?t mindmap revenue plan nhi?u t?ng b?ng TI?NG VI?T C? D?U. "
            "Gi? nguy?n t?n kh?ch h?ng, t?n d? ?n, v? term domain ti?ng Nh?t khi c?n d?ng ?? l?m vi?c th?c t?.\n\n"
            "Th?ng tin c? h?i:\n"
            f"- T?n c? h?i: {opportunity.get('title') or '-'}\n"
            f"- Kh?ch h?ng: {opportunity.get('customer_name') or '-'}\n"
            f"- Pipeline: {opportunity.get('pipeline_status') or '-'}\n"
            f"- Priority stage: {opportunity.get('priority_stage') or '-'}\n"
            f"- Forecast certainty: {opportunity.get('forecast_certainty') or '-'}\n"
            f"- Detail: {opportunity.get('detail') or '-'}\n"
            f"- Forecast note: {opportunity.get('forecast_note') or '-'}\n\n"
            "Planning context:\n"
            f"- Doanh thu m?c ti?u: {planning['target_revenue'] or '-'}\n"
            f"- Qu? m?c ti?u: {planning['target_quarter'] or '-'}\n"
            f"- N?m t?i ch?nh: {planning['fiscal_year'] or '-'}\n"
            f"- T? ng?y: {planning['target_start_date'] or '-'}\n"
            f"- ??n ng?y: {planning['target_end_date'] or '-'}\n"
            f"- Lead time h?p ??ng t?i thi?u: {planning['contract_lead_time_days']} ng?y\n"
            f"- Th?i gian chu?n b? delivery: {planning['delivery_prep_days']} ng?y\n"
            f"- T?ng th?i gian ??n target: {planning['total_days']} ng?y (~{planning['total_months']} th?ng)\n"
            f"- Th?i gian b?n th?c t? sau khi tr? th? t?c: {planning['selling_days']} ng?y (~{planning['selling_months']} th?ng)\n"
            f"- M?c ti?u trung b?nh m?i th?ng: {int(planning['monthly_target']):,} VND\n"
            f"- M?c ti?u trung b?nh m?i th?ng trong selling window: {int(planning['selling_monthly_target']):,} VND\n"
            f"- ??n gi? onsite m?c ??nh: {int(planning['onsite_unit_price']):,}\n"
            f"- ??n gi? offshore m?c ??nh: {int(planning['offshore_unit_price']):,}\n"
            f"- T??ng ???ng onsite/th?ng: {planning['onsite_units']}\n"
            f"- T??ng ???ng offshore/th?ng: {planning['offshore_units']}\n"
            f"- M? h?nh b?n ?u ti?n: {planning['sales_model_preference']}\n"
            f"- Lo?i nhu c?u kh?ch h?ng: {planning['customer_need_type']}\n"
            f"- Kh? n?ng delivery: {planning['delivery_mode']}\n"
            f"- Gi? ??nh th??ng m?i: {planning['planning_notes'] or '-'}\n"
            f"- ?i?u c?n x?c minh: {planning['planning_questions'] or '-'}\n\n"
            f"Stakeholder hi?n c?:\n{stakeholder_lines}\n\n"
            f"Forecast li?n k?t:\n{forecast_lines}\n\n"
            "Y?u c?u suy lu?n:\n"
            f"- T?o t?i ?a {branch_count} nh?nh top-level, nh?ng to?n b? c?y ph?i c? ?? s?u 3 ??n 5 t?ng khi h?p l?.\n"
            "- ??y KH?NG ph?i brainstorming chung chung. ??y l? commercial execution planner.\n"
            "- Ph?i suy lu?n theo logic: m?c ti?u doanh thu -> timeline b?n th?c t? -> monthly target -> onsite/offshore equivalent -> sales model -> stakeholder actions -> risks -> fallback.\n"
            "- N?u nhu c?u kh?ch nghi?ng v? ???? / requirements th? bias onsite. N?u nghi?ng v? ph?t tri?n th? m? nh?nh mix onsite + offshore.\n"
            "- N?u th?ng tin ch?a ??, t?o node 'C?n x?c minh' v? node quy?t ??nh ?i?u ki?n, kh?ng ???c b?a fact.\n"
            "- M?i action node ph?i c? th?: ai l?m g?, l?m khi n?o, v? sao l?m, v? k?t qu? mong ??i.\n"
            "- H?y sinh node theo t? duy n?u A th? B/C, n?u kh?ng ??t th? fallback X/Y. Kh?ng ch? sinh hai c?p r?i d?ng.\n"
            "- H?y th?m relation connector ch?o khi c? dependency/causal logic r? r?ng.\n"
            "- Ph?i c? ?t nh?t c?c nh?m: M?c ti?u doanh thu, Breakdown theo th?ng/giai ?o?n, Strategy th??ng m?i, Staffing onsite/offshore, Stakeholder actions, C?n x?c minh, Risk, Fallback.\n\n"
            "Tr? v? STRICT JSON duy nh?t theo schema:\n"
            "{\n"
            '  "title": string,\n'
            '  "summary": string,\n'
            '  "assumptions": [string],\n'
            '  "target_breakdown": {\n'
            '    "target_revenue": string,\n'
            '    "target_window": string,\n'
            '    "selling_window": string,\n'
            '    "monthly_target": string,\n'
            '    "onsite_equivalent": string,\n'
            '    "offshore_equivalent": string\n'
            "  },\n"
            '  "stakeholder_plan": [\n'
            '    {"person_name": string, "role_title": string, "responsibility": string, "time_window": string, "expected_outcome": string}\n'
            "  ],\n"
            '  "tree": [\n'
            '    {"key": string, "text": string, "note": string, "kind": "goal|metric|assumption|decision|strategy|plan|action|question|risk|fallback|timeline|owner|topic", "side": "left|right", "metadata": {"owner_name": string, "owner_role": string, "due_hint": string, "time_window": string, "expected_outcome": string, "condition_label": string}, "children": [same shape nhi?u t?ng]}\n'
            "  ],\n"
            '  "relations": [\n'
            '    {"source_key": string, "target_key": string, "type": "depends_on|blocks|enables|validates|fallback_for|drives|owned_by|supports", "label": string}\n'
            "  ]\n"
            "}\n"
            "Kh?ng ???c vi?t b?t k? ch? n?o ngo?i JSON."
        )
        prompt += (
            "\nRàng buộc độ dài:\n"
            "- Giữ text mỗi node ngắn gọn, tối đa khoảng 12 từ.\n"
            "- Note và expected outcome chỉ 1 câu ngắn.\n"
            "- Cây nên đủ sâu 3-5 tầng nhưng tổng số node khoảng 18-26 node.\n"
            "- Số connector chéo tối đa khoảng 8 nếu thật sự cần thiết.\n"
        )
        raw = ai_service._call_model(
            "B?n l? tr? l? planning th??ng m?i th?c chi?n cho AM v? delivery lead. Output l? JSON h?p l?, ng?n ng? ch?nh l? ti?ng Vi?t, gi? nguy?n t?n ri?ng v? term Nh?t khi c?n.",
            prompt,
            lane="planning",
            timeout_seconds=180,
            max_output_tokens=9000,
            reasoning_override="low",
            json_schema=smart_create_schema,
        )
        return finalize_payload(parse_payload(raw), fallback_stakeholders=planning["stakeholders"])

    def ai_convert_tasks(
        self,
        entity_type: str,
        entity_id: int,
        *,
        focus_node_id: str | None = None,
        ai_service: AIService,
    ) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        if target != "opportunity":
            raise ValidationError("Convert to tasks is only available for opportunity mindmaps.")

        with self.db.connection() as conn:
            planning = self._build_smart_create_context(conn, entity_id, {})
            document_row = self._ensure_document(conn, target, entity_id)
            stage_rows = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT name, phase_status
                    FROM phases
                    WHERE opportunity_id = ? AND archived_at IS NULL
                    ORDER BY order_index ASC, id ASC
                    """,
                    (entity_id,),
                ).fetchall()
            ]

        document = document_row["document"] or {}
        node_map = {
            str(node.get("id")): node
            for node in (document.get("nodes") or [])
            if isinstance(node, dict) and node.get("id")
        }
        children_map: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for node in node_map.values():
            parent_id = node.get("parentId")
            if parent_id:
                children_map[str(parent_id)].append(node)
        for items in children_map.values():
            items.sort(key=lambda item: int(item.get("order") or 0))

        root_id = str(focus_node_id or document.get("rootNodeId") or "")
        if root_id not in node_map:
            root_id = str(document.get("rootNodeId") or "")
        if root_id not in node_map:
            raise ValidationError("Mindmap document is missing a valid root node.")

        def walk_lines(node_id: str, depth: int = 0) -> list[str]:
            node = node_map.get(node_id)
            if not node:
                return []
            indent = "  " * depth
            metadata = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
            suffix_parts = []
            if node.get("kind"):
                suffix_parts.append(f"kind={node.get('kind')}")
            if metadata.get("owner_name"):
                suffix_parts.append(f"owner={metadata.get('owner_name')}")
            if metadata.get("time_window"):
                suffix_parts.append(f"time={metadata.get('time_window')}")
            if metadata.get("expected_outcome"):
                suffix_parts.append(f"outcome={metadata.get('expected_outcome')}")
            suffix = f" [{' | '.join(suffix_parts)}]" if suffix_parts else ""
            line = f"{indent}- {node.get('text') or 'Untitled'}"
            if _clean(node.get("note")):
                line += f": {_clean(node.get('note'))}"
            line += suffix
            lines = [line]
            for child in children_map.get(node_id, []):
                lines.extend(walk_lines(str(child.get("id")), depth + 1))
            return lines

        relation_lines = []
        for relation in document.get("relations") or []:
            if not isinstance(relation, dict):
                continue
            source = node_map.get(str(relation.get("sourceId")))
            target_node = node_map.get(str(relation.get("targetId")))
            if not source or not target_node:
                continue
            relation_lines.append(
                f"- {source.get('text') or source.get('id')} -> {target_node.get('text') or target_node.get('id')} | "
                f"{_clean(relation.get('label')) or _clean(relation.get('type')) or 'relation'}"
            )

        opportunity = planning["opportunity"]
        stage_options = [
            {"stage_name": _clean(row.get("name")), "stage_status": _clean(row.get("phase_status"))}
            for row in stage_rows
            if _clean(row.get("name"))
        ]
        if not stage_options:
            stage_options = [
                {
                    "stage_name": _clean(opportunity.get("priority_stage")) or "Approach",
                    "stage_status": _clean(opportunity.get("pipeline_status")) or "TT",
                }
            ]

        target_start = self._coerce_date(planning.get("target_start_date")) or date.today()
        target_end = self._coerce_date(planning.get("target_end_date")) or target_start
        revenue_start = self._coerce_date(planning.get("revenue_start_date"))
        delivery_ready = revenue_start - timedelta(days=1) if revenue_start else min(target_end, target_start + timedelta(days=30))
        contract_close = max(target_start, delivery_ready - timedelta(days=max(int(planning.get("delivery_prep_days") or 14), 1)))
        proposal_ready = max(target_start, contract_close - timedelta(days=max(int(planning.get("contract_lead_time_days") or 14), 7)))
        discovery_complete = max(target_start, proposal_ready - timedelta(days=14))
        commercial_alignment = max(target_start, contract_close - timedelta(days=7))

        milestone_dates = {
            "discovery_complete": discovery_complete,
            "proposal_ready": proposal_ready,
            "commercial_alignment": commercial_alignment,
            "contract_close": contract_close,
            "delivery_ready": delivery_ready,
            "revenue_start": revenue_start,
        }
        milestone_lines = "\n".join(
            f"- {key}: {value.isoformat()}"
            for key, value in milestone_dates.items()
            if value
        )

        def infer_task_timing(title: str, note: str = "", stage_name: str = "") -> tuple[str, str, str]:
            haystack = " ".join([_clean(title), _clean(note), _clean(stage_name)]).lower()
            if any(token in haystack for token in ("strategy", "chiến lược", "chien luoc", "model", "mô hình", "mo hinh", "commercial", "deal", "bid", "bidding", "sales")):
                anchor_key = "commercial_alignment"
                reason = "Deadline bám theo mốc commercial alignment để kịp khóa chiến lược bán trước proposal và contract."
            elif any(token in haystack for token in ("contract", "đàm phán", "dam phan", "negotiation")):
                anchor_key = "contract_close"
                reason = "Deadline bám theo mốc chốt hợp đồng/commercial trước khi mở revenue window."
            elif any(token in haystack for token in ("proposal", "estimate", "demo", "deck", "solution", "pricing")):
                anchor_key = "proposal_ready"
                reason = "Deadline bám theo mốc proposal/estimate cần xong trước khi chốt commercial."
            elif any(token in haystack for token in ("discovery", "hearing", "keyword", "scope", "spec", "xác minh", "xac minh", "requirements", "要件")):
                anchor_key = "discovery_complete"
                reason = "Deadline bám theo mốc discovery/spec clarify để kịp mở proposal và commercial path."
            elif any(token in haystack for token in ("delivery", "readiness", "kickoff", "onboard", "start", "go-live")):
                anchor_key = "delivery_ready"
                reason = "Deadline bám theo mốc delivery readiness trước khi bắt đầu ghi nhận doanh thu."
            else:
                anchor_key = "commercial_alignment"
                reason = "Deadline bám theo mốc commercial alignment gần nhất trong opportunity timeline."
            anchor_date = milestone_dates.get(anchor_key)
            return (anchor_date.isoformat() if anchor_date else "", anchor_key, reason)

        opportunity_title = _clean(opportunity.get("title")) or "cơ hội hiện tại"
        customer_name = _clean(opportunity.get("customer_name")) or "khách hàng hiện tại"

        def has_action_verb(*values: str) -> bool:
            haystack = " ".join(_clean(value) for value in values).lower()
            action_tokens = (
                "gọi",
                "goi",
                "liên hệ",
                "lien he",
                "chuẩn bị",
                "chuan bi",
                "làm",
                "lam",
                "soạn",
                "soan",
                "viết",
                "viet",
                "lập",
                "lap",
                "xác minh",
                "xac minh",
                "chốt",
                "chot",
                "gửi",
                "gui",
                "hẹn",
                "hen",
                "review",
                "build",
                "prepare",
                "draft",
                "estimate",
                "demo",
                "proposal",
                "align",
                "clarify",
                "confirm",
                "collect",
                "gather",
                "tách",
                "tach",
                "phân tách",
                "phan tach",
            )
            return any(token in haystack for token in action_tokens)

        def is_context_only_label(value: str) -> bool:
            text = _clean(value)
            if not text:
                return True
            lowered = text.lower()
            explicit_prefixes = (
                "nếu đi theo",
                "neu di theo",
                "kế hoạch theo thời gian",
                "ke hoach theo thoi gian",
                "tháng ",
                "quý ",
                "target tháng",
                "target doanh thu tháng",
                "mục tiêu thương mại tháng",
                "muc tieu thuong mai thang",
                "mục tiêu doanh thu",
                "only onsite",
                "only offshore",
                "combine onsite",
                "combine onsite - offshore",
                "pattern staffing",
                "action trọng tâm",
                "action trong tam",
                "action chính",
                "action chinh",
                "next action",
                "key action",
            )
            if any(lowered.startswith(prefix) for prefix in explicit_prefixes):
                return True
            return bool(re.match(r"^tháng\s+\d{2}/\d{4}$", lowered)) or bool(re.match(r"^quý\s+\d", lowered))

        def is_actionable_node(node: dict[str, Any]) -> bool:
            title = _clean(node.get("text"))
            note = _clean(node.get("note"))
            kind = (_clean(node.get("kind")) or "topic").lower()
            if not title:
                return False
            if is_context_only_label(title) and not has_action_verb(note):
                return False
            if kind == "action":
                return has_action_verb(title, note)
            if kind == "plan" and has_action_verb(title, note):
                return True
            if kind == "topic" and has_action_verb(title, note):
                return True
            return False

        def build_context_labels(node_id: str) -> list[str]:
            labels: list[str] = []
            current = node_map.get(node_id)
            parent_id = str(current.get("parentId") or "") if current else ""
            while parent_id and parent_id in node_map:
                parent = node_map[parent_id]
                parent_text = _clean(parent.get("text"))
                if parent_text and not is_actionable_node(parent):
                    labels.append(parent_text)
                parent_id = str(parent.get("parentId") or "")
            labels.reverse()
            return labels[:4]

        def summarize_context_labels(context_labels: list[str]) -> str:
            return " > ".join(label for label in context_labels if label)

        def detect_split_actions(title: str, note: str = "") -> list[str]:
            haystack = f"{_clean(title)} {_clean(note)}".lower()
            parts: list[str] = []
            if "demo" in haystack:
                parts.append("demo")
            if "estimate" in haystack:
                parts.append("estimate")
            if "proposal" in haystack:
                parts.append("proposal")
            if "call" in haystack or "gọi" in haystack or "goi" in haystack or "liên hệ" in haystack or "lien he" in haystack:
                parts.append("contact")
            if "clarify" in haystack or "xác minh" in haystack or "xac minh" in haystack or "scope" in haystack:
                parts.append("clarify")
            if "align" in haystack or "chốt" in haystack or "chot" in haystack:
                parts.append("align")
            return list(dict.fromkeys(parts))

        def rewrite_action_title(title: str, note: str = "", context_labels: list[str] | None = None, action_key: str | None = None) -> str:
            context_labels = context_labels or []
            context_hint = summarize_context_labels(context_labels)
            subject = opportunity_title
            clean_title = _clean(title)
            clean_note = _clean(note)
            if action_key == "contact":
                return f"Liên hệ {customer_name} để làm rõ scope và bước tiếp theo cho {subject}"
            if action_key == "clarify":
                return f"Xác minh scope và nhu cầu chi tiết với {customer_name} cho {subject}"
            if action_key == "demo":
                return f"Chuẩn bị demo use case cho {customer_name} về {subject}"
            if action_key == "estimate":
                return f"Lập estimate onsite/offshore cho {subject}"
            if action_key == "proposal":
                return f"Soạn proposal thương mại cho {subject}"
            if action_key == "align":
                return f"Chốt phương án thương mại và owner nội bộ cho {subject}"
            clean_title = _clean(title)
            if any(token in clean_title.lower() for token in ("gọi", "goi", "liên hệ", "lien he")):
                return f"Liên hệ {customer_name} để làm rõ scope và next step cho {subject}"
            if "tách" in clean_title.lower() or "tach" in clean_title.lower():
                return f"Phân tách staffing onsite/offshore cho {subject}"
            if has_action_verb(clean_title):
                return clean_title
            if clean_note and has_action_verb(clean_note):
                condensed_note = re.split(r"[.;\n]", clean_note, maxsplit=1)[0].strip(" -:")
                if condensed_note:
                    return condensed_note[:96]
            if context_hint:
                return f"Thực hiện bước hành động trong nhánh {context_hint}"
            return f"Thực hiện bước tiếp theo cho {subject}"

        def build_task_description(title: str, note: str = "", context_labels: list[str] | None = None, action_key: str | None = None) -> tuple[str, str]:
            context_labels = context_labels or []
            context_hint = summarize_context_labels(context_labels)
            clean_note = _clean(note)
            if action_key == "demo":
                description = f"Chuẩn bị kịch bản demo, use case phù hợp và tài liệu trình bày cho {customer_name} về {opportunity_title}."
                next_action = "Xác định nội dung demo, người tham gia và đầu ra cần chốt sau buổi trình bày."
            elif action_key == "estimate":
                description = f"Lập estimate effort, staffing mix onsite/offshore và assumption chính cho {opportunity_title}."
                next_action = "Chốt phạm vi, input effort và giả định thương mại để estimate dùng được cho proposal."
            elif action_key == "proposal":
                description = f"Soạn proposal thương mại kèm timeline, staffing plan và mô hình bán cho {opportunity_title}."
                next_action = "Tổng hợp estimate, scope và điểm mạnh delivery để gửi proposal cho khách."
            elif action_key == "contact":
                description = f"Liên hệ {customer_name} để mở hearing, lấy buying process và làm rõ next step cho {opportunity_title}."
                next_action = "Đặt lịch trao đổi và chuẩn bị bộ câu hỏi xác minh trước buổi làm việc."
            elif action_key == "clarify":
                description = f"Làm rõ scope, requirement và điều kiện delivery cho {opportunity_title} với {customer_name}."
                next_action = "Thu thập câu trả lời còn thiếu và update lại giả định thương mại sau buổi trao đổi."
            elif action_key == "align":
                description = f"Chốt phương án thương mại, owner và hướng tiếp cận nội bộ cho {opportunity_title}."
                next_action = "Tổ chức align nội bộ để thống nhất model bán và trách nhiệm từng người."
            else:
                description = clean_note or f"Thực hiện hành động cụ thể để đẩy {opportunity_title} sang milestone tiếp theo."
                next_action = clean_note or "Xác định bước tiếp theo cụ thể và đầu ra cần đạt cho task này."
            if context_hint:
                description = f"{description} Bối cảnh: {context_hint}."
            return description, next_action

        def expand_task_blueprints(title: str, note: str = "", context_labels: list[str] | None = None) -> list[dict[str, str]]:
            context_labels = context_labels or []
            actions = detect_split_actions(title, note)
            if len(actions) >= 2:
                return [
                    {
                        "title": rewrite_action_title(title, note, context_labels, action_key=action),
                        "description": build_task_description(title, note, context_labels, action_key=action)[0],
                        "next_action": build_task_description(title, note, context_labels, action_key=action)[1],
                        "action_key": action,
                    }
                    for action in actions
                ]
            return [
                {
                    "title": rewrite_action_title(title, note, context_labels),
                    "description": build_task_description(title, note, context_labels)[0],
                    "next_action": build_task_description(title, note, context_labels)[1],
                    "action_key": "",
                }
            ]

        stakeholder_lines = "\n".join(
            f"- {item.get('person_name') or '-'} | {item.get('stakeholder_type') or '-'} | "
            f"{item.get('role_title') or '-'} | trách nhiệm: {item.get('responsibility') or '-'}"
            for item in planning["stakeholders"][:12]
        ) or "- Chưa có stakeholder rõ ràng."
        analysis_counts = {
            "actionable_candidates": 0,
            "context_only_nodes": 0,
            "skipped_labels": [],
        }

        def dedupe_task_drafts(task_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
            unique: list[dict[str, Any]] = []
            seen: set[tuple[str, str]] = set()
            for item in task_items:
                title_key = _clean((item or {}).get("title")).lower()
                anchor_key = _clean((item or {}).get("planning_anchor")).lower()
                dedupe_key = (title_key, anchor_key)
                if not title_key or dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                unique.append(item)
            return unique[:8]

        def scan_convert_nodes(node_id: str, depth: int = 0) -> None:
            node = node_map.get(node_id)
            if not node:
                return
            if depth > 0 and _clean(node.get("text")):
                if is_actionable_node(node):
                    analysis_counts["actionable_candidates"] += 1
                else:
                    analysis_counts["context_only_nodes"] += 1
                    if len(analysis_counts["skipped_labels"]) < 8:
                        analysis_counts["skipped_labels"].append(_clean(node.get("text")))
            for child in children_map.get(node_id, []):
                scan_convert_nodes(str(child.get("id")), depth + 1)

        scan_convert_nodes(root_id)

        prompt = (
            "Bạn là trợ lý PM/AM giúp chuyển một mindmap cơ hội thành danh sách task thực thi cụ thể.\n"
            "Ngôn ngữ output chính là tiếng Việt. Giữ nguyên tên riêng, tên khách hàng và term tiếng Nhật khi cần.\n"
            "Chỉ sinh task thật sự hành động được. Node assumption/risk/question nên chuyển thành mô tả hỗ trợ, "
            "không ép thành task riêng nếu chưa đủ cụ thể.\n"
            "Node sâu hơn nếu là action-step nhỏ thì ưu tiên thành subtask.\n\n"
            f"Cơ hội: {opportunity.get('title') or '-'}\n"
            f"Khách hàng: {opportunity.get('customer_name') or '-'}\n"
            f"Pipeline: {opportunity.get('pipeline_status') or '-'}\n"
            f"Priority stage: {opportunity.get('priority_stage') or '-'}\n"
            f"Target revenue: {planning.get('target_revenue') or '-'}\n"
            f"Target window: {planning.get('target_start_date') or '-'} -> {planning.get('target_end_date') or '-'}\n"
            f"Lead time hợp đồng: {planning.get('contract_lead_time_days') or 0} ngày\n"
            f"Chuẩn bị delivery: {planning.get('delivery_prep_days') or 0} ngày\n\n"
            f"Milestones:\n{milestone_lines}\n\n"
            f"Stakeholder:\n{stakeholder_lines}\n\n"
            "Stage có thể dùng:\n"
            + "\n".join(
                f"- {item['stage_name']} | {item['stage_status'] or '-'}"
                for item in stage_options
            )
            + "\n\nMindmap hiện tại:\n"
            + "\n".join(walk_lines(root_id))
            + ("\n\nRelations:\n" + "\n".join(relation_lines) if relation_lines else "")
            + "\n\nYêu cầu:\n"
            "- Trả về tối đa 8 task chính.\n"
            "- Mỗi task cần có: title, stage_name, stage_status, owner_name, pic_name, manual_status, priority, start_date, deadline, next_action, description, latest_update_summary, subtasks.\n"
            "- stage_name/stage_status phải bám theo stage list bên trên nếu có thể.\n"
            "- Nếu không chắc owner hoặc pic thì để trống, nhưng ưu tiên dùng stakeholder liên quan.\n"
            "- manual_status mặc định là Not Started nếu chưa có lý do khác.\n"
            "- priority chỉ dùng Low, Normal, High, Critical.\n"
            "- deadline phải bám milestone thật của opportunity; start_date chỉ điền nếu chắc chắn, nếu không thì để chuỗi rỗng.\n"
            "- Thêm `date_reason` và `planning_anchor` để giải thích deadline đang bám mốc nào.\n"
            "- Subtask chỉ nên chứa các bước nhỏ thật sự cụ thể.\n"
            "- Trả về JSON duy nhất theo schema."
        )

        def fallback_from_mindmap() -> dict[str, Any]:
            fallback_tasks: list[dict[str, Any]] = []
            stakeholder_names = [
                _clean(item.get("person_name"))
                for item in planning["stakeholders"]
                if _clean(item.get("person_name"))
            ]
            local_default_stage_name = stage_options[0]["stage_name"]
            local_default_stage_status = stage_options[0]["stage_status"]

            collected_tasks: list[dict[str, Any]] = []

            def collect_actionable_candidates(node_id: str, depth: int = 0) -> list[tuple[dict[str, Any], int]]:
                node = node_map.get(node_id)
                if not node:
                    return []
                results: list[tuple[dict[str, Any], int]] = []
                if depth > 0 and is_actionable_node(node):
                    results.append((node, depth))
                for child in children_map.get(node_id, []):
                    results.extend(collect_actionable_candidates(str(child.get("id")), depth + 1))
                return results

            for node, depth in collect_actionable_candidates(root_id):
                node_id = str(node.get("id"))
                metadata = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
                context_labels = build_context_labels(node_id)
                child_nodes = [
                    child
                    for child in children_map.get(node_id, [])[:8]
                    if is_actionable_node(child)
                ]
                for blueprint in expand_task_blueprints(_clean(node.get("text")), _clean(node.get("note")), context_labels):
                    deadline, planning_anchor, date_reason = infer_task_timing(
                        blueprint["title"],
                        blueprint["description"],
                        local_default_stage_name,
                    )
                    collected_tasks.append(
                        {
                            "title": blueprint["title"] or "New task",
                            "stage_name": local_default_stage_name,
                            "stage_status": local_default_stage_status,
                            "owner_name": _clean(metadata.get("owner_name")) or (stakeholder_names[0] if stakeholder_names else ""),
                            "pic_name": _clean(metadata.get("owner_name")) or (stakeholder_names[1] if len(stakeholder_names) > 1 else ""),
                            "manual_status": "Not Started",
                            "priority": "High" if depth <= 2 else "Normal",
                            "start_date": "",
                            "deadline": deadline,
                            "date_reason": date_reason,
                            "planning_anchor": planning_anchor,
                            "next_action": blueprint["next_action"] or "Xác định bước tiếp theo cụ thể với khách hàng và đội nội bộ.",
                            "description": blueprint["description"]
                            or "Task hành động được tách từ mindmap hiện tại để đẩy cơ hội sang milestone kế tiếp.",
                            "latest_update_summary": "Draft hành động được tách từ mindmap; các nhánh planning chỉ được dùng làm context.",
                            "subtasks": [
                                {
                                    "title": rewrite_action_title(_clean(child.get("text")), _clean(child.get("note")), context_labels),
                                    "pic_name": _clean((child.get("metadata") or {}).get("owner_name")),
                                    "deadline": infer_task_timing(
                                        _clean(child.get("text")),
                                        _clean(child.get("note")),
                                        local_default_stage_name,
                                    )[0],
                                    "note": _clean(child.get("note"))
                                    or f"Subtask hành động trong bối cảnh {summarize_context_labels(context_labels)}.",
                                }
                                for child in child_nodes
                                if _clean(child.get("text"))
                            ],
                        }
                    )
                    if len(collected_tasks) >= 8:
                        break
                if len(collected_tasks) >= 8:
                    break

            collected_tasks = dedupe_task_drafts(collected_tasks)

            if not collected_tasks:
                fallback_deadline, fallback_anchor, fallback_reason = infer_task_timing(
                    "commercial alignment fallback",
                    "",
                    local_default_stage_name,
                )
                collected_tasks.append(
                    {
                        "title": f"Rà soát mindmap và chốt các bước hành động cho {opportunity.get('title') or 'cơ hội hiện tại'}",
                        "stage_name": local_default_stage_name,
                        "stage_status": local_default_stage_status,
                        "owner_name": stakeholder_names[0] if stakeholder_names else "",
                        "pic_name": stakeholder_names[1] if len(stakeholder_names) > 1 else "",
                        "manual_status": "Not Started",
                        "priority": "Normal",
                        "start_date": "",
                        "deadline": fallback_deadline,
                        "date_reason": fallback_reason,
                        "planning_anchor": fallback_anchor,
                        "next_action": "Review lại mindmap, chọn nhánh có động từ rõ ràng và phân công owner cho từng bước tiếp theo.",
                        "description": "Fallback task được tạo vì mindmap hiện chưa có đủ nhánh hành động cụ thể để convert trực tiếp thành task.",
                        "latest_update_summary": "Fallback deterministic từ mindmap khi chưa đủ action node rõ ràng.",
                        "subtasks": [],
                    }
                )

            return {
                "summary": f"AI chưa trả JSON sạch nên hệ thống dùng fallback từ các nhánh hành động hiện có trong mindmap. Đã giữ {len(collected_tasks)} task hành động và bỏ qua {analysis_counts['context_only_nodes']} nhánh planning/context.",
                "tasks": collected_tasks,
                "stage_options": stage_options,
                "stats": {
                    "task_count": len(collected_tasks),
                    "actionable_candidates": analysis_counts["actionable_candidates"],
                    "context_only_nodes": analysis_counts["context_only_nodes"],
                    "skipped_labels": analysis_counts["skipped_labels"],
                },
            }

            def collect_task_candidates(node_id: str, depth: int = 0) -> list[tuple[dict[str, Any], int]]:
                node = node_map.get(node_id)
                if not node:
                    return []
                items: list[tuple[dict[str, Any], int]] = []
                if depth > 0 and is_actionable_node(node):
                    items.append((node, depth))
                for child in children_map.get(node_id, []):
                    items.extend(collect_task_candidates(str(child.get("id")), depth + 1))
                return items

            for node, depth in collect_task_candidates(root_id):
                metadata = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
                context_labels = build_context_labels(str(node.get("id")))
                child_nodes = [
                    child
                    for child in children_map.get(str(node.get("id")), [])[:8]
                    if is_actionable_node(child)
                ]
                blueprints = expand_task_blueprints(_clean(node.get("text")), _clean(node.get("note")), context_labels)
                for blueprint in blueprints:
                    deadline, planning_anchor, date_reason = infer_task_timing(
                        blueprint["title"],
                        blueprint["description"],
                        local_default_stage_name,
                    )
                    fallback_tasks.append(
                    {
                        "title": blueprint["title"] or "New task",
                        "stage_name": local_default_stage_name,
                        "stage_status": local_default_stage_status,
                        "owner_name": _clean(metadata.get("owner_name")) or (stakeholder_names[0] if stakeholder_names else ""),
                        "pic_name": _clean(metadata.get("owner_name")) or (stakeholder_names[1] if len(stakeholder_names) > 1 else ""),
                        "manual_status": "Not Started",
                        "priority": "High" if depth <= 2 else "Normal",
                        "start_date": "",
                        "deadline": deadline,
                        "date_reason": date_reason,
                        "planning_anchor": planning_anchor,
                        "next_action": _clean(node.get("note")) or "Xác định bước tiếp theo cụ thể với khách hàng.",
                        "description": _clean(node.get("note"))
                        or "Task được tạo từ mindmap hiện tại; cần refine thêm trước khi thực hiện.",
                        "latest_update_summary": "Draft sinh tự động từ mindmap vì AI chưa trả JSON sạch.",
                        "subtasks": [
                            {
                                "title": _clean(child.get("text")) or "Subtask",
                                "pic_name": _clean((child.get("metadata") or {}).get("owner_name")),
                                "deadline": infer_task_timing(
                                    _clean(child.get("text")),
                                    _clean(child.get("note")),
                                    local_default_stage_name,
                                )[0],
                                "note": _clean(child.get("note")),
                            }
                            for child in child_nodes
                            if _clean(child.get("text"))
                        ],
                    }
                )
                    if len(fallback_tasks) >= 8:
                        break
                if len(fallback_tasks) >= 8:
                    break

            if not fallback_tasks:
                fallback_deadline, fallback_anchor, fallback_reason = infer_task_timing(
                    "commercial alignment fallback",
                    "",
                    local_default_stage_name,
                )
                fallback_tasks.append(
                    {
                        "title": f"Phân rã kế hoạch cho {opportunity.get('title') or 'cơ hội hiện tại'}",
                        "stage_name": local_default_stage_name,
                        "stage_status": local_default_stage_status,
                        "owner_name": stakeholder_names[0] if stakeholder_names else "",
                        "pic_name": stakeholder_names[1] if len(stakeholder_names) > 1 else "",
                        "manual_status": "Not Started",
                        "priority": "Normal",
                        "start_date": "",
                        "deadline": fallback_deadline,
                        "date_reason": fallback_reason,
                        "planning_anchor": fallback_anchor,
                        "next_action": "Review lại mindmap và xác nhận các nhánh có thể chuyển thành task cụ thể.",
                        "description": "Fallback task do mindmap chưa có đủ nhánh hành động cụ thể để chuyển đổi tự động.",
                        "latest_update_summary": "Fallback deterministic từ mindmap.",
                        "subtasks": [],
                    }
                )

            return {
                "summary": "AI chưa trả JSON sạch nên hệ thống dùng fallback từ các nhánh hành động hiện có trong mindmap.",
                "tasks": fallback_tasks,
                "stage_options": stage_options,
                "stats": {
                    "task_count": len(fallback_tasks),
                    "actionable_candidates": analysis_counts["actionable_candidates"],
                    "context_only_nodes": analysis_counts["context_only_nodes"],
                    "skipped_labels": analysis_counts["skipped_labels"],
                },
            }

        convert_schema = {
            "name": "mindmap_convert_tasks",
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "summary": {"type": "string"},
                    "tasks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "title": {"type": "string"},
                                "stage_name": {"type": "string"},
                                "stage_status": {"type": "string"},
                                "owner_name": {"type": "string"},
                                "pic_name": {"type": "string"},
                                "manual_status": {"type": "string"},
                                "priority": {"type": "string"},
                                "start_date": {"type": "string"},
                                "deadline": {"type": "string"},
                                "date_reason": {"type": "string"},
                                "planning_anchor": {"type": "string"},
                                "next_action": {"type": "string"},
                                "description": {"type": "string"},
                                "latest_update_summary": {"type": "string"},
                                "subtasks": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "additionalProperties": False,
                                        "properties": {
                                            "title": {"type": "string"},
                                            "pic_name": {"type": "string"},
                                            "deadline": {"type": "string"},
                                            "note": {"type": "string"},
                                        },
                                        "required": ["title", "pic_name", "deadline", "note"],
                                    },
                                },
                            },
                            "required": [
                                "title",
                                "stage_name",
                                "stage_status",
                                "owner_name",
                                "pic_name",
                                "manual_status",
                                "priority",
                                "start_date",
                                "deadline",
                                "date_reason",
                                "planning_anchor",
                                "next_action",
                                "description",
                                "latest_update_summary",
                                "subtasks",
                            ],
                        },
                    },
                },
                "required": ["summary", "tasks"],
            },
        }

        raw = ai_service._call_model(
            "Bạn là trợ lý chuyển mindmap cơ hội thành task thực thi. Chỉ trả JSON hợp lệ, ngôn ngữ chính là tiếng Việt.",
            prompt,
            lane="planning",
            timeout_seconds=180,
            max_output_tokens=4200,
            reasoning_override="medium",
            json_schema=convert_schema,
        )
        try:
            candidate = _clean(raw)
            try:
                payload = json.loads(candidate)
            except json.JSONDecodeError:
                fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", candidate, re.DOTALL | re.IGNORECASE)
                if fenced:
                    candidate = fenced.group(1)
                else:
                    start = candidate.find("{")
                    end = candidate.rfind("}")
                    if start != -1 and end != -1 and end > start:
                        candidate = candidate[start : end + 1]
                payload = json.loads(candidate)
        except json.JSONDecodeError:
            return fallback_from_mindmap()
        if not isinstance(payload, dict):
            return fallback_from_mindmap()

        valid_stage_names = {item["stage_name"] for item in stage_options}
        stage_status_lookup = {item["stage_name"]: item["stage_status"] for item in stage_options}
        default_stage_name = stage_options[0]["stage_name"]
        default_stage_status = stage_options[0]["stage_status"]
        valid_priorities = {"Low", "Normal", "High", "Critical"}
        valid_manual_statuses = {"Not Started", "In Progress", "Completed", "Blocked", "On Hold"}

        tasks: list[dict[str, Any]] = []
        for item in (payload.get("tasks") or [])[:8]:
            if not isinstance(item, dict):
                continue
            title = _clean(item.get("title"))
            if not title:
                continue
            if is_context_only_label(title):
                continue
            stage_name = _clean(item.get("stage_name")) or default_stage_name
            if stage_name not in valid_stage_names:
                stage_name = default_stage_name
            stage_status = _clean(item.get("stage_status")) or stage_status_lookup.get(stage_name) or default_stage_status
            priority = _clean(item.get("priority")) or "Normal"
            if priority not in valid_priorities:
                priority = "Normal"
            manual_status = _clean(item.get("manual_status")) or "Not Started"
            if manual_status not in valid_manual_statuses:
                manual_status = "Not Started"
            ai_description = _clean(item.get("description"))
            ai_next_action = _clean(item.get("next_action"))
            ai_subtasks = []
            for subtask in (item.get("subtasks") or [])[:8]:
                if not isinstance(subtask, dict):
                    continue
                subtask_title = _clean(subtask.get("title"))
                if not subtask_title or is_context_only_label(subtask_title):
                    continue
                ai_subtasks.append(
                    {
                        "title": rewrite_action_title(subtask_title, _clean(subtask.get("note"))),
                        "pic_name": _clean(subtask.get("pic_name")),
                        "deadline": _parse_deadline(subtask.get("deadline")) or "",
                        "note": _clean(subtask.get("note")),
                    }
                )
            for blueprint in expand_task_blueprints(title, ai_description or ai_next_action, []):
                start_date = _parse_deadline(item.get("start_date")) or ""
                deadline = _parse_deadline(item.get("deadline")) or ""
                if not deadline:
                    deadline, inferred_anchor, inferred_reason = infer_task_timing(blueprint["title"], blueprint["description"], stage_name)
                else:
                    inferred_anchor = _clean(item.get("planning_anchor"))
                    inferred_reason = _clean(item.get("date_reason"))
                    if not inferred_anchor or not inferred_reason:
                        _, fallback_anchor, fallback_reason = infer_task_timing(blueprint["title"], blueprint["description"], stage_name)
                        inferred_anchor = inferred_anchor or fallback_anchor
                        inferred_reason = inferred_reason or fallback_reason
                tasks.append(
                    {
                        "title": blueprint["title"],
                        "stage_name": stage_name,
                        "stage_status": stage_status,
                        "owner_name": _clean(item.get("owner_name")),
                        "pic_name": _clean(item.get("pic_name")),
                        "manual_status": manual_status,
                        "priority": priority,
                        "start_date": start_date,
                        "deadline": deadline,
                        "date_reason": inferred_reason,
                        "planning_anchor": inferred_anchor,
                        "next_action": blueprint["next_action"] or ai_next_action,
                        "description": blueprint["description"] or ai_description,
                        "latest_update_summary": _clean(item.get("latest_update_summary")),
                        "subtasks": ai_subtasks,
                    }
                )
                if len(tasks) >= 8:
                    break
            if len(tasks) >= 8:
                break

        tasks = dedupe_task_drafts(tasks)

        if not tasks:
            return fallback_from_mindmap()

        return {
            "summary": _clean(payload.get("summary")) or "Đã chuyển mindmap thành danh sách công việc gợi ý.",
            "tasks": tasks,
            "stage_options": stage_options,
            "stats": {
                "task_count": len(tasks),
                "actionable_candidates": analysis_counts["actionable_candidates"],
                "context_only_nodes": analysis_counts["context_only_nodes"],
                "skipped_labels": analysis_counts["skipped_labels"],
            },
        }

    def create_node(self, entity_type: str, entity_id: int, *, label: str, node_type: str = "note", x: Any = 0, y: Any = 0, parent_id: int | None = None, sort_order: int | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        clean_label = _clean(label)
        clean_type = _clean(node_type) or "note"
        if clean_type not in MINDMAP_NODE_TYPES:
            raise ValidationError("Mindmap node type is invalid.")
        if not clean_label:
            raise ValidationError("Mindmap node label is required.")
        with self.db.connection() as conn:
            next_order = sort_order if sort_order is not None else conn.execute(
                "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM mindmap_nodes WHERE entity_type = ? AND entity_id = ?",
                (target, entity_id),
            ).fetchone()["next_order"]
            cur = conn.execute(
                """
                INSERT INTO mindmap_nodes (entity_type, entity_id, label, node_type, x, y, parent_id, sort_order, metadata_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """,
                (target, entity_id, clean_label, clean_type, float(x or 0), float(y or 0), parent_id, int(next_order), _json_dumps(metadata or {})),
            )
            node_id = int(cur.lastrowid)
            row = conn.execute("SELECT * FROM mindmap_nodes WHERE id = ?", (node_id,)).fetchone()
        return {**dict(row), "metadata": _json_loads(row["metadata_json"], {})}

    def update_node(self, node_id: int, *, label: str | None = None, node_type: str | None = None, x: Any | None = None, y: Any | None = None, parent_id: int | None = None, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        with self.db.connection() as conn:
            existing = conn.execute("SELECT * FROM mindmap_nodes WHERE id = ?", (node_id,)).fetchone()
            if not existing:
                raise ValidationError("Mindmap node not found.")
            clean_type = _clean(node_type) if node_type is not None else existing["node_type"]
            if clean_type not in MINDMAP_NODE_TYPES:
                raise ValidationError("Mindmap node type is invalid.")
            conn.execute(
                """
                UPDATE mindmap_nodes
                SET label = ?, node_type = ?, x = ?, y = ?, parent_id = ?, metadata_json = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (_clean(label) if label is not None else existing["label"], clean_type, float(existing["x"] if x is None else x), float(existing["y"] if y is None else y), existing["parent_id"] if parent_id is None else parent_id, _json_dumps(metadata if metadata is not None else _json_loads(existing["metadata_json"], {})), node_id),
            )
            row = conn.execute("SELECT * FROM mindmap_nodes WHERE id = ?", (node_id,)).fetchone()
        return {**dict(row), "metadata": _json_loads(row["metadata_json"], {})}

    def delete_node(self, node_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute("SELECT id FROM mindmap_nodes WHERE id = ?", (node_id,)).fetchone()
            if not existing:
                raise ValidationError("Mindmap node not found.")
            conn.execute("DELETE FROM mindmap_edges WHERE source_node_id = ? OR target_node_id = ?", (node_id, node_id))
            conn.execute("DELETE FROM mindmap_nodes WHERE id = ?", (node_id,))

    def create_edge(self, entity_type: str, entity_id: int, source_node_id: int, target_node_id: int, label: str = "") -> dict[str, Any]:
        target = self._validate_entity(entity_type)
        with self.db.connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO mindmap_edges (entity_type, entity_id, source_node_id, target_node_id, label) VALUES (?, ?, ?, ?, ?)",
                (target, entity_id, source_node_id, target_node_id, _clean(label) or None),
            )
            row = conn.execute(
                "SELECT id, entity_type, entity_id, source_node_id, target_node_id, label FROM mindmap_edges WHERE entity_type = ? AND entity_id = ? AND source_node_id = ? AND target_node_id = ?",
                (target, entity_id, source_node_id, target_node_id),
            ).fetchone()
        return dict(row) if row else {}

    def delete_edge(self, edge_id: int) -> None:
        with self.db.connection() as conn:
            existing = conn.execute("SELECT id FROM mindmap_edges WHERE id = ?", (edge_id,)).fetchone()
            if not existing:
                raise ValidationError("Mindmap edge not found.")
            conn.execute("DELETE FROM mindmap_edges WHERE id = ?", (edge_id,))
