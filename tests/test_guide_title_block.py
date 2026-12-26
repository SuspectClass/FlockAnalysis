import shutil
import zipfile

import nbformat
import pytest

from flock.report_export import write_data_methods_guide

pytestmark = pytest.mark.skipif(shutil.which('pandoc') is None, reason='Pandoc is required')


def guide(*sources):
    notebook = nbformat.v4.new_notebook()
    notebook.cells = [nbformat.v4.new_markdown_cell(source, metadata={'tags': ['data-methods-guide']}) for source in sources]
    return notebook


def test_the_guide_is_named_for_its_title_block_and_the_word_file_uses_the_title_style(tmp_path):
    notebook = guide('% Test City Flock Data and Methods Guide', '# Data collection\n\nWhere the data came from.')
    markdown, docx = write_data_methods_guide(notebook, tmp_path)
    assert markdown.name == 'Test_City_Flock_Data_and_Methods_Guide.md'
    assert markdown.read_text().startswith('% Test City Flock Data and Methods Guide\n')
    with zipfile.ZipFile(docx) as archive:
        body = archive.read('word/document.xml').decode()
    assert 'w:val="Title"' in body
    assert body.count('w:val="Heading1"') == 1  # the title is not also a heading
