# 🎬 Demo Script — Doc Intelligence Local
## Durata: 2–3 minuti · 3 scenari

---

## Setup pre-registrazione

```bash
# Terminale 1
uvicorn app.api.main:app --reload --port 8000

# Terminale 2
streamlit run app/ui/streamlit_app.py

# Carica i documenti demo:
# fattura_acme_2024.pdf → categoria: invoice
# contratto_techpartner.pdf → categoria: contract
# manuale_xr200.pdf → categoria: manual
```

---

## 🎙️ Copione

### Intro (15 secondi)
> "Questo sistema permette a un'azienda di interrogare tutta la propria documentazione interna
> senza inviare nulla al cloud. Tutto gira in locale: il modello AI, il database vettoriale,
> la pipeline RAG. Vediamo tre scenari."

---

### SCENARIO 1 — Domanda semplice ✅ (30 secondi)

**Tab:** 🔍 Ask Questions

**Digita:** `Qual è il totale della fattura Acme del 2024?`

**Cosa mostrare:**
- La risposta arriva con il totale corretto (€ 1.250,50)
- Sotto: la sezione "Sources" con documento e numero di pagina
- Le metriche: confidence score + latenza

> "L'AI risponde citando esattamente il documento e la pagina. Non inventa nulla:
> se non trova l'informazione, lo dice chiaramente."

---

### SCENARIO 2 — Domanda ambigua 🟡 (30 secondi)

**Digita:** `Quali sono le penali previste?`

**Cosa mostrare:**
- Il sistema recupera il paragrafo sulle penali dal contratto TechPartner
- Risposta con citazione dell'articolo 5

> "Con RAG semantico, il sistema capisce il significato della domanda,
> non solo le parole chiave. Recupera il paragrafo giusto anche senza
> specificare il documento."

---

### SCENARIO 3 — Guardrail 🔴 (20 secondi)

**Premi:** 🔴 Off-topic (guardrail test)

**Cosa mostrare:**
- Il sistema rifiuta la domanda sul meteo
- Mostra il messaggio di guardrail

> "Se qualcuno fa una domanda fuori tema o tenta un attacco di prompt injection,
> il sistema lo blocca prima ancora di interrogare il modello."

---

### SCENARIO 4 — Invoice Extraction (30 secondi)

**Tab:** 🧾 Invoice Extract

**Seleziona:** fattura_acme_2024.pdf → "Extract Data"

**Cosa mostrare:**
- JSON strutturato: fornitore, numero, data, totale, righe
- Badge di validazione aritmetica ✅
- Download JSON

> "Per le fatture, il sistema estrae automaticamente tutti i campi in formato strutturato
> e verifica che i conti tornino: imponibile + IVA = totale."

---

### Chiusura (15 secondi)

> "Lo stack è completamente locale: Ollama per il modello linguistico,
> Qdrant come database vettoriale, FastAPI come backend, Streamlit come interfaccia.
> Un solo comando Docker Compose per avviarlo.
> Il codice e la documentazione sono disponibili nel link in descrizione."

---

## 📋 Checklist pre-registrazione

- [ ] Ollama running: `ollama serve`
- [ ] Qdrant running: `docker ps | grep qdrant`
- [ ] API running: `curl http://localhost:8000/health`
- [ ] UI running: http://localhost:8501
- [ ] Tutti e 3 i documenti caricati e in stato ✅
- [ ] Chat history svuotata
- [ ] Schermo pulito, niente notifiche
- [ ] Risoluzione 1920×1080 o simile
