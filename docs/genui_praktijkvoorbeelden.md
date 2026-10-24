# Praktijkvoorbeelden voor de GenUI-werkbank

Deze voorbeelden zijn op 21 oktober 2026 via de zichtbare in-app browser getest, met echte lokale EmbeddingGemma 2- en GLiNER-gewichten. Product- en contactvoorbeelden zijn fictief. Books to Scrape is een openbare scraping-testsite met demonstratieprijzen. Dit is een kleine praktijktest, geen onafhankelijke kwaliteitsbenchmark.

Open http://127.0.0.1:8012/genui/v2?mode=review en kies bij een bestaande controle **Nieuwe bron**. Laat **Taak- en schemaselectie** op **EmbeddingGemma 2 · gedeelde pipeline** staan.

## 1. Productgegevens voor een catalogus voorbereiden

Opdracht: `Haal productgegevens op en laat mij de juiste prijs kiezen.`

Brontype: Tekst. Extractieroute: Bronregels + JSON-LD.

```text
Product: ACRE Field Recorder
Merk: Northwind Audio
Artikelnummer: NW-FR-240
Prijs per stuk: € 19,95
Prijs per doos (6 stuks): € 119,70
Beschikbaarheid: Op voorraad
```

Getest resultaat: automatisch productschema, vijf velden, twee prijskandidaten en een gerichte keuzevraag. De stukprijs selecteren, de overige voorstellen bevestigen en afronden werkt. De interface toont daarna 5/5 beoordeelde velden en links naar resultaat-/trainingsrecordexport.

Gebruik: leveranciersinformatie voorbereiden voor een productcatalogus of PIM-import. Er is nog geen automatische koppeling naar een webshop of PIM; de export is JSON.

## 2. Contactgegevens uit een e-mailondertekening halen

Opdracht: `Haal de contactgegevens uit deze e-mailondertekening.`

```text
Met vriendelijke groet,
Noor van Dijk
Accountmanager bij Northwind Design
noor@example.org
+31 20 123 4567
```

Test dezelfde tekst met twee extractieroutes:

| Route | Waargenomen resultaat |
|---|---|
| Bronregels + JSON-LD | Alleen het e-mailadres gevonden; naam, telefoon en organisatie blijven ontbrekend. ACRE vraagt om aanvulling. |
| Bronregels + GLiNER2.5 | Naam, e-mailadres, telefoonnummer en organisatie alle vier correct als voorstellen gevonden, met bronfragmenten. |

In beide gevallen koos Gemma het contactschema. Bij GLiNER was de gemeten pipeline voor de eerste aanvraag circa 39,3 seconden inclusief model laden; de volgende aanvraag circa 697 ms. Dit zijn twee losse waarnemingen, geen latencyverdeling of algemene nauwkeurigheidsclaim.

Gebruik: gegevens uit tekstondertekeningen of gekopieerde contactpagina's klaarzetten voor een adresboek/CRM. Controleer en exporteer; er wordt geen CRM bijgewerkt en niemand wordt benaderd. Een afbeelding van een visitekaartje werkt nog niet.

## 3. Een openbare productpagina gecontroleerd uitlezen

Opdracht: `Haal productgegevens uit deze productpagina en laat mij de verkoopprijs controleren.`

Brontype: URL. Extractieroute: Bronregels + JSON-LD.

```text
https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html
```

Getest resultaat: titel, beschikbaarheid en twee bedragkandidaten gevonden. De productprijs is GBP 51.77; GBP 0.00 komt uit de regel met het btw-bedrag. De bronknop bij die tweede kandidaat markeert exact `Tax £0.00`. Merk en artikelnummer worden niet ingevuld. Na die velden expliciet over te slaan verschijnt de prijskeuze.

Dit toont zowel de waarde als de beperking van de flow: de werkbank maakt broncontrole mogelijk, maar de baseline begrijpt nog niet zelfstandig dat btw geen verkoopprijs is. Een UPC wordt hier niet automatisch als SKU overgenomen.

Gebruik: één bronrecord nalopen voor catalogusonderhoud of een leveranciersvergelijking. Batchcrawling, automatische periodieke monitoring, browserlogins en JavaScript-rendering zijn niet geïmplementeerd.

## 4. Door eerdere extracties zoeken

Open bij een controle **Bekijk graph & ACRE → Semantisch zoeken**.

Zoekvraag: `telefoonnummer`. Vink **Zoek ook in eerdere controles** aan en klik **Zoek**.

Getest resultaat: vanuit de productpagina werden telefoonnummers uit eerder opgeslagen contactextracties gevonden. Er werden in deze lokale test 64 geïndexeerde nodes doorzocht. De zes hoogste resultaten bevatten vijf telefoonvoorstellen en een naamvoorstel. Dit is zoeken op betekenis, geen exact veldfilter of volledige lijst van alle telefoonnummers.

Gebruik: eerder gevonden waarden en hun broncontext terugvinden, ook als de zoekterm niet letterlijk in de bron staat. Resultaten zijn nog niet ontdubbeld; een similarityscore bewijst geen juistheid.

## Wat nu bruikbaar is

- Gecontroleerde voorbereiding van product- en contactgegevens.
- Een bron, een modelvoorstel en een menselijke correctie uit elkaar houden.
- Bij twijfel een gerichte vraag tonen en de ACRE-run laten wachten.
- De opgebouwde gegevens lokaal op betekenis doorzoeken.
- Reviewrecords verzamelen voor latere foutanalyse en mogelijke training.

Facturen, supporttickets, algemene documentschema's, PDF/beeldextractie en automatische integraties vragen nog uitbreiding. De huidige werkbank is een lokale review- en extractieflow met twee ondersteunde schema's.
