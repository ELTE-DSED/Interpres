"""Tests for EmbeddingService, RerankingService, and their interface base classes."""

from unittest.mock import AsyncMock, patch

import pytest
from src.backend.services.interfaces import EmbeddingInterface, RerankingInterface

# ── EmbeddingInterface ───────────────────────────────────────────────────────


class ConcreteEmbedding(EmbeddingInterface):
    async def embed(self, texts):
        return await super().embed(texts)


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embed_empty_input(mock_get_service):
    embedder = ConcreteEmbedding()
    res = await embedder.embed([])
    assert res == []
    mock_get_service.assert_not_called()


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embed_success(mock_get_service):
    embedder = ConcreteEmbedding()
    mock_svc = mock_get_service.return_value
    mock_svc.embed.remote.aio = AsyncMock(return_value=[[0.1, 0.2], [0.3, 0.4]])
    res = await embedder.embed(["hello", "world"])
    assert res == [[0.1, 0.2], [0.3, 0.4]]
    mock_svc.embed.remote.aio.assert_called_once_with(["hello", "world"])


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embed_single_text(mock_get_service):
    embedder = ConcreteEmbedding()
    mock_svc = mock_get_service.return_value
    mock_svc.embed.remote.aio = AsyncMock(return_value=[[0.5, 0.6, 0.7]])
    res = await embedder.embed(["single"])
    assert len(res) == 1
    assert res[0] == [0.5, 0.6, 0.7]


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embed_modal_exception_propagates(mock_get_service):
    embedder = ConcreteEmbedding()
    mock_svc = mock_get_service.return_value
    mock_svc.embed.remote.aio = AsyncMock(side_effect=Exception("Embedding cold start failed"))
    with pytest.raises(Exception, match="Embedding cold start failed"):
        await embedder.embed(["text"])


# ── EmbeddingService (concrete from rag_services) ───────────────────────────


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embedding_service_concrete(mock_get_service):
    from src.backend.services.rag_services import EmbeddingService

    srv = EmbeddingService()
    mock_svc = mock_get_service.return_value
    mock_svc.embed.remote.aio = AsyncMock(return_value=[[1.0, 2.0]])
    res = await srv.embed(["test"])
    assert res == [[1.0, 2.0]]


@pytest.mark.asyncio
async def test_embedding_service_empty():
    from src.backend.services.rag_services import EmbeddingService

    srv = EmbeddingService()
    res = await srv.embed([])
    assert res == []


# ── RerankingInterface ───────────────────────────────────────────────────────


class ConcreteReranking(RerankingInterface):
    async def rerank(self, query, candidates):
        return await super().rerank(query, candidates)


@pytest.mark.asyncio
async def test_rerank_empty_candidates():
    reranker = ConcreteReranking()
    res = await reranker.rerank("query", [])
    assert res == []


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.asyncio.wait_for")
async def test_rerank_success_sorts_by_score(mock_wait_for):
    reranker = ConcreteReranking()
    with patch.object(reranker, "_get_service"):
        mock_wait_for.return_value = [0.1, 0.95, 0.5]
        cands = [
            {"text": "Low", "distance": 0.9},
            {"text": "Best", "distance": 0.1},
            {"text": "Mid", "distance": 0.5},
        ]
        res = await reranker.rerank("query", cands)
        assert res[0]["text"] == "Best"
        assert res[0]["rerank_score"] == 0.95
        assert res[1]["text"] == "Mid"
        assert res[2]["text"] == "Low"


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.asyncio.wait_for")
async def test_rerank_timeout_falls_back_to_distance(mock_wait_for):
    reranker = ConcreteReranking()
    with patch.object(reranker, "_get_service"):
        mock_wait_for.side_effect = TimeoutError("Cold start")
        cands = [
            {"text": "Far", "distance": 0.9},
            {"text": "Near", "distance": 0.1},
        ]
        res = await reranker.rerank("q", cands)
        assert res[0]["text"] == "Near"
        assert res[1]["text"] == "Far"


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.asyncio.wait_for")
async def test_rerank_exception_falls_back_to_distance(mock_wait_for):
    reranker = ConcreteReranking()
    with patch.object(reranker, "_get_service"):
        mock_wait_for.side_effect = Exception("Cross-encoder crashed")
        cands = [
            {"text": "B", "distance": 0.5},
            {"text": "A", "distance": 0.2},
        ]
        res = await reranker.rerank("q", cands)
        assert res[0]["text"] == "A"
        assert res[1]["text"] == "B"


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.asyncio.wait_for")
async def test_rerank_assigns_scores_to_all_candidates(mock_wait_for):
    reranker = ConcreteReranking()
    with patch.object(reranker, "_get_service"):
        mock_wait_for.return_value = [0.8, 0.6, 0.9]
        cands = [
            {"text": "X", "distance": 0.1},
            {"text": "Y", "distance": 0.2},
            {"text": "Z", "distance": 0.3},
        ]
        res = await reranker.rerank("q", cands)
        assert all("rerank_score" in c for c in res)
        assert res[0]["rerank_score"] == 0.9


# ── RerankingService (concrete from rag_services) ───────────────────────────


@pytest.mark.asyncio
async def test_reranking_service_concrete_empty():
    from src.backend.services.rag_services import RerankingService

    srv = RerankingService()
    res = await srv.rerank("query", [])
    assert res == []


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.asyncio.wait_for")
async def test_reranking_service_concrete_success(mock_wait_for):
    from src.backend.services.rag_services import RerankingService

    srv = RerankingService()
    with patch.object(srv, "_get_service"):
        mock_wait_for.return_value = [0.9, 0.1]
        cands = [
            {"text": "A", "distance": 0.5},
            {"text": "B", "distance": 0.3},
        ]
        res = await srv.rerank("query", cands)
        assert res[0]["text"] == "A"
        assert res[0]["rerank_score"] == 0.9
