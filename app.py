import streamlit as st
import fitz
import pytesseract
import time
import random

from PIL import Image
from deep_translator import GoogleTranslator
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)

from reportlab.lib.styles import getSampleStyleSheet


# ==========================================
# WEBSITE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Lingua - Document Translator",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Lingua - Universal Document Translator")

st.write(
    "Upload scanned or non-English PDF documents "
    "and download their English translations."
)


# ==========================================
# OCR LANGUAGES
# ==========================================

OCR_LANGUAGES = (
    "eng+jpn+chi_sim+chi_tra+kor+heb+vie+"
    "fra+deu+spa+ita+por+nld+rus+pol+ukr+"
    "ces+slk+hun+ron+bul+ell+swe+dan+nor+fin+tur"
)


# ==========================================
# FILE UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "📂 Upload your PDF document",
    type=["pdf"]
)


# ==========================================
# TRANSLATION FUNCTION
# ==========================================

def translate_text(text, translator):

    translated_text = ""

    chunks = [
        text[i:i + 3000]
        for i in range(0, len(text), 3000)
    ]

    for chunk in chunks:

        max_retries = 5
        translated = False

        for attempt in range(max_retries):

            try:

                result = translator.translate(chunk)

                translated_text += (
                    result or ""
                ) + "\n"

                translated = True

                # Pause between translation requests
                time.sleep(2)

                break

            except Exception as error:

                error_message = str(error).lower()

                if (
                    "too many requests" in error_message
                    or "429" in error_message
                    or "server error" in error_message
                ):

                    wait_time = min(
                        10 * (2 ** attempt)
                        + random.uniform(0, 3),
                        120
                    )

                    st.warning(
                        f"Translation temporarily limited. "
                        f"Retrying in {wait_time:.0f} seconds..."
                    )

                    time.sleep(wait_time)

                else:

                    raise error

        if not translated:

            raise RuntimeError(
                "Translation service is unavailable "
                "after multiple retries."
            )

    return translated_text


# ==========================================
# OCR FUNCTION
# ==========================================

def extract_text_from_page(page):

    text = page.get_text("text")

    # OCR for scanned pages
    if len(text.strip()) < 30:

        pix = page.get_pixmap(
            matrix=fitz.Matrix(2, 2),
            colorspace=fitz.csRGB,
            alpha=False
        )

        image = Image.frombytes(
            "RGB",
            (pix.width, pix.height),
            pix.samples
        )

        text = pytesseract.image_to_string(
            image,
            lang=OCR_LANGUAGES
        )

    return text


# ==========================================
# ENGLISH PDF GENERATION
# ==========================================

def generate_english_pdf(translated_pages):

    pdf_buffer = BytesIO()

    pdf = SimpleDocTemplate(
        pdf_buffer
    )

    styles = getSampleStyleSheet()

    story = []

    for index, page_text in enumerate(translated_pages):

        if page_text.strip():

            safe_text = escape(page_text).replace(
                "\n",
                "<br/>"
            )

            story.append(
                Paragraph(
                    safe_text,
                    styles["Normal"]
                )
            )

        else:

            story.append(
                Paragraph(
                    "No text extracted from this page.",
                    styles["Normal"]
                )
            )

        story.append(
            Spacer(1, 12)
        )

        if index < len(translated_pages) - 1:

            story.append(
                PageBreak()
            )

    pdf.build(story)

    pdf_buffer.seek(0)

    return pdf_buffer


# ==========================================
# MAIN TRANSLATION PROCESS
# ==========================================

if uploaded_file is not None:

    st.success(
        "✅ File uploaded successfully!"
    )

    if st.button(
        "🚀 Translate to English",
        type="primary"
    ):

        try:

            document = fitz.open(
                stream=uploaded_file.getvalue(),
                filetype="pdf"
            )

            total_pages = len(document)

            st.info(
                f"📄 Total pages detected: {total_pages}"
            )

            translator = GoogleTranslator(
                source="auto",
                target="en"
            )

            translated_pages = []

            progress = st.progress(0)

            status = st.empty()

            for page_number, page in enumerate(document):

                status.write(
                    f"Processing page "
                    f"{page_number + 1} of {total_pages}"
                )

                # Extract text or perform OCR
                text = extract_text_from_page(page)

                # Translate extracted text
                if text.strip():

                    translated_text = translate_text(
                        text,
                        translator
                    )

                else:

                    translated_text = ""

                translated_pages.append(
                    translated_text
                )

                progress.progress(
                    (page_number + 1) / total_pages
                )

            document.close()

            status.success(
                "✅ All pages processed!"
            )

            # Generate English PDF
            english_pdf = generate_english_pdf(
                translated_pages
            )

            st.success(
                "🎉 English PDF generated successfully!"
            )

            # Download translated PDF
            st.download_button(
                label="📥 Download English PDF",
                data=english_pdf.getvalue(),
                file_name="translated_english.pdf",
                mime="application/pdf"
            )

        except Exception as error:

            st.error(
                f"❌ Translation failed: {error}"
            )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Lingua | Multilingual PDF Translation"
)
