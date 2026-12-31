# Previs 3D — Guia

*[English version: GUIDE.md](GUIDE.md)*

Previs 3D és un **plató de cinema virtual** dins de WanGP. Hi muntes un lloc en 3D, hi poses persones i objectes, enquadres cada pla
amb una càmera i converteixes cada fotograma en una **imatge realista** que respecta on és cada cosa. Aquestes imatges serveixen
com a fotograma d'inici o de final d'un vídeo, o es poden enviar a Showrunner.

És un projecte personal i no comercial, i encara està en proves: hi pot haver errors. Quan alguna cosa falli, mira l'apartat
[Si alguna cosa falla](#11-si-alguna-cosa-falla).

**Índex**

1. [Instal·lació](#1-installació)
2. [La pantalla i les tecles](#2-la-pantalla-i-les-tecles)
3. [El primer plató en cinc minuts](#3-el-primer-plató-en-cinc-minuts)
4. [Muntar el lloc](#4-muntar-el-lloc)
5. [Escanejar un lloc real](#5-escanejar-un-lloc-real)
6. [Persones](#6-persones)
7. [Càmeres i fotogrames](#7-càmeres-i-fotogrames)
8. [La imatge realista](#8-la-imatge-realista)
9. [Models](#9-models)
10. [Showrunner i Deepy](#10-showrunner-i-deepy)
11. [Si alguna cosa falla](#11-si-alguna-cosa-falla)
12. [Llicències i crèdits](#12-llicències-i-crèdits)

---

## 1. Instal·lació

**Des de WanGP (la manera fàcil):**

1. A WanGP, obre la pestanya **Plugins**.
2. A **Install New Plugin**, enganxa aquesta adreça i prem **Download and Install Plugin**:
   `https://github.com/ivaxsirc/wan2gp-previs3d`
3. Marca **Previs 3D** a la llista de plugins i prem **Save Settings**.
4. Reinicia WanGP. Apareix la pestanya **Previs 3D**.

**A mà, des d'un zip:**

1. Descomprimeix el zip i copia la carpeta `wan2gp-previs3d` dins de la carpeta `plugins` de WanGP
   (amb Pinokio: `pinokio\api\wan2gp.git\app\plugins`).
2. Reinicia WanGP. Si no apareix la pestanya, activa'l a **Plugins** com a dalt.
3. Per actualitzar-lo, substitueix la carpeta per la nova i torna a reiniciar WanGP.

**A tenir en compte:**

- Les eines més noves necessiten **WanGP 24** o posterior. La resta funciona amb versions anteriors.
- La primera vegada que facis servir un model, WanGP el descarrega: aquella primera vegada triga més.
- No cal Blender ni cap altre programa.

## 2. La pantalla i les tecles

- **A dalt**: **Els teus platós** (obrir, crear o canviar de plató), la frase **Descriu el plató** amb el botó **Munta**,
  **Persones** (el repartiment amb fotos), l'idioma **CA / EN** i **Models**.
- **Panell esquerre**: tot el que pots afegir (formes, figures, càmeres, cases, habitacions, escanejos…) i, a sota, la llista
  de tot el que hi ha al plató.
- **Al mig**: el plató en 3D. Arrossega per mirar al voltant; amb la roda del ratolí t'hi apropes.
- **Panell dret**: les opcions del que tens seleccionat.
- **A baix**: els fotogrames capturats i les feines que s'estan fent.

| Tecla | Què fa |
|---|---|
| **W** / **E** / **R** | Moure / girar / escalar el que tens seleccionat |
| **P** | Posar articulacions: clica una part del cos (l'avantbraç → el colze, la cuixa → el maluc…) i gira-la |
| **M** | Mesurar entre dos punts |
| **F** | Centrar la vista en el que tens seleccionat |
| **C** | Mirar per la càmera (i tornar a la vista lliure) |
| **Espai** | Capturar el fotograma |
| **Ctrl+Z** / **Ctrl+Y** | Desfer / refer |
| **Ctrl+D** | Duplicar |
| **Esc** | Deixar el que estàs fent (un clic pendent, una mesura…) |

## 3. El primer plató en cinc minuts

1. **Els teus platós → nou plató.**
2. A **Descriu el plató**, escriu el lloc, qui hi ha, on són i què fan. Per exemple:
   *«Una cuina petita amb una taula al mig; una dona asseguda a la taula llegint i un home dret a la finestra.»*
3. Prem **Munta**. Deepy hi posa les parets, els mobles, les figures i una càmera, en metres.
   Amb **Fer models** marcat, els mobles es fan com a models 3D de debò (triga més); sense, són formes senzilles.
4. Prem **C** per mirar per la càmera, ajusta-la i prem **Espai** per capturar el fotograma.
5. Obre el fotograma a baix i prem **Fes-lo realista**.

Tot el que surt de Deepy es pot moure, canviar o esborrar després.

## 4. Muntar el lloc

### Formes i objectes

- **Caixa, Paret, Terra, Columna, Esfera, Con, Escales**: formes simples per esbossar. Un cop afegides, canvia'n la mida a l'inspector.
- **Objecte descrit**: escriu què és (un cotxe vermell, una estàtua, una barca) i es fa un model 3D.
- **Importa un model (GLB, PLY)**: un model teu o un escaneig fet amb un altre programa.
- **Marca'l a la foto**: qualsevol objecte agafa la forma d'una foto que li donis. Marques l'objecte a la foto amb un rectangle,
  amb el contorn o escrivint-ne el nom. Un edifici, o qualsevol cosa de 6 m o més, es fa **com un lloc escanejat**.

### Cases i habitacions

- **Una casa a partir dels plànols**: puges els plànols i es fan les parets, portes, finestres, vidres i mobles.
  - Si el plànol és dibuixat a mà, es redibuixa net abans de llegir-lo. Comprova les mides.
  - Pots corregir l'estructura a Photoshop abans de construir-la: **Parets dibuixades al plànol (PSD)** (capa «Murs»)
    i **Mobles del plànol (PSD)**.
- **Una casa a partir d'una descripció**: la casa sencera a partir de paraules (habitacions, plantes, mides).
- **Canvia-ho amb paraules**: «fes la cuina més gran», «posa una finestra a la paret del fons»…
- **Façana des d'una foto (PSD)**: un costat de la casa tornat a fer amb les finestres i portes que es veuen a la foto
  (capes «Façana» i «Finestres»).
- **Una habitació a partir de fotos**: unes fotos d'una habitació real es converteixen en una habitació 3D,
  amb els colors de les fotos.
- **Mobles d'una foto**: una foto d'una habitació; cada moble surt com un objecte per separat, dret a terra i en metres.
  A **Busca també** pots afegir coses que vulguis que trobi (hamaca, piano…), en català o en anglès.
- **El plànol d'una casa a partir de fotos**, **Comprova la casa amb fotos**: per contrastar la casa 3D amb fotos reals.
- **Storyboard** (a dalt de tot dels fotogrames): baixa un PDF amb tots els fotogrames en fulls A4, en ordre i numerats. De cada pla
hi surt la imatge (la realista amb el fang en un racó, només la realista o només el fang), el nom de la càmera, l'objectiu, l'alçada
de la càmera, qui hi surt i les **Notes per al storyboard** que hagis escrit a la càmera. Tries 2, 3 o 4 plans per fila.

**Recorregut per la casa**: una càmera a cada habitació, en l'ordre d'un passeig (vegeu l'apartat 7).

### Plantes

En una casa de diverses plantes pots triar quina es veu (**Planta**, **Totes les plantes**), treure els sostres per veure-hi a dins
(**Sense sostres**), moure una planta sencera, afegir-ne una de nova (**+ Planta**) i **Uneix les plantes** si queda un forat entre elles.

## 5. Escanejar un lloc real

**Escaneja un lloc amb fotos o vídeo** converteix fotos o un vídeo d'un lloc real (una casa, un jardí, una piscina) en un model 3D.

1. Puja les fotos o el vídeo. Per a una casa sencera, grava un sol vídeo continu caminant, passant per totes les habitacions.
2. Tria el model. **Grog3D** és el que fa la malla més neta.
   - **Escena**: *Una habitació o un objecte*, o *Un edifici o un lloc vist des de fora*.
   - **Més detall**: més passos i textura de 4096 (triga més).
   - **Posa els píxels de les fotos sobre la malla** (marcat per defecte): enganxa les fotos de debò sobre el model, molt més definit.
   - **I abans, cada foto ×2, fidel (WinkyUpscaler)**: cada foto es fa el doble de gran sense inventar res, per a una textura més nítida.
3. Si fas servir un vídeo, Previs en tria les fotos. Les pots revisar: **✕** esborra les repetides o borroses,
   **Afegeix fotos** n'afegeix de teves i **Afegeix-ne més del vídeo** n'agafa més.

**Només tens una foto d'un edifici?** Obre **Només tens una foto d'un edifici? Un model de vídeo li fa la volta**: un model de vídeo fa la volta a l'edifici
(en arc o la volta sencera, a 720p o 1080p) i aquell vídeo es fa servir per escanejar. Si tanques la finestra mentre es fa, quan
la tornis a obrir hi trobaràs les fotos.

### Després d'escanejar

Selecciona l'escaneig i, a l'inspector:

- **Mida real**: **A escala real amb MoGe-2** mesura la foto en metres i posa l'escaneig a la seva mida. Si saps quant fa
  alguna cosa, escriu-ho a **O la seva alçada real (m)**. El terra queda a terra.
- **Les coses de l'escaneig → Separa'l en objectes**: cada moble o cosa que troba es converteix en un objecte separat, que pots
  moure o treure. **Busca també** hi afegeix més coses per buscar. Si ja tenies imatges d'aquests objectes, es conserven.
- **Fes les càmeres**: una càmera exactament on es va fer cada foto marcada, amb la foto de fons. Hi pots posar persones i
  objectes 3D a sobre, acostar-te, afinar la foto i fer-la més realista.

## 6. Persones

### Afegir una persona

- **Figura**: un maniquí articulat. A l'inspector en tries el cos (home, dona o infant), l'alçada i la postura.
- **Una persona, descrita**: escriu qui és, què fa i on és. Per exemple:
  - *«una nena de 6 anys asseguda al sofà»*
  - *«una dona amb banyador nedant a la piscina»*
  - *«un home recolzat a la barana amb un colze, mirant el mar»*

  Després pots:
  - prémer **Posa-la-hi** i deixar que la col·loqui ella: si dius on és (*a la vora dreta de la piscina*, *al fons*, *a la banda
    de la finestra*), la busca a la foto de la càmera;
  - o **Clica on al 3D…** i clicar el punt exacte. En una cadira, un sofà o un llit s'hi asseu o s'hi estira; a terra, s'hi queda dreta.

  **Postura**: si la frase diu una postura de la llista (dreta, caminant, asseguda, estirada, nedant, agenollada, saludant…),
  la figura la pren de seguida. Si és qualsevol altra (*fent una foto amb el mòbil*, *estirant-se després de córrer*…), amb
  **Qualsevol altra postura, a partir de la frase** marcat la figura surt dreta i, uns segons després, agafa aquella postura:
  Previs dibuixa una persona en aquella postura i en llegeix el cos. Si alguna articulació no queda bé, corregeix-la amb **P**.
- **Gent d'una foto**: cada persona d'una foto es converteix en una figura, amb la seva postura i el seu lloc.

### Opcions de la figura

- **Postura**: la llista de postures, o **P** per moure cada articulació a mà. **Enlaire** l'aixeca de terra.
- **Com a la foto…**: la figura copia la postura d'una persona d'una foto (braços, cames, esquena, cap i mans).
- Les opcions d'una figura són en cinc pestanyes: **Qui és**, **Cos i roba**, **Postura i lloc**, **Cara** i **Moviment**.
- **Inventa algú…** (pestanya Qui és): una persona realista que no existeix, amb la cara, el cos sencer i els dos girs de vídeo.
- **Foto real**, **Foto de la cara** i **Foto de la roba** (pestanya Qui és): la persona sencera, la cara ben gran i què porta. La cara és per als estils dibuixats i per a «Mira-ho a la foto».
- **Que es mogui com un vídeo**: la figura copia el que fa la persona d'un vídeo, amb el seu propi cos. Tria el vídeo (una persona, tot el cos a la vista, càmera quieta, sense talls), on comença i quant dura. Després pots triar el tros, la velocitat, si es repeteix i si avança per terra. Es veu al **Pla en moviment**; **Moment** tria com queda al plató.
- **Digues-ho amb paraules** (al costat): escrius què ha de fer la persona, H3 en fa un vídeo petit i la figura el copia. **El seu vídeo** ensenya d'on surt el moviment. Per a cops i salts, marca **Acció ràpida**.
- **La cara d'un vídeo**: la figura copia les expressions, els llavis, els ulls i el cap d'algú que parla o actua davant la càmera. Et pots gravar tu amb el mòbil, de prop i de cara. Es llegeix al navegador mateix: el vídeo no s'envia enlloc. La **força de l'expressió** la fa més suau o més marcada. Si el vídeo del cos també ensenya bé la cara, marca-hi **La cara també**. No va amb personatges 3D fets amb fotos. Prem **Mira com es mou** per veure-ho al plató; al vídeo final surt amb **Pla en moviment**.
- **Amb la foto real** (pestanya Cara): **Mira-ho a la foto** ensenya la foto de la persona fent la cara de la figura, i **Que actuï el vídeo** li fa fer tot el vídeo. Només es veu des de l'angle de la foto. **Fes servir aquesta cara per a la imatge** la dona al realista i al dibuix.
- **Un model 3D animat**: una altra manera, que converteix la persona del vídeo en un model 3D sencer que es mou; amb el lliscador tries quin moment es veu. No es mou al «Pla en moviment».
- **Cos realista**: un cos humà de debò en lloc del maniquí, amb edat, pes, musculatura, roba, cabell i sabates.
  Entre la roba hi ha **biquini** i **banyador**. La roba és orientativa: la imatge realista dibuixa la roba de debò a partir
  de la **Roba**, l'**Aspecte** i les fotos.
- **Foto real**: una foto de la persona de debò. A la imatge realista aquella persona es dibuixa a partir de la foto (cara,
  cabell, roba) amb la postura de la figura.
- **Roba** i **Foto de la roba**: per vestir la persona amb una altra roba que la de la seva foto. La cara continua sent la de la
  foto real, i la roba és la que escrius (*un biquini vermell*, *un vestit negre amb corbata*) o la d'una foto (la peça sola o algú
  que la porta: només se n'agafa la roba). Si escrius un biquini o un banyador, el cos realista també es vesteix així.
  També ho pots posar directament a «Una persona, descrita».
- **Personatge 3D → Fes el personatge**: un personatge 3D fet a partir de fotos d'algú, posat sobre la figura.
- **Cara que es mou** (amb **Cos realista**): fa servir el cos de GNM, de Google, que té ulls, dents i llengua. Amb aquest cos,
  l'**Expressió** es veu també en 3D: al plató, a l'Estudi de retrat i a les captures.
- **Expressió**: neutra, somriu, somriure ample, riu, sorpresa, morrets, arrufa les celles, trista, enfadada, ulls entretancats,
  celles amunt, ulls tancats o arrufa el nas, o escrita amb les teves paraules. Surt a la imatge realista (la cara 3D no canvia).
- **Mirada**: cap on mira el cap, o a la càmera.
- **Gira el cap**, **Cap amunt o avall** i **Inclina el cap**: tres lliscadors per moure el cap sense haver de fer servir **P**.
- **Les meves postures**: **Desa aquesta postura…** guarda la postura de la figura amb un nom, i **Fes-ne servir una…** la posa a
  qualsevol figura de qualsevol plató.
- **Estudi de retrat → Obre l'estudi…**: la figura sola, tal com està al plató, sobre un fons d'estudi.
  - **Vista**: de cara, a ¾ (dreta o esquerra), de perfil (dret o esquerre) o d'esquena, d'un sol clic; arrossegant hi gires al voltant.
  - **Enquadrament**: tot el cos, o cap i espatlles.
  - **Com es veu**: tal com és, argila blanca, filferro o esquelet (el costat esquerre en blau i el dret en vermell).
  - **Fons** gris, blanc, negre o verd (per retallar), l'**objectiu**, d'on ve la llum i a quina alçada, la llum de contorn i l'ombra.
  - **Desa aquesta vista**, o **Desa totes les vistes (zip)**: les sis vistes d'un cop (o 24, en totes les maneres de veure-la),
    per fer-les servir de referència.
- **Estudi d'objecte → Obre l'estudi…** (a l'inspector de qualsevol moble, cotxe o model): el mateix per a les coses. Hi ha també
  vistes des de dalt, quatre formats i el fons **transparent**. **Tota l'habitació…** mostra tot el que hi ha a la seva habitació i,
  sense res seleccionat, **Tot el plató…** ho mostra tot, sense teulada ni sostres si vols. Si el model mira cap a una altra banda,
  prem **El davant és un altre costat**. El plató no canvia.

**Persones** (a dalt) és el repartiment: hi poses una foto de cada persona i Deepy dona a cada figura la foto que li toca.

## 7. Càmeres i fotogrames

1. **Càmera** afegeix una càmera on estàs mirant. Prem **C** per mirar-hi a través.
2. A l'inspector hi ha l'**Objectiu** (en mm), la posició i cap on mira.
3. **Imatge per calcar** (opcional): una imatge damunt la vista per fer coincidir el plató amb una foto real. No surt mai als fotogrames.
4. Les càmeres fetes a partir de les fotos d'un escaneig poden fer servir la foto **de fons**: el que poses en 3D queda davant
   de la foto, i allò que hi ha darrere de l'escaneig s'amaga. Pots acostar-t'hi (zoom) i afinar la foto.
5. **Revisa el pla** (a l'inspector de la càmera): abans de fer-lo realista, mostra la vista de la càmera amb un cercle vermell a
   cada problema: figures que suren o s'enfonsen, mans, colzes, genolls, peus o el cap ficats dins d'un moble, el cap tallat per
   dalt, un tall just als genolls o als turmells, una figura mig fora per un costat o amb el cap amagat darrere d'alguna cosa.
   Clicant una línia selecciones aquella figura per arreglar-ho.
6. **Captura el fotograma** (**Espai**): desa el render de fang, el mapa de profunditat i on és cada persona.
   Per a un pla amb moviment, captura l'inici, canvia les postures i captura el final.

**Pla en moviment** (al costat de Storyboard): el plató de fang, animat.

1. Captura un fotograma. Canvia les persones de lloc i de postura, mou la càmera si vols, i captura'n un altre.
2. Prem **Pla en moviment**, tria **Des de** i **Fins a**, i la durada (de 4,5 a 15 segons). Qui canvia de lloc hi va caminant.
   Si ha de voltar una taula, captura també un fotograma a mig camí i marca'l a **Passant per**.
   Amb una figura que es mou com un vídeo n'hi ha prou amb un fotograma. Per a cops, salts i balls, marca **Acció ràpida**: es filma a
   càmera lenta i el pas realista el torna a la velocitat normal (un pla de 5 segons en dona 2,5).
   Quan el facis realista, **Què segueix** tria entre els volums (plans generals) i les línies fines del fang (primers plans i cares que
   parlen: el mapa de profunditat gairebé no ensenya la boca). Si surten massa marcats el cabell o la roba del fang, abaixa **Seguir el plató**.
3. **Vista prèvia** t'ho ensenya en un moment. **Fes el pla** en fa dos vídeos: el de fang i el mapa de profunditat.
4. **Fes-lo realista amb H3…**: MiniMax H3 segueix aquell moviment. Abans, fes realista el primer fotograma: el vídeo n'agafa l'aspecte.
   Prova'l primer a 480p i en mode ràpid.

Amb un sol fotograma, a **Fins a** pots triar un moviment de càmera: acostar-se, fer la volta, pujar, girar…

**Recorregut per la casa**: una càmera a cada habitació, entrant per la porta, i un fotograma de cadascuna. Fes realista el primer
amb «El mateix per a totes les habitacions del recorregut» i després envia-ho tot a Showrunner.

## 8. La imatge realista

Obre un fotograma i prem **Fes-lo realista**.

- **Model**: el que fa la imatge (Qwen Image 2.1, Qwen Image Edit 2511, H3-Image, P-H3-Image…).
- **Imatges de referència**: fotos que diuen com ha de ser cada cosa. De cadascuna digues si és una **persona** (i quina figura),
  el **lloc**, un **objecte**, un **estil** (tot l'aspecte) o **només una part de l'aspecte**. Amb una foto del lloc real, pots triar si
  n'agafa només la llum i l'aspecte o també el contingut.
  - **Només una part de l'aspecte**: marca què n'ha d'agafar, una cosa o més d'una: **la llum**, **els colors**, **el material** o
    **l'ambient** (hora, temps, boira). Amb el material, escriu on va («el sofà», «el terra»); si ho deixes buit, va allà on encaixi.
  - **No n'agafis**: el que no ha de copiar d'aquella foto («els mobles», «el rètol»). Ho pots escriure en català.
  - Va millor que cada foto doni una cosa diferent. Si dues donen la llum, t'avisa.
  - A «Textura + realisme» també es fan servir (menys les fotos de lloc). A «Objecte per objecte», «Pas a pas» i «Ideogram», no:
    allà cada cosa surt de la seva pròpia foto, i les referències es veuen apagades.
- **Respecta les posicions**: primer es dibuixa una foto sobre el mapa de profunditat, perquè les parets, els mobles i les persones
  quedin al seu lloc. Va molt bé en plans tancats.
- Les persones amb **foto real** es tornen a dibuixar a partir de la seva foto, amb la postura de la figura.

Sobre una imatge realista:

- **Fes-la més realista**: una passada més de llum, ombres i textures, sense moure res.
  - **Conserva les persones tal com eren (la cara)**: les persones amb foto real es tornen a posar com eren abans,
    perquè no se'n perdi la cara.
  - El **LoRA Anything2Real** ajuda a fer-ho més fotogràfic (es baixa amb un botó, vegeu l'apartat 9).
- **Revisa objecte per objecte**: tria la foto de cada objecte i fes-la servir com a referència perquè s'assembli al de debò.
  Si busques «taula» i en surten tres, **Assigna-les totes** dona a cada objecte la seva.
- **Afinar i ampliar**: **Només afina aquesta** (més nitidesa) o **Només amplia aquesta ×2/×4, fidel (WinkyUpscaler)**,
  que fa la imatge més gran sense inventar res.
- **Comprova-la**: compara la imatge realista amb la de fang fent servir SAM 3. Marca amb un requadre vermell una figura que no hi és
  o s'ha mogut, una persona que no és al plató i un objecte gran que no hi és o ha canviat.
- **Corregeix només això**: pinta amb el pinzell la part que està malament (una mica més enllà), escriu què hi falla o com ha de
  ser («aquesta mà té sis dits», «el quadre és una marina») i, si vols, posa-hi una foto de com ha de quedar. Només es torna a fer
  aquella part; la resta de la imatge queda igual i surt com a versió nova, per comparar-la amb el lliscador.
- **Retoca la cara** (cal baixar LivePortrait a **Models → Cares amb lliscadors**): mou la cara de la mateixa imatge amb lliscadors.
  Si hi ha més d'una persona, clica la cara que vols. Pots girar una mica el cap, obrir o tancar els ulls, picar l'ullet, moure
  les celles i la mirada, obrir la boca, somriure, ensenyar les dents o fer morrets; els botons (somriu, sorpresa, ulls tancats…)
  hi posen un punt de partida. La pell i els ulls continuen sent els de la imatge. **Abans** (mantingues-lo premut) la mostra com
  era, i **Desa-la com a versió nova** la guarda. Els girs petits queden millor; per girar molt el cap, gira el de la figura.
- **Retoca-la a WanDini**: obre la imatge a WanDini (WanGP 24) per girar-hi un objecte en 3D o retocar-la.
- **Fes una altra versió**, compara versions amb el lliscador, **Desa aquesta imatge** o **Desa tots els passos**.

**Retoca una foto** (botó de dalt): obre qualsevol foto del teu ordinador i, amb lliscadors, mou-li la mirada, les parpelles, el cap o la boca. Es desa a les baixades, tan gran com era. Cal LivePortrait (*Models* → *Cares amb lliscadors*).

### Dibuixar-la: anime, còmic, aquarel·la

El botó **Estil** de cada fotograma (o **Dibuixa-la…** quan mires una versió) el dibuixa en un altre estil: **anime**, **anime senzill** (línia
neta i colors plans), **còmic**, **aquarel·la** o **dibuixos en 3D**. Pot partir del fang o d'una imatge realista ja feta, que sol sortir millor.
El dibuix es guarda com una versió més. A partir del segon, tria a **Mateix traç i personatges que** un dibuix anterior, perquè tothom sigui el
mateix personatge a tots els plans. Un **Pla en moviment** que comença amb un dibuix també surt dibuixat.

Per fixar les cares, a la finestra d'**Estil** posa una **Foto** a cada persona i prem **Dibuixa el personatge**: surt de cara, de tres quarts i de
perfil en aquell estil. Si t'agrada, tots els dibuixos en aquest estil faran servir aquella cara, també sobre una versió ja feta.

Amb **Com una pel·lícula (realista)** el mateix fotograma surt com filmat, també a partir d'un dibuix. Les persones són **inventades**: escriu com són
i prem **Inventa algú**, després **Dibuixa el personatge**, i seran les mateixes a tots els plans.

Les cares de lluny es repassen soles: cada una es pinta gran a partir del seu personatge i es torna a posar al lloc. També ho pots demanar
després, amb **Cares de prop**, mirant una versió.

Si ja tens els personatges fets amb IA, a la finestra d'**Estil** prem **Ja tinc la fitxa…** i posa-hi una imatge ampla amb les tres vistes de
costat: de cara, de tres quarts i de perfil. Amb diverses persones, el programa fa primer el lloc i després cada persona sola. Els fotogrames d'abans de la v330 s'han de tornar a capturar.

### Persones que no estan dretes

Per a persones assegudes, estirades, nedant o amb una postura feta a mà, la imatge realista fa servir **PoseStudio** o **P-H3**,
que segueixen la postura del maniquí. El **LoRA de PoseStudio** es baixa amb un botó, a la mateixa finestra o a **Models**.

## 9. Models

El botó **Models** (a dalt a la dreta) diu quins models es fan servir a cada cosa i quins tens. Alguns s'hi baixen amb un sol botó,
i ja queden a la carpeta que toca de WanGP:

- **LoRA Anything2Real**: imatges més fotogràfiques amb el Qwen Image Edit.
- **LoRA de PoseStudio** i **AnyAngle**: persones a partir de la seva foto, en qualsevol postura.
- **LivePortrait** (Cares amb lliscadors): per a **Retoca la cara**. Uns 500 MB.
- **WinkyUpscaler 2** (Ampliar sense inventar): ×2 o ×4 fidel per a fotos de càmera, escanejos i imatges realistes.

Els altres models (Grog3D, MoGe-2, SAM 3, SAM 3D Body, Qwen…) els descarrega WanGP la primera vegada que es fan servir.

## 10. Showrunner i Deepy

- Pots demanar a **Deepy** que munti un plató, hi posi persones, enquadri plans i torni les imatges realistes d'inici i de final.
- **Des de Showrunner** (WanGP 24.10 o posterior): a **Cast**, cada fitxa de **lloc** té el botó **Open in Previs 3D**. La primera vegada
  tries com començar: un plató nou amb la seva descripció, un de nou a partir de les seves imatges, o un que ja tens. Després, el botó
  obre sempre el plató d'aquell lloc.
- **El repartiment**: sense res seleccionat, el panell del plató mostra les persones de la producció. **Posa-la al plató…** fa que una
  figura sigui aquella persona, amb el nom, la foto i, si vols, l'aspecte en 3D. Si canvies la foto a Showrunner, prem **↻**.
- Si el plató és un lloc de la producció, la imatge d'aquell lloc dona l'aspecte a la imatge realista. La pots treure de la llista.
- **Envia** (a cada fotograma) porta la imatge a un pla, com a inici o final, o a la fitxa d'un **lloc**. «Com a imatge principal» fa que
  els plans d'aquell lloc la facin servir. A Showrunner ho pots desfer. Si la fitxa o el pla està bloquejat, t'ho diu.
- Previs pot llegir el guió 3D de Showrunner i muntar-ne el plató.

## 11. Si alguna cosa falla

- Copia del registre de WanGP les línies que tinguin `[Previs 3D]` i `Traceback`, i envia-les.
- Si un model no hi és, **Models** et diu quin falta.
- Consells:
  - Descriu les persones amb la seva roba a la frase o a la foto real; un cos nu empeny la imatge cap a una persona nua.
  - Posa una **foto real** a la figura quan vulguis una persona concreta: en manté la cara i la roba.
  - Si una persona surt gegant o petita en un escaneig, posa primer l'escaneig a **Mida real**.
  - Si una postura descrita surt estranya, descriu-la una mica més.

## 12. Llicències i crèdits

Previs 3D és un projecte personal i no comercial. Alguns models de WanGP que fa servir (SAM 3D, ActionMesh i altres) només es
poden fer servir per a **ús no comercial**. El cos humà ve de MakeHuman / MPFB2 (CC0, domini públic). WinkyUpscaler 2 és de
llicència Apache-2.0, com MediaPipe, el lector de cares de Google. Els detalls de cada model són al [README](README.md).
