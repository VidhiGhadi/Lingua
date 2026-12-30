import streamlit as st
import fitz
import pytesseract
import time
import random

from PIL import Image
from deep_translator import GoogleTranslator
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet
from io import BytesIO
from xml.sax.saxutils import escape


# ==========================================
# WEBSITE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Universal Document Translator",
    page_icon="🌍"
)

st.title("🌍 Universal Document Translator")

st.write(
    "Translate scanned and non-English PDFs into English."
)


# ==========================================
# PDF UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "Upload your PDF document",
    type=["pdf"]
)


# ==========================================
# MAIN TRANSLATION PROCESS
# ==========================================

if uploaded_file:

    st.success("File uploaded successfully!")

    if st.button("Translate to English"):

        try:

            document = fitz.open(
                stream=uploaded_file.read(),
                filetype="pdf"
            )

            translator = GoogleTranslator(
                source="auto",
                target="en"
            )

            translated_pages = []

            progress = st.progress(0)

            total_pages = len(document)

            st.info(
                f"Total pages detected: {total_pages}"
            )

            for page_number, page in enumerate(document):

                # ----------------------------------
                # EXTRACT TEXT FROM PDF
                # ----------------------------------

                text = page.get_text("text")

                # ----------------------------------
                # OCR FOR SCANNED PDF PAGES
                # ----------------------------------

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

                    # OCR SUPPORT FOR 27 LANGUAGES

                    text = pytesseract.image_to_string(
                        image,
                        lang=(
                            "eng+jpn+chi_sim+chi_tra+kor+heb+vie+"
                            "fra+deu+spa+ita+por+nld+rus+pol+ukr+"
                            "ces+slk+hun+ron+bul+ell+swe+dan+nor+fin+tur"
                        )
                    )

                # ----------------------------------
                # TRANSLATE TEXT INTO ENGLISH
                # ----------------------------------

                translated_text = ""

                if text.strip():

                    chunks = [
                        text[i:i + 3000]
                        for i in range(
                            0,
                            len(text),
                            3000
                        )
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
            "Translation service is still unavailable "
            "after multiple retries. Please try again later."
        )

                translated_pages.append(
                    translated_text
                )

                # ----------------------------------
                # UPDATE PROGRESS BAR
                # ----------------------------------

                progress.progress(
                    (page_number + 1) / total_pages
                )

            document.close()

            # ==========================================
            # GENERATE ENGLISH PDF
            # ==========================================

            pdf_buffer = BytesIO()

            pdf = SimpleDocTemplate(
                pdf_buffer
            )

            styles = getSampleStyleSheet()

            story = []

            for index, page_text in enumerate(
                translated_pages
            ):

                if page_text.strip():

                    safe_text = escape(
                        page_text
                    ).replace(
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

            # ==========================================
            # DOWNLOAD TRANSLATED PDF
            # ==========================================

            st.success(
                "Translation completed successfully!"
            )

            st.download_button(
                label="📥 Download English PDF",
                data=pdf_buffer.getvalue(),
                file_name="translated_english.pdf",
                mime="application/pdf"
            )

        except Exception as e:

            st.error(
                f"Translation failed: {e}"
            )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Universal Document Translator | "
    "Multilingual PDF Translation"
)
