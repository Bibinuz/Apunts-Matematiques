# Apunts del Grau de Matemàtiques — UAB

Aquest repositori recull els apunts i materials d'estudi per al **Grau en Matemàtiques a la Universitat Autònoma de Barcelona (UAB)**. 

El contingut prové d'apunts presos a classe, passats a net (de forma manual o amb l'assistència d'IA) i redactats íntegrament en català amb el màxim rigor formal. Està estructurat en unitats temàtiques completes seguint el pla docent de la facultat, i optimitzat com a **arca d'Obsidian** (o qualsevol editor de Markdown amb suport per a $\LaTeX$) per a una navegació interconnectada i fluïda.

---

## Instal·lació i Sincronització

Pots descarregar i sincronitzar els apunts fàcilment, tant si estàs acostumat/da a la terminal com si prefereixes una interfície gràfica visual:

### Opció A: Windows (Mètode visual amb GitHub Desktop — Recomanat si no uses terminal)

No cal saber fer servir la terminal ni comandes complexes de Git:

1. **Instal·la GitHub Desktop:** Descarrega'l gratuïtament des de [desktop.github.com](https://desktop.github.com/).
2. **Clona el projecte:**
   - Obre GitHub Desktop i ves al menú superior: `File` > `Clone repository...`.
   - Selecciona la pestanya **URL** i enganxa l'enllaç del repositori:
     ```text
     https://github.com/Bibinuz/Apunts-Matematiques.git
     ```
   - Tria la carpeta del teu ordinador on vols desar els apunts i fes clic a **Clone**.
3. **Com rebre les actualitzacions:** Cada vegada que algú afegeixi temes nous, només has d'obrir GitHub Desktop i fer clic al botó superior **Fetch origin** (o **Pull origin**) per descarregar les novetats amb un sol clic.

---

### Opció B: Linux / macOS (o via Terminal)

1. **Clonar el repositori:**
   ```bash
   git clone https://github.com/Bibinuz/Apunts-Matematiques.git
   cd Apunts-Matematiques
   ```
2. **Actualitzar apunts:**
   ```bash
   git pull
   ```

---

### Pas Final: Obrir els apunts a Obsidian (per a tots els sistemes)

1. Descarrega i instal·la [Obsidian](https://obsidian.md/) (disponible per a Windows, Linux i macOS).
2. Obre Obsidian i a la pantalla inicial tria l'opció **"Obre la carpeta com a arca"** (*Open folder as vault* si tens l'aplicació en anglès).
3. Selecciona la carpeta `Matematiques` que s'ha clonat al pas anterior. L'arca d'apunts ja està a punt per llegir i navegar!

---

## Instruccions d'Ús

- **Punt d'inici:** Comença a [`Índex.md`](Índex.md) (a l'arrel de l'arca) per veure la distribució global de tots els cursos i les assignatures en curs.
- **Navegació ràpida:** 
  - Prem `Ctrl + O` (o `Cmd + O` a macOS) per cercar i obrir qualsevol nota instantàniament pel seu nom.
  - Els enllaços interns tipus `[[Títol de la Nota]]` permeten navegar entre temes, lemes i referències creuades.
- **Estructura per Curs:** Totes les notes estan organitzades per curs acadèmic dins de `Apunts/<Curs>/<Assignatura>/`. Cada assignatura conté el seu propi `Índex - <Assignatura>.md` per facilitar l'accés directe.
- **Compilació en Llibre HTML / PDF:**
  Pots compilar els apunts amb l'script de generació. La manera recomanada és amb [uv](https://docs.astral.sh/uv/getting-started/installation/), que instal·la automàticament les dependències la primera vegada (funciona igual a Windows, Linux i macOS):
  ```bash
  uv run scripts/generar_llibre.py          # Tot el compendi (Llibre_Matematiques.html)
  uv run scripts/generar_llibre.py --curs 1 # Només 1r Curs (Llibre_1r-curs.html)
  uv run scripts/generar_llibre.py --curs 2 # Només 2n Curs (Llibre_2n-curs.html)
  uv run scripts/generar_llibre.py -a "Algebra 1" # Només una assignatura
  uv run scripts/generar_llibre.py -s 2         # Només un semestre del grau (1-8): 2 = 2n semestre de 1r
  uv run scripts/generar_llibre.py --check      # No genera res: revisa enllaços trencats i fórmules incorrectes
  uv run scripts/generar_llibre.py -s 1 -e compacte # Amb un estil alternatiu (vegeu més avall)
  ```
  Sense uv: `pip install markdown-it-py mdit-py-plugins` i després `python3 scripts/generar_llibre.py ...` amb les mateixes opcions.
  - **Fórmules:** si tens [Node.js](https://nodejs.org) instal·lat, l'script renderitza les fórmules amb KaTeX en generar el llibre (la primera vegada descarrega KaTeX automàticament). Així el llibre es llegeix sense connexió i les fórmules mal escrites s'indiquen amb fitxer i línia. Sense Node.js, les fórmules es renderitzen al navegador en obrir l'HTML (cal connexió). Es pot forçar amb `--formules node` o `--formules navegador`.
  - **Revisió (`--check`):** mostra errors (enllaços a notes inexistents, fórmules incorrectes) i avisos (seccions inexistents a `[[Nota#Secció]]`, enllaços ambigus, índexs pendents de crear, assignatures sense semestre). Acaba amb codi d'error si n'hi ha cap. Admet els filtres `-c`, `-s` i `-a`.
  - **Estils (`-e` / `--estil` / `--style`):** canvia l'aspecte del llibre sense tocar el contingut. Si no s'indica, s'usa l'estil per defecte (`scripts/estils_llibre.css`). Els alternatius són a `scripts/estils/`; el fitxer de sortida porta el sufix de l'estil (ex: `Llibre_semestre-1_compacte.html`). També es pot passar la ruta a un `.css` propi.

    | Estil | Pensat per a |
    |---|---|
    | `compacte` | Imprimir: mateix aspecte, lletra i espais reduïts, capítols sense salt de pàgina. |
    | `fosc` | Llegir de nit. El PDF també surt fosc (per a pantalla o tauleta, no per imprimir en paper). |
    | `esquema` | Repassar: dues columnes, sense pàgines de presentació de cada assignatura, demostracions atenuades. Les fórmules que no caben a la columna es redueixen una mica o passen a ocupar tota l'amplada: mai no es tallen. |

    Els estils alternatius s'apliquen a sobre de l'estil per defecte i només redefineixen el que canvia, així que qualsevol millora de l'estil base arriba a tots. Per crear-ne un de nou, n'hi ha prou d'afegir un fitxer `scripts/estils/<nom>.css`.
- **Vista de Graf (*Graph View*):** Prem `Ctrl + G` per explorar gràficament la xarxa de connexions i dependències entre conceptes matemàtics.
- **Rigor matemàtic en $\LaTeX$:** Totes les definicions, enunciats i demostracions estan tipografiats en $\LaTeX$ estàndard (`$...$` per a fórmules en línia i `$$...$$` per a blocs destacats).

---

## Ampliació i Contribucions (Forks)

Si vols fer un **fork** d'aquest repositori per afegir nous apunts, assignatures o exercicis:

1. Fes un **Fork** del projecte al teu compte de GitHub i clona'l localment.
2. Crea una branca per a les teves aportacions:
   ```bash
   git checkout -b ampliacio-apunts
   ```
3. Segueix les convencions documentades a [`GUIA_APUNTS.md`](GUIA_APUNTS.md):
   - **Notes completes:** Unitats temàtiques completes per fitxer dins de `Apunts/<Curs>/<Assignatura>/`.
   - **Estil i rigor:** Utilitza callouts d'Obsidian (`> [!IMPORTANT]`, `> [!NOTE]`, etc.) per a definicions, teoremes i alertes; mantén totes les demostracions pas a pas.
   - **Interconnexió:** Actualitza l'índex de l'assignatura corresponent, l'índex del curs (`Índex - <Curs>.md`) i [`Índex.md`](Índex.md) amb els nous enllaços.
4. Fes `commit`, `push` i obre una **Pull Request**.

---

## Llicència

Material d'ús lliure i obert per a la comunitat d'estudiants i docents de matemàtiques.
