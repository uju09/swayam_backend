"""
Pytest configuration and shared fixtures for the API test suite.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from app.main import app

@pytest.fixture
def client():
    """Returns a FastAPI TestClient instance."""
    return TestClient(app)

@pytest.fixture
def mock_pipeline(mocker):
    """Mocks the CrisisPipeline to prevent real HF API calls."""
    mock = mocker.patch("app.api.routes.CrisisPipeline")
    instance = mock.return_value
    
    # Default successful mock response
    instance.process.return_value = {
        "original_text": "Mock earthquake",
        "classification": {"is_relevant": True, "is_aid_request": True, "type": "emergency"},
        "extraction": {
            "need": "water", "location": "Test City", 
            "people_count": 100, "urgency": "high", "additional_context": None
        },
        "geo": {"coordinates": [0.0, 0.0], "location_precision": "high"},
        "scoring": {"confidence": 0.9, "verification_level": "high"},
        "stored": True
    }
    return instance

@pytest.fixture
def mock_vector_store(mocker):
    """Mocks the VectorStore to prevent real Supabase calls."""
    mock = mocker.patch("app.api.routes.VectorStore")
    instance = mock.return_value
    instance.search_similar.return_value = [
        {"id": "123", "text": "Mock event", "confidence": 0.9, "urgency": "high"}
    ]
    return instance

@pytest.fixture
def mock_embedding_service(mocker):
    """Mocks the EmbeddingService to avoid loading local sentence-transformers."""
    mock = mocker.patch("app.api.routes.EmbeddingService")
    instance = mock.return_value
    instance.get_embedding.return_value = [0.1] * 384
    return instance

@pytest.fixture
def mock_chatbot(mocker):
    """Mocks the ChatbotService."""
    mock = mocker.patch("app.api.routes.ChatbotService")
    instance = mock.return_value
    instance.chat.return_value = {
        "answer": "Yes, there is a mock emergency.",
        "sources": [{"text": "Mock event"}],
        "query": "Is there an emergency?"
    }
    return instance

@pytest.fixture
def mock_ingestion(mocker):
    """Mocks the IngestionService to prevent real Reddit/Twitter API calls."""
    mock = mocker.patch("app.api.routes.IngestionService")
    instance = mock.return_value
    instance.run.return_value = {
        "processed": 5,
        "stored": 2,
        "skipped": 3,
        "errors": 0
    }
    return instance
