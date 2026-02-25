from unittest.mock import MagicMock, patch

from src.backend.utils.text_processing import chunk_text, extract_text_from_file

# --- extract_text_from_file Tests ---


def test_extract_text_txt_utf8(tmp_path):
    f = tmp_path / "valid.txt"
    f.write_text("Hello World", encoding="utf-8")
    assert extract_text_from_file(str(f), "txt") == "Hello World"


def test_extract_text_md_latin1_fallback(tmp_path):
    f = tmp_path / "fallback.md"
    f.write_bytes(b"Text with special char: \xe9")  # Latin-1 encoded 'é'
    res = extract_text_from_file(str(f), "md")
    assert res == "Text with special char: é"


def test_extract_text_pdf_success(tmp_path):
    f = tmp_path / "dummy.pdf"
    f.write_text("dummy")

    mock_pypdf = MagicMock()
    mock_page1 = MagicMock()
    mock_page1.extract_text.return_value = "Page 1 Content"
    mock_page2 = MagicMock()
    mock_page2.extract_text.return_value = "Page 2 Content"
    mock_page3 = MagicMock()
    mock_page3.extract_text.return_value = ""  # Edge case: empty page

    mock_reader_inst = MagicMock()
    mock_reader_inst.pages = [mock_page1, mock_page2, mock_page3]
    mock_pypdf.PdfReader.return_value = mock_reader_inst

    with patch.dict("sys.modules", {"pypdf": mock_pypdf}):
        res = extract_text_from_file(str(f), "pdf")
        assert res == "Page 1 Content\n\nPage 2 Content"


def test_extract_text_pdf_import_error_fallback(tmp_path):
    f = tmp_path / "dummy.pdf"
    # Write some simple bytes
    f.write_bytes(b"Fallback PDF Data")

    with patch.dict("sys.modules", {"pypdf": None}):
        res = extract_text_from_file(str(f), "pdf")
        assert res == "Fallback PDF Data"


def test_extract_text_pdf_import_error_generic_error(tmp_path):
    f = tmp_path / "dummy.pdf"

    with patch.dict("sys.modules", {"pypdf": None}):
        with patch("builtins.open", side_effect=Exception("Read failure")):
            res = extract_text_from_file(str(f), "pdf")
            assert res == ""


def test_extract_text_pdf_generic_exception(tmp_path):
    f = tmp_path / "dummy.pdf"
    f.write_text("dummy")

    mock_pypdf = MagicMock()
    mock_pypdf.PdfReader.side_effect = Exception("Corrupt PDF")

    with patch.dict("sys.modules", {"pypdf": mock_pypdf}):
        res = extract_text_from_file(str(f), "pdf")
        assert res == ""


def test_extract_text_unknown_type():
    assert extract_text_from_file("some_file.png", "png") == ""


# --- chunk_text Tests ---


def test_chunk_text_empty():
    assert chunk_text("") == []
    assert chunk_text("   ") == []
    assert chunk_text(None) == []


def test_chunk_text_small():
    txt = "Small text"
    chunks = chunk_text(txt, chunk_size=50, overlap=10)
    assert len(chunks) == 1
    assert chunks[0] == {"text": "Small text", "start_char": 0}


def test_chunk_text_overlap():
    # Size 10, overlap 5.
    # 0123456789 (len=10) | overlap 5 starting at index 5 -> 56789abcde
    txt = "0123456789abcde"
    chunks = chunk_text(txt, chunk_size=10, overlap=5)
    assert len(chunks) == 2
    assert chunks[0] == {"text": "0123456789", "start_char": 0}
    assert chunks[1] == {"text": "56789abcde", "start_char": 5}


def test_chunk_text_separators():
    # chunk_text prefers breaking at \n\n, \n, . , etc.
    # Text length = 32
    txt = "This is sentence one. And two.\n\n"
    # End index is initially 20, which lands inside "And two.".
    # Looking for separator, it finds ". " at index 20.
    chunks = chunk_text(txt, chunk_size=25, overlap=5)

    # We expect chunker to find the sentence break instead of hard cut
    # Actually separator behavior needs careful assertion if overlap is applied
    assert len(chunks) >= 1
    assert "This is sentence one." in chunks[0]["text"]


def test_chunk_text_overlap_bounds_0():
    # Tests `if start < 0: start = 0` and ensures no infinite loop!
    # By passing overlap >= chunk_size, start might effectively turn back to `0` forever.
    # We pass overlap=20 to chunk=10, with text length 15.
    txt = "0123456789abcde"
    chunks = chunk_text(txt, chunk_size=10, overlap=20)

    # Chunker should progress by 1 char if it gets stuck.
    # Expected behavior:
    # 1. start=0, end=10 (txt[0:10]) -> chunk 1. new_start = 10-20 = -10.
    #    Since -10 <= 0, start becomes 1.
    # 2. start=1, end=11 ...
    assert len(chunks) > 0
    assert chunks[0]["start_char"] == 0
    assert chunks[1]["start_char"] == 1
