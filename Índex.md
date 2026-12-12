# Grau de Matemàtiques — Índex General

Benvingut/da al **Repositori Centralitzat d'Apunts del Grau de Matemàtiques** a la **Universitat Autònoma de Barcelona (UAB)**. Aquest espai conté tots els apunts teòrics, teoremes, lemes, demostracions rigoroses i exemples extrets i transcrits de les classes presencials, estructurats per cursos acadèmics.

---

### 1. [[Índex - 1r Curs|Primer Curs]]
Assignatures troncals i formació bàsica de primer any:
- **[[Índex - Àlgebra 1|Àlgebra Lineal 1]]:** Sistemes d'equacions lineals, matrius, determinants i espais vectorials.
- **[[Índex - Fonaments 1|Fonaments de les Matemàtiques 1]]:** Lògica, mètodes de demostració, teoria de conjunts, ordres i equivalència.
- **[[Índex - Funcions 1|Funcions de Variable Real 1]]:** Nombres reals, completesa, cardinalitat de Cantor, successions i criteris de límits.
- **[[Índex - Mecànica Clàssica|Mecànica Clàssica]]:** Anàlisi dimensional, cinemàtica 1D/2D/3D, dinàmica newtoniana, treball i energia, moment lineal, rotació, moment angular, gravitació universal i oscil·lacions.

---

### 2. [[Índex - 2n Curs|Segon Curs]]
Assignatures avançades de segon any:
- **[[Índex - Anàlisi Matemàtica|Anàlisi Matemàtica]]:** Sèries numèriques, convergència absoluta, successions i sèries de funcions, convergència uniforme, sèries de potències, integrals impròpies i sèries de Fourier.

---

## Pautes de Navegació a Obsidian

> [!TIP] Com moure's ràpidament
> - **Cerca global ràpida:** Prem `Ctrl + O` (o `Cmd + O` a macOS) per obrir qualsevol nota directament escrivint el seu nom.
> - **Vista de graf (*Graph View*):** Prem `Ctrl + G` per explorar visualment com es connecten els conceptes entre assignatures i cursos.
> - **Compilació del Llibre:** Pots generar un document HTML / llibre complet amb el script `uv run scripts/generar_llibre.py` (consulta el [`README.md`](README.md) per a la instal·lació), admet opcions per filtrar per curs, semestre o assignatura com: 
> 	- `uv run scripts/generar_llibre.py -c 1` per generar el llibre de primer.
> 	- `uv run scripts/generar_llibre.py -s 2` per generar el llibre del 2n semestre de primer (els semestres es numeren de l'1 al 8 al llarg del grau: `-s 3` és el 1r semestre de segon).
> 	- `uv run scripts/generar_llibre.py -a Fonaments` per generar el llibre amb totes les assignatures el nom de les quals contingui `Fonaments` (sense distingir majúscules ni accents).
> 		- Si fem `-a F` generarà el llibre de Fonaments i Funcions.
> 	- `uv run scripts/generar_llibre.py --check` no genera cap llibre: revisa enllaços trencats i fórmules incorrectes i indica el fitxer i la línia. És recomanable fer-ho abans de pujar canvis.
> 	- `uv run scripts/generar_llibre.py -s 1 -e compacte` genera el llibre amb un estil alternatiu: `compacte`, `fosc` o `esquema` (detalls al [`README.md`](README.md)).
> - Obrint aquest fitxer html en el navegador pots descarregar el llibre com a **PDF**. Si tens [Node.js](https://nodejs.org) instal·lat, les fórmules ja vénen renderitzades i el llibre es pot llegir sense connexió.
> - **Afegir nous apunts:** Consulta el document guia situat a l'arrel: [`GUIA_APUNTS.md`](GUIA_APUNTS.md).
