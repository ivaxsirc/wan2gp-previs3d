# Previs 3D — Tutorial

*English first · [Català més avall](#català)*

---

## English

Previs 3D is a **virtual film set** inside WanGP. You build a place in 3D, put people and objects in it, frame each shot with a
camera, and turn each frame into a **realistic picture** that keeps exactly where everything is. Those pictures can then be used as
start or end frames for video, or sent to Showrunner.

It is a personal, non-commercial project and is still being tested: expect bugs, and please send the WanGP log when something fails.

### 1. Install

1. In WanGP, open **Apps & PlugIn Manager**.
2. Under **Install from URL**, paste `https://github.com/ivaxsirc/wan2gp-previs3d` and click **Download and Install from URL**.
3. Restart WanGP. A **Previs 3D** tab appears. If you had copied it by hand, delete the `plugins/wan2gp-previs3d` folder first (your scenes are kept).
4. The newest tools (marked **WanGP 24** below) need WanGP 24 or later. Everything else works on older versions.
5. The first time you use a model, WanGP downloads it. That first run is slower.

### 2. The screen

- **Left panel**: everything you can add (furniture, people, houses, rooms, photos…).
- **Middle**: the 3D set. Drag to look around; scroll to zoom.
- **Right panel (inspector)**: the settings of whatever is selected.
- **Bottom**: the captured frames.

Keyboard: **W** move, **E** rotate, **R** scale, **P** pose joints, **M** measure, **C** look through the camera, **Space** capture a frame.

### 3. Build the place

| Option | What it does |
|---|---|
| **Build** (describe the place) | Deepy reads your description and places shapes, figures, objects and cameras in metres. |
| **A house from floor plans** | Upload floor plans: walls, doors, windows, glass and furniture are built. A PSD with layers lets you check and correct the structure in Photoshop before building. |
| **Clean the sketch** | In «A house from floor plans», a plan drawn by hand is redrawn clean (straight walls, doors, windows, each room with its name and size) before it is read. Check the numbers. |
| **A room from photos** | Photos of a real room become a 3D room. |
| **Furniture from a photo** *(WanGP 24)* | One photo of a room: each piece of furniture becomes its own object, with its shape and colours, standing on the floor in metres. The photo's camera is added with the photo over its view, to compare. In «Also look for» you can add things in English (piano, aquarium…). |
| **Described object** | Describe an object (a car, a statue…) and it becomes a 3D model. |
| **Scan a real place** | A scan (splats) of a real place becomes the set. |
| **Mark it in a photo** | Any object (a car, a tree, a building) takes the shape of a photo you give it. A building, or anything 6 m or bigger, is shaped like a scanned place (Grog3D); you can also choose «Like a scanned place». |

Use **W / E / R** to move, rotate and scale anything. **M** measures two points so you can set the real size.

### 4. People

Every figure is an articulated mannequin. In the inspector:

- **Body**: man, woman or child, and its **height**.
- **Pose**: standing, walking, sitting, pointing, waving, arms crossed… Press **P** and click a part of the body (forearm → elbow,
  thigh → hip, head…) to turn any joint by hand.
- **Realistic body**: a real human body (MakeHuman, public domain) instead of the mannequin. It takes every pose. You can set:
  - **Age** (1 to 90; the proportions change: a toddler has a big head and short legs) and, for children, **Boy / Girl**.
  - **Weight** and **Muscle**.
  - **Clothes on top**, **Clothes below**, **Hair**, **Shoes**, each with its colour. These are simple shapes; the realistic picture
    draws the real clothes from the «Look» text and the photo.
  - **Looks like**: *A person* or *A white sculpture* (the same body and face, white, without hair or colours).
- **Real photo**: a photo of the actual person. In the realistic picture, that person is drawn again **from the photo** (face, hair,
  clothes) in the **exact pose of the figure**.
- **Pose from a photo** *(WanGP 24)*: «Like in a photo…» — the figure copies the pose of a person in any photo (arms, legs, back,
  head, hands). It stays where it is.
- **Motion from a video** *(WanGP 24)*: the figure becomes the subject of a short video and moves like it; the **Moment** slider
  chooses which instant is shown. Non-commercial models.
- **3D character**: a 3D character made from photos of someone, put on the figure.

Quicker ways to add people (left panel):

- **A person, described**: write who it is and what they do («a 6-year-old girl sitting on the sofa», «a man with a red jacket
  and jeans waving»). Age, clothes, hair and pose are read from your words; click where to place them.
- **People from a photo** *(WanGP 24)*: everyone in a photo becomes a figure with their pose and place.

### 5. Cameras and frames

1. Add a camera, then **Look through it** (**C**). Drag to move it; set the lens (18–135 mm) in the inspector.
2. **Tracing image** (optional): put a picture over the view to match the set to it. It never appears in the frames.
3. **Capture** (**Space**): saves the frame (the clay render, its depth map and where every person is). For a moving shot,
   capture the start, change the poses, then capture the end.
4. **A tour of the house**: a camera in each room, entering by its door, in the order of a walk, and a frame of each. Make the
   first one realistic with «The same for every room of the tour», then **Send → The whole tour**: each Showrunner shot walks
   from one room to the next (create the shots in Showrunner first).

### 6. The realistic picture

Open a frame and choose **Make it realistic**:

- Pick the model (H3-Image, P-H3-Image, Qwen Image 2.1…).
- Add **reference images** and say what each one shows: a **person** (and which figure), the **place**, an **object** or a **style**.
- **Respect the positions**: first a photo is drawn over the depth map so walls, furniture and people stay exactly in place.
- People with a **real photo** are drawn again at the end from their photo, in the figure's pose, and blended in. The optional
  **PoseStudio LoRA** (button in the dialog) follows the pose more closely.

On a realistic picture you can then:

- **Make it more real**: one more light pass (light, shadows, textures) without moving anything. Option: **then sharpen it**
  (ImageSR 2.0 Flash ×1, *WanGP 24*), or **Only sharpen this one**.
- **Retouch in WanDini** *(WanGP 24)*: opens the picture in WanDini, where you can select an object and turn it in 3D inside the picture.
- **Make another version**, compare versions with the slider, save one image or all the steps.

### 7. Showrunner and Deepy

- Deepy can build a set, add people, frame shots and return realistic start and end frames.
- Showrunner's **3D screenplay** can be read by Previs 3D to build its set.

### 8. Tips

- Use **Realistic body** figures, dressed, for people in realistic pictures: a bare body pushes the picture towards a bare person.
- Give people a **real photo** when you want a specific person: it keeps their face and clothes.
- If something fails, copy the lines of the WanGP log with `Traceback` and `[Previs 3D]`.

### Licences

Previs 3D is a personal, non-commercial project. Some WanGP models it uses (ActionMesh V2, SAM 3D, others) are licensed for
**non-commercial use only**. The human body comes from MakeHuman / MPFB2 (CC0, public domain).

---

## Català

Previs 3D és un **plató de cinema virtual** dins de WanGP. Hi muntes un lloc en 3D, hi poses persones i objectes, enquadres cada
pla amb una càmera i converteixes cada fotograma en una **imatge realista** que manté exactament on és cada cosa. Aquestes imatges
serveixen com a fotograma d'inici o de final per a vídeo, o es poden enviar a Showrunner.

És un projecte personal i no comercial, i encara està en proves: hi pot haver errors. Quan alguna cosa falli, envia el registre de WanGP.

### 1. Instal·lació

1. A WanGP, obre **Apps & PlugIn Manager**.
2. A **Install from URL**, enganxa `https://github.com/ivaxsirc/wan2gp-previs3d` i prem **Download and Install from URL**.
3. Reinicia WanGP. Apareix una pestanya **Previs 3D**. Si ja el tenies copiat a mà, esborra abans la carpeta `plugins/wan2gp-previs3d` (les escenes es conserven).
4. Les eines més noves (marcades amb **WanGP 24**) necessiten WanGP 24 o posterior. La resta funciona amb versions anteriors.
5. La primera vegada que facis servir un model, WanGP el descarrega. Aquella primera vegada triga més.

### 2. La pantalla

- **Panell esquerre**: tot el que pots afegir (mobles, persones, cases, habitacions, fotos…).
- **Al mig**: el plató 3D. Arrossega per mirar al voltant; amb la roda del ratolí t'hi apropes.
- **Panell dret (inspector)**: les opcions del que tens seleccionat.
- **A baix**: els fotogrames capturats.

Tecles: **W** moure, **E** girar, **R** escalar, **P** posar articulacions, **M** mesurar, **C** mirar per la càmera, **Espai** capturar.

### 3. Munta el lloc

| Opció | Què fa |
|---|---|
| **Munta** (descriu el lloc) | Deepy llegeix la descripció i hi col·loca formes, figures, objectes i càmeres, en metres. |
| **Una casa a partir dels plànols** | Puges els plànols i es fan les parets, portes, finestres, vidres i mobles. Un PSD amb capes et deixa revisar i corregir l'estructura amb Photoshop abans de construir-la. |
| **Neteja l'esbós** | A «Una casa a partir dels plànols», un plànol dibuixat a mà es redibuixa net (parets rectes, portes, finestres, cada habitació amb el nom i la mida) abans de llegir-lo. Comprova els números. |
| **Una habitació a partir de fotos** | Unes fotos d'una habitació real es converteixen en una habitació 3D. |
| **Mobles d'una foto** *(WanGP 24)* | Una sola foto d'una habitació: cada moble surt com un objecte per separat, amb la seva forma i colors, dret a terra i en metres. També s'hi afegeix la càmera de la foto, amb la foto a sobre, per comparar. A «Busca també» hi pots afegir coses en anglès (piano, aquarium…). |
| **Objecte descrit** | Descrius un objecte (un cotxe, una estàtua…) i es converteix en un model 3D. |
| **Escaneja un lloc real** | Un escaneig (splats) d'un lloc real es converteix en el plató. |
| **Marca'l en una foto** | Qualsevol objecte (un cotxe, un arbre, un edifici) agafa la forma d'una foto que li donis. Un edifici, o qualsevol cosa de 6 m o més, es fa com un lloc escanejat (Grog3D); també pots triar «Com un lloc escanejat». |

Amb **W / E / R** mous, gires i escales qualsevol cosa. Amb **M** mesures dos punts i hi poses la mida real.

### 4. Persones

Cada figura és un maniquí articulat. A l'inspector:

- **Cos**: home, dona o infant, i la seva **alçada**.
- **Postura**: dreta, caminant, asseguda, assenyalant, saludant, braços creuats… Prem **P** i clica una part del cos
  (l'avantbraç → el colze, la cuixa → el maluc, el cap…) per girar qualsevol articulació a mà.
- **Cos realista**: un cos humà de debò (MakeHuman, de domini públic) en lloc del maniquí. Agafa totes les postures. Hi pots triar:
  - **Edat** (d'1 a 90 anys; les proporcions canvien: un nen petit té el cap gran i les cames curtes) i, per als infants, **Nen / Nena**.
  - **Pes** i **Musculatura**.
  - **Roba de dalt**, **Roba de baix**, **Cabell** i **Sabates**, cadascun amb el seu color. Són formes senzilles; la imatge
    realista dibuixa la roba de debò a partir del text de l'«Aspecte» i de la foto.
  - **Com es veu**: *Una persona* o *Una escultura blanca* (el mateix cos i la mateixa cara, blanc, sense cabell ni colors).
- **Foto real**: una foto de la persona de debò. A la imatge realista, aquella persona es torna a dibuixar **a partir de la foto**
  (cara, cabell, roba) amb la **postura exacta de la figura**.
- **Postura d'una foto** *(WanGP 24)*: «Com a la foto…» — la figura copia la postura d'una persona de qualsevol foto (braços,
  cames, esquena, cap i mans). Es queda on és.
- **Moviment d'un vídeo** *(WanGP 24)*: la figura es converteix en el subjecte d'un vídeo curt i es mou com ell; amb el lliscador
  **Moment** tries quin instant es veu. Són models d'ús no comercial.
- **Personatge 3D**: un personatge 3D fet a partir de fotos d'algú, posat a la figura.

Maneres més ràpides d'afegir gent (panell esquerre):

- **Una persona, descrita**: escriu qui és i què fa («una nena de 6 anys asseguda al sofà», «un home amb jaqueta vermella i
  texans saludant»). L'edat, la roba, el cabell i la postura surten de les teves paraules; després cliques on la vols.
- **Gent d'una foto** *(WanGP 24)*: cada persona d'una foto es converteix en una figura, amb la seva postura i el seu lloc.

### 5. Càmeres i fotogrames

1. Afegeix una càmera i **mira-hi a través** (**C**). Arrossegant la mous; l'objectiu (18–135 mm) es canvia a l'inspector.
2. **Imatge per calcar** (opcional): posa una imatge damunt la vista per fer coincidir el plató amb ella. No surt mai als fotogrames.
3. **Captura** (**Espai**): desa el fotograma (el render de fang, el mapa de profunditat i on és cada persona). Per a un pla amb
   moviment, captura l'inici, canvia les postures i captura el final.
4. **Recorregut per la casa**: una càmera a cada habitació, entrant per la porta, en l'ordre d'un passeig, i un fotograma de
   cadascuna. Fes realista el primer amb «El mateix per a totes les habitacions del recorregut» i després **Envia → Tot el
   recorregut**: cada pla de Showrunner camina d'una habitació a la següent (crea primer els plans a Showrunner).

### 6. La imatge realista

Obre un fotograma i tria **Fes-la realista**:

- Tria el model (H3-Image, P-H3-Image, Qwen Image 2.1…).
- Afegeix **imatges de referència** i digues què mostra cadascuna: una **persona** (i quina figura és), el **lloc**, un **objecte**
  o un **estil**.
- **Respecta les posicions**: primer es dibuixa una foto sobre el mapa de profunditat, perquè les parets, els mobles i les persones
  quedin exactament al seu lloc.
- Les persones amb **foto real** es tornen a dibuixar al final a partir de la seva foto, amb la postura de la figura, i s'integren
  a la imatge. El **LoRA PoseStudio**, opcional (botó a la mateixa finestra), segueix més bé la postura.

Sobre una imatge realista pots:

- **Fes-la més realista**: una passada més de llum, ombres i textures, sense moure res. Opció: **i després afina-la**
  (ImageSR 2.0 Flash ×1, *WanGP 24*), o **Només afina aquesta**.
- **Retoca-la a WanDini** *(WanGP 24)*: obre la imatge a WanDini, on pots seleccionar un objecte i girar-lo en 3D dins de la imatge.
- **Fes una altra versió**, comparar versions amb el lliscador, desar una imatge o tots els passos.

### 7. Showrunner i Deepy

- Deepy pot muntar un plató, afegir-hi persones, enquadrar plans i tornar les imatges realistes d'inici i de final.
- Previs 3D pot llegir el **guió 3D** de Showrunner i muntar-ne el plató.

### 8. Consells

- A les imatges realistes, fes servir figures amb **Cos realista** i vestides: un cos nu empeny la imatge cap a una persona nua.
- Posa una **foto real** a la figura quan vulguis una persona concreta: en manté la cara i la roba.
- Si alguna cosa falla, copia les línies del registre de WanGP que tinguin `Traceback` i `[Previs 3D]`.

### Llicències

Previs 3D és un projecte personal i no comercial. Alguns models de WanGP que fa servir (ActionMesh V2, SAM 3D i altres) només es
poden fer servir per a **ús no comercial**. El cos humà ve de MakeHuman / MPFB2 (CC0, domini públic).
