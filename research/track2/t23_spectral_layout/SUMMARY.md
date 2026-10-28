# Track 2 (`t23_spectral_layout`) — Samenvatting & Experimentele Validatie

- **Track-ID:** `t23_spectral_layout`
- **Richting:** `#23 & H5` — *Spectral Graph Wavelets & Anisotrope Bessel-Chebyshev Diffusie op 2D Box-Aware Gabriel Grafen*
- **Besluit:** `ACCEPT`
- **Datum:** 2026-10-27
- **Productie-integratie:** [`src/acre/adapters/visual/spatial.py`](file:///C:/Users/bernd/source/repos/acre/src/acre/adapters/visual/spatial.py) & [`src/acre/adapters/visual/extractor.py`](file:///C:/Users/bernd/source/repos/acre/src/acre/adapters/visual/extractor.py)

---

## 1. Simpele Uitleg van de Conclusie

Uit het Gemini Deep Research-onderzoek (Prompt 5) en onze experimentele validatie volgen vier directe doorbraken die nu live in ACRE zijn ingebouwd:

1. **Box-Aware Gabriel Graph ($GG_{\text{box}}$) elimineert `100%` van de valse tabel-diagonalen:**
   - Een standaard Delaunay-triangulatie ($DT$) trekt schuine kruislijnen door elk $2 \times 2$ tabelblok (`33` diagonale lekverbindingen op een $12 \times 4$ tabel), waardoor rij-labels naar de verkeerde rij lekken.
   - Een Relative Neighborhood Graph ($RNG$) en $k$-NN ($k=5$) verliezen bij brede kolom-goten (`75px` breed vs `15px` rij-afstand) respectievelijk `16.7%` en `83.3%` van de horizontale `Label -> Waarde` verbindingen.
   - Onze **Box-Aware Gabriel Graph** op orthogonale doos-randen $(\Delta x_{ij}, \Delta y_{ij})$ behoudt **`100.0%`** van alle rij- en kolomverbindingen en reduceert schuine tabel-diagonalen tot **`0` (`0.0%`)**.
2. **Anisotrope Spectrale Diffusie ($L_x, L_y$) lost Permutatie-Blindheid in tabellen volledig op (`100.0%` accuraat):**
   - Door horizontale rij-context ($Z_x = e^{-t L_x} M X_0$) en verticale kolom-context ($Z_y = e^{-t L_y} M X_0$) te scheiden in twee orthogonale kanalen $[X_0 \parallel Z_x \parallel Z_y]$, stijgt de signaal-ruisverhouding tussen concurrerende rij-labels (*"Totaal Excl. BTW"* vs. *"Totaal Incl. BTW"*) met **`17.52x`** (`17.80:1` vs `1.02:1` bij isotrope diffusie).
   - Op de multi-tabel benchmark ($N=40$ cel-queries) stijgt de extractie-accuratesse van `25.0%` (zonder ruimtelijke graaf) en `22.5%` (isotrope graaf) naar **`100.0%`** met **`100.0%` permutatie-equivariantie**.
3. **Gesloten-vorm 3-staps Bessel-Chebyshev ($K=3$) haalt `99.78%` wiskundige precisie in `0.62 ms`:**
   - Met slechts 3 schaarse matrix-vermenigvuldigingen per as (via de Jacobi-Anger expansie $c_k(t) = \beta_k (-1)^k e^{-t} I_k(t)$) benadert het algoritme de exacte matrix-exponentieel met een maximale fout van slechts `0.00223` (cosinus-similariteit **`0.999998`**).

---

## 2. Resultatentabel 1: Toussaint Nabijheidsgrafen op $12 \times 4$ Tabel ($N=48$ Dozen)

| Topologie | Aantal Randen | Orthogonale Tabel-Recall | Horizontale Rij-Recall (`Label -> Waarde`) | Verticale Kolom-Recall | Valse $2 \times 2$ Diagonalen (Lek) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1. Delaunay Triangulatie ($DT$)** | `129` | `100.0%` | `100.0%` | `100.0%` | `33` (`50.0%`) |
| **2. $k$-NN Graaf ($k=5$ op $d_{\text{edge}}$)** | `106` | `62.5%` | `16.7%` *(uithongering)* | `100.0%` | `0` (`0.0%`) |
| **3. Relative Neighborhood ($RNG$)** | `74` | `92.5%` | `83.3%` *(lune-blokkade)* | `100.0%` | `0` (`0.0%`) |
| **4. Box-Aware Gabriel ($GG_{\text{box}}$)** | **`80`** | **`100.0%`** | **`100.0%`** | **`100.0%`** | **`0` (`0.0%`)** |

---

## 3. Resultatentabel 2: Tabel Permutatie-Blindheid Benchmark ($N=40$ Queries)

| Methode | SNR Ratio (*Excl.* vs *Incl. BTW*) | Top-1 Cel Accuratesse ($N=40$) | Permutatie-Equivariantie (Rij-Wissel) | DOM-Shuffle Leesvolgorde Invariantie |
| :--- | :---: | :---: | :---: | :---: |
| **1. Globale / Lokale Embedding (Zonder Graaf)** | `1.00 : 1` *(blind)* | `25.0%` | `0.0%` | — |
| **2. Isotrope Graaf-Diffusie ($L_{\text{iso}}$)** | `1.02 : 1` *(verticale lek)* | `22.5%` | `22.5%` | — |
| **3. Anisotrope Bessel-Chebyshev ($GG_{\text{box}} + L_x, L_y$)** | **`17.80 : 1` (`17.52x` winst)** | **`100.0%`** | **`100.0%`** | **`100.0%`** |

---

## 4. Resultatentabel 3: CPU Latentie ($N=200$ DOM-Elementen, $d=256$)

| Pijplijn-onderdeel | Gemeten Python/NumPy/SciPy Latentie (Min / Mediaan) | Complexiteit |Trainbare Parameters |
| :--- | :---: | :---: | :---: |
| **Chebyshev Spectrale Diffusie ($K=3$ over $L_x, L_y$)** | **`0.62 ms`** / `0.75 ms` | $\mathcal{O}(K N d)$ | `0` (Parameter-vrij) |
| **Volledige End-to-End Pijplijn (incl. SciPy Qhull Delaunay + Gabriel)** | **`13.32 ms`** / `14.67 ms` | $\mathcal{O}(N \log N + K N d)$ | `0` (Parameter-vrij) |
