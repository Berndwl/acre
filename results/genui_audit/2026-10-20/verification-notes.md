# Aanvullende verificatie

- Live API: 172 scenario's volledig uitgevoerd; volledige bewijsresponses in evidence.json.
- Browser: state-generatie, Mermaid DSL, Engelse rename, eigen grafiekdata, eigen takenlijst en afvinken van Bel klant gecontroleerd.
- Browserconsole na de Engelse rename: geen warning/error in de laatste tien opgevraagde meldingen.
- Bestaande compiler/model/validator-tests: 16 passed, 12 deselected, 7.04 seconden; compiler-tests.xml.
- Brede pytest-run met intent-aware-tests: gestopt wegens looptijd; geen afgerond suite-resultaat.
- Aanvullende pytest-run voor diagram, contextual semantics en multi-instance: gestopt wegens looptijd; focused-tests.log bevat alleen voortgang en is geen afgerond testresultaat.
- Alleen de bijbehorende pytest-processen zijn gestopt na controle van hun exacte commandoregels. De bestaande uvicorn-server is blijven draaien.
- Geen applicatiebroncode aangepast. Toegevoegd: auditrunner, rapport en bewijsbestanden.

De definitieve herhaling gebruikt reeds opgewarmde servercaches. Timing is geen gecontroleerde productiebenchmark.
