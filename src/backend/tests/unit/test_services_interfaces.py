import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from src.backend.services.interfaces import (
    CorrectionInterface,
    EmbeddingInterface,
    IsSkipInterface,
    LLMInterface,
    ModalInterface,
    OCRInterface,
    RAGInterface,
    RerankingInterface,
)


class ConcreteModal(ModalInterface):
    pass


class ConcreteOCR(OCRInterface):
    async def process(self, image, *args):
        return await super().process(image, *args)


class ConcreteCorrection(CorrectionInterface):
    repo_id = "test-variant"

    async def correct(self, lines):
        return await super().correct(lines)


class ConcreteRAG(RAGInterface):
    async def retrieve(self, queries, collection_names=None):
        pass  # Not natively delegating to Remote inside base class


class ConcreteLLM(LLMInterface):
    async def generate(self, prompt, image=None):
        yield "data"


class ConcreteReranking(RerankingInterface):
    async def rerank(self, query, candidates):
        return await super().rerank(query, candidates)


class ConcreteEmbedding(EmbeddingInterface):
    async def embed(self, texts):
        return await super().embed(texts)


def test_is_skip_interface():
    assert IsSkipInterface().is_skip() is False


def test_modal_interface_service_name():
    inst = ConcreteModal()
    assert inst._service_name == "ConcreteModal"


@patch("src.backend.services.interfaces.MODAL_APP_NAME", "test_app")
@patch("src.backend.services.interfaces.modal.Cls.from_name")
def test_modal_interface_get_service(mock_from_name):
    mock_class = MagicMock()
    mock_from_name.return_value = mock_class
    inst = ConcreteModal()
    inst._get_service()
    mock_from_name.assert_called_once_with(
        "test_app", "ConcreteModal"
    )  # MODAL_APP_NAME is None during test env usually


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_ocr_interface_process(mock_get_service):
    ocr = ConcreteOCR()

    # 1. Invalid input
    res_invalid = await ocr.process("not bytes")
    assert res_invalid == ["[ERROR] Invalid image input type: <class 'str'>. Please provide image as bytes."]

    # 2. Success path
    mock_svc = mock_get_service.return_value
    mock_svc.process.remote.aio = AsyncMock(return_value=["Line 1", "Line 2"])

    res_success = await ocr.process(b"valid bytes")
    assert res_success == ["Line 1", "Line 2"]
    mock_svc.process.remote.aio.assert_called_once_with(b"valid bytes")

    # 3. Exception path
    mock_svc.process.remote.aio = AsyncMock(side_effect=Exception("System Crash"))
    res_err = await ocr.process(b"valid bytes")
    assert res_err == ["[ERROR] Modal execution failed: System Crash"]


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_correction_interface_correct(mock_get_service):
    corr = ConcreteCorrection()

    # 1. Empty lines
    res_empty = await corr.correct([])
    assert res_empty == []

    # 2. Lines all explicitly empty spaces (stripped)
    res_spaces = await corr.correct(["   ", " "])
    assert res_spaces == ["   ", " "]

    # 3. Success path restoring exact indices preserving spacing!
    mock_svc = mock_get_service.return_value
    mock_svc.correct.remote.aio = AsyncMock(return_value=["Fixed Line 1"])

    res_success = await corr.correct(["Bad Line 1", "   "])
    assert res_success == ["Fixed Line 1", "   "]
    mock_svc.correct.remote.aio.assert_called_once_with(["Bad Line 1"], "test-variant")

    # 4. Exception path
    mock_svc.correct.remote.aio = AsyncMock(side_effect=Exception("System Crash"))
    res_err = await corr.correct(["Bad Line 1"])
    assert res_err == ["[ERROR] ByT5 correction failed: System Crash"]


def test_rag_interface_tables():
    rag = ConcreteRAG()

    # None fallback to default tables
    assert set(rag._get_tables_to_search(None)) == {"latin_dictionary", "latin_texts"}

    # Explicit override uses exactly what FE sends
    assert rag._get_tables_to_search(["custom"]) == ["custom"]
    assert set(rag._get_tables_to_search(["latin_dictionary", "custom"])) == {"latin_dictionary", "custom"}

    # Empty list raises — at least one collection is required
    with pytest.raises(ValueError, match="At least one collection"):
        rag._get_tables_to_search([])


@patch("src.backend.services.interfaces.asyncio.wait_for")
def test_reranking_interface_rerank(mock_wait_for):
    rerank = ConcreteReranking()

    # Needs explicit event loop bound manually running wait_for correctly or bypassing wait_for for mock
    async def run_success():
        # Empty input
        res_empty = await rerank.rerank("qry", [])
        assert res_empty == []

        # Success path checking scores mutate candidate order
        # Need to patch `_get_service()` so wait_for args dont break
        with patch.object(rerank, "_get_service") as _mock_get_svc:
            mock_wait_for.return_value = [0.9, 0.1]
            cands = [{"text": "A", "distance": 0.5}, {"text": "B", "distance": 0.2}]
            res = await rerank.rerank("q", cands)
            assert res[0]["text"] == "A"
            assert res[1]["text"] == "B"
            assert res[0]["rerank_score"] == 0.9

        # Timeout path explicitly triggering distance sort fallback
        with patch.object(rerank, "_get_service") as _mock_get_svc:
            mock_wait_for.side_effect = TimeoutError()
            cands = [{"text": "A", "distance": 0.5}, {"text": "B", "distance": 0.2}]
            res = await rerank.rerank("q", cands)
            assert res[0]["text"] == "B"  # Lowest distance first
            assert res[1]["text"] == "A"

        # Arbitrary Exception path explicitly returning distance sort fallback
        with patch.object(rerank, "_get_service") as _mock_get_svc:
            mock_wait_for.side_effect = Exception("Fatal Reranker")
            cands = [{"text": "A", "distance": 0.5}, {"text": "B", "distance": 0.2}]
            res = await rerank.rerank("q", cands)
            assert res[0]["text"] == "B"  # Lowest distance first
            assert res[1]["text"] == "A"

    asyncio.run(run_success())


@pytest.mark.asyncio
@patch("src.backend.services.interfaces.ModalInterface._get_service")
async def test_embedding_interface_embed(mock_get_service):
    embedder = ConcreteEmbedding()

    # Empty input
    assert await embedder.embed([]) == []

    # Success path
    mock_svc = mock_get_service.return_value
    mock_svc.embed.remote.aio = AsyncMock(return_value=[[0.1, 0.2]])

    res = await embedder.embed(["test text"])
    assert res == [[0.1, 0.2]]
    mock_svc.embed.remote.aio.assert_called_once_with(["test text"])
