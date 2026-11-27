"""Generate synthetic sample documents for testing.

Creates:
  - fattura_acme_2024.pdf       — digital invoice
  - contratto_techpartner.pdf   — service contract
  - manuale_xr200.pdf           — device manual
  - fattura_scansione.pdf       — simulated low-text scan (OCR test)

All documents are SYNTHETIC and declared as such.
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path("data/sample_docs")
OUT.mkdir(parents=True, exist_ok=True)

styles = getSampleStyleSheet()


def build_invoice() -> None:
    """SYNTHETIC invoice — Demo Company SRL."""
    doc = SimpleDocTemplate(str(OUT / "fattura_acme_2024.pdf"), pagesize=A4)
    story = []

    story.append(Paragraph("<b>Demo Company SRL</b>", styles["Title"]))
    story.append(Paragraph("Via Roma 1, 20100 Milano — 	P.IVA DEMO", styles["Normal"]))
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph("[DOCUMENTO SINTETICO — SOLO PER TEST]", styles["Italic"]))
    story.append(Spacer(1, 0.3 * cm))

    info_data = [
        ["Numero fattura:", "INV-2024-042"],
        ["Data emissione:", "15 novembre 2024"],
        ["Data scadenza:", "15 dicembre 2024"],
        ["Cliente:", "Cliente Demo SpA, Via Milano 5, Roma"],
        ["P.IVA cliente:", "P.IVA DEMO CLIENTE"],
    ]
    info_table = Table(info_data, colWidths=[5 * cm, 10 * cm])
    info_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph("<b>Dettaglio servizi</b>", styles["Heading2"]))
    items_data = [
        ["Descrizione", "Quantità", "Prezzo unitario", "Totale"],
        ["Consulenza tecnica AI", "5", "€ 150,00", "€ 750,00"],
        ["Sviluppo modulo RAG", "1", "€ 275,00", "€ 275,00"],
    ]
    items_table = Table(items_data, colWidths=[8 * cm, 2.5 * cm, 3.5 * cm, 3.5 * cm])
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.grey),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
    ]))
    story.append(items_table)
    story.append(Spacer(1, 0.3 * cm))

    totals_data = [
        ["Imponibile:", "€ 1.025,00"],
        ["IVA 22%:", "€ 225,50"],
        ["TOTALE:", "€ 1.250,50"],
    ]
    totals_table = Table(totals_data, colWidths=[13 * cm, 5 * cm])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("LINEABOVE", (0, 2), (-1, 2), 1, colors.black),
    ]))
    story.append(totals_table)
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("Pagamento: Bonifico bancario — IBAN [IBAN_DI_TEST]", styles["Normal"]))

    doc.build(story)
    print("✅ fattura_demo_2024.pdf")


def build_contract() -> None:
    """SYNTHETIC service contract — TechPartner."""
    doc = SimpleDocTemplate(str(OUT / "contratto_techpartner.pdf"), pagesize=A4)
    story = []

    story.append(Paragraph("<b>CONTRATTO DI SERVIZI</b>", styles["Title"]))
    story.append(Paragraph("[DOCUMENTO SINTETICO — SOLO PER TEST]", styles["Italic"]))
    story.append(Spacer(1, 0.5 * cm))

    clauses = [
        ("Art. 1 — Parti", "Il presente contratto è stipulato tra TechPartner Demo Srl (Fornitore) e Gamma Demo SpA (Cliente)."),
        ("Art. 2 — Oggetto", "Il Fornitore si impegna a erogare servizi di sviluppo software e consulenza AI."),
        ("Art. 3 — Durata", "Il contratto ha una durata di 12 mesi a partire dal 1 gennaio 2025. "
                            "Potrà essere rinnovato tacitamente per ulteriori 12 mesi salvo disdetta."),
        ("Art. 4 — Corrispettivo", "Il corrispettivo mensile pattuito è di € 2.500,00 + IVA."),
        ("Art. 5 — Penali", "In caso di inadempimento è prevista una penale del 5% del valore contrattuale "
                             "per ogni settimana di ritardo, fino a un massimo del 20%."),
        ("Art. 6 — Riservatezza", "Le parti si impegnano a mantenere riservate tutte le informazioni "
                                   "acquisite nell'ambito del contratto per un periodo di 5 anni."),
        ("Art. 7 — Foro competente", "Per qualsiasi controversia è competente in via esclusiva il Foro di Milano."),
    ]

    for title, body in clauses:
        story.append(Paragraph(f"<b>{title}</b>", styles["Heading3"]))
        story.append(Paragraph(body, styles["Normal"]))
        story.append(Spacer(1, 0.3 * cm))

    story.append(Spacer(1, 1 * cm))
    story.append(Paragraph("Firmato a Milano il 20 dicembre 2024", styles["Normal"]))

    doc.build(story)
    print("✅ contratto_techpartner.pdf")


def build_manual() -> None:
    """SYNTHETIC device manual — XR-200."""
    doc = SimpleDocTemplate(str(OUT / "manuale_xr200.pdf"), pagesize=A4)
    story = []

    story.append(Paragraph("<b>MANUALE UTENTE — Dispositivo XR-200</b>", styles["Title"]))
    story.append(Paragraph("[DOCUMENTO SINTETICO — SOLO PER TEST]", styles["Italic"]))
    story.append(Spacer(1, 0.5 * cm))

    sections = [
        ("1. Introduzione",
         "Il dispositivo XR-200 è un gateway IoT industriale progettato per ambienti di produzione "
         "con temperatura operativa da -10°C a +60°C."),
        ("2. Installazione",
         "Montare il dispositivo su guida DIN. Collegare l'alimentazione 24V DC ai morsetti L+ e L-. "
         "Verificare che il LED verde sia acceso."),
        ("3. Prima accensione",
         "Al primo avvio il dispositivo richiede la configurazione della rete. Accedere all'interfaccia "
         "web all'indirizzo 192.168.1.1 con credenziali USERNAME_DI_TEST/PASSWORD_DI_TEST (da modificare)."),
        ("4. Reset del dispositivo",
         "Per resettare il dispositivo XR-200 tenere premuto il tasto RESET per 5 secondi. "
         "Il LED lampeggerà in rosso 3 volte e il dispositivo si riavvierà con le impostazioni di fabbrica."),
        ("5. Risoluzione problemi",
         "LED rosso fisso: errore di alimentazione. Verificare la tensione di ingresso.\n"
         "LED arancione lampeggiante: connessione di rete assente. Verificare il cavo Ethernet.\n"
         "Dispositivo non risponde: eseguire il reset come descritto al punto 4."),
        ("6. Specifiche tecniche",
         "Processore: ARM Cortex-A7 @ 800 MHz\nRAM: 256 MB\nFlash: 512 MB\n"
         "Connettività: Ethernet 10/100, Wi-Fi 802.11b/g/n, RS-485\nDimensioni: 90×60×35 mm"),
    ]

    for title, body in sections:
        story.append(Paragraph(f"<b>{title}</b>", styles["Heading2"]))
        story.append(Paragraph(body, styles["Normal"]))
        story.append(Spacer(1, 0.4 * cm))

    doc.build(story)
    print("✅ manuale_xr200.pdf")


if __name__ == "__main__":
    try:
        build_invoice()
        build_contract()
        build_manual()
        print("\nAll sample documents created in data/sample_docs/")
    except ImportError:
        print("reportlab not installed. Run: pip install reportlab")
