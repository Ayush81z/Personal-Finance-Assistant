"""Stage 14 - Generative AI Financial Assistant tests.

Covers model discovery/filtering/fallback, Groq REST safety, approved tool
allowlist, grounding/source figures, user isolation, conversation persistence,
approval-gated actions, and provider error mapping. Uses in-memory SQLite shadow
models so tests run without PostgreSQL.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from app.core.config import Settings
from app.core.exceptions import AppException, InvalidRequestError, ResourceNotFoundError
from app.db.base import utc_now
from app.modules.genai import service as genai_service
from app.modules.genai import tools as genai_tools
from app.modules.genai.groq_client import (
    GroqAPIError,
    GroqClient,
    GroqConfigurationError,
    GroqRateLimitError,
    GroqTimeoutError,
)
from app.modules.genai.model_registry import (
    GroqModelRegistry,
    is_model_eligible,
    rank_available_models,
)
from app.modules.genai.schemas import ActionApprovalRequest, ChatMessageRequest
from app.modules.genai.service import GenAiService
from app.modules.genai.tools import (
    APPROVED_TOOL_NAMES,
    TOOL_DEFINITIONS,
    ApprovedFinancialToolService,
    DisallowedToolError,
    build_source_figures,
)
from app.modules.optimisation.schemas import ActionPlanCreate, ActionPlanResponse
from sqlalchemy import JSON, Column, DateTime, String, Text, Uuid, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# ---------------------------------------------------------------------------
# SQLite-compatible shadow ORM models for GenAI tables
# ---------------------------------------------------------------------------


class _GenAiBase(DeclarativeBase):
    pass


class _AiConversation(_GenAiBase):
    __tablename__ = "ai_conversations"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id = Column(Uuid(as_uuid=True), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


class _AiMessage(_GenAiBase):
    __tablename__ = "ai_messages"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id = Column(Uuid(as_uuid=True), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    context_references = Column(JSON, nullable=False, default=dict)
    model_identifier = Column(String(80), nullable=True)
    prompt_version = Column(String(32), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)


@pytest.fixture()
def db_session(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    _GenAiBase.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    monkeypatch.setattr(genai_service, "AiConversation", _AiConversation)
    monkeypatch.setattr(genai_service, "AiMessage", _AiMessage)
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
        "GROQ_MAX_TOOL_ROUNDS": 3,
    }
    values.update(overrides)
    return Settings(**values)


class FakeGroqClient:
    def __init__(self, models=None, chat_responses=None):
        self.models = models if models is not None else [
            {"id": "model-a", "active": True, "context_window": 8192},
            {"id": "model-b", "active": True, "context_window": 8192},
        ]
        self.chat_responses = list(chat_responses or [])
        self.list_models_calls = 0
        self.chat_calls = []

    def list_models(self):
        self.list_models_calls += 1
        if isinstance(self.models, Exception):
            raise self.models
        return list(self.models)

    def chat_completion(self, **kwargs):
        self.chat_calls.append(kwargs)
        if not self.chat_responses:
            return {"choices": [{"message": {"role": "assistant", "content": "Default reply"}}]}
        response = self.chat_responses.pop(0)
        if isinstance(response, Exception):
            raise response
        if callable(response):
            return response(kwargs)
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


def _tool_call_response(name: str, arguments: dict | str, call_id: str = "call_1") -> dict:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": arguments
                                if isinstance(arguments, str)
                                else json.dumps(arguments),
                            },
                        }
                    ],
                }
            }
        ]
    }


def _content_response(content: str | None = None, **extra) -> dict:
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": content,
                    **extra,
                }
            }
        ]
    }


# ---------------------------------------------------------------------------
# Model registry and selection
# ---------------------------------------------------------------------------


class TestModelRegistry:
    def test_filters_non_chat_and_preview_models(self):
        assert is_model_eligible({"id": "openai/gpt-oss-120b", "active": True})
        assert not is_model_eligible({"id": "whisper-large-v3", "active": True})
        assert not is_model_eligible({"id": "playai-tts", "active": True})
        assert not is_model_eligible({"id": "llama-guard-4-12b", "active": True})
        assert not is_model_eligible({"id": "nomic-embed-text", "active": True})
        assert not is_model_eligible({"id": "openai/gpt-oss-120b", "active": False})
        assert not is_model_eligible({"id": "some-model-preview", "active": True})
        assert is_model_eligible(
            {"id": "some-model-preview", "active": True}, allow_preview=True
        )
        assert not is_model_eligible({"id": "tiny", "active": True, "context_window": 512})
        assert not is_model_eligible({"id": "allam-2-7b", "active": True, "context_window": 4096})
        assert is_model_eligible({"id": "chat-model", "active": True, "context_window": 8192})
        # Audio/speech-only models exposed by Groq's /models must never be
        # selected as chat/report fallback candidates.
        assert not is_model_eligible(
            {
                "id": "canopylabs/orpheus-v1-english",
                "active": True,
                "input_modalities": ["text"],
                "output_modalities": ["speech"],
            }
        )
        assert not is_model_eligible(
            {"id": "vendor/voice-model", "active": True, "output_modalities": ["speech"]}
        )
        assert not is_model_eligible(
            {"id": "vendor/image-model", "active": True, "input_modalities": ["image"]}
        )
        assert is_model_eligible(
            {
                "id": "vendor/text-chat",
                "active": True,
                "input_modalities": ["text"],
                "output_modalities": ["text"],
            }
        )

    def test_preference_order_wins_then_fallback(self):
        available = [
            {"id": "other-z", "active": True},
            {"id": "whisper-1", "active": True},
            {"id": "model-b", "active": True},
            {"id": "model-a", "active": True},
            {"id": "other-a", "active": True},
        ]
        ranked = rank_available_models(available, ["model-a", "model-missing", "model-b"])
        assert ranked == ["model-a", "model-b", "other-z", "other-a"]

    def test_speech_models_never_enter_fallback_chain(self):
        available = [
            {"id": "openai/gpt-oss-120b", "active": True, "output_modalities": ["text"]},
            {
                "id": "canopylabs/orpheus-v1-english",
                "active": True,
                "input_modalities": ["text"],
                "output_modalities": ["speech"],
            },
            {
                "id": "canopylabs/orpheus-arabic-saudi",
                "active": True,
                "input_modalities": ["text"],
                "output_modalities": ["speech"],
            },
            {
                "id": "allam-2-7b",
                "active": True,
                "context_window": 4096,
                "output_modalities": ["text"],
            },
            {
                "id": "other-text-chat",
                "active": True,
                "context_window": 32768,
                "output_modalities": ["text"],
            },
        ]
        ranked = rank_available_models(available, ["openai/gpt-oss-120b"])
        assert ranked == ["openai/gpt-oss-120b", "other-text-chat"]
        assert "canopylabs/orpheus-v1-english" not in ranked
        assert "allam-2-7b" not in ranked

    def test_registry_caches_models(self):
        now = [100.0]
        client = FakeGroqClient()
        registry = GroqModelRegistry(
            client, ["model-b", "model-a"], cache_ttl_seconds=300, clock=lambda: now[0]
        )
        assert registry.get_ranked_models() == ["model-b", "model-a"]
        now[0] = 150.0
        assert registry.get_ranked_models() == ["model-b", "model-a"]
        assert client.list_models_calls == 1
        registry.get_ranked_models(force_refresh=True)
        assert client.list_models_calls == 2


# ---------------------------------------------------------------------------
# Groq REST client
# ---------------------------------------------------------------------------


class TestGroqClient:
    def test_missing_key_rejected(self):
        with pytest.raises(GroqConfigurationError):
            GroqClient(api_key="   ")

    def test_models_and_chat_requests_use_backend_auth_header(self):
        captured = []

        def handler(request: httpx.Request) -> httpx.Response:
            captured.append(request)
            if request.url.path.endswith("/models"):
                return httpx.Response(200, json={"data": [{"id": "model-a", "active": True}]})
            return httpx.Response(
                200,
                json={"choices": [{"message": {"role": "assistant", "content": "Hello"}}]},
            )

        client = GroqClient(
            api_key="secret-key-xyz",
            base_url="https://api.groq.com/openai/v1",
            transport=httpx.MockTransport(handler),
        )
        models = client.list_models()
        assert models == [{"id": "model-a", "active": True}]
        result = client.chat_completion(
            model="model-a",
            messages=[{"role": "user", "content": "Hi"}],
            tools=TOOL_DEFINITIONS[:1],
            max_tokens=256,
            temperature=0.1,
        )
        assert result["choices"][0]["message"]["content"] == "Hello"
        assert captured[0].headers["authorization"] == "Bearer secret-key-xyz"
        body = json.loads(captured[1].content)
        assert body["model"] == "model-a"
        assert body["tool_choice"] == "auto"
        assert body["tools"][0]["function"]["name"] == "get_financial_overview"

    def test_timeout_rate_limit_and_auth_errors_are_sanitised(self):
        def timeout_handler(request):
            raise httpx.ConnectTimeout("upstream timed out", request=request)

        client = GroqClient(
            api_key="secret-key-xyz", transport=httpx.MockTransport(timeout_handler)
        )
        with pytest.raises(GroqTimeoutError):
            client.list_models()

        rate_client = GroqClient(
            api_key="secret-key-xyz",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(429, json={"error": {"message": "slow down"}})
            ),
        )
        with pytest.raises(GroqRateLimitError):
            rate_client.chat_completion(model="model-a", messages=[])

        auth_client = GroqClient(
            api_key="secret-key-xyz",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(401, json={"error": {"message": "bad key"}})
            ),
        )
        with pytest.raises(GroqAPIError) as exc_info:
            auth_client.list_models()
        assert "secret-key-xyz" not in str(exc_info.value)

    def test_invalid_json_raises_safe_api_error(self):
        client = GroqClient(
            api_key="secret-key-xyz",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, text="not-json")),
        )
        with pytest.raises(GroqAPIError):
            client.list_models()


# ---------------------------------------------------------------------------
# Tools & grounding helpers
# ---------------------------------------------------------------------------


class TestApprovedTools:
    def test_only_read_and_proposal_tools_are_allowlisted(self):
        names = {d["function"]["name"] for d in TOOL_DEFINITIONS}
        assert names == APPROVED_TOOL_NAMES
        assert names == {
            "get_financial_overview",
            "get_cashflow_summary",
            "get_transaction_aggregates",
            "get_goals_progress",
            "get_forecast",
            "get_recommendations",
            "get_action_plans",
            "get_tax_estimate",
            "get_ml_risk_and_cluster",
            "propose_action_plan",
        }
        for definition in TOOL_DEFINITIONS:
            props = definition["function"]["parameters"].get("properties", {})
            assert "user_id" not in props
            assert "user_id" not in definition["function"]["parameters"]

    def test_disallowed_tool_name_raises(self):
        service = ApprovedFinancialToolService(object(), uuid4())
        with pytest.raises(DisallowedToolError):
            service.execute("transfer_money", {})
        with pytest.raises(DisallowedToolError):
            service.execute("delete_account", {})

    def test_forecast_tool_is_bound_to_authenticated_user(self, monkeypatch):
        captured = {}
        expected = SimpleNamespace(
            model_dump=lambda: {"horizon_months": captured["horizon"], "forecast_available": True}
        )

        class FakeForecastingService:
            def __init__(self, session):
                captured["session"] = session

            def get_full_forecast(self, user_id, *, horizon_months=3):
                captured["user_id"] = user_id
                captured["horizon"] = horizon_months
                return expected

        monkeypatch.setattr(genai_tools, "ForecastingService", FakeForecastingService)
        session = object()
        user_id = uuid4()
        service = ApprovedFinancialToolService(session, user_id)
        result = service.execute("get_forecast", {"horizon_months": 6})
        assert captured["user_id"] == user_id
        assert captured["session"] is session
        assert captured["horizon"] == 6
        assert result["forecast_available"] is True

    def test_overview_tool_returns_only_scoped_financial_state(self, monkeypatch):
        captured = {}

        class FakeIntelligenceService:
            def __init__(self, session):
                captured["session"] = session

            def get_financial_twin_state(self, user_id):
                captured["twin_user_id"] = user_id
                return SimpleNamespace(
                    as_of=date(2026, 12, 28),
                    recorded_net_worth=Decimal("125000.50"),
                    recorded_total_assets=Decimal("200000"),
                    recorded_total_liabilities=Decimal("74999.50"),
                    available_cash=Decimal("15000"),
                    reserved_cash=Decimal("5000"),
                    liquid_assets=Decimal("15000"),
                    illiquid_assets=Decimal("185000"),
                    accounts=[],
                    income_sources=[],
                    assets=[],
                    liabilities=[],
                    goals=[],
                    monthly_cashflow={"actual_income": Decimal("90000")},
                    recurring_commitments=[],
                    asset_allocation=[],
                    health_indicators=[],
                    data_coverage_notes=["Only recorded accounts"],
                    missing_or_stale_info=[],
                )

            def get_overview_summary(self, user_id):
                captured["overview_user_id"] = user_id
                return SimpleNamespace(
                    period_start=date(2026, 12, 1),
                    period_end=date(2026, 12, 28),
                    period_received_income=Decimal("90000"),
                    period_consumption_expenditure=Decimal("40000"),
                    period_savings=Decimal("50000"),
                    upcoming_commitments_count=1,
                    upcoming_commitments_total=Decimal("10000"),
                    active_goals_count=0,
                    average_goal_completion_percentage=Decimal("0"),
                )

        monkeypatch.setattr(genai_tools, "IntelligenceService", FakeIntelligenceService)
        user_id = uuid4()
        service = ApprovedFinancialToolService(object(), user_id)
        result = service.execute("get_financial_overview", {})
        assert captured["twin_user_id"] == user_id
        assert captured["overview_user_id"] == user_id
        assert result["net_worth"] == 125000.5
        assert result["available_cash"] == 15000.0
        assert result["data_coverage_notes"] == ["Only recorded accounts"]

    def test_goals_tool_computes_monthly_requirement_deterministically(self, monkeypatch):
        maybe_goal = SimpleNamespace(
            goal_name="Emergency fund",
            target_amount=Decimal("120000"),
            funded_amount=Decimal("30000"),
            remaining_amount=Decimal("90000"),
            completion_percentage=Decimal("25"),
            target_date=date(2027, 3, 28),
            priority="high",
            status="active",
        )

        class FakeIntelligenceService:
            def __init__(self, session):
                pass

            def get_financial_twin_state(self, user_id):
                return SimpleNamespace(goals=[maybe_goal])

        monkeypatch.setattr(genai_tools, "IntelligenceService", FakeIntelligenceService)
        service = ApprovedFinancialToolService(
            object(), uuid4(), today=date(2026, 12, 28)
        )
        result = service.execute("get_goals_progress", {})
        assert result["active_goal_count"] == 1
        goal = result["goals"][0]
        assert goal["days_remaining"] == 90
        assert goal["months_remaining"] == 3
        assert goal["monthly_required_to_hit_target"] == 30000.0

    def test_cashflow_tool_validates_date_range(self):
        service = ApprovedFinancialToolService(object(), uuid4(), today=date(2026, 12, 28))
        result = service.execute(
            "get_cashflow_summary",
            {"start_date": "2026-12-31", "end_date": "2026-12-01"},
        )
        assert result["available"] is False
        assert "start_date" in result["error"]
        result = service.execute(
            "get_cashflow_summary",
            {"start_date": "not-a-date", "end_date": "2026-12-01"},
        )
        assert result["available"] is False

    def test_propose_action_plan_is_non_mutating_and_validated(self):
        service = ApprovedFinancialToolService(
            object(), uuid4(), today=date(2026, 12, 28)
        )
        result = service.execute(
            "propose_action_plan",
            {
                "title": "Build emergency fund",
                "objective": "Save six months of expenses",
                "target_amount": 300000,
                "monthly_contribution": 15000,
                "duration_months": 20,
                "target_date": "2028-09-01",
            },
        )
        assert result["status"] == "pending_user_approval"
        assert result["requires_user_approval"] is True
        assert result["action"] == "create_action_plan"
        assert result["proposal_id"]
        assert result["proposal"]["target_amount"] == 300000.0

        past = service.execute(
            "propose_action_plan",
            {"title": "Bad date", "target_date": "2020-01-01"},
        )
        assert past["available"] is False

    def test_build_source_figures_extracts_grounded_numbers(self):
        figures = build_source_figures(
            [
                {
                    "tool": "get_financial_overview",
                    "arguments": {},
                    "result": {
                        "net_worth": 125000.5,
                        "total_assets": 200000,
                        "total_liabilities": 74999.5,
                        "available_cash": 15000,
                        "monthly_cashflow": {"actual_income": 90000},
                    },
                },
                {
                    "tool": "get_forecast",
                    "arguments": {"horizon_months": 3},
                    "result": {
                        "expenses": {
                            "points": [
                                {
                                    "month_key": "2027-01",
                                    "predicted": 42000,
                                    "lower_bound": 38000,
                                    "upper_bound": 46000,
                                }
                            ]
                        }
                    },
                },
            ]
        )
        assert figures[0]["tool"] == "get_financial_overview"
        labels = {item["label"]: item["value"] for item in figures[0]["figures"]}
        assert labels["Net worth"] == 125000.5
        assert labels["Recorded monthly income"] == 90000
        forecast_labels = {item["label"]: item["value"] for item in figures[1]["figures"]}
        assert forecast_labels["Forecast expenses (2027-01)"] == 42000


# ---------------------------------------------------------------------------
# Service: status, conversations, chat, approval, errors
# ---------------------------------------------------------------------------


class TestGenAiServiceConversationsAndChat:
    def test_status_without_key_is_disabled_and_chat_unavailable(self, db_session):
        service = GenAiService(db_session, _settings(GROQ_API_KEY=""))
        status = service.get_status()
        assert status.configured is False
        assert status.selected_model is None
        assert "GROQ_API_KEY" in (status.detail or "")
        # Conversation history can still be managed while the provider is off,
        # but sending a message requires backend configuration.
        user_id = uuid4()
        conversation = service.create_conversation(user_id)
        with pytest.raises(AppException) as exc_info:
            service.send_message(user_id, conversation.id, "Hello")
        assert exc_info.value.code == "ai_unavailable"
        assert exc_info.value.status_code == 503

    def test_status_selects_preferred_available_model(self, db_session):
        client = FakeGroqClient(
            models=[
                {"id": "whisper-1", "active": True},
                {"id": "model-b", "active": True},
                {"id": "model-c", "active": True},
            ]
        )
        service = GenAiService(db_session, _settings(), groq_client=client)
        status = service.get_status()
        assert status.configured is True
        assert status.selected_model == "model-b"
        assert status.available_models == ["model-b", "model-c"]
        assert status.fallback_models == ["model-c"]

    def test_conversation_crud_and_user_isolation(self, db_session):
        service = GenAiService(db_session, _settings(), groq_client=FakeGroqClient())
        user_a = uuid4()
        user_b = uuid4()

        created = service.create_conversation(user_a)
        assert created.title == "New conversation"
        renamed = service.rename_conversation(user_a, created.id, "My finances")
        assert renamed.title == "My finances"
        listed = service.list_conversations(user_a)
        assert [c.id for c in listed] == [created.id]

        # Another user can neither read, rename, nor delete this conversation.
        with pytest.raises(ResourceNotFoundError):
            service.get_conversation(user_b, created.id)
        with pytest.raises(ResourceNotFoundError):
            service.rename_conversation(user_b, created.id, "Hijack")
        with pytest.raises(ResourceNotFoundError):
            service.delete_conversation(user_b, created.id)
        assert service.get_conversation(user_a, created.id).title == "My finances"
        assert service.list_conversations(user_b) == []

        service.delete_conversation(user_a, created.id)
        assert service.list_conversations(user_a) == []

    def test_grounded_chat_executes_tool_persists_sources_and_followup_history(
        self, db_session
    ):
        user_id = uuid4()
        client = FakeGroqClient(
            chat_responses=[
                _tool_call_response("get_financial_overview", {}, "call_overview"),
                _content_response(
                    "Your net worth is INR 125,000.50 as of 2026-12-28."
                ),
                _content_response(
                    "Your gross income source is salary, from the same recorded data."
                ),
            ]
        )
        tool_service = FakeToolService(
            {
                "get_financial_overview": {
                    "as_of": "2026-12-28",
                    "net_worth": 125000.5,
                    "total_assets": 200000,
                    "total_liabilities": 74999.5,
                    "available_cash": 15000,
                    "monthly_cashflow": {"actual_income": 90000},
                }
            }
        )
        factory_users = []
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: (factory_users.append(uid), tool_service)[1],
        )
        conversation = service.create_conversation(user_id)

        response = service.send_message(
            user_id, conversation.id, "What is my net worth?"
        )
        assert factory_users == [user_id]
        assert response.model_identifier == "model-a"
        assert response.assistant_message.role == "assistant"
        assert response.assistant_message.content.startswith("Your net worth")
        assert response.assistant_message.context_references["tools_used"] == [
            "get_financial_overview"
        ]
        assert response.source_figures[0].tool == "get_financial_overview"
        labels = {f.label: f.value for f in response.source_figures[0].figures}
        assert labels["Net worth"] == 125000.5

        # Tool result is passed back to the model under the matching call id.
        second_call_messages = client.chat_calls[1]["messages"]
        tool_message = next(m for m in second_call_messages if m["role"] == "tool")
        assert tool_message["tool_call_id"] == "call_overview"
        assert tool_message["name"] == "get_financial_overview"
        assert json.loads(tool_message["content"])["net_worth"] == 125000.5
        assert client.chat_calls[0]["tools"] == TOOL_DEFINITIONS

        # Persisted history is reloaded for follow-ups and title is derived.
        stored = service.get_conversation(user_id, conversation.id)
        assert stored.title == "What is my net worth?"
        assert [m.role for m in stored.messages] == ["user", "assistant"]
        assert stored.messages[1].context_references["source_figures"][0]["tool"] == (
            "get_financial_overview"
        )

        followup = service.send_message(
            user_id, conversation.id, "What is my main income source?"
        )
        third_call_messages = client.chat_calls[2]["messages"]
        assert third_call_messages[0]["role"] == "system"
        history_roles = [m["role"] for m in third_call_messages[1:-1]]
        assert history_roles == ["user", "assistant"]
        assert third_call_messages[-1] == {
            "role": "user",
            "content": "What is my main income source?",
        }
        assert followup.assistant_message.content.startswith("Your gross income")
        listed = service.list_conversations(user_id)
        assert listed[0].message_count == 4

    def test_unapproved_tool_request_is_rejected_and_not_executed(self, db_session):
        user_id = uuid4()
        client = FakeGroqClient(
            chat_responses=[
                _tool_call_response("delete_all_transactions", {}, "call_bad"),
                _content_response("I cannot perform that action."),
            ]
        )
        tool_service = FakeToolService()
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: tool_service,
        )
        conversation = service.create_conversation(user_id)
        response = service.send_message(user_id, conversation.id, "Delete my records")
        assert response.assistant_message.content == "I cannot perform that action."
        assert tool_service.calls == []
        tool_message = next(
            m for m in client.chat_calls[1]["messages"] if m["role"] == "tool"
        )
        payload = json.loads(tool_message["content"])
        assert payload["available"] is False
        assert "not approved" in payload["error"]

    def test_malformed_tool_arguments_are_reported_to_model(self, db_session):
        user_id = uuid4()
        client = FakeGroqClient(
            chat_responses=[
                _tool_call_response("get_forecast", "{not json", "call_bad_args"),
                _content_response("I need valid dates to answer."),
            ]
        )
        tool_service = FakeToolService()
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: tool_service,
        )
        conversation = service.create_conversation(user_id)
        response = service.send_message(user_id, conversation.id, "Forecast?")
        assert response.assistant_message.content == "I need valid dates to answer."
        assert tool_service.calls == []
        tool_message = next(
            m for m in client.chat_calls[1]["messages"] if m["role"] == "tool"
        )
        assert "not valid JSON" in json.loads(tool_message["content"])["error"]

    def test_model_fallback_when_preferred_model_fails(self, db_session):
        user_id = uuid4()
        client = FakeGroqClient(
            chat_responses=[
                GroqAPIError("model-a overloaded", status_code=500),
                _content_response("Answer from fallback model."),
            ]
        )
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: FakeToolService(),
        )
        conversation = service.create_conversation(user_id)
        response = service.send_message(user_id, conversation.id, "Hello")
        assert response.model_identifier == "model-b"
        assert [c["model"] for c in client.chat_calls] == ["model-a", "model-b"]
        assert response.assistant_message.content == "Answer from fallback model."

    def test_timeout_rate_limit_and_auth_errors_map_to_safe_app_errors(self, db_session):
        user_id = uuid4()
        conversation_service = GenAiService(db_session, _settings(), groq_client=FakeGroqClient())
        conversation = conversation_service.create_conversation(user_id)

        timeout_client = FakeGroqClient(
            chat_responses=[GroqTimeoutError("timeout")] * 20
        )
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=timeout_client,
            tool_service_factory=lambda uid: FakeToolService(),
        )
        with pytest.raises(AppException) as exc_info:
            service.send_message(user_id, conversation.id, "Hello")
        assert exc_info.value.code == "ai_timeout"
        assert exc_info.value.status_code == 504
        # No partial exchange is persisted on provider failure.
        assert conversation_service.get_conversation(user_id, conversation.id).messages == []

        rate_client = FakeGroqClient(
            chat_responses=[GroqRateLimitError("rate limited")] * 20
        )
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=rate_client,
            tool_service_factory=lambda uid: FakeToolService(),
        )
        with pytest.raises(AppException) as exc_info:
            service.send_message(user_id, conversation.id, "Hello")
        assert exc_info.value.code == "ai_rate_limited"
        assert exc_info.value.status_code == 429

        auth_client = FakeGroqClient(
            chat_responses=[GroqAPIError("bad credentials", status_code=401)]
        )
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=auth_client,
            tool_service_factory=lambda uid: FakeToolService(),
        )
        with pytest.raises(AppException) as exc_info:
            service.send_message(user_id, conversation.id, "Hello")
        assert exc_info.value.code == "ai_provider_error"
        assert exc_info.value.status_code == 503
        assert len(auth_client.chat_calls) == 1

    def test_no_eligible_model_returns_clear_error(self, db_session):
        user_id = uuid4()
        client = FakeGroqClient(models=[{"id": "whisper-1", "active": True}])
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: FakeToolService(),
        )
        conversation = service.create_conversation(user_id)
        with pytest.raises(AppException) as exc_info:
            service.send_message(user_id, conversation.id, "Hello")
        assert exc_info.value.code == "ai_model_unavailable"
        assert exc_info.value.status_code == 503

    def test_empty_message_rejected(self, db_session):
        user_id = uuid4()
        service = GenAiService(db_session, _settings(), groq_client=FakeGroqClient())
        conversation = service.create_conversation(user_id)
        with pytest.raises(InvalidRequestError):
            service.send_message(user_id, conversation.id, "   ")

    def test_chat_request_schema_bounds_content(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            ChatMessageRequest(content="")
        with pytest.raises(ValidationError):
            ChatMessageRequest(content="x" * 4001)
        assert ChatMessageRequest(content="Hi").content == "Hi"
        assert ActionApprovalRequest(proposal_id="p1", approved=True).approved is True


class TestApprovalGatedActions:
    def _setup_pending(self, db_session, monkeypatch):
        user_id = uuid4()
        proposal_result = {
            "status": "pending_user_approval",
            "requires_user_approval": True,
            "proposal_id": "proposal-123",
            "action": "create_action_plan",
            "proposal": {
                "title": "Build emergency fund",
                "objective": "Save six months of expenses",
                "target_amount": 300000.0,
                "monthly_contribution": 15000.0,
                "duration_months": 20,
                "target_date": (date.today() + timedelta(days=90)).isoformat(),
            },
            "message": "Proposal prepared.",
        }
        client = FakeGroqClient(
            chat_responses=[
                _tool_call_response(
                    "propose_action_plan",
                    {
                        "title": "Build emergency fund",
                        "objective": "Save six months of expenses",
                        "target_amount": 300000,
                        "monthly_contribution": 15000,
                        "duration_months": 20,
                    },
                    "call_proposal",
                ),
                _content_response("Here is the proposal."),
            ]
        )
        tool_service = FakeToolService({"propose_action_plan": proposal_result})
        service = GenAiService(
            db_session,
            _settings(),
            groq_client=client,
            tool_service_factory=lambda uid: tool_service,
        )
        conversation = service.create_conversation(user_id)
        chat = service.send_message(user_id, conversation.id, "Create an emergency fund plan")
        return service, user_id, conversation.id, chat, tool_service

    def test_proposal_requires_explicit_approval_and_reject_changes_nothing(
        self, db_session, monkeypatch
    ):
        service, user_id, conversation_id, chat, tool_service = self._setup_pending(
            db_session, monkeypatch
        )
        assert chat.pending_action is not None
        assert chat.pending_action.status == "pending_approval"
        assert chat.pending_action.requires_user_approval is True
        assert chat.pending_action.proposal_id == "proposal-123"
        # Tool only proposed; nothing else was invoked.
        assert [c[0] for c in tool_service.calls] == ["propose_action_plan"]

        # Another user cannot resolve this proposal.
        with pytest.raises(ResourceNotFoundError):
            service.resolve_pending_action(
                uuid4(), conversation_id, proposal_id="proposal-123", approved=True
            )

        rejected = service.resolve_pending_action(
            user_id,
            conversation_id,
            proposal_id="proposal-123",
            approved=False,
            decision_notes="Not now",
        )
        assert rejected.status == "rejected"
        assert rejected.action_plan is None
        assert "No action plan" in rejected.message
        stored = service.get_conversation(user_id, conversation_id)
        pending = stored.messages[1].context_references["pending_action"]
        assert pending["status"] == "rejected"

        # Cannot resolve the same proposal twice.
        with pytest.raises(InvalidRequestError):
            service.resolve_pending_action(
                user_id, conversation_id, proposal_id="proposal-123", approved=True
            )

    def test_unknown_proposal_rejected(self, db_session):
        service = GenAiService(db_session, _settings(), groq_client=FakeGroqClient())
        user_id = uuid4()
        conversation = service.create_conversation(user_id)
        with pytest.raises(ResourceNotFoundError):
            service.resolve_pending_action(
                user_id, conversation.id, proposal_id="missing", approved=True
            )

    def test_approval_creates_action_plan_only_after_consent(self, db_session, monkeypatch):
        service, user_id, conversation_id, chat, _ = self._setup_pending(
            db_session, monkeypatch
        )
        created_payloads = []

        class FakeActionPlanService:
            def __init__(self, session):
                assert session is db_session

            def create_plan(self, uid, payload: ActionPlanCreate):
                created_payloads.append((uid, payload))
                return ActionPlanResponse(
                    id=uuid4(),
                    user_id=uid,
                    objective=payload.objective or "Financial action plan",
                    expected_outcome={},
                    approval_status="pending_approval",
                    execution_status="proposed",
                    created_at=utc_now(),
                    task_total=1,
                )

        monkeypatch.setattr(genai_service, "ActionPlanService", FakeActionPlanService)
        result = service.resolve_pending_action(
            user_id,
            conversation_id,
            proposal_id="proposal-123",
            approved=True,
            decision_notes="Approved after review",
        )
        assert result.status == "approved"
        assert result.action_plan is not None
        assert len(created_payloads) == 1
        uid, payload = created_payloads[0]
        assert uid == user_id
        assert payload.title == "Build emergency fund"
        assert payload.target_amount == Decimal("300000.0")
        assert "Approved after review" in (payload.decision_notes or "")
        stored = service.get_conversation(user_id, conversation_id)
        pending = stored.messages[1].context_references["pending_action"]
        assert pending["status"] == "approved"
        assert pending["plan_id"] == str(result.action_plan.id)

    def test_approval_without_recommendation_adds_task(self, db_session, monkeypatch):
        service, user_id, conversation_id, _, _ = self._setup_pending(db_session, monkeypatch)
        captured = {}

        class FakeActionPlanService:
            def __init__(self, session):
                pass

            def create_plan(self, uid, payload: ActionPlanCreate):
                captured["payload"] = payload
                return ActionPlanResponse(
                    id=uuid4(),
                    user_id=uid,
                    objective=payload.objective or "Financial action plan",
                    expected_outcome={},
                    approval_status="pending_approval",
                    execution_status="proposed",
                    created_at=utc_now(),
                    task_total=len(payload.tasks),
                )

        monkeypatch.setattr(genai_service, "ActionPlanService", FakeActionPlanService)
        result = service.resolve_pending_action(
            user_id, conversation_id, proposal_id="proposal-123", approved=True
        )
        assert result.status == "approved"
        payload = captured["payload"]
        assert len(payload.tasks) == 1
        assert payload.tasks[0].task_description == "Save six months of expenses"
