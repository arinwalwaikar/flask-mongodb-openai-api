import asyncio
import time
from types import SimpleNamespace

import mongomock
import pytest
from pymongo.errors import PyMongoError

import db
import services.openai_service as openai_service
from app import create_app
from config import Config


@pytest.fixture
def mock_db(monkeypatch):
    mongo_client = mongomock.MongoClient()
    database = mongo_client["test_prompt_service"]
    monkeypatch.setattr(db, "get_db", lambda: database)
    db.seed_default_prompt()
    return database


@pytest.fixture
def client(mock_db):
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _make_completion(text):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
    )


def test_seed_default_prompt_is_idempotent(mock_db):
    doc = mock_db["prompts"].find_one({"_id": "Education_Prompt"})
    assert doc is not None
    assert "{{userInput}}" in doc["template"]

    mock_db["prompts"].update_one(
        {"_id": "Education_Prompt"},
        {"$set": {"template": "Custom template: {{userInput}}"}},
    )
    db.seed_default_prompt()

    updated_doc = mock_db["prompts"].find_one({"_id": "Education_Prompt"})
    assert updated_doc["template"] == "Custom template: {{userInput}}"


def test_ask_success_and_history_saved(client, mock_db, monkeypatch):
    captured_prompts = []

    def fake_get_ai_response(prompt):
        captured_prompts.append(prompt)
        return "You need at least 40% in each subject and 50% aggregate."

    monkeypatch.setattr("routes.get_ai_response", fake_get_ai_response)

    question = "How much should I score in each subject to pass CA final?"
    response = client.post("/ask", json={"userInput": question})

    assert response.status_code == 200
    assert response.get_json() == {
        "response": "You need at least 40% in each subject and 50% aggregate."
    }

    expected_prompt = (
        "You are an expert in education domain. Answer the following: "
        "How much should I score in each subject to pass CA final?"
    )
    assert captured_prompts == [expected_prompt]

    saved_records = list(mock_db["history"].find())
    assert len(saved_records) == 1
    assert saved_records[0]["prompt_id"] == "Education_Prompt"
    assert saved_records[0]["user_input"] == question
    assert saved_records[0]["final_prompt"] == expected_prompt
    assert saved_records[0]["response"] == (
        "You need at least 40% in each subject and 50% aggregate."
    )
    assert "created_at" in saved_records[0]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"userInput": ""},
        {"userInput": "   "},
        {"userInput": 123},
        {"userInput": ["list instead of string"]},
    ],
)
def test_ask_validation_errors(client, payload):
    response = client.post("/ask", json=payload)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_ask_invalid_json(client):
    response = client.post("/ask", data="not-json", content_type="application/json")
    assert response.status_code == 400


def test_ask_prompt_not_found(client, mock_db):
    mock_db["prompts"].delete_many({})
    response = client.post("/ask", json={"userInput": "Hello?"})
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_ask_openai_error_handled(client, monkeypatch):
    def fake_failure(_prompt):
        raise openai_service.OpenAIServiceError("OpenAI rate limit exceeded.", status_code=429)

    monkeypatch.setattr("routes.get_ai_response", fake_failure)

    response = client.post("/ask", json={"userInput": "What is CA Final?"})
    assert response.status_code == 429
    assert response.get_json() == {"error": "OpenAI rate limit exceeded."}


def test_ask_database_error_handled(client, monkeypatch):
    def failing_prompt_lookup(_prompt_id):
        raise PyMongoError("Connection refused")

    monkeypatch.setattr("routes.get_prompt_by_id", failing_prompt_lookup)

    response = client.post("/ask", json={"userInput": "What is CA Final?"})
    assert response.status_code == 503
    assert "error" in response.get_json()


def test_ask_batch_async_execution_and_ordering(client, mock_db, monkeypatch):
    monkeypatch.setattr(Config, "OPENAI_API_KEY", "test-key")

    delays = {
        "First question": 0.25,
        "Second question": 0.05,
        "Third question": 0.15,
    }
    completion_order = []

    class FakeAsyncCompletions:
        async def create(self, model, messages):
            prompt_text = messages[0]["content"]
            for question, delay in delays.items():
                if question in prompt_text:
                    await asyncio.sleep(delay)
                    completion_order.append(question)
                    return _make_completion(f"Answer for: {question}")
            raise AssertionError(f"Unexpected prompt: {prompt_text}")

    class FakeAsyncOpenAI:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=FakeAsyncCompletions())

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(openai_service, "AsyncOpenAI", FakeAsyncOpenAI)

    inputs = ["First question", "Second question", "Third question"]
    start_time = time.perf_counter()
    response = client.post("/ask/batch", json={"userInputs": inputs})
    elapsed = time.perf_counter() - start_time

    assert response.status_code == 200
    assert response.get_json() == {
        "responses": [
            "Answer for: First question",
            "Answer for: Second question",
            "Answer for: Third question",
        ]
    }

    # Verify calls ran concurrently (sequential sum is 0.45s) and finished out of order
    # while responses stayed strictly in the original request order.
    assert elapsed < 0.40
    assert completion_order == ["Second question", "Third question", "First question"]

    saved_records = list(mock_db["history"].find())
    assert len(saved_records) == 3
    assert [record["user_input"] for record in saved_records] == inputs


def test_ask_batch_accepts_user_input_list_key(client, monkeypatch):
    async def fake_batch(prompts):
        return [f"Reply {i}" for i, _ in enumerate(prompts)]

    monkeypatch.setattr("routes.get_batch_ai_responses", fake_batch)

    response = client.post("/ask/batch", json={"userInput": ["Q1", "Q2"]})
    assert response.status_code == 200
    assert response.get_json() == {"responses": ["Reply 0", "Reply 1"]}


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"userInputs": []},
        {"userInputs": "not a list"},
        {"userInputs": ["valid", ""]},
        {"userInputs": ["valid", 42]},
    ],
)
def test_ask_batch_validation_errors(client, payload):
    response = client.post("/ask/batch", json=payload)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_openai_service_missing_api_key(monkeypatch):
    monkeypatch.setattr(Config, "OPENAI_API_KEY", "")
    with pytest.raises(openai_service.OpenAIServiceError) as exc_info:
        openai_service.get_ai_response("Hello")
    assert exc_info.value.status_code == 500


def test_openai_service_sync_call(monkeypatch):
    monkeypatch.setattr(Config, "OPENAI_API_KEY", "test-key")

    class FakeSyncCompletions:
        def create(self, model, messages):
            assert model == Config.OPENAI_MODEL
            assert messages == [{"role": "user", "content": "Test prompt"}]
            return _make_completion("  Sample AI reply  ")

    class FakeOpenAI:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=FakeSyncCompletions())

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(openai_service, "OpenAI", FakeOpenAI)
    assert openai_service.get_ai_response("Test prompt") == "Sample AI reply"

