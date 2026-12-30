import streamlit as st
import fitz
import pytesseract
import torch
import re

from PIL import Image
from io import BytesIO
from xml.sax.saxutils import escape

from transformers import (
    MarianMTModel,
    MarianTokenizer
)

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4


# ==========================================
# WEBSITE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Lingua - PDF Translator",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Lingua")

st.subheader("Universal Document Translator")

st.write(
    "Translate Hebrew, Korean and Vietnamese "
    "PDF documents into English."
)

st.info(
    "Supports scanned and text-based PDFs."
)


# ==========================================
# LANGUAGE CONFIGURATION
# ==========================================

LANGUAGES = {

    "Hebrew": {
        "ocr": "heb",
        "model": "Helsinki-NLP/opus-mt-tc-big-he-en"
    },

    "Korean": {
        "ocr": "kor",
        "model": "Helsinki-NLP/opus-mt-ko-en"
    },

    "Vietnamese": {
        "ocr": "vie",
        "model": "Helsinki-NLP/opus-mt-vi-en"
    }

}


# ==========================================
# DOCUMENT UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "📂 Upload your PDF document",
    type=["pdf"]
)

selected_language = st.selectbox(
    "Select document language",
    list(LANGUAGES.keys())
)

ocr_mode = st.selectbox(
    "Select PDF type",
    [
        "Automatic",
        "Scanned PDF",
        "Text-based PDF"
    ]
)

language_config = LANGUAGES[
    selected_language
]


# ==========================================
# LOAD TRANSLATION MODEL
# ==========================================

@st.cache_resource(max_entries=1)
def load_translation_model(model_name):

    tokenizer = MarianTokenizer.from_pretrained(
        model_name
    )

    model = MarianMTModel.from_pretrained(
        model_name,
        use_safetensors=False
    )

    model.to("cpu")
    model.eval()

    return tokenizer, model


# ==========================================
# TEXT CLEANING
# ==========================================

def clean_text(text):

    text = text.replace("\x00", "")

    text = re.sub(
        r"[ \t]+",
        " ",
        text
    )

    text = re.sub(
        r"\n{3,}",
        "\n\n",
        text
    )

    return text.strip()


# ==========================================
# OCR FUNCTION
# ==========================================

def perform_ocr(page, language):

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

    return clean_text(text)


# ==========================================
# EXTRACT TEXT
# ==========================================

def extract_text(page, language, mode):

    if mode == "Scanned PDF":

        return perform_ocr(
            page,
            language
        )

    text = page.get_text("text")

    text = clean_text(text)

    if mode == "Text-based PDF":

        return text

    # Automatic OCR detection
    if len(text) < 30:

        return perform_ocr(
            page,
            language
        )

    return text


# ==========================================
# SPLIT TEXT
# ==========================================

def split_text(text, max_chars=400):

    chunks = []

    lines = text.split("\n")

    current_chunk = ""

    for line in lines:

        line = line.strip()

        if not line:
            continue

        while len(line) > max_chars:

            if current_chunk:

                chunks.append(current_chunk)

                current_chunk = ""

            chunks.append(
                line[:max_chars]
            )

            line = line[max_chars:]

        if len(current_chunk) + len(line) + 1 <= max_chars:

            current_chunk += line + "\n"

        else:

            if current_chunk:
                chunks.append(current_chunk)

            current_chunk = line + "\n"

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


# ==========================================
# TRANSLATE TEXT
# ==========================================

def translate_text(text, tokenizer, model):

    if not text.strip():
        return ""

    chunks = split_text(text)

    translated_chunks = []

    for chunk in chunks:

        inputs = tokenizer(
            chunk,
            return_tensors="pt",
            truncation=True,
            max_length=400
        )

        with torch.inference_mode():

            translated_tokens = model.generate(
                **inputs,
                max_new_tokens=400,
                num_beams=3
            )

        translated = tokenizer.decode(
            translated_tokens[0],
            skip_special_tokens=True
        )

        translated_chunks.append(
            translated
        )

    return "\n\n".join(
        translated_chunks
    )


# ==========================================
# GENERATE ENGLISH PDF
# ==========================================

def generate_pdf(translated_pages):

    buffer = BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    story = []

    for index, page_text in enumerate(
        translated_pages
    ):

        story.append(
            Paragraph(
                f"Original Page {index + 1}",
                styles["Heading3"]
            )
        )

        story.append(
            Spacer(1, 12)
        )

        if page_text.strip():

            paragraphs = page_text.split("\n")

            for paragraph in paragraphs:

                if paragraph.strip():

                    story.append(
                        Paragraph(
                            escape(paragraph),
                            styles["Normal"]
                        )
                    )

                    story.append(
                        Spacer(1, 8)
                    )

        else:

            story.append(
                Paragraph(
                    "No text extracted from this page.",
                    styles["Normal"]
                )
            )

        if index < len(translated_pages) - 1:

            story.append(
                PageBreak()
            )

    pdf.build(story)

    buffer.seek(0)

    return buffer.getvalue()


# ==========================================
# MAIN TRANSLATION PROCESS
# ==========================================

if uploaded_file is not None:

    st.success(
        "✅ PDF uploaded successfully!"
    )

    if st.button(
        "🚀 Translate to English",
        type="primary"
    ):

        try:

            st.session_state.pop(
                "translated_pdf",
                None
            )

            with st.spinner(
                "Loading translation model..."
            ):

                tokenizer, model = load_translation_model(
                    language_config["model"]
                )

            document = fitz.open(
                stream=uploaded_file.getvalue(),
                filetype="pdf"
            )

            total_pages = len(document)

            if total_pages == 0:
                raise ValueError(
                    "The uploaded PDF contains no pages."
                )

            st.info(
                f"📄 Total pages detected: {total_pages}"
            )

            translated_pages = []

            progress = st.progress(0)

            status = st.empty()

            try:

                for page_number in range(total_pages):

                    status.write(
                        f"Processing page "
                        f"{page_number + 1} "
                        f"of {total_pages}"
                    )

                    page = document.load_page(
                        page_number
                    )

                    extracted_text = extract_text(
                        page,
                        language_config["ocr"],
                        ocr_mode
                    )

                    translated_text = translate_text(
                        extracted_text,
                        tokenizer,
                        model
                    )

                    translated_pages.append(
                        translated_text
                    )

                    progress.progress(
                        (page_number + 1) / total_pages
                    )

            finally:

                document.close()

            english_pdf = generate_pdf(
                translated_pages
            )

            st.session_state["translated_pdf"] = (
                english_pdf
            )

            status.success(
                "✅ Translation completed!"
            )

        except Exception as error:

            st.error(
                f"❌ Translation failed: {error}"
            )

    if "translated_pdf" in st.session_state:

        st.download_button(
            label="📥 Download English PDF",
            data=st.session_state["translated_pdf"],
            file_name="lingua_english.pdf",
            mime="application/pdf"
        )


# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "Lingua | Hebrew, Korean and Vietnamese "
    "PDF Translation"
)
