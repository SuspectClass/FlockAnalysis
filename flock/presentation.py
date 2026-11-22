"""Reusable PowerPoint layout helpers for notebook-authored Flock presentations."""

from pathlib import Path
from urllib.parse import urlparse

from PIL import Image
import qrcode
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Inches, Pt


DEFAULT_PALETTE = {
    "navy": "15354A",
    "blue": "27658A",
    "gold": "E0B24F",
    "gray": "66717D",
    "pale": "EEF4F7",
    "white": "FFFFFF",
    "ink": "18242D",
}


def _color(value: str) -> RGBColor:
    normalized = value.lstrip("#")
    if len(normalized) != 6:
        raise ValueError(f"Expected a six-digit RGB color, got {value!r}")
    try:
        channels = tuple(int(normalized[index:index + 2], 16) for index in (0, 2, 4))
        return RGBColor(*channels)
    except ValueError as error:
        raise ValueError(f"Invalid RGB color: {value!r}") from error


class FlockDeck:
    """Create a widescreen deck with shared typography, footer, figures, and notes.

    Notebook cells own slide order, wording, metrics, source selection, and
    palette values. This class only handles repeated PowerPoint mechanics.
    Coordinates are in inches on a 13.333 by 7.5 inch canvas.
    """

    width = 13.333
    height = 7.5

    def __init__(self, organization: str, period: str, palette=None,
                 presentation_title: str | None = None):
        if not organization.strip():
            raise ValueError("Organization must not be empty")
        self.organization = organization
        self.period = period
        self.presentation_title = presentation_title or f"{organization} Flock Data Briefing"
        if not self.presentation_title.strip():
            raise ValueError("Presentation title must not be empty")
        self.palette = {**DEFAULT_PALETTE, **(palette or {})}
        for name, value in self.palette.items():
            _color(value)
        self.presentation = Presentation()
        self.presentation.slide_width = Inches(self.width)
        self.presentation.slide_height = Inches(self.height)
        self.blank_layout = self.presentation.slide_layouts[6]
        self.narration: list[str] = []
        self.blog_url: str | None = None
        self.blog_qr_path: Path | None = None
        self.blog_qr_size = 1.25
        self.blog_footer_url_size = 15.0

    def set_blog_footer(self, url: str, qr_path, *, qr_size: float = 1.25,
                        url_size: float = 15):
        """Configure a linked blog callout and matching QR code for every slide."""
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Blog URL must be an absolute HTTP or HTTPS URL")
        if qr_size <= 0 or qr_size > 2.0:
            raise ValueError("Footer QR code size must be greater than zero and at most 2 inches")
        if url_size <= 0:
            raise ValueError("Footer URL font size must be positive")
        self.blog_url = url.strip()
        self.blog_qr_path = create_qr_code(self.blog_url, qr_path)
        self.blog_qr_size = qr_size
        self.blog_footer_url_size = url_size

    def add_slide(self, title: str, *, subtitle: str = "", cover: bool = False,
                  show_blog_footer: bool = True):
        """Add a slide with a consistent title and small source-period footer."""
        slide = self.presentation.slides.add_slide(self.blank_layout)
        background = self.palette["navy"] if cover else self.palette["white"]
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = _color(background)
        header_color = self.palette["pale"] if cover else self.palette["gray"]
        self.text(slide, self.presentation_title, 0.62, 0.12, 10.8, 0.22,
                  11, header_color, bold=True)
        title_color = self.palette["white"] if cover else self.palette["navy"]
        title_size = 34 if cover else 27
        self.text(slide, title, 0.62, 0.46 if cover else 0.4, 12.05,
                  1.22 if cover else 0.67, title_size, title_color, bold=True)
        if subtitle:
            subtitle_color = self.palette["pale"] if cover else self.palette["gray"]
            self.text(slide, subtitle, 0.66, 1.82 if cover else 1.15, 11.9, 0.48,
                      16 if cover else 13, subtitle_color)
        if not cover:
            self.shape(slide, 0.62, 1.1, 0.78, 0.045, self.palette["gold"])
            footer_width = 6.8 if self.blog_url else 12.0
            footer_text_x = 0.62 + self.blog_qr_size + 0.18 if self.blog_url else 0.62
            self.text(slide, f"{self.organization}  |  {self.period}",
                      footer_text_x, 7.18 if self.blog_url else 7.08, footer_width,
                      0.18 if self.blog_url else 0.2, 9, self.palette["gray"])
        if self.blog_url and self.blog_qr_path and not cover and show_blog_footer:
            footer_qr_x = 0.62
            footer_text_x = footer_qr_x + self.blog_qr_size + 0.18
            footer_text_width = self.width - footer_text_x - 0.62
            self.text(slide, self.blog_url, footer_text_x, 6.72, footer_text_width, 0.36,
                      self.blog_footer_url_size, self.palette["blue"], True,
                      hyperlink=self.blog_url)
            self.image(
                slide, self.blog_qr_path,
                footer_qr_x, self.height - self.blog_qr_size,
                self.blog_qr_size, self.blog_qr_size,
                f"QR code linking to {self.blog_url}",
            )
        return slide

    def blog_callout(self, slide, x: float, y: float, width: float, height: float,
                     qr_size: float, *, url_size: float = 20,
                     url_color: str | None = None):
        """Place a large visible URL and matching QR together in slide content."""
        if not self.blog_url or not self.blog_qr_path:
            raise ValueError("Configure the blog footer before adding a blog callout")
        if qr_size <= 0 or qr_size > min(width, height):
            raise ValueError("QR code size must fit within the callout dimensions")
        text_gap = 0.32
        text_width = width - qr_size - text_gap
        if text_width <= 0:
            raise ValueError("Callout must leave room for both the URL and QR code")
        text_height = min(0.72, height)
        text_y = y + (height - text_height) / 2
        self.text(slide, self.blog_url, x, text_y, text_width, text_height,
                  url_size, url_color, True, hyperlink=self.blog_url)
        return self.image(
            slide, self.blog_qr_path, x + width - qr_size,
            y + (height - qr_size) / 2, qr_size, qr_size,
            f"QR code linking to {self.blog_url}",
        )

    def text(self, slide, value: str, x: float, y: float, w: float, h: float,
             size: float = 18, color: str | None = None, bold: bool = False,
             align: str = "left", *, valign: str = "middle",
             hyperlink: str | None = None):
        """Place editable text with consistent fonts and bounded geometry."""
        if not isinstance(value, str):
            raise TypeError("PowerPoint text must be a string")
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = shape.text_frame
        frame.clear()
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
        frame.margin_left = Inches(0.03)
        frame.margin_right = Inches(0.03)
        frame.margin_top = Inches(0.02)
        frame.margin_bottom = Inches(0.02)
        frame.vertical_anchor = (MSO_ANCHOR.MIDDLE if valign == "middle"
                                 else MSO_ANCHOR.TOP)
        paragraph = frame.paragraphs[0]
        paragraph.alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER,
                               "right": PP_ALIGN.RIGHT}[align]
        run = paragraph.add_run()
        run.text = value
        run.font.name = "Aptos"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = _color(color or self.palette["ink"])
        if hyperlink:
            run.hyperlink.address = hyperlink
        return shape

    def shape(self, slide, x: float, y: float, w: float, h: float, fill: str,
              *, rounded: bool = False):
        """Draw a simple editable background or accent shape."""
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
        shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
        shape.fill.solid()
        shape.fill.fore_color.rgb = _color(fill)
        shape.line.fill.background()
        return shape

    def metric(self, slide, value: str, label: str, x: float, y: float,
               w: float, h: float, *, accent: str | None = None,
               value_size: float = 32, label_size: float = 14):
        """Emphasize a caller-supplied metric without embedding its data logic."""
        self.shape(slide, x, y, w, h, self.palette["pale"], rounded=True)
        self.shape(slide, x, y, 0.07, h, accent or self.palette["blue"])
        self.text(slide, value, x + 0.2, y + 0.06, w - 0.34, h * 0.55,
                  value_size, accent or self.palette["navy"], bold=True)
        self.text(slide, label, x + 0.2, y + h * 0.56, w - 0.34, h * 0.35,
                  label_size, self.palette["ink"])

    def image(self, slide, source, x: float, y: float, w: float, h: float,
              alt_text: str):
        """Insert a generated figure proportionally and retain its alt text."""
        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"Presentation figure is missing: {path}")
        if not alt_text.strip():
            raise ValueError("Presentation figures require descriptive alt text")
        with Image.open(path) as image:
            image_width, image_height = image.size
        scale = min(w / image_width, h / image_height)
        image_width_inches = image_width * scale
        image_height_inches = image_height * scale
        left = x + (w - image_width_inches) / 2
        top = y + (h - image_height_inches) / 2
        picture = slide.shapes.add_picture(str(path), Inches(left), Inches(top),
                                           Inches(image_width_inches), Inches(image_height_inches))
        picture._element.nvPicPr.cNvPr.set("descr", alt_text)
        return picture

    def notes(self, slide, narration: str, sources=()):
        """Add speaker notes with supporting source references."""
        self.narration.append(narration.strip())
        lines = [narration.strip()] if narration.strip() else []
        source_list = list(dict.fromkeys(str(source).strip() for source in sources if str(source).strip()))
        if source_list:
            lines.extend(["", "Sources:", *source_list])
        slide.notes_slide.notes_text_frame.text = "\n".join(lines)

    @property
    def narration_word_count(self) -> int:
        """Return the spoken-script word count, excluding source notes."""
        return sum(len(line.split()) for line in self.narration)

    def estimated_minutes(self, words_per_minute: int = 130) -> float:
        """Estimate spoken duration so notebook authors can tune the draft."""
        if words_per_minute <= 0:
            raise ValueError("Speaking rate must be positive")
        return self.narration_word_count / words_per_minute

    def save(self, destination) -> Path:
        """Write the assembled deck and return its resolved file path."""
        if not self.presentation.slides:
            raise ValueError("Cannot save an empty presentation")
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.presentation.save(str(path))
        if not path.is_file() or not path.stat().st_size:
            raise OSError(f"Presentation was not written: {path}")
        return path.resolve()


def create_qr_code(url: str, destination) -> Path:
    """Generate a high-contrast PNG QR code for a configurable web link."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("QR code URL must be an absolute HTTP or HTTPS URL")
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    code = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    code.add_data(url.strip())
    code.make(fit=True)
    code.make_image(fill_color="black", back_color="white").save(path)
    if not path.is_file() or not path.stat().st_size:
        raise OSError(f"QR code was not written: {path}")
    return path.resolve()
