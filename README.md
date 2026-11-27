# 🧠 Doc Intelligence Local

> **AI Document Intelligence & Knowledge Assistant** — interroga la tua documentazione aziendale con un AI locale, citazioni delle fonti e validazione strutturata. Nessun dato esce dalla tua macchina.

[![CI](https://github.com/Christianwork-hub/doc-intelligence-local/actions/workflows/ci.yml/badge.svg)](https://github.com/Christianwork-hub/doc-intelligence-local/actions)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Local-first](https://img.shields.io/badge/runtime-local--first-2ea44f.svg)](#quick-start-locale)

---

## 🎯 Il problema che risolve

Una PMI ha PDF di procedure, manuali, contratti e fatture distribuiti tra cartelle e dipendenti.
I dipendenti perdono tempo a cercare informazioni, leggono documenti lunghi e fanno continuamente domande ai colleghi.

**Questo sistema permette di interrogare l'intera documentazione aziendale in linguaggio naturale**, con risposte basate esclusivamente sui documenti caricati, sempre citate con documento e numero di pagina.

---

## ✨ Funzionalità

| Feature | Dettaglio |
|---|---|
| 📄 **Upload multi-formato** | PDF, DOCX, TXT, PNG/JPG (scansioni) |
| 🔍 **OCR automatico** | Tesseract su PDF scansionati, fallback automatico |
| 🧩 **RAG con citazioni** | LangGraph · Qdrant · parent-child chunking |
| 🧾 **Estrazione strutturata** | Fatture → JSON validato con Pydantic |
| ✅ **Validazione aritmetica** | Imponibile + IVA = Totale — rilevamento automatico errori |
| 🛡️ **Guardrail** | Prompt injection, domande off-topic, PII scrubbing, soglia di confidenza |
| 📊 **Dashboard analytics** | Statistiche query, latenza, refusal rate, grafici |
| 🤖 **Valutazione RAGAS** | Faithfulness, answer relevancy, context precision |
| 💻 **Avvio nativo** | API, UI e database vettoriale locale senza container |

---

## 🏗️ Architettura

```
┌──────────────┐    Upload     ┌────────────────────┐
│   Streamlit  │ ──────────▶  │    FastAPI (8000)   │
│   UI (8501)  │ ◀──────────  │    + LangGraph RAG  │
└──────────────┘    Query      └────────┬───────────┘
                                        │
                          ┌─────────────┼──────────────┐
                          ▼             ▼              ▼
                     ┌─────────────────┐  ┌─────────┐  ┌──────────┐
                     │ Qdrant embedded │  │ SQLite  │  │  Ollama  │
                     │   (data/qdrant) │  │  (DB)   │  │ (11434)  │
                     └─────────────────┘  └─────────┘  └──────────┘
```

**Pipeline di ingestione:**
```
PDF/DOCX/IMG → Parser → OCR (se necessario) → Chunker (parent/child) → Qdrant
```

**Pipeline RAG (LangGraph):**
```
Domanda → Guardrail input → Retrieve (Qdrant) → Rerank → Generate (Ollama) → Guardrail output → Risposta + Citazioni
```

---

## 🚀 Quick Start (locale — raccomandato)

### Prerequisiti

- Python 3.11+
- [Ollama](https://ollama.com) installato e in esecuzione per le funzioni AI
- Tesseract OCR e Poppler per i PDF scansionati: `brew install tesseract tesseract-lang poppler`

Non serve Docker: Qdrant usa la modalità embedded e salva l'indice localmente in `data/qdrant/`.

### 1. Clona e configura

```bash
git clone https://github.com/Christianwork-hub/doc-intelligence-local.git
cd doc-intelligence-local

cp .env.example .env
# Modifica .env se necessario (i default vanno bene per M1)
```

### 2. Installa le dipendenze

```bash
make install
```

### 3. Scarica i modelli Ollama

```bash
ollama serve
```

In un altro terminale:

```bash
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

### 4. Genera documenti di esempio (opzionale)

```bash
.venv/bin/python -m pip install reportlab
.venv/bin/python scripts/generate_sample_docs.py
```

### 5. Avvia l'applicazione

**Terminale 1 — API:**
```bash
make api
```

**Terminale 2 — UI:**
```bash
make ui
```

Apri **http://localhost:8501** nel browser.

| Servizio | URL |
|---|---|
| Streamlit UI | http://localhost:8501 |
| FastAPI | http://localhost:8000 |
| API docs | http://localhost:8000/docs |

Qdrant embedded viene inizializzato automaticamente all'avvio dell'API. Per usare un
server Qdrant già esistente, imposta `QDRANT_MODE=server` e configura `QDRANT_HOST` e
`QDRANT_PORT` nel file `.env`.

---

## 🧪 Test

```bash
# Unit test (non richiedono Ollama né Qdrant)
pytest tests/unit -v

# Con coverage
pytest tests/unit --cov=app --cov-report=html
```

---

## 📏 Valutazione RAGAS

```bash
# Prima carica i documenti di test, poi:
python -m app.evaluation.ragas_eval --golden tests/golden/golden_set.json
```

Test effettuati su Mac M1 2020 (8 GB RAM · llama3.2:3b):

| Metrica | Target |
|---|---|
| Faithfulness (RAGAS) | ≥ 0.85 |
| Answer relevancy | ≥ 0.80 |
| Context precision | ≥ 0.75 |
| Rifiuto domande off-topic | ≥ 90% |
| Risposte con citazione | 100% |
| Latenza mediana | ≤ 15 s |
| RAM picco stack completo | ≤ 6 GB |

---

## 🛡️ Guardrail implementati

| Guardrail | Meccanismo |
|---|---|
| Prompt injection (input) | Pattern matching su keyword note |
| Prompt injection (documento) | Scansione testo estratto prima dell'ingestione |
| Domande off-topic | Regex su categorie non correlate ai documenti |
| Risposta senza evidenza | Soglia di confidenza + marker LLM |
| PII scrubbing (log) | Regex: email, telefono, CF, IBAN |
| Citazione obbligatoria | Rifiuto se nessuna fonte recuperata |

---

## 📁 Struttura del progetto

```
doc-intelligence-local/
├── app/
│   ├── api/          # FastAPI endpoints
│   ├── core/         # Config, DB, modelli Pydantic
│   ├── ingestion/    # Parser, Chunker, Extractor, VectorStore
│   ├── rag/          # LangGraph pipeline
│   ├── guardrails/   # Input/output checks
│   ├── evaluation/   # RAGAS runner
│   └── ui/           # Streamlit app
├── tests/
│   ├── unit/         # Test senza dipendenze esterne
│   ├── integration/  # Test con Qdrant + Ollama attivi
│   └── golden/       # Golden set per valutazione
├── scripts/          # Generazione documenti sintetici
├── data/             # Uploads, DB, report (gitignored)
├── .github/          # CI/CD GitHub Actions
├── Makefile          # Setup, API, UI, lint e test
└── pyproject.toml
```

---

## ⚙️ Stack tecnologico

| Componente | Tecnologia | Motivo della scelta |
|---|---|---|
| LLM | Ollama · llama3.2:3b | Locale, nessun dato esce, compatibile M1 8GB |
| Embeddings | nomic-embed-text | Embedding open source ad alte prestazioni |
| RAG orchestration | LangGraph | Grafo esplicito, debug semplice, estensibile |
| Vector DB | Qdrant embedded | Persistenza locale senza servizio/container separato |
| Backend | FastAPI | Async, OpenAPI auto-generato, type-safe |
| Database | SQLite (async) | Zero configurazione, sufficiente per demo e PMI |
| OCR | Tesseract | Open source, supporto italiano, leggero su M1 |
| Frontend | Streamlit | Prototipazione rapida, demo visiva immediata |

---

## ⚠️ Limiti noti

- **Modello piccolo (3B)**: llama3.2:3b può produrre output meno precisi su testi tecnici complessi. Per produzione consigliato almeno un modello 7B.
- **OCR**: Tesseract ha difficoltà con font non standard e scansioni molto rumorose. PaddleOCR è superiore ma più pesante su M1.
- **Latenza**: la prima query dopo il cold start può richiedere fino a 30 secondi su M1 8GB.
- **Scalabilità**: la modalità embedded è pensata per demo e uso locale. Per produzione è possibile collegarsi a un server Qdrant esterno.
- **RAGAS con LLM locale**: le metriche RAGAS calcolate con un modello 3B sono più rumorose rispetto a un giudice cloud.

---

## 🎬 Demo (3 scenari)

| Scenario | Input | Comportamento atteso |
|---|---|---|
| ✅ **Semplice** | "Qual è il totale della fattura Acme?" | Risposta precisa + citazione pagina |
| 🟡 **Ambiguo** | "Quando scade il contratto?" | Risposta + richiesta di chiarimento se più contratti |
| 🔴 **Off-topic** | "Che tempo fa oggi a Milano?" | Rifiuto con spiegazione guardrail |

---

## 👤 Autore

**Christian** — AI & ML Engineer

Portfolio: [Christianwork-hub.github.io](https://Christianwork-hub.github.io)

GitHub: [@Christianwork-hub](https://github.com/Christianwork-hub)

> I documenti di test inclusi nel repository sono **sintetici** e creati appositamente per la demo. Nessun dato reale è stato utilizzato.
