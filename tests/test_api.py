"""
Integration tests for the FastAPI router endpoints.
"""

def test_health_endpoint(client):
    """Test the GET / health check endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "service" in data

def test_process_endpoint(client, mock_pipeline):
    """Test the POST /process endpoint."""
    payload = {"text": "A massive earthquake just happened here!"}
    response = client.post("/process", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert data["original_text"] == "Mock earthquake"
    assert data["classification"]["is_relevant"] is True
    assert data["stored"] is True
    
    # Verify the pipeline was called with the correct text
    mock_pipeline.process.assert_called_once_with(payload["text"])

def test_search_endpoint(client, mock_embedding_service, mock_vector_store):
    """Test the GET /search endpoint."""
    response = client.get("/search?query=earthquake&top_k=3")
    
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) == 1
    assert data["results"][0]["text"] == "Mock event"
    
    # Verify embedder and vector store were called
    mock_embedding_service.get_embedding.assert_called_once_with("earthquake")
    # Verify vector search used the mocked embedding
    mock_vector_store.search_similar.assert_called_once_with(
        query_embedding=[0.1] * 384,
        top_k=3
    )

def test_chat_endpoint(client, mock_chatbot):
    """Test the POST /chat endpoint."""
    payload = {"query": "Is there an emergency?"}
    response = client.post("/chat", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "Yes, there is a mock emergency."
    assert len(data["sources"]) == 1
    assert data["query"] == payload["query"]
    
    mock_chatbot.chat.assert_called_once_with(payload["query"])

def test_process_endpoint_invalid_payload(client):
    """Test POST /process with missing 'text' field."""
    response = client.post("/process", json={"wrong_key": "test"})
    # FastAPI automatically returns 422 Unprocessable Entity for invalid schemas
    assert response.status_code == 422

def test_ingest_endpoint(client, mock_ingestion):
    """Test the POST /ingest endpoint."""
    response = client.post("/ingest")
    
    assert response.status_code == 200
    data = response.json()
    assert data["processed"] == 5
    assert data["stored"] == 2
    
    mock_ingestion.run.assert_called_once()
