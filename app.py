import streamlit as st
import fitz
import pytesseract
from PIL import Image
from deep_translator import GoogleTranslator
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from io import BytesIO
from xml.sax.saxutils import escape

st.set_page_config(
    page_title="Universal Document Translator",
    page_icon="🌍"
)

st.title("🌍 Universal Document Translator")
st.write("Translate scanned and non-English PDFs into English.")

uploaded_file = st.file_uploader(
    "Upload your PDF document",
    type=["pdf"]
)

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

            for page_number, page in enumerate(document):

                text = page.get_text("text")

                # OCR for scanned pages
                if len(text.strip()) < 30:
                    pix = page.get_pixmap(
                        matrix=fitz.Matrix(2, 2)
                    )

                    image = Image.frombytes(
                        "RGB",
                        [pix.width, pix.height],
                        pix.samples
                    )

                    text = pytesseract.image_to_string(
                        image,
                        lang="eng+jpn+chi_sim+kor"
                    )

                translated_text = ""

                if text.strip():

                    chunks = [
                        text[i:i + 3000]
                        for i in range(0, len(text), 3000)
                    ]

                    for chunk in chunks:
                        result = translator.translate(chunk)
                        translated_text += (result or "") + "\n"

                translated_pages.append(translated_text)

                progress.progress(
                    (page_number + 1) / len(document)
                )

            document.close()

            pdf_buffer = BytesIO()

            pdf = SimpleDocTemplate(pdf_buffer)
            styles = getSampleStyleSheet()
            story = []

            for page_text in translated_pages:

                if page_text.strip():

                    safe_text = escape(page_text).replace(
                        "\n", "<br/>"
                    )

                    story.append(
                        Paragraph(safe_text, styles["Normal"])
                    )

                else:
                    story.append(
                        Paragraph(
                            "No text extracted from this page.",
                            styles["Normal"]
                        )
                    )

                story.append(Spacer(1, 12))
                story.append(PageBreak())

            pdf.build(story)

            st.success("Translation completed!")

            st.download_button(
                "📥 Download English PDF",
                pdf_buffer.getvalue(),
                "translated_english.pdf",
                "application/pdf"
            )

        except Exception as e:
            st.error(f"Error: {e}")
