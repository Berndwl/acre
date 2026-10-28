# Opzet voor de twee open validaties

## H5: onafhankelijke websites

Gebruik een aparte lijst met websites of lokaal verkregen snapshots. Leg per site vast waarom de pagina binnen de test valt en laat een reviewer daarna de `annotations` invullen.

```powershell
.venv/Scripts/python.exe research/track1_followup/setup_external_web_pilot.py `
  --url https://example.org/page-a `
  --url https://example.net/page-b `
  --out research/track1_followup/external_web_samples.json
```

De runner schrijft HTML-snapshots en een JSON-bestand met DOM-nodes, bounding boxes en lege annotaties. Zonder annotaties is de status `ANNOTATION_REQUIRED`; de scorer hoort dan niet als resultaat te worden geïnterpreteerd.

## H12: live llama-server

Start een lokaal llama-server met de gewenste modelconfiguratie en controleer daarna de endpoint:

```powershell
.venv/Scripts/python.exe research/track1_followup/run_h12_live_measurement.py `
  --endpoint http://127.0.0.1:1237 `
  --limit 20 `
  --out research/track1_followup/h12_live_measurements.json
```

De runner stopt met `BLOCKED_SERVER` als de endpoint niet bereikbaar is. Bij succes worden volledige HTTP-verstreken tijd, server-gerapporteerde prompt-/decode-tokens, accuracy en kandidaatvolgorde-consistentie opgeslagen. De uitkomst wordt uitdrukkelijk als HTTP één-tokenmeting gelabeld; dit bewijst geen zero-decode runtime.

## Acceptatiepoorten

- H5: minimaal 8 onafhankelijke sites, sitegescheiden testgroepen, volledige annotaties en kandidaatrecall apart van rankingkwaliteit.
- H12: minimaal 100 testscenario’s, aparte kalibratieset per route, gemeten p95 en tokenaantallen, plus permutatietest zonder geschatte waarden.
- Ontbrekende websites, annotaties of server worden als blokkade gerapporteerd en niet vervangen door synthetische scores.
