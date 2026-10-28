# Production-readiness gates voor Track 1

Deze gate controleert of de drie kansrijkste onderdelen en de H12-keuzeroute genoeg bewijs hebben voor een beperkte, menselijke pilot.

```powershell
.venv/Scripts/python.exe research/track1_followup/run_production_readiness.py `
  --out research/track1_followup/production_readiness.json
```

De uitvoer is `READY_FOR_PILOT` alleen wanneer alle gates slagen. Ontbrekende data geeft `BLOCKED` en wordt niet vervangen door een schatting.

| Gate | Vereiste |
|---|---|
| H5 | Minimaal 8 onafhankelijk verkregen websites, alle records volledig geannoteerd |
| H2 | Verifieerbare handmatige correcties, tenant-gescheiden |
| H10 | 100% veilige resolutie en 0% premature uitvoering in de benchmark |
| H12 | Minimaal 100 gemeten scenario’s, token-tellingen en semantische permutatietest |

De huidige run hoort `BLOCKED` te zijn: H10 slaagt, maar H5, H2 en H12 missen nog productie-evidence.
