"""Write notebook-authored HTML flyers with local image assets."""

from html import escape
from collections.abc import Mapping, Sequence
from pathlib import Path
import shutil


def write_html_flyer(
    output_dir: str | Path,
    *,
    title: str,
    pages: Sequence[str],
    stylesheet: str,
    assets: Mapping[str, str | Path],
    html_filename: str = 'index.html',
    css_filename: str = 'flyer.css',
) -> tuple[Path, Path]:
    """Write an HTML flyer package from notebook-authored page and style markup.

    ``pages`` contains complete page-body HTML fragments and ``stylesheet``
    contains the matching CSS. The helper owns packaging and relative asset
    paths; the calling notebook owns content, page composition, and styling.
    ``assets`` maps flat output filenames to source image paths.
    """
    output_dir = Path(output_dir)
    if not title.strip():
        raise ValueError('Flyer title must not be empty')
    if not pages or any(not page.strip() for page in pages):
        raise ValueError('Flyer must contain non-empty page markup')
    if not stylesheet.strip():
        raise ValueError('Flyer stylesheet must not be empty')
    if Path(html_filename).name != html_filename or Path(css_filename).name != css_filename:
        raise ValueError('Flyer HTML and CSS names must be flat filenames')

    assets_dir = output_dir / 'assets'
    assets_dir.mkdir(parents=True, exist_ok=True)
    for filename, source_path in assets.items():
        if Path(filename).name != filename or not filename:
            raise ValueError(f'Flyer asset name must be a flat filename: {filename!r}')
        source_path = Path(source_path)
        if not source_path.is_file():
            raise FileNotFoundError(f'Flyer asset does not exist: {source_path}')
        asset_path = assets_dir / filename
        if source_path.resolve() != asset_path.resolve():
            shutil.copyfile(source_path, asset_path)

    output_dir.mkdir(parents=True, exist_ok=True)
    css_path = output_dir / css_filename
    css_path.write_text(stylesheet.rstrip() + '\n', encoding='utf-8')
    page_markup = '\n'.join(
        f'<article class="page page-{page_number}">\n{page}\n</article>'
        for page_number, page in enumerate(pages, start=1)
    )
    html = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <link rel="stylesheet" href="{escape(css_filename, quote=True)}">
</head>
<body>
  <main class="flyer">
{page_markup}
  </main>
</body>
</html>
'''
    html_path = output_dir / html_filename
    html_path.write_text(html, encoding='utf-8')
    return html_path, css_path
