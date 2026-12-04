from pathlib import Path
import streamlit as st
import pandas as pd

from modules.pdf_processor import open_pdf, render_page
from modules.ocr_engine import page_ocr
from modules.table_reconstructor import reconstruct_rows
from modules.excel_exporter import build_workbook

st.set_page_config(page_title="CMA PDF to Excel", page_icon="📊", layout="wide")
st.title("CMA PDF to Excel - Full Page Extraction")
st.caption("Extract every PDF page into editable Excel sheets while also preserving an exact visual replica.")

uploaded_file = st.file_uploader("Upload audited financial PDF", type=["pdf"])

if uploaded_file:
    pdf_bytes = uploaded_file.getvalue()
    document = open_pdf(pdf_bytes)

    c1, c2, c3 = st.columns(3)
    c1.metric("File", uploaded_file.name)
    c2.metric("Size", f"{uploaded_file.size / 1024 / 1024:.2f} MB")
    c3.metric("Pages", len(document))

    dpi = st.select_slider("Rendering quality", [200, 250, 300, 350], value=300)
    psm = st.selectbox(
        "OCR page segmentation",
        options=[3, 4, 6, 11, 12],
        index=0,
        format_func=lambda value: {
            3: "3 - Automatic page layout (recommended)",
            4: "4 - Multiple columns",
            6: "6 - Single uniform block",
            11: "11 - Sparse text",
            12: "12 - Sparse text with orientation",
        }[value],
    )
    min_confidence = st.slider("Minimum OCR confidence", 0, 90, 25)

    if st.button("Extract all pages", type="primary"):
        progress = st.progress(0)
        status = st.empty()
        pages = []

        for page_index in range(len(document)):
            status.write(f"Processing page {page_index + 1} of {len(document)}")
            png_bytes, rgb_array, width, height = render_page(document, page_index, dpi)
            words = page_ocr(rgb_array, page_index + 1, psm, min_confidence)
            rows = reconstruct_rows(words, width, height)
            pages.append({
                "page": page_index + 1,
                "image": png_bytes,
                "width": width,
                "height": height,
                "words": words,
                "rows": rows,
            })
            progress.progress(int(((page_index + 1) / len(document)) * 100))

        st.session_state["pages"] = pages
        status.success(f"Completed all {len(document)} pages")

if "pages" in st.session_state:
    pages = st.session_state["pages"]
    preview_tab, editable_tab, raw_tab = st.tabs(["PDF preview", "Editable reconstructed rows", "Raw OCR"])

    with preview_tab:
        for page in pages:
            with st.expander(f"Page {page['page']}", expanded=page["page"] == 1):
                st.image(page["image"], use_container_width=True)

    with editable_tab:
        for page in pages:
            st.subheader(f"Page {page['page']}")
            frame = pd.DataFrame(page["rows"])
            if frame.empty:
                st.warning("No rows recognized on this page.")
            else:
                edited = st.data_editor(frame, key=f"edit_{page['page']}", use_container_width=True, num_rows="dynamic")
                page["rows"] = edited.to_dict("records")

    with raw_tab:
        all_words = []
        for page in pages:
            all_words.extend(page["words"])
        st.dataframe(pd.DataFrame(all_words), use_container_width=True)

    excel_bytes = build_workbook(uploaded_file.name, pages)
    st.download_button(
        "Download complete Excel",
        data=excel_bytes,
        file_name=f"{Path(uploaded_file.name).stem}_complete_extraction.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )

    st.info(
        "The workbook contains an exact page-image replica and an editable coordinate-based sheet for every page, plus Raw_OCR and Review sheets."
    )
