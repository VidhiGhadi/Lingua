import streamlit as st
import fitz
import pytesseract
import argostranslate.package
import argostranslate.translate

from PIL import Image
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

st.title("🌍 Lingua - Document Translator")

st.write(
    "Translate scanned and non-English PDFs "
    "into English using offline AI translation."
)


# ==========================================
# SUPPORTED OCR LANGUAGES
# ==========================================

LANGUAGES = {
    "Japanese": ("jpn", "ja"),
    "Chinese Simplified": ("chi_sim", "zh"),
    "Chinese Traditional": ("chi_tra", "zh"),
    "Korean": ("kor", "ko"),
    "Hebrew": ("heb", "he"),
    "Vietnamese": ("vie", "vi"),
    "French": ("fra", "fr"),
    "German": ("deu", "de"),
    "Spanish": ("spa", "es"),
    "Italian": ("ita", "it"),
    "Portuguese": ("por", "pt"),
    "Dutch": ("nld", "nl"),
    "Russian": ("rus", "ru"),
    "Polish": ("pol", "pl"),
    "Ukrainian": ("ukr", "uk"),
    "Czech": ("ces", "cs"),
    "Slovak": ("slk", "sk"),
    "Hungarian": ("hun", "hu"),
    "Romanian": ("ron", "ro"),
    "Bulgarian": ("bul", "bg"),
    "Greek": ("ell", "el"),
    "Swedish": ("swe", "sv"),
    "Danish": ("dan", "da"),
    "Norwegian": ("nor", "no"),
    "Finnish": ("fin", "fi"),
    "Turkish": ("tur", "tr"),
    "English": ("eng", "en")
}


# ==========================================
# DOCUMENT UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "Upload your PDF",
    type=["pdf"]
)

selected_language = st.selectbox(
    "Select document language",
    list(LANGUAGES.keys())
)

ocr_code, translation_code = LANGUAGES[
    selected_language
]

ocr_mode = st.selectbox(
    "Text extraction mode",
    [
        "Automatic",
        "Force OCR",
        "Text only"
    ]
)


# ==========================================
# INSTALL TRANSLATION MODEL
# ==========================================

@st.cache_resource(show_spinner=False)
def get_translation_model(source_code):

    if source_code == "en":
        return None

    installed = (
        argostranslate.translate.get_installed_languages()
    )

    source = next(
        (lang for lang in installed if lang.code == source_code),
        None
    )

    english = next(
        (lang for lang in installed if lang.code == "en"),
        None
    )

    if source and english:
        try:
            return source.get_translation(english)
        except Exception:
            pass

    argostranslate.package.update_package_index()

    available = (
        argostranslate.package.get_available_packages()
    )

    package = next(
        (
            item for item in available
            if item.from_code == source_code
            and item.to_code == "en"
        ),
        None
    )

    if package is None:
        raise ValueError(
            f"No direct English translation model "
            f"is available for {selected_language}. "
            "Please choose another supported language."
        )

    download_path = package.download()

    argostranslate.package.install_from_path(
        download_path
    )

    installed = (
        argostranslate.translate.get_installed_languages()
    )

    source = next(
        lang for lang in installed
        if lang.code == source_code
    )

    english = next(
        lang for lang in installed
        if lang.code == "en"
    )

    return source.get_translation(english)


# ==========================================
# OCR FUNCTION
# ==========================================

def extract_text(page, language, mode):

    if mode != "Force OCR":

        text = page.get_text("text")

        if mode == "Text only":
            return text

        if len(text.strip()) >= 30:
            return text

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
        lang=language
    )

    return text


# ==========================================
# TRANSLATION FUNCTION
# ==========================================

def translate_text(text, model):

    if not text.strip():
        return ""

    if model is None:
        return text

    chunks = []

    for start in range(0, len(text), 1000):
        chunks.append(
            text[start:start + 1000]
        )

    translated_chunks = []

    for chunk in chunks:

        if chunk.strip():

            result = model.translate(chunk)

            translated_chunks.append(result)

    return "\n".join(translated_chunks)


# ==========================================
# PDF GENERATION
# ==========================================

def generate_pdf(translated_pages):

    buffer = BytesIO()

    pdf = SimpleDocTemplate(buffer)

    styles = getSampleStyleSheet()

    story = []

    for index, page_text in enumerate(translated_pages):

        story.append(
            Paragraph(
                f"Original Page {index + 1}",
                styles["Heading3"]
            )
        )

        story.append(Spacer(1, 10))

        if page_text.strip():

            for paragraph in page_text.split("\n"):

                if paragraph.strip():

                    story.append(
                        Paragraph(
                            escape(paragraph),
                            styles["Normal"]
                        )
                    )

                    story.append(Spacer(1, 8))

        else:

            story.append(
                Paragraph(
                    "No text extracted from this page.",
                    styles["Normal"]
                )
            )

        if index < len(translated_pages) - 1:
            story.append(PageBreak())

    pdf.build(story)

    buffer.seek(0)

    return buffer.getvalue()


# ==========================================
# MAIN PROCESS
# ==========================================

if uploaded_file is not None:

    st.success("PDF uploaded successfully!")

    if st.button(
        "Translate to English",
        type="primary"
    ):

        try:

            with st.spinner(
                "Loading translation model..."
            ):

                model = get_translation_model(
                    translation_code
                )

            document = fitz.open(
                stream=uploaded_file.getvalue(),
                filetype="pdf"
            )

            total_pages = len(document)

            if total_pages == 0:
                raise ValueError("The PDF is empty.")

            st.info(
                f"Total pages: {total_pages}"
            )

            translated_pages = []

            progress = st.progress(0)

            status = st.empty()

            try:

                for page_number in range(total_pages):

                    page = document.load_page(
                        page_number
                    )

                    status.write(
                        f"Processing page "
                        f"{page_number + 1} "
                        f"of {total_pages}"
                    )

                    text = extract_text(
                        page,
                        ocr_code,
                        ocr_mode
                    )

                    translated = translate_text(
                        text,
                        model
                    )

                    translated_pages.append(
                        translated
                    )

                    progress.progress(
                        (page_number + 1) / total_pages
                    )

            finally:
                document.close()

            english_pdf = generate_pdf(
                translated_pages
            )

            st.session_state["english_pdf"] = (
                english_pdf
            )

            st.success(
                "Translation completed successfully!"
            )

        except Exception as error:

            st.error(
                f"Translation failed: {error}"
            )

    if "english_pdf" in st.session_state:

        st.download_button(
            label="Download English PDF",
            data=st.session_state["english_pdf"],
            file_name="lingua_english.pdf",
            mime="application/pdf"
        )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Lingua | Offline AI Document Translation"
)
