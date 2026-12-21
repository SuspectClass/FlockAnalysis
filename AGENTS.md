# Code Design Principles
The notebook should contain all wording and design decisions, including basic layout, wording, photo captions, etc.  Libraries should contain reusable logic that can be unit tested.  In the future we will clone this notebook for other cities, and we should be able to modify the notebook for another city without having to edit the libraries.

Structure the notebook as literate programming. Use a heading to introduce each report topic, and keep its prose, calculations, charts, tables, and display cells together under that heading. Place Data and Methods Guide cells beside the calculations and outputs they explain, even when those cells are assembled into a separate document. Place source descriptions immediately before the cells that load those inputs. In the exported guide, assemble the tagged source descriptions before the methods, and retain notebook order within each group. Define shared input schemas once in the guide appendix, and refer to those definitions from the relevant sections. Put setup and calculations used by multiple sections in clearly labeled shared cells.

# Tone
This is an advocacy document, not a data science report. While it cannot be misleading, it does not need to spell out caveats and hedge against gaps in data or alternate interpretations.  Each caveat uses valuable time and column inches and detracts from the main point.  It is OK to add them in our internal notes or discuss them.

# Project collaboration preferences

Do not edit wording the user has written without their approval. This is especially important for report prose: do not rephrase, add hedging, qualifications, or new framing unless asked. When the user requests variables or placeholders in supplied wording, preserve the wording exactly and make only those substitutions.

When copying from the template, follow `docs/VENDORED_FEATURES.md` ("How to copy from the template").
