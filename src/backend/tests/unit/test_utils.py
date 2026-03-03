from unittest.mock import mock_open, patch

from src.backend.utils.text_processing import chunk_text, extract_text_from_file


def test_chunk_text_empty():
    """Test chunk text with empty or whitespace input."""
    assert chunk_text("") == []
    assert chunk_text("   ") == []
    assert chunk_text(None) == []


def test_chunk_text_basic():
    """Test basic chunking without natural breaks."""
    text = "a" * 1000
    chunks = chunk_text(text, chunk_size=500, overlap=100)

    # 1st chunk: 0 to 500
    # 2nd chunk: 400 to 900
    # 3rd chunk: 800 to 1000
    assert len(chunks) == 3
    assert len(chunks[0]["text"]) == 500
    assert chunks[0]["start_char"] == 0
    assert len(chunks[1]["text"]) == 500
    assert chunks[1]["start_char"] == 400
    assert len(chunks[2]["text"]) == 200
    assert chunks[2]["start_char"] == 800


def test_chunk_text_natural_breaks():
    """Test chunking respects natural breaks like paragraphs."""
    part1 = "a" * 400
    part2 = "b" * 400
    text = f"{part1}\n\n{part2}"

    chunks = chunk_text(text, chunk_size=500, overlap=100)

    # Text length = 802.
    # 1st chunk: tries to take 500. Finds paragraph break at 400.
    # So chunk 1 takes 0 to 402 (\n\n included but stripped).
    assert len(chunks) >= 2
    assert chunks[0]["text"] == part1
    assert chunks[0]["start_char"] == 0


def test_extract_text_from_txt():
    """Test extracting text from txt files."""
    m_open = mock_open(read_data=b"hello world")
    with patch("builtins.open", m_open):
        result = extract_text_from_file("dummy.txt", "txt")
    assert result == "hello world"


@patch("pypdf.PdfReader")
def test_extract_text_from_pdf(mock_reader_class):
    """Test extracting text from PDF files."""
    mock_reader_instance = mock_reader_class.return_value
    mock_page1 = type("obj", (object,), {"extract_text": lambda: "Page 1 text"})
    mock_page2 = type("obj", (object,), {"extract_text": lambda: "Page 2 text"})
    mock_reader_instance.pages = [mock_page1, mock_page2]

    # Needs to return bytes for pypdf.PdfReader(io.BytesIO(file_bytes)) to work
    m_open = mock_open(read_data=b"%PDF-1.4 mock pdf data")
    with patch("builtins.open", m_open):
        result = extract_text_from_file("dummy.pdf", "pdf")

    assert result == "Page 1 text\n\nPage 2 text"


def test_extract_text_from_unknown():
    """Test standard unknown file fallback returns empty string."""
    assert extract_text_from_file("dummy.xyz", "xyz") == ""
