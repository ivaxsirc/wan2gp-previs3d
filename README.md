# Previs 3D per a WanGP / Previs 3D for WanGP

[Català](#català) · [English](#english)

---

## Català

> **Per provar-lo:** copia la carpeta `wan2gp-previs3d` dins de `plugins` de WanGP i reinicia'l. Les eines noves (postura d'una foto,
> gent d'una foto, mobles d'una foto, moviment d'un vídeo, afinar amb ImageSR Flash, retocar a WanDini) necessiten **WanGP 24** o
> posterior. És un projecte personal i no comercial, en proves: hi pot haver errors. ActionMesh V2, SAM 3D i altres models de WanGP
> tenen llicències **només per a ús no comercial**. El cos humà ve de MakeHuman/MPFB2 (CC0).
> **Instal·lació:** WanGP → Plugins → Install New Plugin → `https://github.com/ivaxsirc/wan2gp-previs3d`.
> **Guia pas a pas: [GUIA.md](GUIA.md)** (també dins de Previs, amb el botó **Guia**).

Previs 3D munta un plató en clay gris a partir d'una descripció, te'l deixa editar en 3D i en captura fotogrames des de les
càmeres de pla. Després converteix cada fotograma en una imatge realista amb H3-Image i l'envia a un pla de Showrunner com a
imatge d'inici o de final.

La interfície està en català i en anglès (botó CA/EN a dalt a la dreta). Els prompts que van a Deepy i a H3-Image s'escriuen en
anglès, perquè és com millor funcionen els models.

### Instal·lació

1. Copia la carpeta `wan2gp-previs3d` dins de la carpeta `plugins` de WanGP.
2. Reinicia WanGP. Apareix la pestanya **Previs 3D** (també es pot obrir a pantalla completa a `/previs3d/`).
3. Per muntar platons a partir d'una descripció cal **Deepy Prime** (Configuració > Deepy / Prompt Enhancer).

No cal internet: three.js va inclòs dins del plugin.

### Com es treballa

1. **Plató**: crea'n un i, si és per a una producció, tria-la a la barra superior juntament amb el pla.
2. **Munta**: descriu el lloc, qui hi ha i què fan, i prem *Munta*. Deepy col·loca formes, figures amb postura, objectes
   descrits i càmeres, en metres i amb mides reals. Amb *Fer models*, els objectes descrits (un cotxe, una estàtua…) es converteixen
   en models 3D: H3-Image en fa una imatge i TRELLIS.2 la malla.
3. **Corregeix**: mou (W), gira (E) i escala (R). Les figures són maniquins articulats d'artista; a *Cos* tries home, dona o nen
   o nena (amb les seves proporcions), i el prompt realista ho diu. Selecciona una figura i prem *Posa articulacions* (P) per girar braços, cames o
   el cap. Si una cosa no fa la mida que toca, *Mesura* (M) dos punts i posa'n la mida real.
4. **Calca una imatge (opcional)**: a la càmera, *Imatge per calcar* posa una imatge semitransparent damunt la vista. Fes coincidir
   la càmera (objectiu, posició, *Mira cap a*) amb les parets de la imatge i després mou i escala els objectes fins que quedin damunt
   seu. Així les mides del plató surten de la teva imatge. La imatge no surt mai als fotogrames.
5. **Enquadra**: tria *A través de…* (o prem C) per mirar per la càmera del pla. Arrossegant mous la càmera; l'objectiu es canvia
   a l'inspector (18 a 135 mm).
5. **Captura** (Espai): desa el fotograma clay i el seu mapa de profunditat. Per a un pla amb moviment, captura l'inici, canvia
   les postures i captura el final.
6. **Realista**: en un fotograma d'un escaneig, **Restaura la captura** (per defecte) dona la captura, amb els forats omplerts, com a
   imatge 1 a Qwen Image 2.1 (o H3-Image), i les fotos reals del lloc com a referència de com és cada cosa: el model redibuixa el llit,
   els quadres i la fusta on són a la captura, sense moure res ni inventar-los. *Fidelitat a la captura* fa que parteixi de la captura
   mateixa (imatge a imatge): amb un escaneig de splats, al 70% només en millora l'aspecte i no pot moure res. Amb fotos de persones es fa en dues passades: primer
   l'habitació amb persones reals al lloc dels maniquins, i després només les cares, amb cada figura nomenada pel cos, la postura i el lloc. Amb **Respecta les posicions**, Z-Image ControlNet dibuixa primer una foto sobre el mapa de
   profunditat del fotograma, de manera que parets, mobles i persones queden on són, i després H3-Image li dona l'aspecte de les
   referències sense moure res. En un fotograma d'un escaneig, aquesta segona passada també agafa els colors, materials i quadres
   de l'escaneig vist des de la mateixa càmera (*Agafa els colors de l'escaneig*): com que coincideix píxel a píxel amb la foto de
   l'estructura, no es mou res. Els forats de l'escaneig s'omplen amb els colors del voltant, i el mapa de profunditat d'un escaneig
   s'iguala abans de passar-lo a Z-Image, perquè un objecte molt a prop de la càmera no deixi el llit i el terra en el mateix gris. **Des de les fotos reals** (fotogrames d'un escaneig) gira la foto original més propera a la càmera
   fins a l'angle del fotograma amb Qwen Image 2.1 i el LoRA AnyAngle (de lilylilith, descarregat un cop des del diàleg i
   verificat pel seu hash), de manera que el lloc es veu com a la foto de debò. **Més lliure** fa servir només H3-Image, que pot recompondre l'escena. Afegeix imatges de referència i digues què mostra cadascuna: una **persona** (i quina figura és), el **lloc**,
   un **objecte** o un **estil**. Les figures que interpreta algú del repartiment de Showrunner ja surten amb la seva foto. El prompt
   es pot retocar.
7. **Envia**: el fotograma realista va al pla triat com a imatge d'inici o de final.

### Una casa sencera

Les caixes que es diuen com un moble (cadira, llit, sofà, taula, armari, nevera, vàter, banyera, cotxe…) es dibuixen com aquell moble de fang, a la seva mida; a l'inspector, **Forma** ho canvia. **Una habitació a partir de fotos** fa que Deepy refaci en fang una habitació real (parets, portes, finestres i mobles) a partir d'una a quatre fotos, amb una càmera i la primera foto de fons per corregir-la calcant. Tota una casa va en un sol plató. Cada objecte té una **planta** i una **habitació** (a l'inspector). El selector de planta de sobre
la llista amaga les plantes de dalt mentre edites, i **+ Planta** n'afegeix una 3 m més amunt; a l'inspector del plató es canvia el
nom i l'alçada de cada planta. A la llista, clicant el nom d'una habitació (o **Només**) es veu només aquella habitació, retallada a les seves parets i vista des de dalt; cada habitació també es pot **amagar** mentre edites o **moure** sencera. **Captura el fotograma** des de la vista lliure captura el que s'hi veu, amb aquest retall inclòs, a través d'una càmera anomenada «Vista lliure». Deepy també munta
cases: "casa de dues plantes amb sala, cuina i garatge a baix, dos dormitoris i bany a dalt, terrassa amb piscina".

### Escanejar un lloc real

**WorldMirror 2.0 (recomanat).** Fa *Gaussian splats* en lloc de punts: vist des d'un angle nou, el lloc sembla una foto i no un
núvol de punts, i les imatges realistes el respecten molt millor. Els splats es veuen i es capturen; els punts es mantenen
(invisibles) per al mapa de profunditat, els talls i la màscara de les figures. *Mostra'l com a splats* a l'inspector de l'escaneig
canvia entre splats i punts. *Neteja de fantasmes* amaga els splats tènues: la còpia transparent d'un quadre o d'una paret
que deixa de vegades la reconstrucció. Els splats es dibuixen amb Spark (World Labs, MIT).

**Difix (NVIDIA, opcional, només ús no comercial).** A *Restaura la captura*, *Descarrega Difix* baixa un cop (uns 5 GB) el model que
NVIDIA va fer per netejar vistes de reconstruccions 3D. Si està marcat, neteja la captura guiat per la foto real més propera abans
de restaurar l'habitació. Si falla (per exemple, per falta de memòria de vídeo), la restauració continua sense.


*Escaneja un lloc amb fotos o vídeo* reconstrueix un núvol de punts amb MapAnything (en metres), LingBot-Map 2 (almenys 8 fotos
o un vídeo, escala relativa), MoGe-2 (una foto) o Depth Anything 3. Un escaneig a escala relativa es posa a la mida real amb
l'eina *Mesura*.

**Posat a terra.** Els models de reconstrucció retornen l'escena des de la primera càmera, per sota del terra i sovint inclinada.
En importar-la, el plugin troba el terra real, l'anivella a l'alçada 0, la centra, apaga el terra infinit (que tapava el terra
escanejat) i posa la càmera del plató al lloc de la primera foto. Si l'escala és relativa, l'estima suposant que les fotos es van fer
a 1,55 m: comprova-la amb *Mesura*. El botó *Posa a terra* de l'escaneig ho torna a fer (per a escanejos antics o moguts a mà), i
*Amaga el sostre* el treu només mentre edites.

**Treure el que tapa.** Per fer un pla tancat sense un gran angular, posa la càmera fora de l'habitació (darrere una paret, en
una cantonada o a dalt de tot) i posa *Mira cap a* sobre el que vols veure. *Treu el que tapa* troba tot el que hi ha entre la
càmera i aquest punt, sigui quina sigui l'habitació (dormitori, menjador en L, bany, cuina): les parets de davant (dues en una
cantonada), un envà, un armari, una mampara o el sostre si mires des de dalt. Els objectes de fang s'amaguen només per a aquesta
càmera; un escaneig (o un model d'una habitació sencera) es talla seguint cada superfície que tapa. El terra de davant, els mobles
baixos i el que mira la càmera no es toquen mai. Si encara queda alguna cosa, prem *Clica el que vols treure* i clica-la a la
vista. *Mostra-ho tot* ho torna a posar tot; els talls es queden on són encara que moguis la càmera, i també s'apliquen al mapa
de profunditat.

**Una casa sencera.** Amb LingBot-Map 2, tria la *Mida del lloc*: una habitació (32 fotogrames del vídeo, 1 milió de punts), un pis
o una casa (256 fotogrames, 3 milions) o una casa gran o diverses plantes (1.024 fotogrames, 4 milions). Grava un sol vídeo continu
caminant per totes les habitacions i portes i torna al punt de partida. Un recorregut lent de 3 a 10 minuts funciona bé.

Les fotos i el vídeo de l'escaneig es guarden. Quan fas realista un fotograma d'un plató escanejat, el diàleg hi afegeix sol les
dues fotos originals preses des del punt de vista més semblant al de la càmera (o els fotogrames del vídeo), com a referència del
lloc. Així la imatge final copia l'aspecte real del lloc encara que la reconstrucció tingui poca qualitat. *De l'escaneig…* en
mostra més, ordenades per proximitat.

### On es desa

A la carpeta de configuració de WanGP: `settings/previs3d/scenes/<plató>/` (`scene.json`, models, escanejos i fotogrames). Els
platons esborrats van a `settings/previs3d/.trash/`.

### Models

Es poden canviar al botó *Models*: el model que dibuixa els objectes, el que en fa la malla (TRELLIS.2, Hunyuan3D 2.1 o TripoSG),
el de reconstrucció, el de l'estructura (Z-Image ControlNet) i el que fa realistes els fotogrames.

### Limitacions

- La connexió amb Showrunner fa servir la seva API per a plugins (WanGP 24.10 o posterior); amb un WanGP més antic, la seva API web interna.
- La qualitat del plató que munta Deepy depèn del model que faci servir; per això tot és editable a mà.

---

## English

> **To try it:** copy the `wan2gp-previs3d` folder into WanGP's `plugins` folder and restart WanGP. The newest tools (pose from a photo,
> people from a photo, furniture from a photo, motion from a video, sharpening with ImageSR Flash, retouching in WanDini) need
> **WanGP 24** or later. It is a personal, non-commercial project, still being tested: expect bugs. ActionMesh V2, SAM 3D and other
> WanGP models are licensed for **non-commercial use only**. The human body comes from MakeHuman/MPFB2 (CC0).
> **Install:** WanGP → Plugins → Install New Plugin → `https://github.com/ivaxsirc/wan2gp-previs3d`.
> **Step-by-step guide: [GUIDE.md](GUIDE.md)** (also inside Previs, with the **Guide** button).

Previs 3D lays out a grey clay set from a description, lets you edit it in 3D and captures frames from its shot cameras. It then
turns each frame into a realistic picture with H3-Image and sends it to a Showrunner shot as its start or end picture.

The interface is in English and Catalan (CA/EN switch, top right). Prompts sent to Deepy and H3-Image are written in English,
which the models follow best.

### Install

1. Copy the `wan2gp-previs3d` folder into WanGP's `plugins` folder.
2. Restart WanGP. A **Previs 3D** tab appears (full screen at `/previs3d/`).
3. Laying out a set from a description needs **Deepy Prime** (Configuration > Deepy / Prompt Enhancer).

No internet needed: three.js ships inside the plugin.

### Workflow

1. **Set**: create one and, if it is for a production, pick the production and the shot in the top bar.
2. **Lay out**: describe the place, who is in it and what they do, then press *Lay out*. Deepy places shapes, posed figures,
   described objects and cameras, in metres at real sizes. With *Make models*, described objects (a car, a statue…) become 3D
   models: H3-Image draws them, TRELLIS.2 makes the mesh.
3. **Fix**: move (W), turn (E), scale (R). Figures are articulated artist's mannequins; *Body* picks a man, a woman or a child
   (with their proportions), and the realistic prompt says so. Select a figure and press *Pose joints* (P) to turn arms, legs or head. When something is
   the wrong size, *Measure* (M) two points and type the real length.
4. **Frame**: choose *Through…* (or press C) to look through the shot camera. Dragging moves the camera; the lens is set in the
   inspector (18 to 135 mm).
5. **Capture** (Space): keeps the clay frame and its depth map. For a shot with movement, capture the start, change the poses and
   capture the end.
6. **Realistic**: on a frame of a scan, **Restore the capture** (the default) gives the capture, its holes filled, to Qwen Image 2.1
   (or H3-Image) as picture 1, and the real photos of the place as the reference for what each thing looks like: the model redraws the
   bed, the paintings and the wood where the capture has them, without moving or inventing them. With pictures of people it takes two
   passes: first the room with real people where the mannequins are, then only the faces, each figure named by body, pose and place. With **Keep positions**, Z-Image ControlNet first draws a photo on the frame's depth map, so walls,
   furniture and people stay where they are, then H3-Image gives it the look of the references without moving anything. On a frame of a scan, that second pass also takes the
   colours, materials and paintings of the scan seen from the same camera (*Take the colours from the scan*): it lines up pixel for
   pixel with the structure photo, so nothing moves. The scan's holes are filled with the colours around them, and a scan's depth map is
   equalised before it goes to Z-Image, so that something very near the camera does not leave the bed and the floor in the same grey. **Freer**
   uses H3-Image alone, which may recompose the scene. **From the real photos** (frames of a scan) turns the original photo nearest to
   the camera to the frame's angle with Qwen Image 2.1 and the AnyAngle LoRA (by lilylilith, downloaded once from the dialog and
   checked by its hash), so the place looks as in the real photo. Add reference pictures and say what each shows: a **person** (and which figure they are), the **place**, an
   **object** or a **look**. Figures played by a Showrunner cast member start with their picture. The prompt can be edited.
7. **Send**: the realistic frame goes to the chosen shot as its start or end picture.

### Scanning a real place

**WorldMirror 2.0 (recommended).** Makes *Gaussian splats* instead of points: seen from a new angle, the place looks like a photo
rather than a cloud of dots, so realistic pictures keep it much better. The splats are shown and captured; the points stay (invisible)
for the depth map, the cuts and the figures' mask. *Show as splats* in the scan's inspector switches between splats and points.
Splats are drawn with Spark (World Labs, MIT).

**Difix (NVIDIA, optional, non-commercial use only).** In *Restore the capture*, *Download Difix* fetches once (about 5 GB) the model
NVIDIA made to clean views of 3D reconstructions. When ticked, it cleans the capture, guided by the nearest real photo, before the
room is restored. If it fails (for instance, out of video memory), the restore goes on without it.


*Scan a place from photos or video* reconstructs a point cloud with MapAnything (metric), LingBot-Map 2 (8+ photos or a video,
relative scale), MoGe-2 (one photo) or Depth Anything 3. A relative-scale scan gets its real size with the *Measure* tool.

**Standing on the floor.** Reconstruction models return the scene from the first camera, under the floor and often tilted. On
import the plugin finds the real floor, levels it at height 0, centres it, turns off the endless floor (which hid the scanned floor)
and puts the set's camera where the first photo was taken. A relative-scale scan gets an estimated size, assuming the photos were
taken at 1.55 m: check it with *Measure*. The scan's *Stand on the floor* button does it again (for older scans, or after moving one
by hand), and *Hide the ceiling* removes it while editing only.

**Taking out what is in the way.** For a close shot without a wide lens, put the camera outside the room (behind a wall, in a
corner or high above) and put *Looks at* on what you want to see. *Take out what is in the way* finds everything between the
camera and that point, whatever the room (a bedroom, an L-shaped dining room, a bathroom, a kitchen): the walls in front (two in a
corner), a partition, a wardrobe, a shower screen, or the ceiling when looking from above. Clay objects are hidden for that camera
only; a scan (or a model of a whole room) is cut along each surface in the way. The floor in front, low furniture and what the
camera looks at are never touched. If something is still in the way, press *Click what to take out* and click it in the view.
*Show everything* brings it all back; the cuts stay where they are when the camera moves, and apply to the depth map too.

**A whole home.** With LingBot-Map 2, choose the *Size of the place*: one room (32 video frames, 1 million points), a flat or a house
(256 frames, 3 million) or a large house or several floors (1024 frames, 4 million). Record one continuous video walking through
every room and doorway and back to where you started. A slow 3 to 10 minute walk works well.

The scan's photos and video are kept. When you make a frame of a scanned set realistic, the dialog adds the two original photos (or
video frames) taken nearest to the frame's camera as references of the place, so the picture copies the real place even when the
reconstruction is rough. *From the scan…* lists more, nearest first.

### Where things are kept

In WanGP's settings folder: `settings/previs3d/scenes/<set>/` (`scene.json`, models, scans and frames). Deleted sets go to
`settings/previs3d/.trash/`.

### Models

Change them with the *Models* button: the model that draws objects, the one that makes their mesh (TRELLIS.2, Hunyuan3D 2.1 or
TripoSG), the reconstruction model, the structure model (Z-Image ControlNet) and the one that makes frames realistic.

### Limits

- The Showrunner link uses its API for plugins (WanGP 24.10 or later); with an older WanGP, its internal web API.
- How good Deepy's layout is depends on the model it runs; that is why everything stays editable by hand.

three.js (MIT) is included under `web/vendor/three/`.

- **WinkyUpscaler 2** (faithful ×2/×4 enlarging): network `winkynet.py` by Luca Castelli (zyromay / Winky, https://getwinky.me), Apache-2.0; its weights are downloaded apart from Models.
- **GNM Body** (Google, https://github.com/google/GNM, Apache 2.0, `web/assets/GNM_LICENSE.txt`): `web/assets/gnm.json`, made from its body and OpenXR head models: the body, the 68 OpenXR face expressions moved onto it, and body shapes fitted to MakeHuman's (women, men, ages, weight and muscle). The «Face that moves» body.
- **LivePortrait** («Retouch the face»): the human part of https://github.com/KwaiVGI/LivePortrait in `liveportrait/` (MIT, Kuaishou), used by `faceedit.py`; its weights are downloaded apart from Models. Its face detector (insightface's SCRFD, `det_10g.onnx`) is for non-commercial use.
