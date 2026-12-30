"""AI financial report generator tests.

Exercises grounded report generation, selected-section tool scoping, persistence,
model fallback, configuration failures, and output normalisation without a live
PostgreSQL/Groq connection.
"""
from __future__ import annotations

import json
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.exceptions import AppException, InvalidRequestError
from app.modules.genai import service as genai_service
from app.modules.genai.groq_client import GroqAPIError, GroqTimeoutError
from app.modules.genai.schemas import ReportGenerateRequest
from app.modules.genai.service import GenAiService
from pydantic import ValidationError
from sqlalchemy import JSON, Column, Date, DateTime, String, Uuid, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class _ReportBase(DeclarativeBase):
    pass


class _FinancialReport(_ReportBase):
    __tablename__ = "financial_reports"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(Uuid(as_uuid=True), nullable=False, index=True)
    report_name = Column(String(200), nullable=False)
    report_type = Column(String(48), nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    selected_sections = Column(JSON, nullable=False, default=list)
    financial_snapshot_id = Column(Uuid(as_uuid=True), nullable=True)
    generated_content = Column(JSON, nullable=False, default=dict)
    generation_status = Column(String(24), nullable=False, default="simulated")
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC))


@pytest.fixture()
def db_session(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    _ReportBase.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(genai_service, "FinancialReport", _FinancialReport)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _settings(**overrides) -> Settings:
    values = {
        "DATABASE_URL": "",
        "GROQ_API_KEY": "test-groq-key",
        "GROQ_MODEL_PREFERENCES": ["model-a", "model-b", "model-c"],
        "GROQ_MODEL_CACHE_TTL_SECONDS": 0,
        "GROQ_MAX_TOKENS": 1024,
    }
    values.update(overrides)
    return Settings(**values)


class FakeGroqClient:
    def __init__(self, chat_responses=None):
        self.models = [
            {"id": "model-a", "active": True, "context_window": 8192},
            {"id": "model-b", "active": True, "context_window": 8192},
        ]
        self.chat_responses = list(chat_responses or [])
        self.chat_calls = []

    def list_models(self):
        return list(self.models)

    def chat_completion(self, **kwargs):
        self.chat_calls.append(kwargs)
        if not self.chat_responses:
            return {"choices": [{"message": {"role": "assistant", "content": "{}"}}]}
        response = self.chat_responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeToolService:
    def __init__(self, results=None):
        self.results = results or {}
        self.calls = []

    def execute(self, name, arguments=None):
        self.calls.append((name, arguments))
        result = self.results.get(name, {"available": False, "error": "No test data"})
        if callable(result):
            return result(name, arguments)
        return result


def _content_response(content: str) -> dict:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def _report_json(keys: list[str]) -> str:
    return json.dumps(
        {
            "executive_summary": "Net worth is INR 250,000.00 for the selected period.",
            "sections": [
                {
                    "key": key,
                    "title": key.replace("_", " ").title(),
                    "content": f"Grounded narrative for {key}.",
                    "highlights": [f"Highlight for {key}"],
                }
                for key in keys
            ],
            "recommended_focus": ["Review the emergency fund target."],
        }
    )


def _tool_results() -> dict:
    return {
        "get_financial_overview": {
            "net_worth": 250000.0,
            "total_assets": 300000.0,
            "total_liabilities": 50000.0,
            "monthly_cashflow": {"actual_income": 90000.0, "actual_expenditure": 60000.0},
        },
        "get_cashflow_summary": {
            "start_date": "2026-04-01",
            "end_date": "2026-06-30",
            "received_income": 270000.0,
            "consumption_expenditure": 180000.0,
            "savings_amount": 90000.0,
            "savings_rate": 33.33,
        },
        "get_goals_progress": {
            "active_goal_count": 1,
            "goals": [
                {
                    "goal_name": "Emergency Fund",
                    "completion_percentage": 40.0,
                    "remaining_amount": 180000.0,
                }
            ],
        },
    }


def test_generate_report_uses_selected_tools_and_persists_grounded_content(db_session):
    user_id = uuid4()
    tools = FakeToolService(_tool_results())
    client = FakeGroqClient(
        [
            _content_response(
                "```json\n" + _report_json(["overview", "cashflow", "goals"]) + "\n```"
            )
        ]
    )
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=client,
        tool_service_factory=lambda uid: tools,
        today=date(2026, 7, 1),
    )
    payload = ReportGenerateRequest(
        report_name="Q1 Review",
        report_type="custom",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview", "cashflow", "goals", "overview"],
        user_instructions="Focus on savings progress.",
    )

    result = service.generate_report(user_id, payload)

    assert result.user_id == user_id
    assert result.report_name == "Q1 Review"
    assert result.report_type == "custom"
    assert result.period_start == date(2026, 4, 1)
    assert result.period_end == date(2026, 6, 30)
    assert result.selected_sections == ["overview", "cashflow", "goals"]
    assert result.generation_status == "generated"

    content = result.generated_content
    assert content["executive_summary"].startswith("Net worth is INR 250,000.00")
    assert [section["key"] for section in content["sections"]] == [
        "overview",
        "cashflow",
        "goals",
    ]
    assert content["sections"][0]["highlights"] == ["Highlight for overview"]
    assert content["recommended_focus"] == ["Review the emergency fund target."]
    assert content["tools_used"] == [
        "get_financial_overview",
        "get_cashflow_summary",
        "get_goals_progress",
    ]
    assert content["ai_model"] == "model-a"
    assert content["provider"] == "groq"
    assert content["prompt_version"] == "stage14-report-v2"
    assert content["user_instructions"] == "Focus on savings progress."
    assert [fig["tool"] for fig in content["source_figures"]] == [
        "get_financial_overview",
        "get_cashflow_summary",
        "get_goals_progress",
    ]

    assert tools.calls == [
        ("get_financial_overview", {}),
        (
            "get_cashflow_summary",
            {"start_date": "2026-04-01", "end_date": "2026-06-30"},
        ),
        ("get_goals_progress", {}),
    ]
    assert "propose_action_plan" not in [name for name, _ in tools.calls]

    call = client.chat_calls[0]
    assert call["model"] == "model-a"
    assert "tools" not in call
    assert call["messages"][0]["role"] == "system"
    assert "Every financial number you mention must appear" in call["messages"][0]["content"]
    user_prompt = call["messages"][1]["content"]
    assert "AUTHORITATIVE_TOOL_RESULTS_JSON" in user_prompt
    assert "250000.0" in user_prompt

    persisted = db_session.query(_FinancialReport).all()
    assert len(persisted) == 1
    assert persisted[0].id == result.id
    assert persisted[0].generation_status == "generated"


def test_generate_report_falls_back_to_next_model(db_session):
    client = FakeGroqClient(
        [
            GroqTimeoutError("The AI provider timed out."),
            _content_response(_report_json(["overview"])),
        ]
    )
    tools = FakeToolService(_tool_results())
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=client,
        tool_service_factory=lambda uid: tools,
        today=date(2026, 7, 1),
    )
    payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview"],
    )

    result = service.generate_report(uuid4(), payload)

    assert result.generated_content["ai_model"] == "model-b"
    assert [call["model"] for call in client.chat_calls] == ["model-a", "model-b"]
    assert result.report_name.startswith("Comprehensive Financial Report")


def test_generate_report_maps_provider_auth_error_without_trying_fallbacks(db_session):
    client = FakeGroqClient([GroqAPIError("Invalid API key.", status_code=401)])
    tools = FakeToolService(_tool_results())
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=client,
        tool_service_factory=lambda uid: tools,
    )
    payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview"],
    )

    with pytest.raises(AppException) as exc_info:
        service.generate_report(uuid4(), payload)

    assert exc_info.value.code == "ai_provider_error"
    assert exc_info.value.status_code == 503
    assert len(client.chat_calls) == 1
    assert db_session.query(_FinancialReport).count() == 0


def test_generate_report_normalises_missing_sections_and_plain_text(db_session):
    tools = FakeToolService(_tool_results())
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=FakeGroqClient([_content_response(_report_json(["overview"]))]),
        tool_service_factory=lambda uid: tools,
    )
    payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview", "cashflow"],
    )

    result = service.generate_report(uuid4(), payload)
    sections = result.generated_content["sections"]
    assert [section["key"] for section in sections] == ["overview", "cashflow"]
    assert sections[1]["content"].startswith("The AI response for this section")

    plain_service = GenAiService(
        db_session,
        _settings(),
        groq_client=FakeGroqClient([_content_response("Plain narrative without JSON.")]),
        tool_service_factory=lambda uid: tools,
    )
    plain_result = plain_service.generate_report(uuid4(), payload)
    assert plain_result.generated_content["executive_summary"] == "Plain narrative without JSON."


def test_generate_report_validates_period_and_requires_configuration(db_session):
    payload = ReportGenerateRequest(
        period_start=date(2026, 6, 30),
        period_end=date(2026, 4, 1),
        selected_sections=["overview"],
    )
    tools = FakeToolService(_tool_results())
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=FakeGroqClient(),
        tool_service_factory=lambda uid: tools,
    )
    with pytest.raises(InvalidRequestError, match="period_end"):
        service.generate_report(uuid4(), payload)
    assert tools.calls == []

    unconfigured = GenAiService(
        db_session,
        _settings(GROQ_API_KEY=""),
        tool_service_factory=lambda uid: tools,
    )
    valid_payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview"],
    )
    with pytest.raises(AppException) as exc_info:
        unconfigured.generate_report(uuid4(), valid_payload)
    assert exc_info.value.code == "ai_unavailable"
    assert exc_info.value.status_code == 503
    assert tools.calls == []


def test_report_prompt_compacts_large_tool_results_within_token_budget(db_session):
    huge_recs = [
        {
            "id": str(uuid4()),
            "title": f"Recommendation {index}",
            "category": "debt",
            "reason": "Reason " + ("x" * 900),
            "expected_impact": 1234.5,
            "priority": "high",
            "supporting_figures": {"blob": "y" * 5000},
            "calculation_trace": "trace " + ("z" * 5000),
            "suggested_action": "Take action " + ("a" * 600),
        }
        for index in range(40)
    ]
    tools = FakeToolService(
        {
            "get_recommendations": {
                "recommendations": huge_recs,
                "snapshot_note": "Grounded snapshot.",
            },
            "get_tax_estimate": {
                "financial_year": "FY2026-27",
                "old_regime_tax": 100000.0,
                "new_regime_tax": 90000.0,
                "huge_note": "n" * 20000,
            },
        }
    )
    client = FakeGroqClient(
        [_content_response(_report_json(["recommendations", "tax"]))]
    )
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=client,
        tool_service_factory=lambda uid: tools,
    )
    payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["recommendations", "tax"],
    )

    result = service.generate_report(uuid4(), payload)

    prompt = client.chat_calls[0]["messages"][1]["content"]
    assert len(prompt) <= 15000
    assert "calculation_trace" not in prompt
    assert "x" * 400 not in prompt
    assert "n" * 400 not in prompt
    assert "1234.5" in prompt
    assert "90000.0" in prompt
    assert client.chat_calls[0]["max_tokens"] == 2048
    assert result.generated_content["source_figures"][0]["data"] == {}


def test_generate_report_maps_token_limit_error_to_friendly_message(db_session):
    client = FakeGroqClient(
        [
            GroqAPIError("Request too large for model on tokens per minute.", status_code=413),
            GroqAPIError("Request too large for model on tokens per minute.", status_code=413),
            GroqAPIError("Request too large for model on tokens per minute.", status_code=413),
            GroqAPIError("Request too large for model on tokens per minute.", status_code=413),
        ]
    )
    tools = FakeToolService(_tool_results())
    service = GenAiService(
        db_session,
        _settings(),
        groq_client=client,
        tool_service_factory=lambda uid: tools,
    )
    payload = ReportGenerateRequest(
        period_start=date(2026, 4, 1),
        period_end=date(2026, 6, 30),
        selected_sections=["overview"],
    )

    with pytest.raises(AppException) as exc_info:
        service.generate_report(uuid4(), payload)

    assert exc_info.value.code == "ai_request_too_large"
    assert exc_info.value.status_code == 413
    assert "too large" in exc_info.value.message.lower()
    assert db_session.query(_FinancialReport).count() == 0


def test_report_request_schema_rejects_empty_sections():
    with pytest.raises(ValidationError):
        ReportGenerateRequest(
            period_start=date(2026, 4, 1),
            period_end=date(2026, 6, 30),
            selected_sections=[],
        )


def test_reports_generate_route_is_exposed_in_openapi():
    from app.main import create_app

    paths = create_app().openapi()["paths"]
    assert "/api/v1/reports/generate" in paths
    assert "post" in paths["/api/v1/reports/generate"]
