from pathlib import Path

from app.services import library

FIXTURES = Path(__file__).parent / "fixtures"


def test_pdf_blocks_keep_page_numbers():
    blocks = library.parse_blocks(FIXTURES / "sample.pdf", ".pdf")
    text = " ".join(block["text"] for block in blocks)
    assert "Learner Agent" in text
    assert "Attention" in text
    assert all(block["page"] == 1 for block in blocks)


def test_docx_blocks_keep_sections(tmp_path):
    import docx

    document = docx.Document()
    document.add_heading("Chapter 1", level=1)
    document.add_paragraph("The dative case marks the indirect object.")
    document.add_heading("Chapter 2", level=1)
    document.add_paragraph("The accusative case marks the direct object.")
    path = tmp_path / "notes.docx"
    document.save(path)

    blocks = library.parse_blocks(path, ".docx")
    text = " ".join(block["text"] for block in blocks)
    assert "dative" in text
    sections = {block["section"] for block in blocks}
    assert "Chapter 1" in sections and "Chapter 2" in sections


def test_pptx_blocks_keep_slide_numbers(tmp_path):
    from pptx import Presentation

    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[1])
    slide.shapes.title.text = "Backpropagation"
    slide.placeholders[1].text = "The chain rule flows backwards through layers."
    path = tmp_path / "slides.pptx"
    presentation.save(path)

    blocks = library.parse_blocks(path, ".pptx")
    assert blocks[0]["page"] == 1
    assert "chain rule" in blocks[0]["text"]


def test_chunking_splits_long_text_with_overlap():
    long_text = "\n".join(f"Line {index}: " + ("attention " * 30) for index in range(30))
    chunks = library.chunk_blocks([{"text": long_text, "page": 3, "section": "Long section"}])
    assert len(chunks) > 1
    assert all(chunk["page"] == 3 for chunk in chunks)
    assert all(len(chunk["content"]) <= 1200 for chunk in chunks)
    # Consecutive chunks share context rather than dropping sentences at the seam.
    assert chunks[0]["content"][-50:].strip()[:10] in chunks[1]["content"]
