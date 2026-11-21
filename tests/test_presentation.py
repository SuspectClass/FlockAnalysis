"""Focused tests for reusable PowerPoint composition helpers."""

from PIL import Image
from pptx import Presentation
from pptx.util import Inches
import pytest

from flock.presentation import FlockDeck, create_qr_code


def test_slide_uses_caller_organization_period_and_palette():
    deck = FlockDeck("Sample City", "August 1–27, 2026", {"navy": "10234F"})
    slide = deck.add_slide("Sample headline", subtitle="Supporting context")

    assert deck.presentation.slide_width == Inches(deck.width)
    assert deck.presentation.slide_height == Inches(deck.height)
    texts = [shape.text for shape in slide.shapes if shape.has_text_frame and shape.text]
    assert texts == [
        "Sample City Flock Data Briefing", "Sample headline", "Supporting context",
        "Sample City  |  August 1–27, 2026",
    ]


def test_metric_uses_caller_values_and_image_alt_text(tmp_path):
    image_path = tmp_path / "generated-chart.png"
    Image.new("RGB", (400, 200), "white").save(image_path)
    deck = FlockDeck("Sample City", "2026")
    slide = deck.add_slide("Search activity")
    deck.metric(slide, "12,345", "searches", 1, 2, 4, 1.5)
    picture = deck.image(slide, image_path, 5, 2, 7, 4, "Generated search chart")

    texts = [shape.text for shape in slide.shapes if shape.has_text_frame and shape.text]
    assert "12,345" in texts
    assert "searches" in texts
    assert picture.width / picture.height == pytest.approx(2)
    assert picture._element.nvPicPr.cNvPr.get("descr") == "Generated search chart"


def test_notes_keep_narration_and_deduplicated_sources():
    deck = FlockDeck("Sample City", "2026")
    slide = deck.add_slide("Evidence")
    deck.notes(slide, "Explain the finding.", ["source-a", "source-a", "source-b"])

    notes = slide.notes_slide.notes_text_frame.text
    assert "Explain the finding." in notes
    assert notes.count("source-a") == 1
    assert "source-b" in notes
    assert deck.narration_word_count == 3
    assert deck.estimated_minutes(words_per_minute=60) == pytest.approx(0.05)


def test_text_can_link_to_the_full_report():
    deck = FlockDeck("Sample City", "2026")
    slide = deck.add_slide("Read more")
    shape = deck.text(
        slide, "Full report", 1, 2, 4, 0.5,
        hyperlink="https://example.com/report",
    )

    assert shape.text_frame.paragraphs[0].runs[0].hyperlink.address == "https://example.com/report"


def test_blog_footer_link_and_generated_qr_appear_on_every_slide(tmp_path):
    url = "https://example.com/blog-post"
    deck = FlockDeck("Sample City", "2026")
    deck.set_blog_footer(url, tmp_path / "blog-qr.png", qr_size=0.7)
    cover = deck.add_slide("Cover", cover=True)
    deck.blog_callout(cover, 0.5, 4, 8, 1.2, 0.9, url_size=20, url_color="FFFFFF")
    slides = [cover, deck.add_slide("Evidence")]

    for index, slide in enumerate(slides):
        link = next(shape for shape in slide.shapes
                    if shape.has_text_frame and shape.text == url)
        qr = next(shape for shape in slide.shapes if shape.shape_type == 13)
        assert link.text_frame.paragraphs[0].runs[0].hyperlink.address == url
        assert qr._element.nvPicPr.cNvPr.get("descr") == f"QR code linking to {url}"
        assert qr.width == Inches(0.9 if index == 0 else 0.7)

    with Image.open(tmp_path / "blog-qr.png") as qr_image:
        assert qr_image.width == qr_image.height


def test_qr_code_requires_an_absolute_web_url(tmp_path):
    with pytest.raises(ValueError, match="absolute HTTP or HTTPS"):
        create_qr_code("example.com/blog", tmp_path / "invalid.png")


def test_image_requires_existing_file_and_alt_text(tmp_path):
    deck = FlockDeck("Sample City", "2026")
    slide = deck.add_slide("Evidence")
    with pytest.raises(FileNotFoundError, match="missing.png"):
        deck.image(slide, tmp_path / "missing.png", 0, 0, 1, 1, "Missing image")
    image_path = tmp_path / "chart.png"
    Image.new("RGB", (10, 10), "white").save(image_path)
    with pytest.raises(ValueError, match="alt text"):
        deck.image(slide, image_path, 0, 0, 1, 1, "")


def test_save_reopens_as_a_widescreen_presentation(tmp_path):
    deck = FlockDeck("Sample City", "2026")
    deck.add_slide("One")
    deck.add_slide("Two", cover=True)

    output = deck.save(tmp_path / "deck.pptx")
    reopened = Presentation(output)

    assert output.is_file()
    assert len(reopened.slides) == 2
    assert reopened.slide_width == deck.presentation.slide_width
    assert reopened.slide_height == deck.presentation.slide_height


def test_empty_presentation_cannot_be_saved(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        FlockDeck("Sample City", "2026").save(tmp_path / "empty.pptx")


def test_invalid_palette_color_is_rejected():
    with pytest.raises(ValueError, match="color"):
        FlockDeck("Sample City", "2026", {"navy": "not-a-color"})
