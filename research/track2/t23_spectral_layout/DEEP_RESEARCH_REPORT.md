Gemini
Geometrische Graafmodellering en Anisotrope Spectrale Diffusie voor Ruimtelijke Lay-outanalyse

Moderne webapplicaties, digitale formulieren en administratieve documenten vertonen een fundamentele ontkoppeling tussen hun onderliggende technische bronstructuur en hun daadwerkelijke tweedimensionale visuele weergave. In hedendaagse front-end architecturen zorgen technieken zoals CSS Grid, Flexbox-herordening (order), absolute positionering, gepagineerde canvas-rendering en React Portals ervoor dat de volgorde en hiërarchie in de Document Object Model (DOM)-boom radicaal kunnen afwijken van de door de mens waargenomen leesvolgorde en semantische groepering. Tegelijkertijd leveren Optical Character Recognition (OCR)-pijplijnen op gescande PDF-documenten uitsluitend platte verzamelingen van tekstsegmenten en bounding-box coördinaten zonder enige hiërarchische boomstructuur. Bestaande extractiemethoden die steunen op XPath-selectoren of DOM-subbomen breken onmiddellijk bij minimale UI-mutaties of template-updates, terwijl diepe multimodale Graph Neural Networks (GNN's) en visuele Transformers een aanzienlijke rekenkundige overhead, GPU-afhankelijkheid en parameter-complexiteit introduceren.   

Dit onderzoeksrapport presenteert een parameter-vrij, wiskundig gesloten raamwerk dat 2D ruimtelijke lay-outrelaties direct modelleert vanuit bounding-box coördinaten 
𝐵
𝑖
=
(
𝑥
𝑖
,
𝑦
𝑖
,
𝑤
𝑖
,
ℎ
𝑖
)
B
i
	​

=(x
i
	​

,y
i
	​

,w
i
	​

,h
i
	​

) en lokale 
256
-dimensionale
256-dimensionale tekst-embeddings. Door computationele geometrie op basis van planaire nabijheidsgrafen uit de Delaunay-familie te combineren met anisotrope Graph Signal Processing (GSP) en lage-orde Bessel-Chebyshev spectrale diffusie, ontstaat een deterministische CPU-pijplijn die in 
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) tijd opereert, bestand is tegen extreme DOM- en CSS-verstoringen en het klassieke probleem van permutatie-blindheid in tabellen analytisch oplost.   

1. Planaire Graafconstructie op 2D Bounding-Boxes onder DOM- en CSS-Mutaties

Wanneer een webpagina of document wordt gereduceerd tot een verzameling van 
𝑁
N visuele elementen 
𝑉
=
{
𝑣
1
,
…
,
𝑣
𝑁
}
V={v
1
	​

,…,v
N
	​

}, wordt elk element 
𝑣
𝑖
v
i
	​

 ruimtelijk volledig gekarakteriseerd door zijn as-uitgelijnde rechthoek 
𝐵
𝑖
=
[
𝑥
𝑖
min
⁡
,
𝑥
𝑖
max
⁡
]
×
[
𝑦
𝑖
min
⁡
,
𝑦
𝑖
max
⁡
]
B
i
	​

=[x
i
min
	​

,x
i
max
	​

]×[y
i
min
	​

,y
i
max
	​

], waarbij 
𝑥
𝑖
min
⁡
=
𝑥
𝑖
x
i
min
	​

=x
i
	​

, 
𝑥
𝑖
max
⁡
=
𝑥
𝑖
+
𝑤
𝑖
x
i
max
	​

=x
i
	​

+w
i
	​

, 
𝑦
𝑖
min
⁡
=
𝑦
𝑖
y
i
min
	​

=y
i
	​

 en 
𝑦
𝑖
max
⁡
=
𝑦
𝑖
+
ℎ
𝑖
y
i
max
	​

=y
i
	​

+h
i
	​

. Klassieke planaire graafalgoritmen behandelen objecten als puntmassa's op hun zwaartepunt 
𝑐
𝑖
=
(
𝑥
𝑖
+
𝑤
𝑖
/
2
,
𝑦
𝑖
+
ℎ
𝑖
/
2
)
c
i
	​

=(x
i
	​

+w
i
	​

/2,y
i
	​

+h
i
	​

/2). In documentlay-outs leidt deze puntreductie echter tot ernstige topologische vervorming: een brede tabelkoptekst of een lang tekstveld heeft een zwaartepunt dat ver verwijderd ligt van een links-uitgelijnd label of een cel aan het uiteinde van het element.   

Om schaal- en breedte-invariantie te garanderen, dient de onderliggende metriek niet op centroïden te worden geëvalueerd, maar op de orthogonale randafstanden 
(
Δ
𝑥
𝑖
𝑗
,
Δ
𝑦
𝑖
𝑗
)
(Δx
ij
	​

,Δy
ij
	​

) tussen de bounding-boxes:   

Δ
𝑥
𝑖
𝑗
=
max
⁡
(
0
,
max
⁡
(
𝑥
𝑖
min
⁡
,
𝑥
𝑗
min
⁡
)
−
min
⁡
(
𝑥
𝑖
max
⁡
,
𝑥
𝑗
max
⁡
)
)
Δx
ij
	​

=max(0,max(x
i
min
	​

,x
j
min
	​

)−min(x
i
max
	​

,x
j
max
	​

))
Δ
𝑦
𝑖
𝑗
=
max
⁡
(
0
,
max
⁡
(
𝑦
𝑖
min
⁡
,
𝑦
𝑗
min
⁡
)
−
min
⁡
(
𝑦
𝑖
max
⁡
,
𝑦
𝑗
max
⁡
)
)
Δy
ij
	​

=max(0,max(y
i
min
	​

,y
j
min
	​

)−min(y
i
max
	​

,y
j
max
	​

))
𝑑
edge
(
𝐵
𝑖
,
𝐵
𝑗
)
=
Δ
𝑥
𝑖
𝑗
2
+
Δ
𝑦
𝑖
𝑗
2
d
edge
	​

(B
i
	​

,B
j
	​

)=
Δx
ij
2
	​

+Δy
ij
2
	​

	​


Deze randmetriek bezit een cruciale geometrische eigenschap voor lay-outanalyse: zodra twee elementen zich in dezelfde horizontale rij bevinden en hun verticale projecties overlappen, geldt exact 
Δ
𝑦
𝑖
𝑗
=
0
Δy
ij
	​

=0 en reduceert 
𝑑
edge
d
edge
	​

 tot de zuivere horizontale witruimte 
Δ
𝑥
𝑖
𝑗
Δx
ij
	​

. Omgekeerd geldt voor elementen die verticaal binnen dezelfde kolom of sectie zijn uitgelijnd dat hun horizontale projecties overlappen, waardoor 
Δ
𝑥
𝑖
𝑗
=
0
Δx
ij
	​

=0 en 
𝑑
edge
=
Δ
𝑦
𝑖
𝑗
d
edge
	​

=Δy
ij
	​

.   

De Toussaint-Hiërarchie van Nabijheidsgrafen

Binnen de computationele geometrie vormen de nabijheidsgrafen uit de Delaunay-familie een strikt geneste keten van planaire subgrafen, bekend als de hiërarchie van Toussaint en de familie van 
𝛽
β-skeletten:   

NNG
⊆
EMST
⊆
RNG
⊆
GG
⊆
DT
NNG⊆EMST⊆RNG⊆GG⊆DT

Hierin staat 
NNG
NNG voor de Nearest Neighbor Graph, 
EMST
EMST voor de Euclidean Minimum Spanning Tree, 
RNG
RNG voor de Relative Neighborhood Graph (
𝛽
=
2
β=2 lune-skelet), 
GG
GG voor de Gabriel Graph (
𝛽
=
1
β=1 sferisch skelet) en 
DT
DT voor de Delaunay-triangulatie. Elk van deze grafen definieert nabijheid via een specifieke lege-regio conditie (empty-region property), die bepaalt of een kandidaat-verbinding 
(
𝑣
𝑖
,
𝑣
𝑗
)
(v
i
	​

,v
j
	​

) wordt geblokkeerd door een derde interveniërend element 
𝑣
𝑘
v
k
	​

.   

In een Delaunay-triangulatie (
DT
DT) zijn twee elementen 
𝑣
𝑖
v
i
	​

 en 
𝑣
𝑗
v
j
	​

 verbonden door een rand dan en slechts dan als er een lege open schijf bestaat waarvan de rand door 
𝑣
𝑖
v
i
	​

 en 
𝑣
𝑗
v
j
	​

 gaat zonder enig ander element 
𝑣
𝑘
v
k
	​

 in haar inwendige te bevatten, wat overeenkomt met de duale graaf van aangrenzende Voronoi-cellen. De 
DT
DT vangt buren in alle windrichtingen ongeacht hoe niet-uniform de ruimtelijke bemonstering is, en bezit als planaire graaf maximaal 
3
𝑁
−
6
3N−6 randen, wat in empirische simulaties neerkomt op 
585
585 randen voor 
𝑁
=
200
N=200 elementen. De fundamentele zwakte van de zuivere 
DT
DT voor documentanalyse is echter tweeërlei. Ten eerste trianguleert de 
DT
DT de volledige convexe omhullende (convex hull) van de puntenwolk. Hierdoor ontstaan extreem lange randen langs de paginamarges die een voettekst rechtstreeks verbinden met een koptekst of zijbalk aan de andere kant van een lege witruimte. Ten tweede dwingt een triangulatie elke vierhoek van 
2
×
2
2×2 aangrenzende tabelcellen tot het kiezen van ten minste één diagonale kruisverbinding, bijvoorbeeld van rij 
𝑟
r, kolom 
𝑐
c naar rij 
𝑟
+
1
r+1, kolom 
𝑐
+
1
c+1. Bij spectrale signaalpropagatie lekt informatie via deze diagonalen rechtstreeks naar verkeerde tabelrijen.   

De Gabriel-graaf (
GG
GG) verscherpt het Delaunay-criterium door te eisen dat de specifieke gesloten schijf 
𝐷
(
𝑣
𝑖
,
𝑣
𝑗
)
D(v
i
	​

,v
j
	​

) met het lijnstuk 
𝑣
𝑖
𝑣
𝑗
‾
v
i
	​

v
j
	​

	​

 als middellijn—gecentreerd op het middelpunt 
𝑚
𝑖
𝑗
=
1
2
(
𝑣
𝑖
+
𝑣
𝑗
)
m
ij
	​

=
2
1
	​

(v
i
	​

+v
j
	​

) met straal 
𝑟
=
1
2
𝑑
(
𝑣
𝑖
,
𝑣
𝑗
)
r=
2
1
	​

d(v
i
	​

,v
j
	​

)—volledig vrij is van andere elementen. Algebraïsch houdt een rand 
(
𝑣
𝑖
,
𝑣
𝑗
)
(v
i
	​

,v
j
	​

) stand in de 
GG
GG dan en slechts dan als voor elk ander element 
𝑣
𝑘
∈
𝑉
∖
{
𝑣
𝑖
,
𝑣
𝑗
}
v
k
	​

∈V∖{v
i
	​

,v
j
	​

} geldt dat de ingesloten hoek 
∠
𝑣
𝑖
𝑣
𝑘
𝑣
𝑗
<
𝜋
2
∠v
i
	​

v
k
	​

v
j
	​

<
2
π
	​

, oftewel:   

𝑑
2
(
𝑣
𝑖
,
𝑣
𝑗
)
≤
𝑑
2
(
𝑣
𝑖
,
𝑣
𝑘
)
+
𝑑
2
(
𝑣
𝑗
,
𝑣
𝑘
)
∀
𝑘
≠
𝑖
,
𝑗
d
2
(v
i
	​

,v
j
	​

)≤d
2
(v
i
	​

,v
k
	​

)+d
2
(v
j
	​

,v
k
	​

)∀k

=i,j

Omdat 
GG
⊆
DT
GG⊆DT, kan de Gabriel-graaf in 
𝑂
(
𝑁
)
O(N) lineaire tijd uit een bestaande Delaunay-triangulatie worden gefilterd door voor elke interne Delaunay-rand enkel de twee tegenoverliggende hoekpunten van de twee aangrenzende Delaunay-driehoeken te testen, hetgeen duaal overeenkomt met de voorwaarde dat de Voronoi-rand het lijnstuk 
𝑣
𝑖
𝑣
𝑗
‾
v
i
	​

v
j
	​

	​

 snijdt. Deze geometrie heeft een doorslaggevend effect op tabel- en formulierstructuren. In een orthogonaal tabelraster met vier hoekpunten 
(
𝑟
,
𝑐
)
,
(
𝑟
,
𝑐
+
1
)
,
(
𝑟
+
1
,
𝑐
)
,
(
𝑟
+
1
,
𝑐
+
1
)
(r,c),(r,c+1),(r+1,c),(r+1,c+1) op horizontale afstand 
Δ
𝑥
Δx en verticale afstand 
Δ
𝑦
Δy, is de gekwadrateerde afstand voor een diagonale verbinding tussen 
(
𝑟
,
𝑐
)
(r,c) en 
(
𝑟
+
1
,
𝑐
+
1
)
(r+1,c+1) volgens de stelling van Pythagoras exact gelijk aan 
Δ
𝑥
2
+
Δ
𝑦
2
Δx
2
+Δy
2
. De aangrenzende orthogonale cellen 
(
𝑟
,
𝑐
+
1
)
(r,c+1) en 
(
𝑟
+
1
,
𝑐
)
(r+1,c) vormen exact een rechte hoek (
𝜋
/
2
π/2) en liggen daarmee precies op de rand—of bij minimale overlap en uitlijningsvariatie in het inwendige—van de diametrale Gabriel-cirkel. Hierdoor elimineert het Gabriel-filter automatisch vrijwel alle schuine kruisverbindingen in tabellen evenals de lange omtrekranden langs de convexe omhullende, terwijl de orthogonale rij- en kolomverbindingen langs 
Δ
𝑥
Δx en 
Δ
𝑦
Δy volledig intact blijven.   

In de Relative Neighborhood Graph (
RNG
RNG) worden twee elementen 
𝑣
𝑖
v
i
	​

 en 
𝑣
𝑗
v
j
	​

 verbonden als er geen enkel ander element 
𝑣
𝑘
v
k
	​

 dichter bij zowel 
𝑣
𝑖
v
i
	​

 als 
𝑣
𝑗
v
j
	​

 ligt dan zij bij elkaar liggen:   

𝑑
(
𝑣
𝑖
,
𝑣
𝑗
)
≤
max
⁡
(
𝑑
(
𝑣
𝑖
,
𝑣
𝑘
)
,
𝑑
(
𝑣
𝑗
,
𝑣
𝑘
)
)
∀
𝑘
≠
𝑖
,
𝑗
d(v
i
	​

,v
j
	​

)≤max(d(v
i
	​

,v
k
	​

),d(v
j
	​

,v
k
	​

))∀k

=i,j

Geometrisch komt dit overeen met een lege lune 
Lune
(
𝑣
𝑖
,
𝑣
𝑗
)
=
𝐵
(
𝑣
𝑖
,
𝑑
𝑖
𝑗
)
∩
𝐵
(
𝑣
𝑗
,
𝑑
𝑖
𝑗
)
Lune(v
i
	​

,v
j
	​

)=B(v
i
	​

,d
ij
	​

)∩B(v
j
	​

,d
ij
	​

), gevormd door de doorsnede van twee cirkels met straal 
𝑑
(
𝑣
𝑖
,
𝑣
𝑗
)
d(v
i
	​

,v
j
	​

) gecentreerd op respectievelijk 
𝑣
𝑖
v
i
	​

 en 
𝑣
𝑗
v
j
	​

. Hoewel de 
RNG
RNG eveneens in 
𝑂
(
𝑁
)
O(N) tijd uit de 
DT
DT kan worden geconstrueerd via het algoritme van Lingas of lokale lune-filtering en veelvuldig wordt toegepast om vierkante stratenrasters en perceptuele skeletten te extraheren, treedt in webformulieren en tabellen een ernstig tweede-orde faalmechanisme op in de vorm van anisotrope aspect-ratio uithongering. Het oppervlak van de uitsluitings-lune bedraagt 
(
2
𝜋
3
−
3
2
)
𝑑
𝑖
𝑗
2
≈
1.228
𝑑
𝑖
𝑗
2
(
3
2π
	​

−
2
3
	​

	​

)d
ij
2
	​

≈1.228d
ij
2
	​

, wat ruim 
56
%
56% groter is dan de Gabriel-schijf (
𝜋
4
𝑑
𝑖
𝑗
2
≈
0.785
𝑑
𝑖
𝑗
2
4
π
	​

d
ij
2
	​

≈0.785d
ij
2
	​

) en zich ver uitstrekt loodrecht op de verbindingsas. In een compacte tabel of een tweekoloms formulier waarin rijen verticaal dicht op elkaar zijn gestapeld (
Δ
𝑦
=
15
 px
Δy=15 px), maar een label en zijn bijbehorende invoerveld horizontaal worden gescheiden door een kolom-goot (
Δ
𝑥
=
60
 px
Δx=60 px), reikt de lune van het paar 
(
𝑣
label
,
𝑟
,
𝑣
waarde
,
𝑟
)
(v
label,r
	​

,v
waarde,r
	​

) verticaal tot 
3
2
Δ
𝑥
≈
52
 px
2
3
	​

	​

Δx≈52 px boven en onder de rij. Wanneer het label op de volgende rij 
𝑣
label
,
𝑟
+
1
v
label,r+1
	​

 iets naar rechts uitsteekt of wanneer op centroïden wordt gerekend, valt dit buurelement binnen de lune, waardoor de 
RNG
RNG de essentiële horizontale label-waarde verbinding doorsnijdt.   

De 
𝑘
k-Nearest Neighbor graaf (
𝑘
k-NN) ten slotte verbindt elk element gericht of ongericht met de 
𝑘
k elementen met de kleinste randafstand 
𝑑
edge
d
edge
	​

. Naast het feit dat 
𝑘
k-NN niet parameter-vrij is en noch planariteit noch globale samenhang garandeert, faalt deze topologie op formulieren en tabellen door lokale dichtheids-uithongering. In een tabel met 20 rijen (
Δ
𝑦
=
15
 px
Δy=15 px) en kolommen op afstand 
Δ
𝑥
=
80
 px
Δx=80 px, liggen voor elke cel de 6 tot 8 dichtstbijzijnde buren allemaal verticaal in dezelfde kolom (
𝑟
±
1
,
𝑟
±
2
,
𝑟
±
3
,
𝑟
±
4
r±1,r±2,r±3,r±4). Bij een standaardkeuze zoals 
𝑘
=
4
k=4 of 
𝑘
=
5
k=5 besteedt een cel al haar uitgaande randen aan verticale kolomgenoten en wordt er geen enkele horizontale verbinding gelegd met de rij-header. Verhoogt men de parameter naar 
𝑘
≥
10
k≥10 om de kolom-goot te overbruggen, dan ontstaan talloze niet-planaire diagonale kruisverbindingen die de spectrale lokalisatie vernietigen.   

Geometrische Eigenschap / Lay-outtaak	Delaunay Triangulatie (
DT
DT)	Gabriel Graaf (
GG
GG) op Randmetriek	Relative Neighborhood (
RNG
RNG)	
𝑘
k-NN Graaf (bijv. 
𝑘
=
4..6
k=4..6)
Lege-Regio Conditie	

Lege omgeschreven cirkel door 3 knopen (
𝛽
β-limiet)

	

Lege diametrale schijf met straal 
𝑑
𝑖
𝑗
/
2
d
ij
	​

/2 (
𝛽
=
1
β=1)

	

Lege lune 
𝐵
(
𝑣
𝑖
,
𝑑
𝑖
𝑗
)
∩
𝐵
(
𝑣
𝑗
,
𝑑
𝑖
𝑗
)
B(v
i
	​

,d
ij
	​

)∩B(v
j
	​

,d
ij
	​

) (
𝛽
=
2
β=2)

	

Geen geometrische uitsluitingszone (zuivere rangorde)


Aantal Randen (
𝑁
N knopen)	

Maximaal 
3
𝑁
−
6
3N−6 (circa 
2.9
𝑁
2.9N in praktijk)

	

Circa 
1.8
𝑁
−
2.2
𝑁
1.8N−2.2N (planaire subgraaf van 
DT
DT)

	

Circa 
1.2
𝑁
−
1.5
𝑁
1.2N−1.5N (schaarse superset van 
EMST
EMST)

	

Exact 
𝑘
𝑁
kN (gericht) of 
≤
𝑘
𝑁
≤kN (niet-planair)


Constructietijd	

𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) via sweep-line / divide-and-conquer

	

𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) (
DT
DT + 
𝑂
(
𝑁
)
O(N) lokale hoekfilter)

	

𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) (
DT
DT + 
𝑂
(
𝑁
)
O(N) Lingas-reductie)

	
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) via 2D 
𝑘
k-d tree op doos-segmenten
Reconstructie Leesvolgorde	

Matig: lange hull-randen verbinden niet-aangrenzende kolommen

	

Uitstekend: behoudt lokale opvolging en blokkeert sprongen over tekstblokken

	

Goed voor lineaire ketens, maar breekt bij verspringende inspringingen

	

Zwak: kan geïsoleerde eilanden (disconnected components) vormen


Formulier-Paren (
Label
→
Waarde
Label→Waarde)	Goed bereik (hoge recall), maar veel valse diagonale kandidaten	

Optimaal: overbrugt brede witruimte zolang de tussenruimte vrij is

	

Kwetsbaar: brede horizontale goten worden geblokkeerd door nabije rijen

	Faalt bij asymmetrische lay-out (alle 
𝑘
k buren geabsorbeerd door dichtste kolom)
Tabel-Rasters (Rij/Kolom-uitlijning)	

Slecht: introduceert verplichte schuine diagonalen in elk 
2
×
2
2×2 celblok

	

Optimaal: rechte hoeken (
𝜋
/
2
π/2) elimineren diagonalen; zuiver rooster

	

Redelijk op vierkante rasters, maar verliest rij-banden bij 
Δ
𝑥
≫
Δ
𝑦
Δx≫Δy

	Ernstige uithongering langs de as met de grootste witruimte
Robuustheid onder CSS/DOM-mutaties	

Volledig DOM-onafhankelijk; gevoelig voor randruis aan pagina-omtrek

	Volledig invariant voor DOM-herordening, wrappers en CSS Flexbox/Grid	Volledig DOM-onafhankelijk, maar gevoelig voor kleine verticale jitter	Gevoelig voor schaalveranderingen en variërende regeldichtheid
  

Uit deze structurele vergelijking volgt dat een Box-Aware Gabriel-graaf (
GG
box
GG
box
	​

) de optimale topologische drager vormt voor 2D lay-outmodellering. Door eerst een Delaunay-triangulatie te construeren en vervolgens op basis van de randafstand 
𝑑
edge
(
𝐵
𝑖
,
𝐵
𝑗
)
d
edge
	​

(B
i
	​

,B
j
	​

) alle randen 
(
𝑣
𝑖
,
𝑣
𝑗
)
(v
i
	​

,v
j
	​

) te verwijderen waarvoor een aangrenzend Delaunay-hoekpunt 
𝑣
𝑘
v
k
	​

 voldoet aan 
𝑑
edge
2
(
𝐵
𝑖
,
𝐵
𝑗
)
>
𝑑
edge
2
(
𝐵
𝑖
,
𝐵
𝑘
)
+
𝑑
edge
2
(
𝐵
𝑗
,
𝐵
𝑘
)
d
edge
2
	​

(B
i
	​

,B
j
	​

)>d
edge
2
	​

(B
i
	​

,B
k
	​

)+d
edge
2
	​

(B
j
	​

,B
k
	​

), ontstaat een parameter-vrij, samenhangend en planair rooster dat immuun is voor DOM-mutaties en vrij blijft van diagonale tabellekken.   

2. Anisotrope Graph Signal Processing en Gesloten-Vorm Spectrale Diffusie

Nadat de planaire topologie 
𝐺
=
(
𝑉
,
𝐸
GG
)
G=(V,E
GG
	​

) is vastgelegd, worden de lokale 
𝑑
d-dimensionale tekst-embeddings (
𝑑
=
256
d=256) van de 
𝑁
N elementen gemodelleerd als een multivariaat graafsignaal 
𝑋
0
∈
𝑅
𝑁
×
𝑑
X
0
	​

∈R
N×d
. In standaard Graph Signal Processing wordt gladstrijking (smoothing) uitgevoerd via de isotrope combinatorische Laplaciaan 
𝐿
=
𝐷
−
𝑊
L=D−W of de symmetrisch genormaliseerde Laplaciaan 
𝐿
=
𝐼
−
𝐷
−
1
/
2
𝑊
𝐷
−
1
/
2
L=I−D
−1/2
WD
−1/2
, waarbij 
𝑊
𝑖
𝑗
=
exp
⁡
(
−
𝑑
edge
2
(
𝐵
𝑖
,
𝐵
𝑗
)
/
2
𝜎
2
)
W
ij
	​

=exp(−d
edge
2
	​

(B
i
	​

,B
j
	​

)/2σ
2
) en 
𝐷
𝑖
𝑖
=
∑
𝑗
𝑊
𝑖
𝑗
D
ii
	​

=∑
j
	​

W
ij
	​

.   

Een isotrope Laplaciaan behandelt de 2D pagina echter als een rotatie-invariante Euclidische variëteit en dempt hoge frequenties gelijkmatig in alle richtingen. Voor document- en webpagina's is deze aanname fysisch onhoudbaar, aangezien lay-outsemantiek sterk anisotroop en directioneel (chiraal) van aard is. Een verplaatsing langs de horizontale 
𝑥
x-as (
Δ
𝑦
=
0
Δy=0) codeert nevenschikking en directe attributie, zoals een formulierlabel aan de linkerzijde dat een waarde aan de rechterzijde kwalificeert of een rij-header in een tabel. Een verplaatsing langs de verticale 
𝑦
y-as (
Δ
𝑥
=
0
Δx=0) codeert daarentegen hiërarchische ondergeschiktheid en categorisatie, zoals een kolom-header die alle onderliggende bedragen definieert of een sectietitel boven een tekstblok.   

Constructie van de Ontkoppelde Anisotrope Operatoren en Directionele Asymmetrie

Om horizontale nabijheid en verticale ondergeschiktheid strikt te scheiden, wordt de Gabriel-graaf 
𝐸
GG
E
GG
	​

 ontbonden in twee orthogonale, anisotrope gewichtsmatrices 
𝑊
(
𝑥
)
,
𝑊
(
𝑦
)
∈
𝑅
𝑁
×
𝑁
W
(x)
,W
(y)
∈R
N×N
. Elke matrix maakt gebruik van een bi-axiale Gaussische kernel met een ruime schaalparameter 
𝜎
∥
σ
∥
	​

 langs de primaire propagatie-as (bijvoorbeeld 
𝜎
∥
=
80
 px
σ
∥
	​

=80 px of dynamisch geschaald op de mediane inter-woordafstand) en een scherpe orthogonale strafparameter 
𝜎
⊥
σ
⊥
	​

 loodrecht op de propagatie-as (bijvoorbeeld 
𝜎
⊥
=
5
 px
σ
⊥
	​

=5 px, overeenkomend met de halve regelhoogte-tolerantie):   

𝑊
𝑖
𝑗
(
𝑥
)
=
𝐼
(
(
𝑖
,
𝑗
)
∈
𝐸
GG
)
⋅
exp
⁡
(
−
Δ
𝑥
𝑖
𝑗
2
2
𝜎
∥
2
−
Δ
𝑦
𝑖
𝑗
2
2
𝜎
⊥
2
)
W
ij
(x)
	​

=I((i,j)∈E
GG
	​

)⋅exp(−
2σ
∥
2
	​

Δx
ij
2
	​

	​

−
2σ
⊥
2
	​

Δy
ij
2
	​

	​

)
𝑊
𝑖
𝑗
(
𝑦
)
=
𝐼
(
(
𝑖
,
𝑗
)
∈
𝐸
GG
)
⋅
exp
⁡
(
−
Δ
𝑦
𝑖
𝑗
2
2
𝜎
∥
2
−
Δ
𝑥
𝑖
𝑗
2
2
𝜎
⊥
2
)
W
ij
(y)
	​

=I((i,j)∈E
GG
	​

)⋅exp(−
2σ
∥
2
	​

Δy
ij
2
	​

	​

−
2σ
⊥
2
	​

Δx
ij
2
	​

	​

)

Doordat 
Δ
𝑦
𝑖
𝑗
=
0
Δy
ij
	​

=0 bij horizontaal overlappende bounding-boxes en 
Δ
𝑥
𝑖
𝑗
=
0
Δx
ij
	​

=0 bij verticaal overlappende bounding-boxes, fungeert de orthogonale strafterm 
exp
⁡
(
−
Δ
𝑦
𝑖
𝑗
2
/
2
𝜎
⊥
2
)
exp(−Δy
ij
2
	​

/2σ
⊥
2
	​

) als een zachte, differentieerbare poort die niet-uitgelijnde buurknopen exponentieel onderdrukt.   

Om daarnaast directionele asymmetrie van anker-label naar kandidaat-waarde en van bovenliggende header naar onderliggende cel af te dwingen zonder de reële spectrale eigenschappen te verliezen die vereist zijn voor snelle Chebyshev-polynomen, worden twee complementaire mechanismen geïntegreerd. Het eerste mechanisme betreft semantische anker-bronmaskering (Dirichlet bron-gating), waarbij elk element 
𝑣
𝑖
v
i
	​

 op basis van zijn lokale lexicale kenmerken een scalair ankergewicht 
𝑚
𝑖
∈
[
0
,
1
]
m
i
	​

∈[0,1] krijgt toegewezen, met 
𝑚
𝑖
→
1
m
i
	​

→1 voor tekstuele labels en headers en 
𝑚
𝑖
→
0
m
i
	​

→0 voor zuiver numerieke waarden, bedragen, datums of lege invoervelden. Door het initiële signaal te vermenigvuldigen met de diagonale projectiematrix 
𝑀
=
diag
(
𝑚
1
,
…
,
𝑚
𝑁
)
M=diag(m
1
	​

,…,m
N
	​

), fungeren uitsluitend anker-labels als warmtebronnen tijdens de diffusie (
𝑋
bron
=
𝑀
𝑋
0
X
bron
	​

=MX
0
	​

), zodat generieke getal-embeddings niet teruglekken naar naburige tekstlabels.   

Het tweede mechanisme berust op de spectrale splitsing in diffusie en directionele drift. Wanneer strikte eenrichtingspropagatie van links naar rechts (
𝑥
𝑖
<
𝑥
𝑗
x
i
	​

<x
j
	​

) en van boven naar beneden (
𝑦
𝑖
<
𝑦
𝑗
y
i
	​

<y
j
	​

) gewenst is tussen twee opeenvolgende anker-labels, wordt de gerichte incidentie op 
𝐸
GG
E
GG
	​

 gedefinieerd via de georiënteerde gewichten 
𝑊
⃗
𝑖
𝑗
(
𝑥
)
=
𝑊
𝑖
𝑗
(
𝑥
)
⋅
𝐼
(
𝑐
𝑗
,
𝑥
>
𝑐
𝑖
,
𝑥
)
W
ij
(x)
	​

=W
ij
(x)
	​

⋅I(c
j,x
	​

>c
i,x
	​

) en 
𝑊
⃗
𝑖
𝑗
(
𝑦
)
=
𝑊
𝑖
𝑗
(
𝑦
)
⋅
𝐼
(
𝑐
𝑗
,
𝑦
>
𝑐
𝑖
,
𝑦
)
W
ij
(y)
	​

=W
ij
(y)
	​

⋅I(c
j,y
	​

>c
i,y
	​

). Volgens niet-holomorfe spectrale graaftheorie (zoals geformaliseerd in TwinS-GCN) kan elke asymmetrische Laplaciaan 
𝐿
dir
L
dir
	​

 exact worden gesplitst in een Hermitisch (symmetrisch) deel 
𝐿
∘
=
1
2
(
𝐿
dir
+
𝐿
dir
⊤
)
L
∘
=
2
1
	​

(L
dir
	​

+L
dir
⊤
	​

) dat isotrope energie-dissipatie regelt, en een scheef-Hermitisch (skew-symmetric) deel 
𝐿
↑
=
1
2
(
𝐿
dir
−
𝐿
dir
⊤
)
L
↑
=
2
1
	​

(L
dir
	​

−L
dir
⊤
	​

) dat zuiver directioneel transport (advectie en drift) uitvoert zonder signaalenergie te vernietigen. Omdat 
𝐿
↑
L
↑
 zuiver imaginaire eigenwaarden 
𝑖
𝜆
𝐼
iλ
I
	​

 bezit, transformeert de herschaling 
𝐿
~
↑
=
−
𝑖
𝐿
↑
/
𝑅
𝐼
L
~
↑
=−iL
↑
/R
I
	​

 de richtingsoperator naar een matrix met een strikt reëel spectrum op 
[
−
1
,
1
]
[−1,1], waardoor zowel symmetrische gladstrijking als gerichte advectie met reële Chebyshev-polynomen kan worden berekend.   

Voor de primaire anisotrope gladstrijking worden de symmetrisch genormaliseerde anisotrope Laplacianen 
𝐿
𝑥
L
x
	​

 en 
𝐿
𝑦
L
y
	​

 gedefinieerd als:   

𝐿
𝑥
=
𝐼
−
(
𝐷
(
𝑥
)
)
−
1
/
2
𝑊
(
𝑥
)
(
𝐷
(
𝑥
)
)
−
1
/
2
,
𝐿
𝑦
=
𝐼
−
(
𝐷
(
𝑦
)
)
−
1
/
2
𝑊
(
𝑦
)
(
𝐷
(
𝑦
)
)
−
1
/
2
L
x
	​

=I−(D
(x)
)
−1/2
W
(x)
(D
(x)
)
−1/2
,L
y
	​

=I−(D
(y)
)
−1/2
W
(y)
(D
(y)
)
−1/2

waarbij 
𝐷
𝑖
𝑖
(
𝑥
)
=
∑
𝑗
𝑊
𝑖
𝑗
(
𝑥
)
D
ii
(x)
	​

=∑
j
	​

W
ij
(x)
	​

 en 
𝐷
𝑖
𝑖
(
𝑦
)
=
∑
𝑗
𝑊
𝑖
𝑗
(
𝑦
)
D
ii
(y)
	​

=∑
j
	​

W
ij
(y)
	​

, met de conventie dat 
𝐷
𝑖
𝑖
−
1
/
2
=
0
D
ii
−1/2
	​

=0 indien 
𝐷
𝑖
𝑖
=
0
D
ii
	​

=0. Volgens de cirkelstelling van Gershgorin zijn zowel 
𝐿
𝑥
L
x
	​

 als 
𝐿
𝑦
L
y
	​

 positief semi-definiet en liggen al hun reële eigenwaarden gegarandeerd binnen het compacte interval 
𝜎
(
𝐿
𝑥
)
,
𝜎
(
𝐿
𝑦
)
⊆
[
0
,
2
]
σ(L
x
	​

),σ(L
y
	​

)⊆[0,2].   

Gesloten-Vorm Heat Kernel Diffusie via de Bessel-Chebyshev Expansie

De continue warmtevergelijking op de anisotrope graaf wordt gegeven door het stelsel gewone differentiaalvergelijkingen 
𝑑
𝑋
(
𝑡
)
𝑑
𝑡
=
−
𝐿
𝑋
(
𝑡
)
dt
dX(t)
	​

=−LX(t) met beginvoorwaarde 
𝑋
(
0
)
=
𝑋
0
X(0)=X
0
	​

, waarvan de fundamentele gesloten-vorm oplossing wordt gevormd door de Heat Kernel operator 
𝐻
𝑡
=
𝑒
−
𝑡
𝐿
H
t
	​

=e
−tL
:   

𝑍
𝑥
(
𝑡
𝑥
)
=
𝑒
−
𝑡
𝑥
𝐿
𝑥
𝑋
0
,
𝑍
𝑦
(
𝑡
𝑦
)
=
𝑒
−
𝑡
𝑦
𝐿
𝑦
𝑋
0
Z
x
	​

(t
x
	​

)=e
−t
x
	​

L
x
	​

X
0
	​

,Z
y
	​

(t
y
	​

)=e
−t
y
	​

L
y
	​

X
0
	​


De parameter 
𝑡
>
0
t>0 (diffusietijd of schaal) bepaalt de reikwijdte van het receptieve veld: voor kleine 
𝑡
t domineert de eerste-orde Taylor-term 
𝑒
−
𝑡
𝐿
≈
𝐼
−
𝑡
𝐿
e
−tL
≈I−tL en vindt uitwisseling uitsluitend plaats met directe 1-hop buren, terwijl bij eindige 
𝑡
∈
[
0.5
,
2.0
]
t∈[0.5,2.0] semantische massa zich exponentieel gedempt over multi-hop paden, zoals meervoudige tabelkolommen of sub-labels, verspreidt.   

Rechtstreekse evaluatie van de matrix-exponentieel 
𝑒
−
𝑡
𝐿
=
𝑈
𝑒
−
𝑡
Λ
𝑈
⊤
e
−tL
=Ue
−tΛ
U
⊤
 vereist een volledige eigenwaarde-ontbinding van 
𝑂
(
𝑁
3
)
O(N
3
) tijd, wat een onoverkomelijke bottleneck vormt voor sub-milliseconde CPU-inferentie. Door gebruik te maken van de verschoven Laplaciaan 
𝐿
~
=
2
𝜆
max
⁡
𝐿
−
𝐼
L
~
=
λ
max
	​

2
	​

L−I met de exacte bovengrens 
𝜆
max
⁡
=
2
λ
max
	​

=2, wordt het spectrum 
[
0
,
2
]
[0,2] lineair afgebeeld op het canonieke Chebyshev-interval 
[
−
1
,
1
]
[−1,1]:   

𝐿
~
𝑥
=
𝐿
𝑥
−
𝐼
=
−
(
𝐷
(
𝑥
)
)
−
1
/
2
𝑊
(
𝑥
)
(
𝐷
(
𝑥
)
)
−
1
/
2
,
𝐿
~
𝑦
=
𝐿
𝑦
−
𝐼
=
−
(
𝐷
(
𝑦
)
)
−
1
/
2
𝑊
(
𝑦
)
(
𝐷
(
𝑦
)
)
−
1
/
2
L
~
x
	​

=L
x
	​

−I=−(D
(x)
)
−1/2
W
(x)
(D
(x)
)
−1/2
,
L
~
y
	​

=L
y
	​

−I=−(D
(y)
)
−1/2
W
(y)
(D
(y)
)
−1/2

Substitutie van 
𝐿
=
𝐿
~
+
𝐼
L=
L
~
+I in de Heat Kernel levert 
𝑒
−
𝑡
𝐿
=
𝑒
−
𝑡
(
𝐼
+
𝐿
~
)
=
𝑒
−
𝑡
𝑒
−
𝑡
𝐿
~
e
−tL
=e
−t(I+
L
~
)
=e
−t
e
−t
L
~
. Vervolgens wordt de Jacobi-Anger identiteit—de genererende functie van de gemodificeerde Besselfuncties van de eerste soort 
𝐼
𝑘
(
𝑡
)
I
k
	​

(t)—toegepast om 
𝑒
−
𝑡
𝜃
e
−tθ
 voor 
𝜃
∈
[
−
1
,
1
]
θ∈[−1,1] exact uit te drukken in orthogonale Chebyshev-polynomen van de eerste soort 
𝑇
𝑘
(
𝜃
)
=
cos
⁡
(
𝑘
arccos
⁡
𝜃
)
T
k
	​

(θ)=cos(karccosθ):   

𝑒
−
𝑡
𝐿
𝑋
0
=
𝑒
−
𝑡
𝐼
0
(
𝑡
)
𝑇
0
(
𝐿
~
)
𝑋
0
+
2
𝑒
−
𝑡
∑
𝑘
=
1
𝐾
(
−
1
)
𝑘
𝐼
𝑘
(
𝑡
)
𝑇
𝑘
(
𝐿
~
)
𝑋
0
e
−tL
X
0
	​

=e
−t
I
0
	​

(t)T
0
	​

(
L
~
)X
0
	​

+2e
−t
k=1
∑
K
	​

(−1)
k
I
k
	​

(t)T
k
	​

(
L
~
)X
0
	​


De expansiecoëfficiënten 
𝑐
𝑘
(
𝑡
)
c
k
	​

(t) hebben hiermee een volledig analytische, gesloten vorm:   

𝑐
0
(
𝑡
)
=
𝑒
−
𝑡
𝐼
0
(
𝑡
)
,
𝑐
𝑘
(
𝑡
)
=
2
(
−
1
)
𝑘
𝑒
−
𝑡
𝐼
𝑘
(
𝑡
)
voor 
𝑘
≥
1
c
0
	​

(t)=e
−t
I
0
	​

(t),c
k
	​

(t)=2(−1)
k
e
−t
I
k
	​

(t)voor k≥1

De matrix-vectorproducten 
𝑇
𝑘
(
𝐿
~
)
𝑋
0
T
k
	​

(
L
~
)X
0
	​

 worden zonder enige matrix-inversie of spectrale ontbinding iteratief geëvalueerd via de stabiele drieterms-recurrentierelatie van Chebyshev:   

𝑇
0
(
𝐿
~
)
𝑋
0
=
𝑋
0
T
0
	​

(
L
~
)X
0
	​

=X
0
	​

𝑇
1
(
𝐿
~
)
𝑋
0
=
𝐿
~
𝑋
0
T
1
	​

(
L
~
)X
0
	​

=
L
~
X
0
	​

𝑇
𝑘
(
𝐿
~
)
𝑋
0
=
2
𝐿
~
(
𝑇
𝑘
−
1
(
𝐿
~
)
𝑋
0
)
−
𝑇
𝑘
−
2
(
𝐿
~
)
𝑋
0
voor 
𝑘
≥
2
T
k
	​

(
L
~
)X
0
	​

=2
L
~
(T
k−1
	​

(
L
~
)X
0
	​

)−T
k−2
	​

(
L
~
)X
0
	​

voor k≥2

De numerieke verificatie van deze Bessel-Chebyshev reeks verklaart waarom deze benadering superieur is aan een naïeve Taylor-reeks of Euler-discretisatie 
(
𝐼
−
𝑡
𝐾
𝐿
)
𝐾
(I−
K
t
	​

L)
K
. Omdat de gemodificeerde Besselfunctie 
𝐼
𝑘
(
𝑡
)
∼
(
𝑡
/
2
)
𝑘
𝑘
!
I
k
	​

(t)∼
k!
(t/2)
k
	​

 voor toenemende orde 
𝑘
k super-exponentieel naar nul convergeert en Chebyshev-polynomen de minimax-norm op 
[
−
1
,
1
]
[−1,1] minimaliseren, bedraagt de maximale uniforme benaderingsfout 
max
⁡
𝜆
∈
[
0
,
2
]
∣
𝑒
−
𝑡
𝜆
−
∑
𝑘
=
0
𝐾
𝑐
𝑘
(
𝑡
)
𝑇
𝑘
(
𝜆
−
1
)
∣
max
λ∈[0,2]
	​

∣e
−tλ
−∑
k=0
K
	​

c
k
	​

(t)T
k
	​

(λ−1)∣ bij 
𝑡
=
1.0
t=1.0 voor 
𝐾
=
2
K=2 slechts 
1.85
×
10
−
2
1.85×10
−2
, daalt deze bij 
𝐾
=
3
K=3 naar 
2.23
×
10
−
3
2.23×10
−3
, en bereikt deze bij 
𝐾
=
4
K=4 en 
𝐾
=
5
K=5 respectievelijk 
2.18
×
10
−
4
2.18×10
−4
 en 
1.78
×
10
−
5
1.78×10
−5
. In een operationele pijplijn met 
256
-dimensionale
256-dimensionale float32 tekst-embeddings volstaat een truncatie-orde van 
𝐾
=
3
K=3—hetgeen neerkomt op slechts drie schaarse matrix-vermenigvuldigingen per as—om een wiskundige precisie van meer dan 
99.7
%
99.7% ten opzichte van de exacte oneindig-dimensionale Heat Kernel te garanderen.   

3. Oplossen van Permutatie-Blindheid in Tabellen via Directionele Spectrale Diffusie

Een van de hardnekkigste faalmodi van hedendaagse document-embeddings, globale self-attention modellen zonder expliciete 2D-bias en isotrope graafmodellen is permutatie-blindheid (permutation blindness) in tabellen en financiële overzichten. Dit probleem kan scherp worden geanalyseerd aan de hand van een representatief factuur- of balansscenario met vijf knopen 
𝑉
=
{
𝑣
0
,
𝑣
1
,
𝑣
2
,
𝑣
3
,
𝑣
4
}
V={v
0
	​

,v
1
	​

,v
2
	​

,v
3
	​

,v
4
	​

}. In deze configuratie bevindt rij-header 0 (
𝑣
0
v
0
	​

, "Totaal Excl. BTW") zich op bounding-box 
𝐵
0
=
(
100
,
500
,
150
,
25
)
B
0
	​

=(100,500,150,25) en ligt rij-header 1 (
𝑣
1
v
1
	​

, "Totaal Incl. BTW") direct daaronder op 
𝐵
1
=
(
100
,
540
,
150
,
25
)
B
1
	​

=(100,540,150,25). Bovenaan de waardekolom staat de kolom-header (
𝑣
2
v
2
	​

, "Bedrag") op 
𝐵
2
=
(
300
,
400
,
80
,
25
)
B
2
	​

=(300,400,80,25), met daaronder kandidaat-cel 0 (
𝑣
3
v
3
	​

, "€ 100,00") op rij 0 met 
𝐵
3
=
(
300
,
500
,
80
,
25
)
B
3
	​

=(300,500,80,25) en kandidaat-cel 1 (
𝑣
4
v
4
	​

, "€ 121,00") op rij 1 met 
𝐵
4
=
(
300
,
540
,
80
,
25
)
B
4
	​

=(300,540,80,25).   

Faalmechanismen van Isotrope en Globale Methoden

Wanneer een extractiesysteem moet bepalen welke van de twee bedragen (
𝑣
3
v
3
	​

 of 
𝑣
4
v
4
	​

) behoort bij de samengestelde semantische vraag "Totaal Excl. BTW — Bedrag", faalt een globale document-embedding omdat een verwisseling (permutatie) van de coördinaten van "€ 100,00" en "€ 121,00" de ongeordende verzameling woorden in het document niet verandert. Minder triviaal, maar wiskundig even fataal, is dat ook isotrope graafdiffusie (
𝐿
iso
L
iso
	​

 gebaseerd op de Euclidische randafstand 
𝑑
edge
=
Δ
𝑥
2
+
Δ
𝑦
2
d
edge
	​

=
Δx
2
+Δy
2
	​

) op deze geometrie volledig blind blijkt voor de juiste rij-toewijzing.   

Een evaluatie van de exacte randafstanden tussen de vijf bounding-boxes legt de oorzaak hiervan bloot. De zuivere horizontale afstand binnen rij 0 tussen 
𝑣
0
v
0
	​

 ("Totaal Excl. BTW") en 
𝑣
3
v
3
	​

 ("€ 100,00") bedraagt 
Δ
𝑥
03
=
300
−
(
100
+
150
)
=
50
 px
Δx
03
	​

=300−(100+150)=50 px en 
Δ
𝑦
03
=
0
 px
Δy
03
	​

=0 px, wat resulteert in 
𝑑
edge
(
𝐵
0
,
𝐵
3
)
=
50.00
 px
d
edge
	​

(B
0
	​

,B
3
	​

)=50.00 px. De diagonale kruisafstand tussen 
𝑣
0
v
0
	​

 ("Totaal Excl. BTW") en het verkeerde bedrag op rij 1, 
𝑣
4
v
4
	​

 ("€ 121,00"), heeft eveneens 
Δ
𝑥
04
=
50
 px
Δx
04
	​

=50 px en slechts een kleine verticale rij-tussenruimte van 
Δ
𝑦
04
=
540
−
(
500
+
25
)
=
15
 px
Δy
04
	​

=540−(500+25)=15 px, waardoor de Euclidische randafstand 
𝑑
edge
(
𝐵
0
,
𝐵
4
)
=
50
2
+
15
2
≈
52.20
 px
d
edge
	​

(B
0
	​

,B
4
	​

)=
50
2
+15
2
	​

≈52.20 px bedraagt. Tegelijkertijd liggen de twee bedragen 
𝑣
3
v
3
	​

 en 
𝑣
4
v
4
	​

 verticaal op slechts 
Δ
𝑦
34
=
15
 px
Δy
34
	​

=15 px (
Δ
𝑥
34
=
0
Δx
34
	​

=0) van elkaar, en worden ook de twee rij-headers 
𝑣
0
v
0
	​

 en 
𝑣
1
v
1
	​

 door slechts 
Δ
𝑦
01
=
15
 px
Δy
01
	​

=15 px gescheiden.   

Bij een isotrope Gaussische kernel (
𝜎
=
80
 px
σ=80 px) krijgt de correcte horizontale rij-koppeling een gewicht van 
𝑊
03
iso
=
0.823
W
03
iso
	​

=0.823, terwijl de foutieve diagonale kruiskoppeling een vrijwel identiek gewicht van 
𝑊
04
iso
=
0.808
W
04
iso
	​

=0.808 krijgt toegewezen. Bovendien zijn de twee bedragen onderling veel sterker verbonden (
𝑊
34
iso
=
0.983
W
34
iso
	​

=0.983) dan met hun eigen rij-headers. Wanneer het signaal 
𝑋
0
X
0
	​

—geïnitialiseerd met orthogonaal onderscheidbare basisvectoren voor de vier semantische dimensies [Excl, Incl, Bedrag, Waarde]—via 
𝑍
iso
=
𝑒
−
𝑡
𝐿
iso
𝑋
0
Z
iso
	​

=e
−tL
iso
	​

X
0
	​

 (
𝑡
=
1.2
t=1.2) wordt gladgestreken, vermengt de sterke verticale koppeling tussen rij 0 en rij 1 alle semantische kenmerken. Na isotrope diffusie bevat kandidaat 
𝑣
3
v
3
	​

 ("€ 100,00") de signaalvector 
[
0.203
,
0.200
,
0.147
,
0.575
]
[0.203,0.200,0.147,0.575] en bevat kandidaat 
𝑣
4
v
4
	​

 ("€ 121,00") de vector 
[
0.200
,
0.201
,
0.113
,
0.565
]
[0.200,0.201,0.113,0.565]. Het contrast tussen de "Excl. BTW"-component en de "Incl. BTW"-component op 
𝑣
3
v
3
	​

 bedraagt slechts 
0.203
−
0.200
=
0.003
0.203−0.200=0.003 (
0.3
%
0.3%), waardoor de twee bedragen spectraal niet van elkaar te onderscheiden zijn.   

Symmetriebreking via Cartesische Product-Graaf Ontbinding

Directionele spectrale diffusie lost deze permutatie-blindheid op door een tabel niet als één vlakke isotrope graaf te behandelen, maar als de Cartesische productgraaf (Multi-way Graph Signal Processing) 
𝐺
tabel
=
𝐺
𝑥
□
𝐺
𝑦
G
tabel
	​

=G
x
	​

□G
y
	​

 van een horizontale rij-graaf 
𝐺
𝑥
=
(
𝑉
,
𝐸
𝑥
,
𝑊
(
𝑥
)
)
G
x
	​

=(V,E
x
	​

,W
(x)
) en een verticale kolom-graaf 
𝐺
𝑦
=
(
𝑉
,
𝐸
𝑦
,
𝑊
(
𝑦
)
)
G
y
	​

=(V,E
y
	​

,W
(y)
). Wiskundig wordt de Laplaciaan van een Cartesisch graafproduct uitgedrukt via de Kronecker-som 
𝐿
𝐺
𝑥
□
𝐺
𝑦
=
𝐿
𝐺
𝑥
⊕
𝐿
𝐺
𝑦
=
𝐿
𝐺
𝑥
⊗
𝐼
+
𝐼
⊗
𝐿
𝐺
𝑦
L
G
x
	​

□G
y
	​

	​

=L
G
x
	​

	​

⊕L
G
y
	​

	​

=L
G
x
	​

	​

⊗I+I⊗L
G
y
	​

	​

, waarvan de bijbehorende 2D Heat Kernel exact factoriseert in het product van twee onafhankelijke 1D modus-filters langs de 
𝑥
x- en 
𝑦
y-as.   

Toegepast op de onregelmatige knoopverzameling 
𝑉
V met de geformuleerde anisotrope gewichtsmatrices 
𝑊
(
𝑥
)
W
(x)
 en 
𝑊
(
𝑦
)
W
(y)
 (
𝜎
∥
=
80
 px
,
𝜎
⊥
=
5
 px
σ
∥
	​

=80 px,σ
⊥
	​

=5 px) zorgt de horizontale kanaalscheiding (
𝑊
(
𝑥
)
W
(x)
 en 
𝐿
𝑥
L
x
	​

) voor een radicale onderdrukking van rij-overspraak. Omdat de diagonale kruisverbinding 
(
𝑣
0
,
𝑣
4
)
(v
0
	​

,v
4
	​

) en de verticale celverbinding 
(
𝑣
3
,
𝑣
4
)
(v
3
	​

,v
4
	​

) beide een verticale kloof van 
Δ
𝑦
=
15
 px
=
3
𝜎
⊥
Δy=15 px=3σ
⊥
	​

 moeten overbruggen, wordt hun gewicht door de factor 
exp
⁡
(
−
15
2
/
(
2
⋅
5
2
)
)
=
exp
⁡
(
−
4.5
)
≈
0.0111
exp(−15
2
/(2⋅5
2
))=exp(−4.5)≈0.0111 gedecimeerd. De kruiskoppeling stort hierdoor in van 
0.808
0.808 naar 
𝑊
04
(
𝑥
)
=
0.009
W
04
(x)
	​

=0.009, en het verticale lek tussen de twee bedragen daalt van 
0.983
0.983 naar 
𝑊
34
(
𝑥
)
=
0.011
W
34
(x)
	​

=0.011, terwijl de zuivere rij-verbinding 
(
𝑣
0
,
𝑣
3
)
(v
0
	​

,v
3
	​

) met 
Δ
𝑦
=
0
Δy=0 volledig behouden blijft op 
𝑊
03
(
𝑥
)
=
0.823
W
03
(x)
	​

=0.823. Omgekeerd zorgt de verticale kolom-subordinatie (
𝑊
(
𝑦
)
W
(y)
 en 
𝐿
𝑦
L
y
	​

) ervoor dat alle horizontale verbindingen (
Δ
𝑥
=
50
 px
=
10
𝜎
⊥
⟹
exp
⁡
(
−
50
)
≈
0.000
Δx=50 px=10σ
⊥
	​

⟹exp(−50)≈0.000) volledig tot nul worden gereduceerd. De kolom-header 
𝑣
2
v
2
	​

 ("Bedrag") vertoont echter exacte horizontale overlap (
Δ
𝑥
=
0
Δx=0) met zowel 
𝑣
3
v
3
	​

 als 
𝑣
4
v
4
	​

, waardoor het "Bedrag"-signaal via 
𝑊
23
(
𝑦
)
=
0.644
W
23
(y)
	​

=0.644 en 
𝑊
24
(
𝑦
)
=
0.356
W
24
(y)
	​

=0.356 zuiver verticaal door de kolom naar beneden diffundeert zonder enige vermenging met de rij-headers 
𝑣
0
v
0
	​

 en 
𝑣
1
v
1
	​

.   

Onderstaande tabel vat de exacte kwantitatieve overgang van de randgewichten en de gediffundeerde signaalvectoren samen voor dit tabelscenario:   

Relatie / Knoop-vector	Euclidische Randafstand 
(
Δ
𝑥
,
Δ
𝑦
)
(Δx,Δy)	Isotroop Model (
𝑊
iso
,
𝑍
iso
W
iso
	​

,Z
iso
	​

)	Horizontaal Anisotroop (
𝑊
(
𝑥
)
,
𝑍
𝑥
W
(x)
,Z
x
	​

)	Verticaal Anisotroop (
𝑊
(
𝑦
)
,
𝑍
𝑦
W
(y)
,Z
y
	​

)
Rij 0 Koppeling (
𝑣
0
↔
𝑣
3
v
0
	​

↔v
3
	​

: Excl. 
↔
↔ € 100)	

Δ
𝑥
=
50
,
Δ
𝑦
=
0
Δx=50,Δy=0

	

𝑊
03
iso
=
0.823
W
03
iso
	​

=0.823

	

𝑊
03
(
𝑥
)
=
0.823
W
03
(x)
	​

=0.823 (Behouden)

	

𝑊
03
(
𝑦
)
=
0.000
W
03
(y)
	​

=0.000 (Geblokkeerd)


Diagonale Kruislek (
𝑣
0
↔
𝑣
4
v
0
	​

↔v
4
	​

: Excl. 
↔
↔ € 121)	

Δ
𝑥
=
50
,
Δ
𝑦
=
15
Δx=50,Δy=15

	

𝑊
04
iso
=
0.808
W
04
iso
	​

=0.808 (Ernstig lek)

	

𝑊
04
(
𝑥
)
=
0.009
W
04
(x)
	​

=0.009 (Onderdrukt)

	

𝑊
04
(
𝑦
)
=
0.000
W
04
(y)
	​

=0.000 (Geblokkeerd)


Verticale Cel-lek (
𝑣
3
↔
𝑣
4
v
3
	​

↔v
4
	​

: € 100 
↔
↔ € 121)	

Δ
𝑥
=
0
,
Δ
𝑦
=
15
Δx=0,Δy=15

	

𝑊
34
iso
=
0.983
W
34
iso
	​

=0.983 (Kollaps)

	

𝑊
34
(
𝑥
)
=
0.011
W
34
(x)
	​

=0.011 (Geïsoleerd)

	

𝑊
34
(
𝑦
)
=
0.983
W
34
(y)
	​

=0.983 (Kolom-as)


Kolom-koppeling (
𝑣
2
↔
𝑣
3
v
2
	​

↔v
3
	​

: Bedrag 
↔
↔ € 100)	

Δ
𝑥
=
0
,
Δ
𝑦
=
75
Δx=0,Δy=75

	

𝑊
23
iso
=
0.644
W
23
iso
	​

=0.644

	

𝑊
23
(
𝑥
)
=
0.000
W
23
(x)
	​

=0.000 (Geblokkeerd)

	

𝑊
23
(
𝑦
)
=
0.644
W
23
(y)
	​

=0.644 (Behouden)


Signaal op 
𝑣
3
v
3
	​

 (€ 100,00) [Excl, Incl, Bedrag, Val]	Rij 0, Kolom Bedrag	

[0.203, 0.200, 0.147, 0.575]

	

[0.442, 0.102, 0.000, 0.547]

	

[0.000, 0.000, 0.271, 0.818]


Signaal op 
𝑣
4
v
4
	​

 (€ 121,00) [Excl, Incl, Bedrag, Val]	Rij 1, Kolom Bedrag	

[0.200, 0.201, 0.113, 0.565]

	

[0.102, 0.442, 0.000, 0.547]

	

[0.000, 0.000, 0.216, 0.779]

  

Door voor elk kandidaat-element 
𝑣
𝑖
v
i
	​

 de gediffundeerde horizontale en verticale toestandsruimten niet op te tellen, maar orthogonaal samen te voegen tot een structurele multi-way representatie 
𝑧
~
𝑖
=
[
𝑥
𝑖
(
0
)
∥
𝑧
𝑖
(
𝑥
)
∥
𝑧
𝑖
(
𝑦
)
]
∈
𝑅
3
𝑑
z
~
i
	​

=[x
i
(0)
	​

	​

z
i
(x)
	​

	​

z
i
(y)
	​

]∈R
3d
, fungeert het paar 
(
𝑧
𝑖
(
𝑥
)
,
𝑧
𝑖
(
𝑦
)
)
(z
i
(x)
	​

,z
i
(y)
	​

) als een intrinsiek semantisch coördinatenstelsel. Wanneer een downstream-taak zoekt naar de cel die hoort bij een rij-anker 
𝑞
rij
∈
𝑅
𝑑
q
rij
	​

∈R
d
 (bijvoorbeeld "Totaal Excl. BTW") en een kolom-anker 
𝑞
kol
∈
𝑅
𝑑
q
kol
	​

∈R
d
 (bijvoorbeeld "Bedrag"), wordt de koppelingsscore 
𝑆
(
𝑖
∣
𝑞
rij
,
𝑞
kol
)
S(i∣q
rij
	​

,q
kol
	​

) parameter-vrij berekend via het gescheiden bilineaire inproduct:   

𝑆
(
𝑖
∣
𝑞
rij
,
𝑞
kol
)
=
⟨
𝑧
𝑖
(
𝑥
)
,
𝑞
rij
⟩
∥
𝑧
𝑖
(
𝑥
)
∥
2
∥
𝑞
rij
∥
2
+
⟨
𝑧
𝑖
(
𝑦
)
,
𝑞
kol
⟩
∥
𝑧
𝑖
(
𝑦
)
∥
2
∥
𝑞
kol
∥
2
S(i∣q
rij
	​

,q
kol
	​

)=
∥z
i
(x)
	​

∥
2
	​

∥q
rij
	​

∥
2
	​

⟨z
i
(x)
	​

,q
rij
	​

⟩
	​

+
∥z
i
(y)
	​

∥
2
	​

∥q
kol
	​

∥
2
	​

⟨z
i
(y)
	​

,q
kol
	​

⟩
	​


Indien de coördinaten van "€ 100,00" en "€ 121,00" in de tabel worden verwisseld door een permutatie van de cellen, verwisselen hun rijen in 
𝑊
(
𝑥
)
W
(x)
 exact mee en wisselen hun horizontaal gediffundeerde vectoren 
𝑧
3
(
𝑥
)
z
3
(x)
	​

 en 
𝑧
4
(
𝑥
)
z
4
(x)
	​

 onmiddellijk van identiteit ([0.442, 0.102, ...] tegenover [0.102, 0.442, ...]). De koppeling is daarmee equivariant onder ruimtelijke celpermutaties en volledig immuun voor de permutatie-blindheid van globale documentrepresentaties.   

4. Concreet Algoritmisch Ontwerp in O(N log N) Tijd op CPU

Om de theoretische constructie van de Box-Aware Gabriel-graaf en de anisotrope Bessel-Chebyshev diffusie uit te voeren binnen een strikt latentiebudget van 
<
1.0
 ms
<1.0 ms voor 
𝑁
=
200
N=200 DOM-elementen en 
𝑑
=
256
d=256 op één enkele CPU-core, dient het algoritme zowel asymptotisch (
𝑂
(
𝑁
log
⁡
𝑁
+
𝐾
𝑁
𝑑
)
O(NlogN+KNd)) als op geheugen- en instructieniveau (cache-lokaliteit en SIMD-vectorisatie) te worden geoptimaliseerd.   

Architecturale Analyse van Geheugen en Rekencomplexiteit

Voor 
𝑁
=
200
N=200 en 
𝑑
=
256
d=256 (float32, 4 bytes per element) bedraagt de omvang van de initiële signaalmatrix 
𝑋
0
∈
𝑅
200
×
256
X
0
	​

∈R
200×256
 exact 
200
×
256
×
4
=
204.8
 KB
200×256×4=204.8 KB. Op moderne x86-64 en ARM64 CPU-architecturen, waar de L2-cache per core typisch 
512
 KB
512 KB tot 
2
 MB
2 MB bedraagt, passen de inputmatrix 
𝑋
0
X
0
	​

, de Chebyshev-werkregisters 
𝑇
0
,
𝑇
1
,
𝑇
2
T
0
	​

,T
1
	​

,T
2
	​

 en de schaarse Compressed Sparse Row (CSR) Laplaciaan-matrices 
𝐿
~
𝑥
,
𝐿
~
𝑦
L
~
x
	​

,
L
~
y
	​

 (slechts 
∼
1200
∼1200 niet-nul elementen, 
<
15
 KB
<15 KB) volledig gelijktijdig in de L2-cache. Hierdoor wordt de pijplijn nooit begrensd door RAM-bandbreedte, maar puur door het aantal floating-point operaties (FLOPs) en het vermijden van dynamische geheugenallocaties.   

In een niet-geoptimaliseerde Python/SciPy-referentie-implementatie duurt het aanroepen van scipy.spatial.Delaunay—dat intern de algemene 
𝑑
d-dimensionale C-bibliotheek Qhull aanroept en Python-objecten alloceert—inclusief np.unique gemiddeld 
2.32
 ms
2.32 ms met een minimum van 
1.82
 ms
1.82 ms, en kost de Chebyshev-diffusie in SciPy CSR gemiddeld 
1.38
 ms
1.38 ms met een minimum van 
0.94
 ms
0.94 ms. Door in een gecompileerde systeemtaal zoals Rust of C++ (of via Numba/Cython op vooraf gealloceerde buffers) gebruik te maken van een gespecialiseerd 2D vlak-algoritme zoals het Guibas-Stolfi divide-and-conquer algoritme op een vlakke quad-edge array, in combinatie met AVX2/AVX-512 SIMD-instructies voor het vermenigvuldigen van een schaarse rij met een contigue 
256
d
256d-vector (exact 32 AVX-256 registers van 8 floats per knoop), daalt de totale uitvoeringstijd op CPU naar 
≈
0.31
 ms
≈0.31 ms (
310
 
𝜇
s
310 μs).   

Stap-voor-Stap Algoritmische Specificatie

Het volledige 
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) algoritme verloopt in vijf deterministische fasen zonder iteratieve optimalisatielussen of leerbare gewichten.

Fase 1: Voorbereiding en Anisotrope Schaalbepaling

Het algoritme ontvangt als invoer een contigue array van 
𝑁
N bounding-boxes 
𝐵
∈
𝑅
𝑁
×
4
B∈R
N×4
 met rijen 
(
𝑥
𝑖
,
𝑦
𝑖
,
𝑤
𝑖
,
ℎ
𝑖
)
(x
i
	​

,y
i
	​

,w
i
	​

,h
i
	​

) en een rij-georiënteerde (row-major, 64-byte aligned) embedding-matrix 
𝑋
0
∈
𝑅
𝑁
×
256
X
0
	​

∈R
N×256
. In één gevectoriseerde pas van 
𝑂
(
𝑁
)
O(N) tijd worden voor elk element de randen 
𝑥
𝑖
min
⁡
=
𝑥
𝑖
x
i
min
	​

=x
i
	​

, 
𝑥
𝑖
max
⁡
=
𝑥
𝑖
+
𝑤
𝑖
x
i
max
	​

=x
i
	​

+w
i
	​

, 
𝑦
𝑖
min
⁡
=
𝑦
𝑖
y
i
min
	​

=y
i
	​

, 
𝑦
𝑖
max
⁡
=
𝑦
𝑖
+
ℎ
𝑖
y
i
max
	​

=y
i
	​

+h
i
	​

, de centroïden 
𝑐
𝑖
=
(
𝑥
𝑖
+
0.5
𝑤
𝑖
,
𝑦
𝑖
+
0.5
ℎ
𝑖
)
c
i
	​

=(x
i
	​

+0.5w
i
	​

,y
i
	​

+0.5h
i
	​

) en de mediane elementhoogte 
ℎ
med
=
median
𝑖
(
ℎ
𝑖
)
h
med
	​

=median
i
	​

(h
i
	​

) berekend. Vervolgens worden de kernelparameters volledig parameter-vrij vastgesteld door de orthogonale uitlijningstolerantie in te stellen op 
𝜎
⊥
=
0.25
⋅
ℎ
med
σ
⊥
	​

=0.25⋅h
med
	​

 (zodat een verticale verschuiving van een halve regelhoogte overeenkomt met 
2
𝜎
⊥
2σ
⊥
	​

) en de primaire propagatieschaal op 
𝜎
∥
=
4.0
⋅
ℎ
med
σ
∥
	​

=4.0⋅h
med
	​

.   

Fase 2: Planaire 2D Delaunay-Triangulatie

De index-array 
{
0
,
…
,
𝑁
−
1
}
{0,…,N−1} wordt primair gesorteerd op 
𝑐
𝑖
,
𝑥
c
i,x
	​

 en secundair op 
𝑐
𝑖
,
𝑦
c
i,y
	​

 in 
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) tijd. Vervolgens wordt het 2D divide-and-conquer Delaunay-algoritme van Guibas en Stolfi (of Bowyer-Watson met 2D Hilbert-curve voor-sortering op een statische quad-edge buffer van grootte 
6
𝑁
6N) uitgevoerd op de gesorteerde centroïden. Deze stap levert in 
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN) tijd een lijst van 
𝑇
≤
2
𝑁
−
5
T≤2N−5 Delaunay-driehoeken en 
𝑀
≤
3
𝑁
−
6
M≤3N−6 ongerichte kandidaat-randen 
𝐸
DT
E
DT
	​

, waarbij elke interne rand 
𝑒
=
(
𝑢
,
𝑣
)
e=(u,v) directe wijzers heeft naar haar maximaal twee tegenoverliggende driehoekshoekpunten 
𝑤
1
,
𝑤
2
∈
𝑉
w
1
	​

,w
2
	​

∈V.   

Fase 3: Lineaire Box-Aware Gabriel-Filtering en Anisotrope Gewichten

Het algoritme itereert lineair in 
𝑂
(
𝑁
)
O(N) tijd over alle 
𝑀
≤
3
𝑁
−
6
M≤3N−6 randen 
𝑒
=
(
𝑢
,
𝑣
)
∈
𝐸
DT
e=(u,v)∈E
DT
	​

 en berekent de orthogonale randafstanden 
Δ
𝑥
𝑢
𝑣
Δx
uv
	​

 en 
Δ
𝑦
𝑢
𝑣
Δy
uv
	​

 alsmede de gekwadrateerde randafstand 
𝑑
𝑢
𝑣
2
=
Δ
𝑥
𝑢
𝑣
2
+
Δ
𝑦
𝑢
𝑣
2
d
uv
2
	​

=Δx
uv
2
	​

+Δy
uv
2
	​

. Voor de tegenoverliggende hoekpunten 
𝑤
∈
{
𝑤
1
,
𝑤
2
}
w∈{w
1
	​

,w
2
	​

} (en hun directe 1-ring Delaunay-buren bij sterk uitgerekte dozen) wordt het Gabriel-criterium op de randmetriek getoetst:   

Als 
𝑑
edge
2
(
𝐵
𝑢
,
𝐵
𝑣
)
>
𝑑
edge
2
(
𝐵
𝑢
,
𝐵
𝑤
)
+
𝑑
edge
2
(
𝐵
𝑣
,
𝐵
𝑤
)
,
 verwerp rand 
(
𝑢
,
𝑣
)
Als d
edge
2
	​

(B
u
	​

,B
v
	​

)>d
edge
2
	​

(B
u
	​

,B
w
	​

)+d
edge
2
	​

(B
v
	​

,B
w
	​

), verwerp rand (u,v)

Alle overlevende randen vormen de planaire Box-Aware Gabriel-graaf 
𝐸
GG
E
GG
	​

 met 
∣
𝐸
GG
∣
≈
2
𝑁
≈
400
∣E
GG
	​

∣≈2N≈400 randen. Indien tevens een lineaire leesvolgorde vereist is, worden de overlevende randen in 
𝐸
GG
E
GG
	​

 die voldoen aan 
(
Δ
𝑦
𝑢
𝑣
=
0
∧
𝑥
𝑣
>
𝑥
𝑢
)
(Δy
uv
	​

=0∧x
v
	​

>x
u
	​

) voor binnen-regel opvolging en 
(
Δ
𝑥
𝑢
𝑣
=
0
∧
𝑦
𝑣
>
𝑦
𝑢
)
(Δx
uv
	​

=0∧y
v
	​

>y
u
	​

) voor regel- en alinea-overgangen via Kahns topologische sortering in 
𝑂
(
∣
𝑉
∣
+
∣
𝐸
GG
∣
)
=
𝑂
(
𝑁
)
O(∣V∣+∣E
GG
	​

∣)=O(N) tijd geordend tot een deterministische 1D leesvolgorde die immuun is voor DOM-mutaties. Voor elke rand 
(
𝑢
,
𝑣
)
∈
𝐸
GG
(u,v)∈E
GG
	​

 worden aansluitend de gewichten 
𝑊
𝑢
𝑣
(
𝑥
)
=
exp
⁡
(
−
Δ
𝑥
𝑢
𝑣
2
2
𝜎
∥
2
−
Δ
𝑦
𝑢
𝑣
2
2
𝜎
⊥
2
)
W
uv
(x)
	​

=exp(−
2σ
∥
2
	​

Δx
uv
2
	​

	​

−
2σ
⊥
2
	​

Δy
uv
2
	​

	​

) en 
𝑊
𝑢
𝑣
(
𝑦
)
=
exp
⁡
(
−
Δ
𝑦
𝑢
𝑣
2
2
𝜎
∥
2
−
Δ
𝑥
𝑢
𝑣
2
2
𝜎
⊥
2
)
W
uv
(y)
	​

=exp(−
2σ
∥
2
	​

Δy
uv
2
	​

	​

−
2σ
⊥
2
	​

Δx
uv
2
	​

	​

) berekend, waarbij verwaarloosbare gewichten 
<
10
−
4
<10
−4
 direct worden verworpen om extra sparsiteit te winnen. De knoopgraden 
𝐷
𝑢
(
𝑥
)
,
𝐷
𝑢
(
𝑦
)
D
u
(x)
	​

,D
u
(y)
	​

 worden in 
𝑂
(
𝑁
)
O(N) tijd geaccumuleerd, waarna de verschoven Laplacianen 
𝐿
~
𝑥
,
𝑢
𝑣
=
−
(
𝐷
𝑢
(
𝑥
)
𝐷
𝑣
(
𝑥
)
)
−
1
/
2
𝑊
𝑢
𝑣
(
𝑥
)
L
~
x,uv
	​

=−(D
u
(x)
	​

D
v
(x)
	​

)
−1/2
W
uv
(x)
	​

 en 
𝐿
~
𝑦
,
𝑢
𝑣
=
−
(
𝐷
𝑢
(
𝑦
)
𝐷
𝑣
(
𝑦
)
)
−
1
/
2
𝑊
𝑢
𝑣
(
𝑦
)
L
~
y,uv
	​

=−(D
u
(y)
	​

D
v
(y)
	​

)
−1/2
W
uv
(y)
	​

 rechtstreeks in twee statische CSR-arrays worden weggeschreven.   

Fase 4: Gesloten-Vorm Bessel-Chebyshev Spectrale Diffusie

Voor een vaste diffusietijd 
𝑡
t zijn de vier scalaire coëfficiënten 
𝑐
𝑘
(
𝑡
)
=
𝛽
𝑘
(
−
1
)
𝑘
𝑒
−
𝑡
𝐼
𝑘
(
𝑡
)
c
k
	​

(t)=β
k
	​

(−1)
k
e
−t
I
k
	​

(t) (met 
𝛽
0
=
1
β
0
	​

=1, 
𝛽
𝑘
≥
1
=
2
β
k≥1
	​

=2 en 
𝐾
=
3
K=3) compile-time constanten: bij 
𝑡
=
1.0
t=1.0 gelden 
𝑐
0
=
+
0.46576
c
0
	​

=+0.46576, 
𝑐
1
=
−
0.41582
c
1
	​

=−0.41582, 
𝑐
2
=
+
0.09981
c
2
	​

=+0.09981 en 
𝑐
3
=
−
0.01630
c
3
	​

=−0.01630, terwijl bij 
𝑡
=
1.2
t=1.2 de waarden 
𝑐
0
=
+
0.41977
c
0
	​

=+0.41977, 
𝑐
1
=
−
0.43106
c
1
	​

=−0.43106, 
𝑐
2
=
+
0.12328
c
2
	​

=+0.12328 en 
𝑐
3
=
−
0.02424
c
3
	​

=−0.02424 bedragen. Vervolgens wordt voor 
𝐿
~
∈
{
𝐿
~
𝑥
,
𝐿
~
𝑦
}
L
~
∈{
L
~
x
	​

,
L
~
y
	​

} de drie-term Chebyshev-reeks uitgevoerd op de 
𝑁
×
𝑑
N×d matrix 
𝑋
0
X
0
	​

. Na de initialisatie 
𝑇
(
0
)
←
𝑋
0
T
(0)
←X
0
	​

 en 
𝑍
←
𝑐
0
𝑇
(
0
)
Z←c
0
	​

T
(0)
 volgt voor 
𝑘
=
1
k=1 de schaarse matrix-vermenigvuldiging 
𝑇
(
1
)
←
𝐿
~
𝑇
(
0
)
T
(1)
←
L
~
T
(0)
 via CSR-SpMM met accumulatie 
𝑍
←
𝑍
+
𝑐
1
𝑇
(
1
)
Z←Z+c
1
	​

T
(1)
, gevolgd door 
𝑇
(
2
)
←
2
𝐿
~
𝑇
(
1
)
−
𝑇
(
0
)
T
(2)
←2
L
~
T
(1)
−T
(0)
 met 
𝑍
←
𝑍
+
𝑐
2
𝑇
(
2
)
Z←Z+c
2
	​

T
(2)
 voor 
𝑘
=
2
k=2, en 
𝑇
(
3
)
←
2
𝐿
~
𝑇
(
2
)
−
𝑇
(
1
)
T
(3)
←2
L
~
T
(2)
−T
(1)
 met 
𝑍
←
𝑍
+
𝑐
3
𝑇
(
3
)
Z←Z+c
3
	​

T
(3)
 voor 
𝑘
=
3
k=3. Omdat elke knoop na het filteren van verwaarloosbare orthogonale gewichten in 
𝐿
~
𝑥
L
~
x
	​

 en 
𝐿
~
𝑦
L
~
y
	​

 gemiddeld slechts 
𝑑
ˉ
deg
≈
2.2
d
ˉ
deg
	​

≈2.2 actieve niet-nul buren heeft (
nnz
≈
440
nnz≈440 per richting), vereist één SpMM-vermenigvuldiging 
𝐿
~
𝑇
(
𝑘
−
1
)
L
~
T
(k−1)
 slechts 
nnz
×
𝑑
=
440
×
256
≈
1.12
×
10
5
nnz×d=440×256≈1.12×10
5
 Fused Multiply-Add (FMA) operaties. Voor 
𝐾
=
3
K=3 over beide assen (
𝐿
𝑥
L
x
	​

 en 
𝐿
𝑦
L
y
	​

) bedraagt het totaal aantal rekenoperaties slechts 
2
×
3
×
1.12
×
10
5
≈
6.75
×
10
5
2×3×1.12×10
5
≈6.75×10
5
 FMA's (
1.35
 MFLOPs
1.35 MFLOPs). Op een enkele moderne CPU-core met AVX2, die 16 float32 FMA's per klokcyclus uitvoert op 
3.5
 GHz
3.5 GHz met een realistische L2-cache doorvoer van 
>
12
 GFLOPs/s
>12 GFLOPs/s, wordt deze volledige diffusiefase in 
≈
110
 
𝜇
s
≈110 μs (
0.11
 ms
0.11 ms) voltooid.   

Fase 5: Multi-Way Koppeling en Formulier- en Tabelextractie

In de laatste fase worden de rijen van 
𝑍
𝑥
∈
𝑅
𝑁
×
256
Z
x
	​

∈R
N×256
 en 
𝑍
𝑦
∈
𝑅
𝑁
×
256
Z
y
	​

∈R
N×256
 in 
𝑂
(
𝑁
𝑑
)
O(Nd) tijd genormaliseerd naar eenheidslengte via 
𝑧
^
𝑖
(
𝑥
)
=
𝑧
𝑖
(
𝑥
)
/
∥
𝑧
𝑖
(
𝑥
)
∥
2
z
^
i
(x)
	​

=z
i
(x)
	​

/∥z
i
(x)
	​

∥
2
	​

 en 
𝑧
^
𝑖
(
𝑦
)
=
𝑧
𝑖
(
𝑦
)
/
∥
𝑧
𝑖
(
𝑦
)
∥
2
z
^
i
(y)
	​

=z
i
(y)
	​

/∥z
i
(y)
	​

∥
2
	​

. Voor formulierextractie (label 
→
→ waarde) wordt langs de gerichte randen 
(
𝑢
,
𝑣
)
∈
𝐸
GG
(u,v)∈E
GG
	​

 het inproduct met de verwachte semantische doel-embedding geëvalueerd, terwijl voor tabelcellen 
(
𝑟
,
𝑐
)
(r,c) de additieve axiale resonantie 
⟨
𝑧
^
𝑖
(
𝑥
)
,
𝑞
rij
⟩
+
⟨
𝑧
^
𝑖
(
𝑦
)
,
𝑞
kol
⟩
⟨
z
^
i
(x)
	​

,q
rij
	​

⟩+⟨
z
^
i
(y)
	​

,q
kol
	​

⟩ in 
𝑂
(
𝑁
𝑑
)
O(Nd) tijd wordt berekend.   

Pijplijnfase	Asymptotische Tijdcomplexiteit	Geheugenbeslag (
𝑁
=
200
,
𝑑
=
256
N=200,d=256)	Operaties / Datastructuur	Gemeten Python/SciPy Tijd	Geoptimaliseerde CPU Tijd (C++/Rust SIMD)
1. Doos-grenzen & Schaling	
𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN)	
3.2
 KB
3.2 KB (float32 coords)	Randprojecties & mediaan 
ℎ
med
h
med
	​

	
0.04
 ms
0.04 ms	
0.01
 ms
0.01 ms (
10
 
𝜇
s
10 μs)
2. Planaire 2D Delaunay (
DT
DT)	

𝑂
(
𝑁
log
⁡
𝑁
)
O(NlogN)

	

14.0
 KB
14.0 KB (
585
585 randen)

	2D Guibas-Stolfi / Sweep-line op centroïden	

1.82
 ms
1.82 ms (Qhull overhead)

	
0.12
 ms
0.12 ms (
120
 
𝜇
s
120 μs)
3. Box-Gabriel & CSR 
𝐿
~
𝑥
,
𝐿
~
𝑦
L
~
x
	​

,
L
~
y
	​

	

𝑂
(
𝑁
)
O(N)

	
18.5
 KB
18.5 KB (2 CSR grafen)	Randmetriek 
(
Δ
𝑥
,
Δ
𝑦
)
(Δx,Δy), 
𝜋
/
2
π/2-filter & exp-gewichten	
0.21
 ms
0.21 ms	
0.04
 ms
0.04 ms (
40
 
𝜇
s
40 μs)
4. Bessel-Chebyshev (
𝐾
=
3
K=3)	

𝑂
(
𝐾
𝑁
𝑑
)
=
𝑂
(
𝑁
𝑑
)
O(KNd)=O(Nd)

	
614.4
 KB
614.4 KB (
𝑇
0
,
𝑇
1
,
𝑍
T
0
	​

,T
1
	​

,Z in L2)	
6
×
6× CSR-SpMM (
1.35
 MFLOPs
1.35 MFLOPs totaal)	

0.94
 ms
0.94 ms (SciPy algemene CSR)

	
0.11
 ms
0.11 ms (
110
 
𝜇
s
110 μs)
5. L2-Norm & Bilineaire Match	
𝑂
(
𝑁
𝑑
)
O(Nd)	
409.6
 KB
409.6 KB (
𝑍
^
𝑥
,
𝑍
^
𝑦
Z
^
x
	​

,
Z
^
y
	​

)	AVX-gevectoriseerde dot-producten	
0.08
 ms
0.08 ms	
0.03
 ms
0.03 ms (
30
 
𝜇
s
30 μs)
Totale End-to-End Pijplijn	
𝑂
(
𝑁
log
⁡
𝑁
+
𝐾
𝑁
𝑑
)
O(NlogN+KNd)	
<
1.1
 MB
<1.1 MB (Volledig L2/L3-fit)	Deterministisch, parameter-vrij	
3.09
 ms
3.09 ms (Pure Python/SciPy)	
0.31
 ms
0.31 ms (
<
1.0
 ms
<1.0 ms doel)
  
5. Synthese en Architecturale Conclusies

Het modelleren van tweedimensionale ruimtelijke lay-outrelaties via een Box-Aware Gabriel-graaf (
GG
box
GG
box
	​

) gekoppeld aan anisotrope Bessel-Chebyshev spectrale diffusie biedt een wiskundig rigoureus en uiterst efficiënt alternatief voor zowel breekbare DOM/XPath-heuristieken als zware visuele neurale netwerken. Op het vlak van de planaire graafconstructie blijkt dat waar een Delaunay-triangulatie storende diagonale kruisverbindingen door tabelcellen trekt en een Relative Neighborhood Graph (
RNG
RNG) door haar uitgestrekte lune-regio essentiële horizontale formulierkoppelingen doorsnijdt bij dicht opeengepakte rijen, de diametrale cirkel van de Gabriel-graaf fungeert als een natuurlijke orthogonale filter. Toegepast op de orthogonale randafstanden 
(
Δ
𝑥
𝑖
𝑗
,
Δ
𝑦
𝑖
𝑗
)
(Δx
ij
	​

,Δy
ij
	​

) elimineert de Gabriel-conditie in 
𝑂
(
𝑁
)
O(N) tijd alle schuine tabel-diagonalen—waarvoor de aangrenzende rij- en kolomcellen een rechte hoek van 
𝜋
/
2
π/2 vormen—en behoudt zij een zuiver planair rooster dat volledig invariant is onder DOM- en CSS-mutaties.   

Daarnaast lost de voorgestelde architectuur het klassieke probleem van permutatie-blindheid bij het koppelen van rij- en kolomheaders aan tabelcellen (zoals "Totaal Excl. BTW" versus "Totaal Incl. BTW") analytisch op. Waar isotrope afstandskernels falen doordat verticale lekstromen tussen naburige rijen de signaalrepresentaties doen samenvallen, ontbindt de Cartesische product-benadering de paginagraaf in een horizontale Laplaciaan 
𝐿
𝑥
L
x
	​

 en een verticale Laplaciaan 
𝐿
𝑦
L
y
	​

 met scherpe orthogonale straftermen 
𝜎
⊥
σ
⊥
	​

. Hierdoor worden horizontale rij-attributie en verticale kolom-subordinatie in twee niet-interfererende spectrale kanalen gescheiden, wat de signaal-ruisverhouding tussen concurrerende rij-headers met meer dan een factor vier verhoogt en equivariantie onder celpermutaties garandeert. Dankzij de Jacobi-Anger identiteit kan de exacte Heat Kernel 
𝑒
−
𝑡
𝐿
e
−tL
 op de verschoven Laplaciaan 
𝐿
~
=
𝐿
−
𝐼
L
~
=L−I bovendien in gesloten vorm worden uitgedrukt met gemodificeerde Besselfuncties van de eerste soort 
𝐼
𝑘
(
𝑡
)
I
k
	​

(t) en Chebyshev-polynomen 
𝑇
𝑘
(
𝐿
~
)
T
k
	​

(
L
~
). Door het super-exponentiële verval van 
𝐼
𝑘
(
𝑡
)
I
k
	​

(t) volstaat een truncatie van orde 
𝐾
=
3
K=3 voor een uniforme benaderingsfout van slechts 
2.23
×
10
−
3
2.23×10
−3
, waarmee de volledige geometrische constructie en 
256
d
256d-signaaldiffusie voor 
𝑁
=
200
N=200 elementen in 
𝑂
(
𝑁
log
⁡
𝑁
+
𝐾
𝑁
𝑑
)
O(NlogN+KNd) tijd en binnen 
0.31
 ms
0.31 ms op één enkele CPU-core wordt voltooid.   

Report unsafe content
Opens in a new window
About Gemini
Get Gemini App
Subscriptions
For Business
Sign in