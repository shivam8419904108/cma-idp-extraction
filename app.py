from pathlib import Path
import pandas as pd
import streamlit as st

from modules.pdf_processor import open_pdf, render_page
from modules.ocr_engine import page_ocr
from modules.statement_classifier import classify_page
from modules.table_reconstructor import reconstruct_statement
from modules.excel_exporter import build_workbook
from modules.ai_table_reviewer import ollama_available, warm_up_model, review_rows

st.set_page_config(page_title="CMA PDF to Excel", page_icon="📊", layout="wide")
st.title("CMA PDF to Excel - Validated Statement Extraction")
st.caption("All pages, statement-specific columns, exact replica sheets, editable data, and raw OCR audit.")

uploaded_file = st.file_uploader("Upload audited financial PDF", type=["pdf"])
if uploaded_file is not None:
    try:
        document = open_pdf(uploaded_file.getvalue())
    except Exception as exc:
        st.error(f"Unable to open PDF: {exc}"); st.stop()
    c1, c2, c3 = st.columns(3)
    c1.metric("File", uploaded_file.name)
    c2.metric("Size", f"{uploaded_file.size / 1024 / 1024:.2f} MB")
    c3.metric("Pages", len(document))
    dpi = st.select_slider("Rendering quality", [200, 250, 300, 350], value=300)
    psm = st.selectbox("OCR layout mode", [3, 4, 6, 11, 12], index=0)
    confidence = st.slider("Minimum OCR confidence", 0, 90, 25)
    st.subheader("Optional local AI review")
    use_ai = st.checkbox("Use Ollama AI to repair OCR rows", value=False)
    ai_model = st.text_input("Ollama model", value="qwen2.5:7b", disabled=not use_ai)

    if st.button("Extract all pages", type="primary"):
        progress, status, pages = st.progress(0), st.empty(), []
        for page_index in range(len(document)):
            status.write(f"Processing page {page_index + 1} of {len(document)}")
            image, rgb, width, height = render_page(document, page_index, dpi)
            words = page_ocr(rgb, page_index + 1, psm, confidence)
            statement_type = classify_page(words)
            rows = reconstruct_statement(words, statement_type, width, height)
            if use_ai:
                if not ollama_available():
                    st.warning("Ollama is unavailable. This page will use deterministic OCR without AI.")
                else:
                    ai_status = st.empty()
                    if page_index == 0:
                        ai_status.info("Loading the Ollama model. The first load can take several minutes...")
                        try:
                            warm_up_model(model=ai_model, timeout=600)
                        except Exception as exc:
                            st.warning(f"AI warm-up did not finish: {exc}. Deterministic OCR will be retained if AI times out.")
                    def show_ai_progress(batch_no, total_batches):
                        ai_status.info(f"AI reviewing page {page_index + 1}: batch {batch_no} of {total_batches}")
                    rows = review_rows(
                        statement_type,
                        rows,
                        model=ai_model,
                        timeout=600,
                        batch_size=12,
                        progress_callback=show_ai_progress,
                    )
                    ai_status.empty()
            pages.append({"page": page_index + 1, "image": image, "width": width,
                          "height": height, "words": words, "rows": rows,
                          "statement_type": statement_type})
            progress.progress(int((page_index + 1) / len(document) * 100))
        st.session_state["pages"] = pages
        st.session_state["source_name"] = uploaded_file.name
        status.success(f"Completed all {len(document)} pages")

if "pages" in st.session_state:
    pages = st.session_state["pages"]
    source_name = st.session_state["source_name"]
    labels = ", ".join(f"Page {p['page']}: {p['statement_type'].replace('_', ' ').title()}" for p in pages)
    st.success(f"Detected: {labels}")
    try:
        excel = build_workbook(source_name, pages)
        st.download_button("⬇ Download complete Excel", excel,
            file_name=f"{Path(source_name).stem}_complete_extraction.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary", use_container_width=True)
    except Exception as exc:
        st.error(f"Excel generation failed: {exc}")

    t1, t2, t3 = st.tabs(["PDF preview", "Editable statement rows", "Raw OCR"])
    with t1:
        for page in pages:
            with st.expander(f"Page {page['page']} - {page['statement_type'].replace('_', ' ').title()}", expanded=page['page']==1):
                st.image(page["image"], use_container_width=True)
    with t2:
        for i, page in enumerate(pages):
            st.subheader(f"Page {page['page']} - {page['statement_type'].replace('_', ' ').title()}")
            df = pd.DataFrame(page["rows"])
            if not df.empty:
                edited = st.data_editor(df, key=f"edit_{page['page']}", use_container_width=True, num_rows="dynamic")
                pages[i]["rows"] = edited.where(pd.notna(edited), None).to_dict("records")
            else:
                st.warning("No table rows detected on this page.")
    with t3:
        st.dataframe(pd.DataFrame([w for p in pages for w in p["words"]]), use_container_width=True)
