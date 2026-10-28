# ACRE Research Track 1 Follow-up: Validatie- en Correctieplan

**Documentversie:** 1.0.0  
**Datum:** 25 oktober 2026  
**Status:** Pre-registered plan vóór follow-up experimenten  
**Scope:** `research/track1_followup/` (met read-only verificatie van `research/track1_v2/` en `research/track1/`; `src/acre/core/` blijft strikt onaangeroerd)  
**Doel:** Bepalen welke methoden uit ACRE Research Track 1 (H1–H12) betrouwbaar genoeg zijn voor een beperkte productpilot en welke claims gecorrigeerd, afgezwakt of geparkeerd moeten worden.

---

## 1. Doelstellingen en Volgorde van Werkzaamheden

Het follow-up onderzoek volgt strikt vier fasen:

1. **Fase 1 — Meetcontracten corrigeren (H1, H4, H5, H11, H12):**
   - Onderzoek in broncode en ruwe artefacten waarom rapportages afweken van onderliggende metingen.
   - Corrigeer meetfouten (batch vs. interactieve batch-1 latency, cache-effecten, ongeldige `n`-velden, noemer-nul-fouten, hardcoded token-aantallen).
   - Herbereken gecorrigeerde tabellen met verifieerbare links naar onderliggende code en data.

2. **Fase 2 — H5 externe validatie (Tekst + Geometrie op Webextractie):**
   - Toets 2D bounding-box geometrie zonder goldkandidaat-injectie.
   - Houd template- en domeinfamilies strikt gescheiden tussen ontwikkeling en test.
   - Vergelijk DOM-regels, geometry-only, tekst+geometrie en pixelroute met gelijke kandidaatsets.
   - Meet volledige acquisitieketen (browser, DOM, bounding-boxen) en rapporteer kandidaatrecall los van ranking.
   - Lever een exact datacontract en adapter op voor onafhankelijke externe webdata.

3. **Fase 3 — H2 correctiegeheugen (Menselijke Review in Productiecontext):**
   - Evalueer predict-observe-update chronologisch op controleerbare reviewdata.
   - Vergelijk sterke extractor, field-aware retrieval en prototypes bij gelijk supportbudget.
   - Valideer exacte karaktergrenzen én genormaliseerde representaties (bedrag, ISO-valuta, eenheidsbasis).
   - Toets multi-tenant scheiding, ruis-/foutcorrecties en leveranciersverschuiving.
   - Documenteer ontbrekende gereviewde menselijke correctielogs via datacontract en adapter.

4. **Fase 4 — H10 vraagvolgorde (Afhankelijkheidsbewuste Verduidelijking):**
   - Leid afhankelijkheden dynamisch en topologisch af uit echte schemacontracten (geen hardcoded ranglijst).
   - Vergelijk dependency-aware vraagvolgorde met formulierorde, GBS en informatiegestuurde selectie (VoI/EGER).
   - Toets robuustheid bij weigeringen, inconsistente antwoorden en ontbrekende velden.
   - Scheid menselijke sessies van gesimuleerde orakels.

---

## 2. Vooraf Vastgelegde Criteria en Stop/Go Beslisregels

Voor elk onderzocht onderdeel hanteren we vooraf vastgelegde besliscriteria:

| Onderdeel | Stop/Go Criterium voor Productpilot | Falsificatie- / Parkeervoorwaarde |
| :--- | :--- | :--- |
| **H1 (CNS Selector)** | $\Delta_{\text{complete}} \ge +5.0\text{ pp}$ vs beste baseline met $95\% \text{ CI} > 0$; interactieve batch-1 warm $p95 \le 75\text{ ms}$. | Winst verdwijnt bij eerlijke baselines; batch-1 latency overschrijdt budget; fixed head faalt op open plugins. |
| **H4 (Schema Matching)** | $\Delta_{\text{F1}} \ge +3.0\text{ pp}$ boven `StatsOnly` op ambigue kolommen met $95\% \text{ CI} > 0$; $p95 \le 20\text{ ms}$. | Structuur voegt $\le 0.5\text{ pp}$ toe bij $>2\times$ latency; feature hashing presteert gelijk aan zware embeddings. |
| **H5 (Webextractie)** | $\Delta_{\text{EM}} \ge +5.0\text{ pp}$ boven DOM-regels zonder gold-injectie op gemuteerde/nieuwe pagina's; kandidaatrecall $\ge 90\%$. | Geen voordeel buiten synthetische generator; DOM-regels volstaan op echte layouts; beeldcrops verlagen nauwkeurigheid. |
| **H11 (Distillatie)** | Selectief risico $\le 2.0\%$ (Wilson upper bound $\le 5.0\%$); autonome dekking $\ge 30\%$; legacy-verlies $\le 2.0\%$. | Selectief risico $> 5.0\%$; replay-interval omvat nul; retrieval presteert beter dan parameterhertraining. |
| **H12 (Logits/Korte Keuze)** | Non-inferioriteit ($\Delta_{\text{acc}} \ge -2.0\text{ pp}$) vs vrije generatie; echte runtime speedup $\ge 2.0\times$; permutatieconsistentie $\ge 90\%$. | Permutatiegevoeligheid $>15\%$; token-parsing fouten; latency-voordeel is artefact van serverprotocol. |
| **H2 (Correctiegeheugen)** | $\Delta_{\text{exact}} \ge +10.0\text{ pp}$ na 3 correcties; 0% cross-tenant datalek; p95 latency $\le 5\text{ ms}$. | Graphstructuur biedt geen meetbare winst boven kNN/prototypes; overgevoelig voor foute correcties. |
| **H10 (Vraagvolgorde)** | Vraaglastreductie $\ge 20\%$ bij gelijke oplossingsgraad ($\Delta_{\text{res}} \ge -2\%$) via generieke topologie. | Vaste formulier- of topologische volgorde verslaat actieve VoI/entropie; falen bij gebruikersweigeringen. |

### Categorieën voor Eindadvies:
1. **`PILOT`**: Methode voldoet aan alle stop/go-criteria, heeft reproduceerbaar empirisch bewijs zonder goldhulp, respecteert latency- en risicobudgetten, en lost een reëel productknelpunt op.
2. **`FURTHER_RESEARCH`**: Positief lokaal signaal, maar materiële onzekerheid (bijv. steekproefomvang, ontbrekende hardwareversneller of open architectuurvragen) vereist gerichte vervolgstudie vóór deployment.
3. **`PARK`**: Hypothese gefalsifieerd, complexiteit biedt geen meerwaarde boven een eenvoudige deterministische baseline, of architectuur levert onaanvaardbaar risico op.
4. **`BLOCKED_DATA`**: Noodzakelijke externe brondata (zoals echte klantcorrecties of live crawls) ontbreken in de huidige repository; exact contract en adapter opgeleverd.

---

## 3. Pre-Experimentele Datasets en Splits

- **H5 Evaluatie:**
  - `synthetic_offline_benchmark`: 24 domeinen, 96 gerenderde pagina's (clean, flexbox-reversed, DOM-obfuscated, spatial-shift).
  - `external_reference_web`: Gestructureerde externe e-commerce/contact-templates (onafhankelijke DOM-bomen zonder annotatie-artefacten).
- **H2 Evaluatie:**
  - `genui_reviews_live`: Echte productiereviewsessies uit `.cache/genui-reviews.sqlite3` met persistente commando-historie.
  - `chronological_quarantine`: $t_{\text{support}} < t_{\text{query}}$, strikte tenantisolatie (`tenant_alpha` vs `tenant_beta`).
- **H10 Evaluatie:**
  - Echte ACRE-schemacontracten: [`ReviewInput`](file:///c:/Users/bernd/source/repos/acre/src/acre/reference_app/edge/review_contracts.py), product/contact entiteitenschema's, en relationele foreign key grafen.

---

## 4. Berekenings- en Resourceprotocol

- **Compute Lease:** Alle zware modelruns (EmbeddingGemma, GLiNER, inference-benchmarks) worden uitgevoerd onder de OS-coöperatieve compute lease (`scripts/research_track1/run_isolated.py`).
- **Cache Namespace:** `.cache/research-track1/followup/`.
- **Reproduceerbaarheid:** Vaste pseudo-random seeds (`42, 1337, 2026, 777, 9999`) voor sampling en bootstraps.
