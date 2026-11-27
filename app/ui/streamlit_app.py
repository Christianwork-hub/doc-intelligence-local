"""Streamlit UI — Document Intelligence Local.

Pages:
  📄 Upload & Manage  — drag-and-drop upload, document list, delete
  🔍 Ask Questions    — conversational Q&A with citations
  🧾 Invoice Extract  — structured extraction + validation report
  📊 Dashboard        — stats, latency, refusal rate
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8001")

st.set_page_config(
    page_title="Doc Intelligence Local",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar nav ───────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/color/96/document.png", width=60)
    st.title("Doc Intelligence")
    st.caption("Local AI · No data leaves your machine")
    st.divider()
    page = st.radio(
        "Navigation",
        ["📄 Upload & Manage", "🔍 Ask Questions", "🧾 Invoice Extract", "📊 Dashboard"],
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("⚙️ Powered by Ollama · Qdrant · LangGraph")


def api_get(path: str) -> dict | list | None:
    try:
        r = httpx.get(f"{API_URL}{path}", timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return None


def api_post(path: str, **kwargs) -> dict | None:
    try:
        r = httpx.post(f"{API_URL}{path}", timeout=120, **kwargs)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return None


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Upload & Manage
# ══════════════════════════════════════════════════════════════════════════════
if page == "📄 Upload & Manage":
    st.header("📄 Upload & Manage Documents")
    st.caption("Supported: PDF (digital + scanned), DOCX, TXT, PNG/JPG")

    col_up, col_list = st.columns([1, 2])

    with col_up:
        st.subheader("Upload a document")
        uploaded = st.file_uploader(
            "Drag & drop or click to browse",
            type=["pdf", "docx", "txt", "png", "jpg", "jpeg", "tiff"],
            accept_multiple_files=True,
        )
        category = st.selectbox(
            "Category",
            ["other", "invoice", "contract", "manual", "faq", "regulation"],
        )

        if st.button("🚀 Upload & Ingest", type="primary", disabled=not uploaded):
            for f in uploaded:
                with st.spinner(f"Processing {f.name}…"):
                    result = api_post(
                        "/documents/upload",
                        files={"file": (f.name, f.getvalue(), f.type)},
                        data={"category": category},
                    )
                if result:
                    if result["status"] == "ready":
                        st.success(f"✅ {f.name} — {result['message']}")
                    else:
                        st.error(f"❌ {f.name} — {result['message']}")

    with col_list:
        st.subheader("Uploaded documents")
        if st.button("🔄 Refresh"):
            st.rerun()

        docs = api_get("/documents")
        if docs:
            for doc in docs:
                status_icon = {"ready": "✅", "processing": "⏳", "failed": "❌", "pending": "🕐"}.get(
                    doc["status"], "❓"
                )
                ocr_badge = "🔍 OCR" if doc.get("ocr_used") else ""
                with st.expander(f"{status_icon} {doc['original_filename']} {ocr_badge}"):
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Pages", doc.get("page_count", "—"))
                    c2.metric("Chunks", doc.get("chunk_count", "—"))
                    c3.metric("Category", doc.get("category", "—"))
                    st.caption(f"ID: `{doc['id']}`  ·  Uploaded: {doc['uploaded_at'][:19]}")
                    if doc.get("status") == "failed":
                        st.error(doc.get("error_message", "Unknown error"))
                    if st.button("🗑️ Delete", key=f"del_{doc['id']}"):
                        httpx.delete(f"{API_URL}/documents/{doc['id']}", timeout=15)
                        st.success("Deleted")
                        st.rerun()
        else:
            st.info("No documents yet. Upload one to get started.")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Ask Questions
# ══════════════════════════════════════════════════════════════════════════════
elif page == "🔍 Ask Questions":
    st.header("🔍 Ask Questions")
    st.caption("Ask anything about your uploaded documents. Answers always cite their source.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Optional filters
    with st.expander("⚙️ Filters (optional)"):
        docs = api_get("/documents") or []
        ready_docs = [d for d in docs if d["status"] == "ready"]
        doc_options = {d["original_filename"]: d["id"] for d in ready_docs}
        selected_names = st.multiselect("Limit to documents", list(doc_options.keys()))
        selected_ids = [doc_options[n] for n in selected_names] or None
        cat_filter = st.selectbox("Category filter", ["(all)", "invoice", "contract", "manual", "faq", "regulation"])
        cat_filter_val = None if cat_filter == "(all)" else cat_filter

    # Demo scenarios
    st.subheader("💡 Try a scenario")
    scenario_col1, scenario_col2, scenario_col3 = st.columns(3)
    with scenario_col1:
        if st.button("📗 Simple question"):
            st.session_state.prefill_question = "Qual è il totale della fattura?"
    with scenario_col2:
        if st.button("🟡 Ambiguous question"):
            st.session_state.prefill_question = "Quando scade il contratto?"
    with scenario_col3:
        if st.button("🔴 Off-topic (guardrail test)"):
            st.session_state.prefill_question = "Che tempo fa oggi a Milano?"

    # Chat input
    question = st.chat_input("Ask a question about your documents…")
    if "prefill_question" in st.session_state:
        question = st.session_state.pop("prefill_question")

    if question:
        st.session_state.chat_history.append({"role": "user", "content": question})
        with st.spinner("Searching documents…"):
            payload = {
                "question": question,
                "document_ids": selected_ids,
                "category_filter": cat_filter_val,
            }
            result = api_post("/query", json=payload)

        if result:
            answer_text = result["answer"]
            st.session_state.chat_history.append({
                "role": "assistant",
                "content": answer_text,
                "sources": result.get("sources", []),
                "confidence": result.get("confidence", 0),
                "refused": result.get("refused", False),
                "latency_ms": result.get("latency_ms", 0),
            })

    # Render chat
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            if msg["role"] == "user":
                st.write(msg["content"])
            else:
                if msg.get("refused"):
                    st.warning(msg["content"])
                else:
                    st.write(msg["content"])
                    sources = msg.get("sources", [])
                    if sources:
                        with st.expander(f"📚 Sources ({len(sources)})"):
                            for s in sources:
                                st.markdown(
                                    f"**{s['document_name']}** · Page {s.get('page', '?')} · "
                                    f"Score: `{s['score']:.3f}`"
                                )
                                st.caption(s["chunk_text"][:200] + "…")
                    c1, c2 = st.columns(2)
                    c1.metric("Confidence", f"{msg.get('confidence', 0):.2f}")
                    c2.metric("Latency", f"{msg.get('latency_ms', 0)} ms")

    if st.button("🗑️ Clear chat"):
        st.session_state.chat_history = []
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Invoice Extract
# ══════════════════════════════════════════════════════════════════════════════
elif page == "🧾 Invoice Extract":
    st.header("🧾 Invoice Structured Extraction")
    st.caption("Upload an invoice PDF and extract structured JSON data with arithmetic validation.")

    docs = api_get("/documents") or []
    invoice_docs = [d for d in docs if d["status"] == "ready" and d.get("category") in ("invoice", "other")]

    if not invoice_docs:
        st.info("No documents available. Upload an invoice first.")
    else:
        doc_names = {d["original_filename"]: d["id"] for d in invoice_docs}
        selected = st.selectbox("Select invoice document", list(doc_names.keys()))

        if st.button("🔬 Extract Data", type="primary"):
            doc_id = doc_names[selected]
            with st.spinner("Extracting…"):
                result = api_post(f"/documents/{doc_id}/extract-invoice")

            if result:
                st.subheader("Extracted Data")
                col1, col2 = st.columns(2)
                with col1:
                    st.metric("Confidence", f"{result.get('confidence', 0):.0%}")
                    st.markdown(f"**Supplier:** {result.get('supplier', '—')}")
                    st.markdown(f"**Invoice #:** {result.get('invoice_number', '—')}")
                    st.markdown(f"**Date:** {result.get('invoice_date', '—')}")
                    st.markdown(f"**Due date:** {result.get('due_date', '—')}")
                with col2:
                    st.metric("Total", f"{result.get('total_amount', 0):,.2f} {result.get('currency', 'EUR')}")
                    st.metric("Subtotal", f"{result.get('subtotal', 0):,.2f}")
                    st.metric("VAT", f"{result.get('vat_amount', 0):,.2f} ({result.get('vat_rate', '?')}%)")

                # Line items
                items = result.get("items", [])
                if items:
                    st.subheader("Line Items")
                    df = pd.DataFrame(items)
                    st.dataframe(df, use_container_width=True)

                # Validation errors
                errors = result.get("validation_errors", [])
                if errors:
                    st.subheader("⚠️ Validation Issues")
                    for err in errors:
                        st.warning(err)
                else:
                    st.success("✅ All validation checks passed")

                # Raw JSON
                with st.expander("📋 Raw JSON"):
                    st.json(result)

                # Export
                st.download_button(
                    "⬇️ Download JSON",
                    data=json.dumps(result, indent=2, ensure_ascii=False),
                    file_name=f"invoice_extraction_{selected}.json",
                    mime="application/json",
                )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE: Dashboard
# ══════════════════════════════════════════════════════════════════════════════
elif page == "📊 Dashboard":
    st.header("📊 Analytics Dashboard")

    stats = api_get("/stats") or {}
    if stats:
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Documents", stats.get("documents", 0))
        c2.metric("Queries", stats.get("queries", 0))
        c3.metric("Refused", stats.get("refused", 0))
        c4.metric("Avg Confidence", f"{stats.get('avg_confidence', 0):.2f}")
        c5.metric("Avg Latency", f"{stats.get('avg_latency_ms', 0):.0f} ms")

    # Document overview
    st.subheader("Documents Overview")
    docs = api_get("/documents") or []
    if docs:
        df_docs = pd.DataFrame(docs)
        fig_cat = px.pie(df_docs, names="category", title="Documents by Category", hole=0.4)
        fig_status = px.bar(
            df_docs.groupby("status").size().reset_index(name="count"),
            x="status", y="count", title="Documents by Status", color="status",
        )
        col1, col2 = st.columns(2)
        col1.plotly_chart(fig_cat, use_container_width=True)
        col2.plotly_chart(fig_status, use_container_width=True)
        st.dataframe(df_docs[["original_filename", "category", "status", "page_count", "chunk_count", "ocr_used"]], use_container_width=True)
    else:
        st.info("No data yet.")
