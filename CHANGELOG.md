# Previs 3D: versions / versions

## v337
- **Retoca una foto** (botó nou a dalt, al costat de Guia; idea de l'usuari). Obres qualsevol foto del teu ordinador, sense plató ni figura, i amb lliscadors li mous la mirada, les parpelles, el cap, la boca… Fa servir LivePortrait.
- **Es desa amb la mateixa mida i qualitat** (PNG, a les baixades). LivePortrait només treballa a 512 píxels: ara només diu cap on es mou cada cosa, i els píxels són els de la teva foto. El que no es mou no es toca.

## v336
- **Estil «com una pel·lícula»: ja no surt gent de més.** El lloc es pintava buit, però el text del plató parlava de persones i el model n'hi posava. Ara no rep aquella part del text, i el programa mira si hi ha algú: ho repeteix i, si cal, l'esborra.
- **Cap cap d'estàtua**: la figura guarda el color de la pell (només la roba va en gris i sense cabells), i si un cap surt de guix, es repeteix.
- **Aigua només on n'hi ha**: sortia aigua als peus del sofà.
- **«Realista» amb dues persones**: la roba ja no agafa el gris del maniquí, i menys resplendor al voltant de les persones.
- Cal tornar a capturar.

## v335
- **«Realista» amb dues persones o més**: el model també veu cada figura com una escultura blanca, sense cabells, perquè no copiï la roba llisa del maniquí. La cara i la roba surten de la foto, o de la roba que has escrit. Amb una persona no canvia res.

## v334
- **Estil «com una pel·lícula»: roba i cabells de veritat** (idea de l'usuari: li sortia millor amb la figura com una escultura blanca). El model copiava la roba llisa i el casquet de cabells del maniquí. Ara cada persona es captura també en blanc, amb la forma de la roba i sense cabells, i els colors es diuen amb paraules. No cal canviar res a la figura.
- Els nens i les figures pintades amb una foto es fan com abans.
- Cal tornar a capturar els fotogrames.

## v333
- **Les persones ja no semblen retallades i enganxades** (a Realista amb dues o més persones, i a Estil «com una pel·lícula»). Al final, el model refà la unió amb el lloc: l'aigua, l'herba o el llit tapen el que toca, hi ha ombres on es recolzen, i es completen els trossos de roba que faltaven. Serveix per a qualsevol escena.
- Els caps es conserven tal com han sortit, amb la llum nova. Si el model els canvia, ho repeteix un cop, i si no, es queda la unió d'abans.
- L'anime i «Realista» amb una persona no canvien.

## v332
- **Dues persones juntes, també a Realista.** Si es tocaven, el programa les veia com una de sola i en podia pintar una dues vegades. Ara cadascuna es fa sola i sencera, des de la seva figura, i es posa al seu lloc sense tapar l'altra.
- Amb dues o més persones, també es diu cap on mira cada cap i, amb LivePortrait, es comprova.
- Amb **una** persona, «Realista» fa exactament el mateix que abans.

## v331
- **Els caps miren on toca, a Estil.** El model copiava l'angle de la foto, que és de front. Ara una persona girada o d'esquena es dibuixa sense la foto; si té fitxa, només amb la vista que hi correspon. La cara s'hi posa després, de prop.
- **Es comprova.** Amb LivePortrait instal·lat, el programa mesura cap on mira cada cara: si mira malament, la repeteix un cop, i una cara nova mal girada no es fa servir.
- També es té en compte si el cap mira amunt o avall (als fotogrames capturats a partir d'ara).
- Fora els puntets blancs entre els dits i els cabells.

## v330
- **Dues persones juntes, a Estil.** Cada persona es dibuixa ara completament sola i sencera, sense veure l'altra, i després es posa al seu lloc: ja no es poden agafar la roba, la cara ni les mans. Primer es fa el lloc buit, i al final una passada suau ho lliga tot.
- **El cap mira cap on mira la figura.** Es diu si es veu de cara, de perfil o d'esquena, i ja no s'enganxa una cara de front en un cap girat.
- **Cal tornar a capturar** els fotogrames d'abans (la finestra d'Estil ho avisa).
- «Realista» no s'ha tocat.

## v329
- **Ja pots triar tothom.** Una persona amb els malucs fora del fotograma (dins l'aigua, o en un pla curt) no sortia a la llista, ni a «Realista» ni a «Estil». Ara compta si se li veu el cap, el pit o els malucs. Els fotogrames capturats amb la v324 o posterior s'arreglen sols.

## v328
- **Cada persona per separat.** A **Estil**, amb dues persones o més, el model barrejava cares, roba i llocs, o hi afegia algú. Ara primer fa el lloc i després pinta cada persona sola, amb la seva cara i la seva roba, just on és la seva figura.
- **Ja tinc la fitxa…** Pots posar la imatge de tres vistes (cara, tres quarts i perfil) dels teus personatges, també a **Com una pel·lícula**, si són creats amb IA.
- A la foto de la roba, la cara de qui la porta es tapa abans d'enviar-la al model.
- Si parteixes d'una versió que ja és d'aquell estil, només es tornen a fer les persones.

## v327
- **Foto de la cara.** A **Qui és**, al costat de la foto real i de la foto de la roba, ara també pots triar la cara sola, ben gran. D'aquí surten el personatge dibuixat, els estils dibuixats i «Mira-ho a la foto».
- La **foto de la roba** també es fa servir a **Estil**, quan parteixes del fang.

## v326
- **Inventa algú…**, ara a la pestanya **Qui és** de cada figura. En una sola finestra: escrius com és i com va vestida, i en surt la cara gran i el cos sencer de la mateixa persona. Des d'allà es fan el **gir de cara** i el **gir de cos**, i es pot baixar tot en un zip.

## v325
- **Els personatges 3D ja no s'esquincen.** Si la figura estava girada quan se li posava el personatge, la malla quedava lligada a l'esquelet amb un quart de volta de diferència, i en moure-la es trencava.
- **Vestits llargs.** La faldilla va amb els malucs i les cames com una sola tela, no se l'enduen les mans que hi reposaven, i en estirar la persona cau a terra. Una cua llarga ja no descentra el cos.
- No cal tornar a fer el personatge: s'arregla sol en obrir el plató.

## v324
- **El personatge 3D ja no perd la postura.** Si la figura estava estirada, asseguda o posada a mà, s'hi queda.
- **Cares de prop.** Quan una cara es veu de lluny, surt amb pocs detalls. Ara es pinta gran, a partir de la fitxa del personatge, i es torna a posar al seu lloc. Es fa sol en acabar un fotograma amb «Estil», i també hi ha el botó **Cares de prop** en qualsevol versió. Cal que el fotograma sigui capturat amb aquesta versió.

## v323
- **Com una pel·lícula.** El botó «Dibuix» ara es diu **Estil** i té una opció nova, **Com una pel·lícula (realista)**: surt com filmat, directe del fang o a partir d'un dibuix ja fet, amb els mateixos personatges a tots els plans.
- **Inventa algú.** Escrius com és la persona i en surt una que no existeix. Serveix per a la pel·lícula, l'anime i tots els estils, i també per a «La foto que actua».
- En «Com una pel·lícula», les cares són sempre de persones inventades. «Realista» continua igual que abans.
- Si poses la foto després de capturar el fotograma, també es fa servir.

## v322
- **Els personatges, dibuixats.** A la finestra de **Dibuix**, cada persona del fotograma pot tenir una foto i un botó **Dibuixa el personatge**: la converteix en un personatge d'aquell estil, vist de cara, de tres quarts i de perfil. El mires, i tots els plans fan servir aquella cara.
- Serveix també per **canviar les cares d'un dibuix ja fet**: parteix d'aquella versió i només canvia la cara i el cabell.
- **Arreglat:** un home podia sortir dibuixat com una noia. Ara es diu clarament si és home o dona i quin cabell porta la figura.

## v321
- **El moviment, amb paraules.** A la pestanya **Moviment**, **Digues-ho amb paraules…**: escrius què ha de fer la persona («camina tres passes, s'atura i mira enrere»), WanGP en fa un vídeo senzill amb H3 i la figura el copia. No cal gravar res.
- **Acció ràpida** fa el vídeo a càmera lenta, i la figura el fa a velocitat normal.
- **El seu vídeo** ensenya el vídeo d'on surt el moviment.

## v320
- **La foto que actua.** A la pestanya **Cara**, **Mira-ho a la foto** obre un quadre al costat del plató amb la **foto real** de la persona fent la cara que fa la figura: l'expressió que triïs o el moment del teu vídeo.
- **Que actuï el vídeo:** la foto fa tot el vídeo de la cara, i el veus en bucle.
- **Fes servir aquesta cara per a la imatge:** aquella cara passa a ser la foto de la persona, per a «Realista» i «Dibuix». Sempre pots tornar a la d'abans.
- Fa servir LivePortrait, el mateix de «Retoca la cara». Si no el tens, el botó el baixa allà mateix. Per a les cares de vídeo llegides abans d'aquesta versió, torna a llegir el vídeo: així la foto segueix la teva cara de debò.

## v319
- **El menú ja no puja sol.** En deixar anar un lliscador, o en triar qualsevol opció, es queda on era. Val per a les figures, els objectes, les càmeres i el plató.
- **Les opcions d'una figura, en cinc pestanyes:** Qui és, Cos i roba, Postura i lloc, Cara i Moviment. Es queden sempre a dalt, i la que tens oberta continua oberta quan tries una altra figura. Un punt (•) avisa que hi ha una cara o un moviment de vídeo.

## v318
- **Mira com es mou.** Les figures que copien un vídeo (cos o cara) tenen un botó que les fa moure allà mateix, al plató, sense haver de fer cap pla. En acabar, tornen a quedar com estaven.

## v317
- **El lector de cares ja no es queda a mitja baixada.** La comprovació del fitxer era massa estricta i podia rebutjar un fitxer bo. Ara ho prova tres vegades i, si WanGP no pot, el baixa el navegador. Si tot falla, l'error diu què ha arribat.

## v316
- **Dibuix: anime, còmic, aquarel·la.** Cada fotograma té el botó nou **Dibuix**, al costat de «Realista», amb cinc estils: anime, anime senzill (línia neta i colors plans), còmic, aquarel·la i dibuixos en 3D. Parteix del fang o d'una imatge realista ja feta, i manté la càmera, el lloc, les postures i les expressions.
- **Els mateixos personatges a tots els plans.** A partir del segon dibuix, copia el traç, la cara, el cabell i la roba d'un dibuix anterior del plató.
- **El pla en moviment també surt dibuixat** quan comença amb un dibuix. Si la primera imatge i l'última són d'estils diferents, t'avisa.

## v315
- **La cara d'un vídeo.** Tria una figura, **La cara d'un vídeo → Tria un vídeo…**, i copia les expressions, els llavis, els ulls, els parpelleigs i el cap de la persona del vídeo. Et pots gravar tu mateix fent l'escena. Es llegeix al navegador, sense ocupar WanGP, i el vídeo no s'envia enlloc.
- Troba també cares petites dins la imatge i les segueix. Si hi ha més d'una persona, tries quina. Per als selfies en mirall hi ha una casella que canvia dreta i esquerra.
- **La cara també**, a «Que es mogui com un vídeo»: cos i cara del mateix vídeo, sempre alhora, també si canvies la velocitat o el tros.
- **Què segueix**, en fer realista un pla en moviment: els volums, com fins ara, o **les línies fines del fang**, per a primers plans i cares que parlen. Amb una cara d'un vídeo ja surt triat.
- La figura agafa sola el cos de «Cara que es mou». Els personatges 3D fets amb fotos encara no poden moure la cara.

## v314
- **Que es mogui com un vídeo.** Tria una figura, **Que es mogui com un vídeo → Tria un vídeo…**, i la figura copia el que fa la persona del vídeo amb el seu propi cos: camina, balla, gira, salta. Els peus que toquen a terra s'hi queden clavats, i d'aquí surt quant avança. Serveix un vídeo del mòbil, de fins a 20 segons per lectura.
- Després pots triar el tros bo, la velocitat, **Repeteix-lo** (per exemple, un sol cicle de caminar) i si **avança per terra** o es queda al lloc. Tot això es canvia sense tornar a llegir el vídeo.
- Al **Pla en moviment**, amb un sol fotograma ja n'hi ha prou.
- **Acció ràpida**: el pla es filma a càmera lenta i el pas realista el torna a la velocitat normal, perquè els braços i les cames ràpids surtin sencers.
- Els fotogrames del mig («Passant per») ja no aturen el moviment.
- El «Moviment d'un vídeo» d'abans continua igual i ara es diu **Un model 3D animat**.

## v313
- **El repartiment de Showrunner, al plató.** Quan el plató està unit a una producció, el panell del plató (sense res seleccionat) mostra el repartiment amb les fotos, i diu qui surt al pla triat. **Posa-la al plató…** fa una figura nova que és aquella persona, o diu que una figura que ja hi ha és ella. La figura n'agafa el nom, la descripció, el cos (home, dona o criatura) i la foto. Amb **Amb el seu aspecte en 3D**, el cos es pinta a partir de la foto. «Interpretat per», a l'inspector, fa el mateix.
- Quan Deepy munta el plató, les figures que són algú del repartiment agafen la foto soles.
- Si el plató és un **lloc** de la producció, la seva imatge entra sola a «Fes-lo realista» i dona la llum, els colors, els materials i l'ambient. On és cada cosa ho continua dient el plató.
- **Asseure's bé.** En un seient fondo, com un sofà, les cames ja no queden ficades a dins. Un moble que és un sofà només pel nom també es reconeix com a seient. En triar la postura «Asseguda» al costat d'un seient, la figura s'hi asseu. Al «Pla en moviment», arriba fins davant del seient, es gira i s'asseu.

## v312
- **Pla en moviment.** El plató ja es pot animar. Captures un fotograma, canvies les persones de lloc i de postura (i la càmera, si vols), en captures un altre, i el botó nou **Pla en moviment** (al costat de Storyboard) fa el vídeo que va de l'un a l'altre. Qui canvia de lloc hi va **caminant** (o corrent, si va lluny en poc temps), es gira cap on va i, al final, agafa la postura del segon fotograma. **Passant per** hi afegeix fotogrames del camí, per exemple per voltar una taula.
- Amb un sol fotograma pots moure només la càmera: acostar-se, allunyar-se, desplaçar-se, fer la volta, pujar o girar.
- En surten dos vídeos de 4,5 a 15 segons, a 24 fotogrames: el de **fang** i el **mapa de profunditat**. Es poden baixar i fer servir com a guia en altres models.
- **Fes-lo realista amb H3**: MiniMax H3 Pruned (20B, el lleuger) amb ControlNet-Union segueix el mapa de profunditat del plató, comença amb la imatge realista del primer fotograma i pot acabar amb la de l'últim. Ràpid (8 passos) o sencer (20), a 480p o 720p, amb so.

## v311
- **Showrunner, amb la seva API oficial per a plugins** (de deepbeepmeep, WanGP 24.10). A Showrunner, cada fitxa de **lloc** té el botó **Open in Previs 3D**: obre el plató d'aquell lloc o, la primera vegada, te'n deixa fer un amb la seva descripció, amb les seves imatges o amb un plató que ja tens.
- **Envia** també pot portar un fotograma a la fitxa d'un lloc, com una imatge més o com la principal, a més de l'inici o el final d'un pla. Si està bloquejat, es veu el missatge de Showrunner.
- Els llocs del repartiment ja no surten com a persones: a les imatges de referència entren com a **Lloc**.
- **Les accions que crida Showrunner ja no obren cap feina de Deepy** (s'haurien quedat esperant que Showrunner acabés). La casa a partir de plànols i l'habitació a partir de fotos pregunten a l'inspector visual i tornen el resultat; la imatge realista també. Per muntar un plató amb paraules, l'agent rep les instruccions i l'escriu ell mateix. Acció nova: `make_models`.
- Arreglat: l'acció `realistic` dels agents fallava sempre.
- Amb un WanGP més antic, la connexió va com abans.

## v310
- **Estudi per a qualsevol objecte** (com l'Estudi de retrat). A l'inspector de cada moble, cotxe, paret o model 3D, «Obre l'estudi…» el mostra sol sobre un fons, amb les seves fotos i textures. **Tota l'habitació…** hi posa tot el que hi ha a la seva habitació, i, sense res seleccionat, **Tot el plató…** ho mostra tot (els escanejos no hi surten).
- Vistes: de cara, ¾, costats, d'esquena, des de dalt i des de dalt en angle, sempre enquadrades a la mida de la cosa, d'una tassa a una casa. Format 16:9, 4:3, 1:1 o 4:5; tal com és, argila blanca o filferro. «El davant és un altre costat» el gira si el model mira cap a una altra banda, sense tocar el plató. A les habitacions i cases es treuen la teulada i els sostres.
- **Fons transparent**, també a l'Estudi de retrat: el PNG surt retallat.
- «Desa aquesta vista» o totes en un zip: 8 imatges, o 24 en totes les maneres.

## v309
- **Rols més fins per a les imatges de referència.** Una foto pot donar **només una part de l'aspecte**: la llum, els colors, el material o l'ambient (hora, temps, boira), una cosa o més d'una alhora. Amb el material dius on va («el sofà», «el terra»). El text diu al model que no n'agafi res més, i on és cada cosa ho continua dient la captura.
- **No n'agafis**: a cada foto (menys les de persones) pots escriure què no n'ha de copiar («els mobles», «el rètol»). El que escrius en català es posa en anglès.
- **«Textura + realisme» ja fa servir les referències.** Fins ara ignorava els objectes i els estils de la llista i només mirava les persones i «Estil de». Ara hi van totes, menys les fotos de lloc.
- Avisa si dues fotos donen el mateix i si n'hi ha més de les que admet el model. Als mètodes que no fan servir les referències, es veuen apagades.
- Arreglat: en anglès, el tipus de cada referència es veia com a «ref:person».

## v308
- **Corregeix només això** (a la imatge realista; idea de l'article: «un cercle vermell mal dibuixat i canvia només això»). Pintes amb un pinzell la part que està malament, escrius què hi falla o com ha de ser i, si vols, hi poses una foto de referència. Es torna a fer només la zona pintada amb Qwen (el model de repintar de la configuració) i s'enganxa a la imatge, de manera que la resta queda exactament igual. Surt com a versió nova i es pot comparar amb el lliscador. Hi ha pinzell de mida variable, goma i «Esborra-ho tot».

## v307
- **Comprova-la** (a la imatge realista; idea del «revisor independent»). Compara la imatge realista amb el fang: SAM 3 hi busca les persones (cadascuna per separat) i fins a sis objectes grans pel seu nom, i el mapa del fotograma diu on era cada figura i cada objecte. Marca amb un requadre vermell una figura que no hi és o s'ha mogut, una persona que no és al plató i un objecte gran que no hi és o ha canviat, i diu quantes persones hi ha a la imatge i quantes figures al plató.

## v306
- **Revisa el pla** (a l'inspector de la càmera). Abans de fer-lo realista, mostra la vista de la càmera amb un cercle vermell numerat a cada problema i la llista a sota: figures que suren o s'enfonsen (i quants cm), mans, colzes, genolls, peus o el cap ficats dins d'un moble, el cap tallat per dalt, un tall just als genolls o als turmells, una figura mig fora per un costat o amb el cap amagat darrere d'alguna cosa. Clicant una línia se selecciona la figura. No compta com a error una figura aixecada expressament («Enlaire») o nedant.

## v305
- **Storyboard en PDF** (idea de Storyboarder). Un botó «Storyboard» a la capçalera dels fotogrames baixa un PDF amb tots els fotogrames en fulls A4 apaïsats, en ordre i numerats: la imatge (realista amb el fang en un racó, només realista o només fang), el nom de la càmera, l'objectiu, l'alçada de la càmera, qui hi surt i les notes. 2, 3 o 4 plans per fila.
- Les càmeres tenen un camp nou, **Notes per al storyboard**.

## v304
- **Cara que es mou en 3D: el cos de GNM** (Google, Apache 2.0). Amb «Cos realista», la casella nova «Cara que es mou» canvia el cos de MakeHuman pel de GNM, que té ulls (blanc, iris i nineta), dents, genives i llengua. Els botons d'**Expressió** (somriu, riu, sorpresa, ulls tancats, morrets…) li mouen la cara en 3D, al plató i a l'Estudi de retrat, amb les 68 expressions estàndard (OpenXR) de GNM passades al cos sencer. Agafa totes les postures, la roba, el cabell, l'edat i els lliscadors de pes i musculatura, com el cos de sempre: les formes de dona, home i edats s'han ajustat a les de MakeHuman.

## v303
- **Vídeo de gir més fiable** (idees de Mawari, MIT). Quan el model de vídeo accepta una imatge final, la volta sencera (d'una persona o d'un edifici) acaba exactament amb la mateixa foto amb què comença, de manera que el model ha de fer tota la volta. El prompt de la persona és ara d'«estàtua»: gira en un sol sentit, l'esquena sencera a mig vídeo, el cos rígid, els peus fixos, sense moure braços, cap, cabell ni roba. Abans de triar-ne les fotos, Previs revisa el vídeo: treu el tros final on ja no es mou res, troba on es tanca la volta, mira en quin sentit gira (i anomena bé els costats) i t'avisa si ha anat i tornat en lloc de fer la volta sencera.

## v302
- **Retoca la cara** (LivePortrait, MIT). Sobre una imatge realista, el botó nou «Retoca la cara» mou la cara de la mateixa imatge amb lliscadors: cap (girar, amunt o avall, inclinar), ulls (oberts, ullet, celles, mirada horitzontal i vertical) i boca (oberta, somriure, dents, morrets, llavis, mandíbula). Els botons d'expressió (somriu, sorpresa, ulls tancats…) posen un punt de partida. Es veu en un moment, «Abans» la compara amb l'original i «Desa-la com a versió nova» la guarda. Amb diverses persones, cliques la cara. La pell, els ulls i les arrugues són els de la imatge.
- **Models → Cares amb lliscadors**: un botó baixa LivePortrait (uns 500 MB) a la carpeta del plugin. El detector de cares (insightface) és només per a ús no comercial.
- La guia ho explica.

## v301
- **Expressió, mirada i cap** (idea de PortraitOrbit). A l'inspector de cada figura: **Expressió** amb 13 botons (neutra, somriu, somriure ample, riu, sorpresa, morrets, arrufa les celles, trista, enfadada, ulls entretancats, celles amunt, ulls tancats, arrufa el nas) o escrita; **Mirada** (cap on mira el cap, o a la càmera); i tres lliscadors per al cap (girar, amunt o avall, inclinar), que es veuen al plató i a l'Estudi de retrat. L'expressió i la mirada van a la imatge realista, també quan la persona es redibuixa a partir de la seva foto; l'expressió escrita en català es tradueix. La cara 3D no canvia: el cos realista no té una cara que es pugui deformar.

## v300
- **Estudi de retrat** (idea de PortraitOrbit): a l'inspector de cada figura, «Obre l'estudi…» mostra la figura sola, tal com està al plató (cos realista, roba, personatge 3D), sobre un fons d'estudi. Vistes d'un clic (de cara, ¾ dreta i esquerra, perfil dret i esquerre, d'esquena), tot el cos o cap i espatlles, i quatre maneres de veure-la: tal com és, argila blanca, filferro i esquelet. Fons gris, blanc, negre o verd, objectiu de 24 a 135 mm, llum principal que gira al seu voltant i a l'alçada que vulguis, llum de contorn i ombra. «Desa aquesta vista» o «Desa totes les vistes (zip)»: 6 imatges, o 24 en totes les maneres.
- **Les meves postures** (idea de Dessindai): «Desa aquesta postura…» guarda la postura d'una figura amb un nom (al servidor, `poses.json`) i «Fes-ne servir una…» la posa a qualsevol figura de qualsevol plató.
- La guia explica totes dues coses.

## v299
- **La roba de cada persona, a part de la cara.** Cada figura té **Roba** (escrita: «un biquini vermell», «un vestit negre amb corbata») i **Foto de la roba** (la peça sola o algú que la porta). Amb una foto real, la cara és la de la persona i la roba la que has triat: PoseStudio o P-H3 la dibuixen (AnyAngle copia la roba de la foto, així que en aquest cas no es fa servir), i el text de la imatge realista també la diu. La roba escrita en català es posa en anglès abans d'arribar al model. També es pot posar a «Una persona, descrita».
- **Biquini i banyador** al cos realista: «Biquini (a dalt)», «Banyador (d'una peça)» i «Biquini (a baix) o slip». Si la frase o la roba diuen biquini o banyador, la figura ja surt vestida així (un home, amb banyador curt).
- La guia explica la roba nova.

## v298
- **Guia: la instal·lació, corregida.** Ara explica la manera fàcil, des de la pestanya **Plugins** de WanGP enganxant l'adreça del GitHub (`https://github.com/ivaxsirc/wan2gp-previs3d`), i a mà amb el zip. El README també hi porta l'adreça.

## v297
- **Guia nova, en català i en anglès.** Un botó **Guia** a dalt (al costat de Models) obre la guia dins de Previs, en l'idioma triat, amb un índex clicable i un enllaç per canviar d'idioma. És el mateix text que `GUIA.md` i `GUIDE.md`, que es veuen també al GitHub. Explica pas a pas el primer plató, muntar el lloc, escanejar un lloc real (Grog3D, mida real, separar en objectes, càmeres amb la foto de fons), persones (descrites, on van, qualsevol postura), càmeres, la imatge realista, els models i què fer si alguna cosa falla. Substitueix l'antic `TUTORIAL.md`.

## v296
- **Qualsevol postura, a partir de la frase.** A «Una persona, descrita», si la frase descriu una postura que no és a la llista («recolzada a la barana amb un colze», «fent una foto amb el mòbil», «estirant-se després de córrer»…), la figura apareix de seguida al seu lloc i, uns segons després, agafa aquella postura: el model de fotos dibuixa una persona sola, de cos sencer i sobre fons gris, en aquella postura (sense el lloc, que el dibuix no necessita), i SAM 3D Body en llegeix la postura, com fa amb les fotos reals. Si la postura és a la llista (asseguda, nedant…), o n'has triat una, va com sempre. La casella «Qualsevol altra postura, a partir de la frase» ho activa (marcada per defecte). Qualsevol articulació es pot corregir a mà (P).
- El realista dibuixa les persones amb postura pròpia (a partir de la frase o feta a mà) amb PoseStudio o P-H3, que segueixen la postura del maniquí.

## v295
- **Postura nova: «Nedant».** El cos de bocaterrosa, en una braçada de crol: el braç dret estirat endavant per sobre del cap, l'esquerre enrere al llarg del cos, el cap una mica alçat per respirar i les cames llargues. Surt a la llista de postures, i la frase la tria sola amb «nedant», «nedar», «neda», «nadando» o «swimming». «Surant» o «flotant» la posen estirada panxa enlaire.
- **A l'aigua.** Mirant per una càmera amb foto de fons, «una dona nedant a la piscina» (o clicant a l'aigua) la posa a la superfície de l'aigua, mig submergida (no dreta al fons ni a sobre).
- El realista la dibuixa amb el mètode que agafa la postura del maniquí (PoseStudio o P-H3), com les persones assegudes.

## v294
- **L'escaneig a mida real, perquè les persones no surtin gegants.** Un escaneig de Grog3D no surt a mida real (es fa dins d'un cub i en col·locar-lo se n'endevina la mida); les persones sí que fan 1,70 m. A l'inspector de l'escaneig, «Mida real» diu quants metres fa ara i:
  - «A escala real amb MoGe-2»: MoGe-2 llegeix la primera foto en metres, i la distància real de cada punt de la foto a la càmera, comparada amb la de l'escaneig des de la mateixa càmera, en dona l'escala (la mediana de milers de punts).
  - «O la seva alçada real (m)»: si saps quant fa (la casa, 7,2 m), l'escrius i «Aplica».
  - Totes les peces de l'escaneig (també les separades) i les càmeres de les seves fotos s'escalen al voltant de la càmera de la primera foto, de manera que les fotos de fons continuen coincidint; el terra del plató (on es posen les persones) es queda a l'altura 0.
- Provat amb una escena de mides conegudes: el quadrat que és a 4 m de la càmera queda a 3,999 m, i les càmeres de les fotos coincideixen amb 0,1 mm.

## v293
- **WinkyUpscaler 2: ampliar sense inventar.** Un model petit (39 MB, de Luca Castelli, Apache-2.0) que amplia ×2 o ×4 de manera fidel: més nítid que una ampliació normal, sense afegir detall inventat (l'ImageSR, que sí n'afegeix, es queda per afinar). Es baixa a Models → «Ampliar sense inventar» (es comprova la suma SHA-256). Funciona amb el PyTorch de WanGP, per trossos (una foto gran hi cap).
  - **Càmera amb foto de fons:** «Més gran ×2, fidel» i «×4, fidel», per apropar-s'hi sense perdre nitidesa.
  - **Fotogrames:** a «Fes-la més realista», «Només amplia aquesta ×2 / ×4, fidel»: una versió nova.
  - **Escaneig amb Grog3D:** «I abans, cada foto ×2, fidel» abans de posar-ne els píxels a la malla: una textura més nítida, sobretot amb «Més detall» (textura de 4096).
- Provat amb el model real a la CPU: una foto de la casa reduïda a ¼ i tornada a ampliar ×4 queda més a prop de l'original que l'ampliació bicúbica (25,2 dB contra 24,6) i amb les vores més netes.

## v292
- **El 2511 sense LoRA ja no surt gris.** Sense LoRA, Previs no li deia quants passos fer, i WanGP agafava els de l'últim cop que vas fer servir el model (pocs, de LoRA ràpid): imatge grisa. Ara, sense LoRA: 30 passos i guiatge 4.
- **«Fes-la més realista» conserva la cara de les persones.** Les persones amb foto real hi entren com a referència abans que cap altra cosa («la persona del mig és exactament la de la imatge N: la mateixa cara, faccions, cabells i pell»), dins del límit de 3 imatges del 2511 (1 persona) o de 6 amb el Qwen 2.1. I l'opció nova, marcada, «Conserva les persones tal com eren (la cara)»: després del pas, la persona de la versió d'abans (la del «Realista», amb la cara bona) es torna a posar a sobre, fosa per les vores, amb la màscara de les persones del fotograma.

## v291
- **El botó del LoRA de PoseStudio ja surt.** Al diàleg «Realista», si ja tenies el LoRA d'AnyAngle, el de PoseStudio no s'ensenyava mai. Ara surten tots dos, cadascun instal·lat o amb el seu botó.
- **A Models, «Persones a partir de la seva foto»:** el LoRA d'AnyAngle (conserva la postura de la foto: persones dretes) i el de PoseStudio (agafa la postura de la figura: asseguda, estirada…), cadascun amb «Baixa» o «instal·lat». Amb tots dos, «auto» fa servir PoseStudio per a les persones que no estan dretes.

## v290
- **Una persona asseguda continua asseguda al realista.** Quan una figura té foto real, el pas «persones» la torna a dibuixar a partir de la foto. En mode «auto», sense el LoRA de PoseStudio, ho feia AnyAngle, que només gira la foto cap a la càmera i en conserva la postura (dreta). Ara, si la figura no està dreta (asseguda, estirada, agenollada, ajupida), la dibuixa PoseStudio si hi és o, si no, P-H3-Image, que agafa la postura del maniquí i la cara i la roba de la foto. Si a Models has triat AnyAngle a mà, el log avisa que per a aquesta postura cal «auto», PoseStudio o P-H3.

## v289
- **Quina banda del lloc.** «Posa-la-hi» entén la banda: «a la dreta», «a l'esquerra», «a l'altra banda / al fons», o la de davant (la més propera a la càmera, si no dius res), per a qualsevol lloc (piscina, arbre, taula…). «A la banda de…» compta com «a la vora»; «dins … a la banda dreta» la posa dins, cap a aquella banda.
- **Clicar on va, amb la frase.** Mirant per una càmera amb foto de fons, «Clica on va al 3D…» posa la persona exactament on cliques, i la frase continua comptant: es gira cap al lloc que dius i, si està asseguda a la vora o amb els peus/cames dins, s'hi asseu amb el maluc a l'alçada de la vora. Si el lloc no es troba a la foto, va igualment on has clicat.

## v288
- **«Una persona, descrita» sobre la foto de fons.** Mirant per una càmera amb la foto com a fons (v287), «Posa-la-hi» ja no demana clicar quan la frase diu un lloc que no és un seient de l'escena: busca a la frase el lloc (piscina, arbre, gespa, taula…, en català o castellà) i SAM 3 el troba a la foto. Segons la frase, tria el punt: «a la vora / al costat» = la vora més propera a la càmera, «dins» = el mig, «sobre» = la part de dalt, o si no, just davant. Des de la càmera de la foto, el punt es busca a la malla de l'escaneig (exacte, també amb «Apropa»), i la persona hi queda girada cap al lloc. Asseguda a la vora (de la piscina), té el maluc a l'alçada de la vora i una mica enrere, amb les cames per sobre de l'aigua. Si SAM 3 no troba el lloc, ho diu i pots clicar on va.

## v287
- **Les fotos de l'escaneig com a fons, amb figures 3D a sobre.** A l'inspector d'un escaneig de Grog3D (fet amb la v281 o després), «Les fotos de l'escaneig com a fons»: marques les fotos (les del vídeo de la volta, per exemple) i «Fes les càmeres» posa una càmera exactament on es va fer cada foto (la posició, el gir i la lent de Grog3D, també si després has mogut, girat o escalat l'escaneig), amb la foto com a fons dels fotogrames.
- **A la càmera, «La imatge és el fons dels fotogrames (figures 3D a sobre)».** La foto es veu sencera darrere el plató, a la vista i a la captura; l'escaneig no es dibuixa, però s'hi dibuixa primer «invisible» perquè les persones i coses 3D que hi posis quedin amagades allà on alguna cosa de la foto és davant seu. «Apropa» (1 a 4) i la posició retallen la vista de la càmera (no canvia la lent ni la perspectiva: les figures continuen encaixant). «Més gran i més nítida ×2» i «Més nítida» passen la foto per l'ImageSR 2.0 Flash (×2 o ×1) per quan t'hi apropes. Després, «Realista» o «Fes-la més realista» ho uneix en una sola foto.
- Si tornes a fer les càmeres, les de la mateixa foto es corregeixen en lloc de duplicar-se; mirant per una càmera, les altres que són al mateix lloc no es dibuixen.

## v286
- **En separar un escaneig, es reaprofiten les imatges soles que ja tenies.** Cada peça nova busca entre els objectes de l'escena un que tingui imatge sola (dibuixada o pujada a la revisió) i que sigui al seu lloc (dins de 0,6 m o de la seva mida), primer els del mateix tipus pel nom («Cadira 1» → «Cadira de fusta»). Si en troba un, la peça es queda amb aquella imatge en lloc del retall automàtic de la foto; cada objecte antic es fa servir una sola vegada. L'avís en acabar diu quines s'han reaprofitat. Els objectes antics no s'esborren.

## v285
- **Diverses troballes de SAM 3, cadascuna al seu objecte.** A la revisió («Revisa objecte per objecte» → marcar a les fotos → «Per nom (SAM 3)»), quan SAM 3 en troba dues o més (tres taules de colors diferents), surt una fila per a cadascuna, ordenades d'esquerra a dreta: el seu color, on és («a l'esquerra», «al mig», «a la dreta») i un desplegable amb els objectes (primer els del mateix tipus). «Assigna-les totes» marca cada objecte amb la seva troballa d'un sol cop. Per defecte, la troballa triada va a l'objecte que estàs marcant i les altres als següents de la llista; no deixa posar-ne dues al mateix objecte.

## v284
- **Cada cosa amb la seva foto real.** «Separa'l en objectes» desa per a cada peça el seu tros de la foto real (només ella, sobre gris clar) com a «foto sola», la mateixa que dona la revisió. Ara també busca quadres i llums penjants.
- **«Fes-la més realista» amb les fotos de cada cosa.** En mode «Com és de veritat» (o sense foto d'estil), les coses que surten a la imatge i tenen la seva foto real (les peces d'un escaneig separat, o les que has marcat o pujat a la revisió) hi van com a referències pròpies, cadascuna amb «el sofà del mig és exactament el de la imatge N: la mateixa forma, material, color, dibuix i detalls, al lloc i mida que té a la imatge 1». Vistes de prop, el model les copia molt millor que de la foto sencera. Fins a 3 amb el Qwen Image Edit 2511 i fins a 6 amb el Qwen 2.1. La foto sencera de referència va ara a 1536 px en aquest mode (abans 1024).

## v283
- **SAM 3 en català.** SAM 3 (Magic Mask) només entén l'anglès; ara el que hi escriguis es passa a l'anglès abans: les coses habituals d'un plató (cadira, taula, tauleta de nit, làmpades, gandula, piscina, persiana… i en castellà) amb un diccionari propi, a l'instant i sempre igual, amb plurals i articles («les cadires»); la resta, amb Deepy. Val per a «Per nom (SAM 3)» de la revisió (diu quina paraula ha buscat SAM 3), «Busca també» dels mobles d'una foto i de «Separa'l en objectes».

## v282
- **«Com un lloc escanejat» ja no s'atura amb «Grog3D found no surface in this scene».** Vol dir que la primera fase de Grog3D no hi ha vist res sòlid: amb un tros retallat d'una foto, els filtres d'exterior (cel, punts llunyans i solts) el poden deixar amb massa pocs punts, i la llavor també hi compta. Ara ho torna a provar sol: primer guardant tots els punts (mode interior) i després amb una altra llavor. Si cap no va, l'avís diu què fer: marcar un tros més gran de la foto, amb una mica del terra. També val per a «Escaneja un lloc» amb Grog3D.

## v281
- **Separa un escaneig de Grog3D en objectes.** A l'inspector de l'escaneig, «Separa'l en objectes»: Magic Mask busca a la primera foto les cadires, gandules, la taula, el sofà, les plantes, els arbres, la piscina, la bicicleta… (i el que hi afegeixis a «Busca també»), i la càmera d'aquella foto diu sobre quines cares de la malla cau cada marca. Les cares que la foto no veu (el darrere d'una cadira) s'uneixen a la cosa que toquen, només dins del seu espai; una cara molt més a prop o més lluny que la cosa (la paret de darrere que surt per la vora de la màscara) no en forma part. Cada cosa passa a ser un objecte propi, amb la mateixa textura, al lloc on era (també si havies mogut, girat o escalat l'escaneig); la resta (la casa, el terra) es queda amb el nom de l'escaneig. Després «Revisa objecte per objecte» els troba un per un, i a cadascun li pots posar la seva foto.
- Els escanejos de Grog3D guarden ara les càmeres col·locades com la malla, les fotos i els límits. Els d'abans d'aquesta versió s'han de tornar a fer per poder-los separar.

## v280
- **Botó «Baixa l'Anything2Real i fes-lo servir»**, sota el camp «LoRA de realisme (Qwen Image Edit 2511)» (a «Fes-la més realista» i al diàleg realista). Baixa `anything2real_2601.safetensors` (614 MB, de Hugging Face; si una còpia falla, prova l'altra) a la carpeta de LoRAs del Qwen Image Edit que fa servir WanGP (`loras\qwen`), i el deixa posat com a LoRA de realisme. Si ja hi és, el botó només el posa.
- Correcció de la nota de «Com és de veritat»: amb el Qwen Image Edit 2511 la imatge s'edita sencera i no hi ha canvi per ajustar; el canvi de 0,55 a 0,75 és per als altres models.

## v279
- **«Fes-la més realista» amb una foto de com és de veritat.** Sota «Estil de», el nou «Què n'agafa»: «Només el seu aspecte» (com fins ara: llum, color i gra, mai el contingut) o «Com és de veritat»: una foto real del mateix lloc, de la qual el model copia els materials, els marcs, la fusta, el vidre i els detalls de cada cosa, però mantenint la càmera, l'enquadrament i on és cada cosa de la imatge. Per a aquest mode, més canvi (de 0,55 a 0,75) i el Qwen Image Edit 2511. També funciona amb Ideogram. La tria es recorda entre intents.

## v278
- **Grog3D amb els píxels de les fotos.** Grog3D fa una textura a la seva mida de treball i hi perd el detall de la foto (marcs, lamel·les, vores). Però també diu on era la càmera de cada foto. Ara Previs agafa cada punt de la malla que una foto veu i hi posa el píxel de la foto a la mida original; si una cosa més propera l'amaga, no. Quan diverses fotos el veuen, guanya la que el mira més de cara (res no queda borrós per petits desajustos). El que no veu cap foto es queda amb la textura de Grog3D, amb la vora fosa. És el que es fa a mà al Blender (fSpy + pintar per projecció), fet automàtic. El fitxer de Grog3D de la galeria es queda tal com era; la versió amb fotos es desa al costat.
- **Opcions de Grog3D a «Escaneja un lloc»:** «Una habitació o un objecte» o «Un edifici o un lloc vist des de fora» (Grog3D treu el cel i el fons llunyà; abans sempre era «interior»), «Més detall» (24 passos i textura de 4096), i la casella dels píxels de les fotos (marcada). Amb el vídeo de la volta, l'escena passa sola a «des de fora».
- «Com un lloc escanejat» (el tros marcat d'una foto) fa servir també la textura de 4096 i els píxels de la foto.

## v277
- **Les fotos del vídeo de la casa ja no es perden si tanques el diàleg.** L'escena recorda l'últim vídeo i les fotos que hi has deixat (després d'afegir-ne o esborrar-ne). Quan tornes a obrir «Escaneja un lloc», l'apartat de l'edifici s'obre sol amb el vídeo i les fotos. Si el vídeo encara s'està fent, l'espera i hi posa les fotos quan acaba; si l'acaba amb el diàleg tancat, surt un avís. També val si reinicies WanGP.
- El nombre triat (6, 8 o 16) ja compta des del primer vídeo.

## v276
- **Les fotos del vídeo s'afegeixen, no se substitueixen.** «Afegeix-ne més del vídeo» suma 6, 8 o 16 fotos noves a les que ja tens (cap igual a les que hi ha, ni a les que has esborrat i tornes a tenir), ordenades segons on surten al vídeo; les teves fotos («+ Afegeix fotos») es queden al final. Un vídeo nou substitueix només les fotos del vídeo anterior.

## v275
- **Vídeo de la casa a 720p o 1080p**, triat al mateix apartat (surt el de Models per defecte).
- **Les fotos del vídeo, a la teva mida.** Tries quantes en vols treure (6, 8 o 16) i «Torna-les a treure del vídeo» les refà sense tornar a fer el vídeo. Ja no surten repetides: si una s'assembla massa a una que ja hi és (la càmera d'anar i tornar passa dues vegades pel principi), se'n pren una del costat. Cada foto té una ✕ per treure-la, i «+ Afegeix fotos» hi suma les teves.
- **Reconstrueix fa servir aquestes fotos** (abans el vídeo s'havia de posar al camp «Fotos o vídeo» i de vegades no hi quedava). Si ho prefereixes, una casella envia el vídeo sencer en lloc de les fotos.

## v274
- **El vídeo del gir ja no tria un model que no tens.** «auto» agafava «MiniMax H3 Ref2VA Pruned Singularity v1.3» (va abans per ordre alfabètic), que és a la llista però no té el fitxer descarregat ni cap adreça per baixar-lo, i WanGP fallava. Ara: primer FastH3 Omni (`minimax_h3_fasth3_omni`), després qualsevol altre Ref2VA; dins de cada grup, el que ja té els pesos a ckpts abans que el que s'ha de baixar, i mai un sense fitxer ni adreça. La versió NVFP4 queda fora (no va a la RTX 4090).

## v273
- **La idea d'OpenPersonGS per a edificis.** A «Escaneja un lloc», nou apartat «Només tens una foto d'un edifici?»: el model de vídeo del gir (FastH3 Omni Ref2VA, el de Models) mou la càmera al voltant de la casa de la foto i el vídeo es posa sol a «Fotos o vídeo», a punt per a LingBot o WorldMirror. Dues càmeres: un quart de volta a cada costat (només el que es veu a la foto, més fidel) o una volta sencera (els laterals i el darrere s'inventen). Vídeo apaïsat (1280×720 o 1920×1080), 175 fotogrames, i sis fotogrames de mostra per comprovar que la casa no canvia de forma.

## v272
- **La façana amb el perfil de la casa, no un requadre.** MoGe-2 ja no busca només un rectangle: agafa cada punt que està girat com la paret (no el lateral que s'allunya, ni el terra) i que és sobre la paret o una mica davant o darrere (la planta de dalt que sobresurt, els panells de fusta, els marcs), i fila per fila n'omple de la vora esquerra a la dreta (el vidre de mig, a través del qual es veu l'interior, també és façana). El contorn fa graó on una planta és més estreta, i la línia groga ara dibuixa aquest perfil tal com és.
- **Planta baixa i primera planta, cadascuna amb la seva amplada.** L'amplada de la planta de dalt respecte de la de baix es mesura en metres sobre la paret (no a ull sobre el contorn en perspectiva), i surt l'opció de fer la planta de dalt d'aquella mida. Prova amb una casa de baix 10 m i dalt 7 m: el perfil coincideix en un 98% i la planta de dalt surt del 20% al 90%, com és.

## v271
- **«Costat de la casa» amb la casa vista des de dalt.** A «Façana a partir d'una foto», al costat del desplegable hi ha un dibuix de les parets de la casa vistes des de dalt (la planta baixa): el costat triat surt en **groc** i un **ull** marca des d'on es va fer la foto. Clicant a prop d'un costat del dibuix el tries directament, sense haver de saber què vol dir «la de baix del plànol».

## v270
- **La teva idea: la façana passada a dibuix, amb cada cosa d'un color.** Un cop redreçada, **Qwen Image (Turbo)** redibuixa la façana com un **alçat d'arquitecte**, pla i amb colors purs: tots els vidres (finestres, portes de vidre, finestrals) en **blau**, les portes en **taronja**, les parets en blanc i la fusta en gris. Llavors Previs no ha d'endevinar res: cada taca blava és una obertura de vidre i cada taca taronja una porta, llegides píxel a píxel. Si el dibuix no dona cap obertura, ho llegeix Deepy (v269), i si tampoc, Magic Mask. El dibuix es guarda a «exports» (…_facana_alcat.png) al costat de la façana redreçada, per veure què ha entès.

## v269
- **Les finestres i portes de la façana, llegides per Deepy.** Magic Mask es descuidava el gran finestral de baix i prenia un tros de la vora de dalt per una finestra. Ara, un cop trobada la façana (amb MoGe-2), Previs la **redreça** (com un plànol de façana, a la seva proporció en metres) i la ensenya a **Deepy**, que diu on és cada finestra, cada porta i cada paret de vidre (sense comptar els llistons de fusta, ni el que es veu a través del vidre). Aquestes obertures, tornades a la foto, substitueixen les de Magic Mask. Si Deepy no hi és o no en diu res, es queden les de Magic Mask. La façana redreçada es guarda a «exports» per si la vols mirar.
- Un forat enfonsat gran (una paret de vidre sota la planta de dalt) ja no es descarta per gran.

## v268
- **La façana llegida en 3D amb MoGe-2.** «Façana a partir d'una foto → La foto» ara, a més de Magic Mask, passa la foto per **MoGe-2** (el model d'«Escaneja un lloc» que, d'una sola foto, dona tot el que es veu en 3D i en metres). D'aquí Previs troba **la paret que mira la foto com un pla**, i:
  - **la façana de debò**: el que hi ha sobre aquest pla o enfonsat fins a 1,5 m (porxo, vidres), en lloc del contorn de «casa» de Magic Mask, que a la teva foto n'agafava només la meitat;
  - **la seva mida en metres** (amplada × alçada), que surt a la finestra;
  - **quant entren els vidres**: el posa sol a «Quant entren els vidres i la fusta»;
  - **les obertures que Magic Mask no ha vist**: els forats enfonsats de mida de finestra passen a ser finestres (o portes, si toquen a terra).
  Si MoGe-2 no hi és o falla, es queda el que fa Magic Mask, com abans.

## v267
- **Façana a partir d'una foto, sense haver de pintar el PSD primer.** A «Façana a partir d'una foto» hi ha **«Encara no tens el PSD? La foto (Magic Mask la marca)»**: tries la foto de la façana i Magic Mask hi troba la casa, les finestres i les portes. Surt directament a la mateixa finestra per revisar-ho (clicant una obertura la canvies: finestra → porta → res), i també el fitxer de Photoshop amb les capes «Façana», «Finestres» i «Portes» per si ho vols corregir i tornar-lo a triar.
- **Amb DeepBump, si el tens descarregat (v256):** llegeix el relleu de la foto i en treu una alçada; una «finestra» que no queda enfonsada a la paret, sinó que en sobresurt, no es construeix i va a una capa a part, «Dubtoses», perquè la miris. Ull: DeepBump llegeix sobretot les ombres, i una cosa plana però fosca (un cartell fosc) li pot semblar enfonsada; la detecció de debò és la de Magic Mask.

## v266
- **Ajustar la planta amb fletxes, veient la de sota.** «Mou la planta…» ja no obre una finestra que tapa la vista: obre una barra sota el selector de plantes amb **← →** (esquerra, dreta), **↑ ↓** (endarrere, endavant), **⤒ ⤓** (amunt, avall) i **− +** (més petita, més gran), i el **pas** de cada clic (1 cm, 5 cm, 10 cm, 50 cm, 1 m). Mentre l'ajustes, les plantes de sota es veuen («Amb les de sota» s'activa sol), així la pots encaixar a ull. «Exacte…» obre els números com abans, i «Fet» tanca la barra.

## v265
- **Moure o escalar una planta sencera.** Tria la planta al selector de plantes (a dalt de la llista d'objectes) i prem **«Mou la planta…»**: a la dreta/esquerra, endavant/endarrere, amunt/avall (en metres) i l'escala (%). Tot el que hi ha es mou alhora: parets, terres, portes, finestres, mobles i persones. L'escala estira les parets i els terres en planta (no l'alçada de les parets, ni la mida dels mobles, que només es mouen). Si la planta és de parets dibuixades, els mobles que hi posis després a partir del plànol aniran al seu lloc nou.
- **Veure l'interior des de la vista lliure.** Al mateix lloc: **«Sense sostres»** treu els sostres, les teulades i els terres de les plantes que en tenen una a sota; i, amb una planta triada, **«Amb les de sota»** mostra també les plantes de sota, com una casa de nines (la triada es veu des de dalt, sense sostre).

## v264
- **Després de posar els mobles, tornes a les plantes.** Quan premies «Posa els mobles», la finestra es tancava i no hi havia manera de continuar amb l'altra planta. Ara, en una casa feta amb parets dibuixades, després de posar els mobles es torna a obrir «Parets dibuixades al plànol» amb totes les plantes fetes (amb la ✓ a les que ja tenen mobles) i la planta següent ja triada: tries el plànol de la planta de dalt i continues, i així fins a l'última.

## v263
- **El vídeo de gir amb FastH3 Omni 8-Step Ref2VA 20B.** Previs busca els models del teu WanGP pel nom que hi surt (llegeix els fitxers de models del mateix WanGP), així no cal saber com es diu per dins. Amb «auto» tria **FastH3 Omni 8-Step Ref2VA** si el tens; si no, MiniMax H3 Ref2VA. Amb un model destil·lat de 8 passos fa servir els seus 8 passos i guiatge 1 (amb més passos perd qualitat). A **Models → Model del vídeo de gir** també pots escriure el nom tal com surt a WanGP, i triar **720p** (720×1280, per defecte) o **1080p** (1080×1920), vertical. El vídeo fa 124 fotogrames (uns 5 segons a 24 per segon, la mida que fa servir H3 i OpenPersonGS).

## v262
- **Les vistes del «Personatge 3D» amb un vídeo de gir, com OpenPersonGS.** Al diàleg «Personatge 3D a partir de fotos», posa només la foto de davant i prem **«Les altres tres vistes amb un vídeo de gir…»**. MiniMax H3 fa un vídeo de la persona girant sobre si mateixa una volta sencera davant d'una càmera quieta (el truc d'OpenPersonGS: no una càmera que hi dona la volta, que fa ballar el fons i l'enfocament). Dels fotogrames a un quart de volta en surten el costat dret, l'esquena i el costat esquerre, tots de la mateixa persona, amb la mateixa llum i a la mateixa distància. Els veus a les caselles abans de fer el personatge (i en pots canviar algun) i pots mirar el vídeo.
- A **Models → Model del vídeo de gir**: «auto» agafa el primer model de vídeo H3 que tingui el teu WanGP; si el teu el diu d'una altra manera, hi escrius el nom.
- De moment no hi ha la resta d'OpenPersonGS (els splats 3D quiets): les nostres figures s'han de moure.

## v261
- **Els mobles de qualsevol planta, no només de l'última.** A «Parets dibuixades al plànol», la finestra mostra totes les plantes ja fetes amb un botó per a cadascuna: **«Mobles a partir del seu plànol: Planta baixa · Planta 1 …»**. Cada botó agafa el plànol d'aquella planta i proposa els seus mobles. També surt en obrir la finestra, així pots fer les parets de totes les plantes primer i els mobles després, en l'ordre que vulguis. Les plantes que ja tenen mobles porten una ✓.

## v260
- **Parets dibuixades: després de fer una planta, continues.** La finestra ja no es tanca quan construeixes les parets. A dalt et diu que la planta està feta i et dona dos camins: **una altra planta** (tries el seu fitxer o el seu plànol, i la planta ja és la següent de dalt) o **«Els mobles de … a partir del plànol»**, que agafa el mateix plànol i proposa els mobles (el detector de mobles i Deepy) en aquella planta. Quan acaba, s'obre «Mobles del plànol» per revisar-los i posar-los.
- Els mobles van al lloc de les parets de la seva planta també quan la planta s'ha posat sobre una altra (v259).

## v259
- **Parets dibuixades: una planta i després l'altra, i totes dues juntes.** Quan obres el PSD d'una altra planta, si el nom del fitxer no diu quina és, Previs ja no proposa la mateixa planta que acabes de fer (la substituïa), sinó la següent de dalt. Si tries una planta que ja té parets, t'avisa abans de substituir-les. Si el plànol és de la mateixa mida que el d'una planta ja feta (els plànols d'una casa), agafa la seva escala i el seu lloc: la planta nova va just a sobre, i si és més petita o reculada queda on la posa el dibuix (abans es centrava sobre la de sota). En acabar, si n'hi ha dues o més, es veu tota la casa.

## v258
- **Les parets del PSD, tal com estan dibuixades.** Per construir només l'estructura del teu Photoshop (la capa vermella «Murs»), sense buscar habitacions, el camí és **«Parets dibuixades al plànol (PSD)»** (menú d'afegir). Ara també s'hi arriba des de «Una casa a partir dels plànols», amb el botó **«Només les parets del PSD, tal com són…»**, al costat d'«Estructura corregida…». Les portes i finestres surten de les seves capes.
- **Les parets pintades a traços ja no es perden.** Una paret de la capa feta amb traços trencats (com la de sobre del bany de la planta 1) era un munt de trossets, i els petits es llençaven: la paret desapareixia. Ara els talls curts al llarg d'una paret (molt menys que una porta) es tanquen abans de quadrar-la, i només es treuen les taques soltes que no toquen cap paret. Provat amb el PSD de la planta 1: totes les parets vermelles hi són, amb 4 portes i 5 finestres.

## v257
- **«Troba les habitacions per les parets» separa les habitacions que no tenen paret entre elles.** Les escales de la planta 1 s'obren al distribuïdor sense cap paret (és així al plànol, i el Photoshop estava bé). Previs trobava un sol espai tancat per les parets i li posava el nom de l'habitació més gran: el distribuïdor sortia com «Escales (2)». Ara, si dins d'un mateix espai hi ha dues o més habitacions de les que ha llegit Deepy, l'espai es parteix entre elles (cada punt va a l'habitació on és, o a la més propera), cada part es diu com ha de dir-se, i queden obertes entre elles (sense paret). Provat amb el PSD de la planta 1: Escales, Distribuïdor, Bany, Dormitori 3, Dormitori 2 i Dormitori principal, cadascun al seu lloc.

## v256
- **DeepBump com a opció per al relleu de les textures.** A **Models → Relleu de les textures** pots triar entre el **simple** (el de la v255: a partir dels clars i foscos de la imatge, sense descàrrega) i **DeepBump** (una xarxa entrenada que llegeix el relleu de debò). DeepBump no forma part del plugin: el descarregues tu amb el botó **«Descarrega DeepBump»** (26 MB, del repositori del seu autor, Hugo Tini; GPL-3), i s'hi instal·la ONNX Runtime si no hi és. Funciona amb el processador (CPU), uns 2 segons per textura la primera vegada; després es guarda. Diferència a la prova amb maons: el simple fa sobresortir les juntes clares; DeepBump fa sobresortir els maons i enfonsa les juntes, com és de debò.

## v255
- **Relleu i brillantor a les textures, com PlaneToPBR** (la idea del vídeo de Scarlett Studios). Fins ara, quan un objecte agafava el material d'una foto (la fusta d'una paret, el maó, la tela d'un sofà, l'estil de la foto de la v253), al 3D només se'n veia el color, pla. Ara, de la mateixa imatge, Previs en treu dos mapes més, com fa un conjunt PBR: el **relleu** (normal map: les juntes del maó, la veta de la fusta, el teixit) i la **rugositat** (les parts fosques i enfonsades més mates). La llum hi juga i els fotogrames ho mostren, així el pas realista té més pistes del material. Es fa al navegador, sense cap model ni descàrrega, i val també per a les textures que ja tenies.

## v254
- **Persones amb foto quan descrius l'escena**, com el repartiment de Showrunner. Al costat de «Munta» hi ha el botó **«Persones»**: hi poses una foto de cada persona (o les tries del repartiment de Showrunner, si n'hi ha), amb el nom que li dones a la descripció i si és home, dona o nen/nena. Deepy munta l'escena amb una figura per a cada persona, amb aquest nom. Quan acaba, cada figura agafa la seva foto (la imatge realista la dibuixa a partir d'ella) i, si ho deixes marcat, el seu cos realista es pinta amb la foto (SAM 3D Body) **en la postura que li ha donat Deepy** (asseguda, caminant...).

## v253
- **L'estil de la foto a les altres peces de l'edifici.** Quan un objecte està marcat en una foto (el supermercat), al seu inspector hi ha el botó **«L'estil de la seva foto a altres peces…»**. Surt la llista de peces del voltant (les de menys de 4 m ja marcades): el porxo, les columnes, el rètol, les parets... Deepy mira la foto i, per a cada peça, hi busca la part que és ella o, si no hi surt, la que s'hi assembla més, encara que sigui en un altre lloc de la foto. Aquella part es converteix en el material i el color de la peça. Si Deepy no hi troba res, només li posa el color.
- Amb **«També la seva forma 3D a partir de la foto»**, cada peça trobada queda marcada a la foto i se'n fa la forma després (una feina per peça, més lent).

## v252
- **Neteja l'esbós**: a «Una casa a partir dels plànols», cada plànol que tries té el botó **«Neteja l'esbós»**. Si és un dibuix a mà, Qwen Image (Turbo) el redibuixa com un plànol net: parets rectes, portes amb l'arc, finestres, i cada habitació amb el seu nom i les mides tal com les vas escriure. El veus al costat de l'esbós i tries: **«Fes servir el plànol net»** (és el que llegirà Deepy) o et quedes l'esbós. Comprova les mides: el model es pot equivocar en algun número.

## v251
- **Recorregut per la casa** (la idea del vídeo d'Instagram): un botó nou al menú d'afegir. Previs posa una càmera a cada habitació de la planta, a la porta per on s'hi entra des de l'habitació anterior i mirant cap a dins, amb un objectiu ample (18 mm). Les ordena com un passeig: comença pel rebedor o l'entrada (pel nom), o per l'habitació amb la porta del carrer, i va passant per les portes. En fa un fotograma de cada una. Si el tornes a prémer, refà el recorregut.
- **Realista per a tot el recorregut**: quan fas realista un fotograma del recorregut, hi ha la casella «El mateix per a totes les habitacions del recorregut»: amb els mateixos ajustos, totes les habitacions es posen a la cua.
- **El recorregut a Showrunner com un vídeo**: al menú «Envia» d'un fotograma del recorregut, «Tot el recorregut, a partir d'aquest pla»: el pla 1 va de l'habitació 1 a la 2, el pla 2 de la 2 a la 3... (cal que a Showrunner hi hagi prou plans a partir del triat).

## v250
- **Un edifici marcat en una foto es fa com un lloc escanejat.** Fins ara, qualsevol objecte marcat en una foto passava per dos passos pensats per a mobles: Qwen el tornava a dibuixar sol sobre fons blanc, i un model d'objectes (Pixal3D, FLiTo, TRELLIS) en feia la forma. Amb un edifici, tots dos en perdien la forma. En canvi, «Escaneja un lloc» (Grog3D) el fa bé. Ara, si l'objecte és un edifici (pel nom: edifici, casa, torre, església, nau...) o fa 6 m o més, el tros de la foto on l'has marcat va directament a Grog3D, sense redibuixar-lo. Després es posa dret a terra, de cara a la foto, i omple la caixa (la placa de terra i els trossets solts es treuen, v249).
- Botó nou **«Com un lloc escanejat»** a l'inspector, per fer-ho així amb qualsevol objecte encara que sigui petit.

## v249
- **El model fet d'una foto ja no surt petit.** La forma 3D s'estira per omplir la caixa de l'objecte. Però sovint el model porta trossets solts del fons de la foto, o una placa plana a terra (l'ombra de sota el cotxe), i la caixa s'omplia amb tot plegat: el cotxe quedava petit al mig. Ara, abans d'estirar-lo, Previs treu els trossets solts que queden lluny de l'objecte i la placa de terra que és molt més ampla que el que hi ha a sobre. Si hagués de treure massa, ho deixa com està.

## v248
- **Qualsevol objecte pot tenir la seva foto.** Marcar un objecte en una foto només funcionava amb els objectes d'una habitació feta a partir de fotos. Amb un cotxe, un arbre o un edifici que havia posat Deepy, sortia «Aquest objecte no és d'una habitació feta a partir de fotos». Ara qualsevol objecte sòlid té el botó **«Marca'l en una foto»**: hi puges la teva foto (+ La teva foto), hi marques el cotxe, i d'aquí surt la seva forma, igual que amb la planta. Les fotos de fons de les càmeres també s'hi ofereixen.

## v247
- **Pots escriure en català (o castellà) a tot arreu.** Els models d'imatge entenen sobretot l'anglès. Abans, només l'ambient i les correccions es traduïen; el que escrivies a «Aspecte» d'una figura, a la descripció del lloc o a la caixa del realista anava al model en català, i el model en feia poc cas. Ara, abans d'enviar qualsevol text a un model, Previs hi busca les frases en català o castellà i Deepy les posa en anglès (una vegada cada frase; la segona vegada ja la recorda). La resta del text, que ja és anglès, no es toca. Si Deepy no hi és, el text va tal com l'has escrit.
- **«Fes-la més realista» sap què és el lloc.** Amb el text mínim, abans només deia «fes-ho més real sense canviar res», i el model decidia ell què eren les coses. Ara també li diu, en anglès, el que has escrit del lloc (un carrer amb edificis, un cotxe, arbres), perquè cada cosa es faci més real com el que és.

## v246
- **«Lliga'l amb la postura de la foto» posa el personatge com a la foto.** Un personatge fet amb els braços separats es lligava (bé) en aquella postura en A, però la figura s'hi quedava, i semblava que el botó no feia res. Ara el lliga en la postura en A i després el posa en la postura de la persona a la seva foto (braços avall, mans a la cintura...). Els personatges nous amb braços separats també surten ja en la postura de la foto.

## v245
- **«Fes-la realista» respecta la postura del «Personatge 3D».** Abans, per fer real una figura amb personatge, Previs donava al model la figura i també la foto original, i el model copiava la postura de la foto. Ara, si la figura ja porta el seu personatge 3D (que ja és la persona, amb la roba i la cara), només li dona el render del personatge, i li demana que el faci foto real sense canviar res de la postura, l'angle ni la roba. Les figures sense personatge 3D continuen igual (PoseStudio, AnyAngle o H3).
- La persona antiga s'esborra amb més marge: quedava un rastre prim al costat.

## v244
- **El maniquí i el «Personatge 3D» ara coincideixen.** Quan la persona de la foto estava una mica girada, Previs llegia la postura però li treia el gir, i la malla sí que el tenia: els braços del maniquí quedaven en un altre lloc que els del personatge. Per això no podies seleccionar el braç esquerre, i per això el personatge no feia el mateix que el maniquí. Ara es manté el gir de la foto (i, si la malla ha sortit recta, Previs ho veu i no el posa).
- Per als personatges que ja tens fets: botó **«Lliga'l amb la postura de la foto»** a l'inspector, i torna a llegir la postura amb el gir.

## v243
- **El «Personatge 3D» es mou amb l'esquelet del cos realista**: quan fas un personatge a partir de fotos, a dins de la malla s'hi encaixa el cos realista (de la mateixa alçada i amb la postura de la foto) i cada punt de la malla es mou amb els ossos del punt del cos que té més a prop. Abans l'esquelet era aproximat; ara és el de MakeHuman, fet a mà per a un cos de debò: els colzes, les espatlles i els genolls es doblegen com els d'una persona i la jaqueta segueix el braç sense estirar el pit.
- **Límits de les articulacions**: cap articulació pot girar més del que gira la d'una persona. El colze i el genoll només es doblegen cap a un costat i no van més enllà de rectes, el canell no fa la volta, el cap no passa de l'espatlla. Quan arrossegues una articulació, s'atura al límit. Totes les postures del menú hi caben.

## v242
- **El cos realista pintat amb la foto de la persona** (l'últim pas de charbaby, sense Blender): a l'inspector d'una figura, «Pintat amb una foto» → «Amb una foto…». **SAM 3D Body** llegeix a la foto la postura, l'alçada i on és cada articulació; el cos realista agafa aquella postura, s'hi encaixa (es gira, es mou i s'escala perquè les seves articulacions caiguin sobre les de la foto) i **la foto s'hi posa a sobre**, vista des de la càmera de la foto: la cara, la roba, les sabates. L'esquena la pinta una imatge de la mateixa persona d'esquena que fa Qwen Image 2.1; el que la foto no veu (darrere d'un braç) queda d'un color de la persona.
- Com que és el cos realista, **manté l'esquelet bo**: es doblega net en qualsevol postura i els colors el segueixen. La roba queda pintada, sense volum propi. «Treu-li la pintura» ho desfà.

## v241
- **Personatge 3D d'una sola foto, amb els braços separats:** si a la foto la persona té una mà a la cintura o a la butxaca, la malla enganxa el braç al cos, i en doblegar-lo s'estripava (la jaqueta estirada, un tros de mà penjant). Ara, amb només la foto de davant, primer **Qwen Image 2.1 posa la mateixa persona dreta amb els braços separats del cos** (com fa charbaby, en postura en A) i la malla es fa d'aquesta imatge; així cada braç queda separat i es doblega bé. La foto original es continua fent servir per a la imatge realista. Es pot desmarcar a la finestra del personatge.

## v240
- Arreglat: **la persona sortia doble.** Les primeres passades ja hi dibuixaven una persona i la nova s'hi enganxava al damunt, i a més el model l'enquadrava a la seva manera (més petita o desplaçada). Ara, abans de posar-hi les persones de les fotos, **s'esborren les que hi havia** (es deixa el lloc buit) i cada persona nova **es mou i s'escala perquè quedi exactament on és la figura** i tan alta com ella (els peus damunt dels seus). També s'hi afegeixen les parts de la figura que queden tallades per alguna cosa (els peus sota una cadira).
- **«Persones fetes amb»**, a la finestra de la imatge realista: *LoRA PoseStudio* (la persona amb **la postura de la figura**), *LoRA AnyAngle* (com AnyAngle Studio: la foto vista des de l'angle de la figura, però **amb la postura de la foto**), *P-H3-Image*, o *el millor que tingui* (primer PoseStudio). Si la figura té una postura diferent de la de la foto, cal PoseStudio.

## v239
- **Les persones de la imatge realista es fan com a AnyAngle Studio:** si tens el **LoRA AnyAngle** (el mateix fitxer `QI2.1_AnyAngle.safetensors` que fa servir AnyAngle Studio; si ja el tens a la carpeta de LoRAs de Qwen Image 2.1, el fa servir directament), cada persona amb foto es dibuixa amb **Qwen Image 2.1** (el normal o el Turbo, el que tinguis triat a «Models») i el missatge «Change the camera angle from <image2> to <image1>»: <image1> és la figura amb els seus colors i <image2> la foto. Si no el tens, PoseStudio i, si tampoc, P-H3-Image. A la finestra de la imatge realista hi ha el botó per baixar-lo.
- El retall de la figura ara és vertical (com el d'AnyAngle Studio), i no un quadrat on la persona quedava petita.

## v238
- Arreglat: **la imatge realista no respectava la postura de la persona** (sortia com a la seva foto: de cara, amb les mans a la cintura, encara que la figura estigués girada i amb els braços avall). Dues causes:
  - amb «Respecta les posicions» (i altres camins), la persona la dibuixava la passada de les cares a partir de la foto, i el pas nou de persones no s'hi feia. Ara **el pas de persones es fa sempre**, sigui quin sigui el camí, i les altres passades ja no dibuixen les persones amb foto;
  - a P-H3-Image se li donava la figura en gris. Com fa AnyAngle Studio, ara se li dona **amb els seus colors** (la roba i la cara del personatge 3D), que és el que lliga la foto amb el render perquè giri la persona a la postura i l'angle de la figura.

## v237
- Arreglat: **el personatge 3D fet amb fotos no movia els braços** quan es movien les articulacions. El plugin el lligava a un maniquí dret, amb els braços avall; si a la foto la persona tenia, per exemple, les mans a la cintura, els braços del personatge quedaven lligats als malucs i no es movien mai. Ara, en fer el personatge, **SAM 3D Body llegeix la postura de la foto**, el maniquí l'agafa per lligar-hi la malla (cada braç al seu os) i la figura comença en aquella postura; a partir d'aquí, en moure una articulació, el personatge la segueix.
- Per als personatges fets abans: a l'inspector, **«Lliga'l amb la postura de la foto»** fa el mateix sense refer el personatge (cal WanGP 24).

## v236
- **Ja no cal cap LoRA per dibuixar les persones a partir de la seva foto:** fa el mateix que feia el plugin AnyAngle Studio, que et funcionava: **P-H3-Image** amb el seu missatge («el render 3D només defineix l'angle, la postura i l'enquadrament; la persona de la foto manté la cara, el cabell, la roba i els colors»). Si tens el LoRA PoseStudio, el fa servir en lloc d'això. La persona es retalla amb Magic Mask («person») i, si no pot, pel fons gris.

## v235
- **Les persones de les fotos, amb la seva roba, la seva cara i la postura exacta de la figura** (PoseStudio): la imatge realista ja no enganxa una cara sobre el cos. Cada figura que té foto de la persona es dibuixa de nou **a partir de la foto** (cara, cabell, roba) **amb la postura de la figura**, amb Qwen Image 2.1 i el **LoRA VNCCS PoseStudio** (entrenat precisament amb el cos de MakeHuman, el mateix del «Cos realista»). Després es retalla, es posa on és la figura i una passada suau la integra a la imatge (llum, colors, ombres). Funciona amb els tres camins de la imatge realista.
- A la finestra de la imatge realista, si hi ha persones amb foto, surt «Baixa el LoRA PoseStudio» (uns 160 MB, una sola vegada, a la carpeta de LoRAs de Qwen Image 2.1). Si la baixada falla, el missatge diu d'on baixar-lo a mà i on posar-lo.
- En marcar «Cos realista», la figura ja surt vestida (samarreta, pantalons, sabates): un cos nu empenyia la imatge realista cap a una persona nua.

## v234
- Arreglat: amb «Posa articulacions», en deixar anar una articulació d'una figura amb cos realista, **desapareixia tota la figura**. El cos nou de la v233 té dos materials (la pell i els ulls) i, en treure el cos vell per posar-hi el nou, el plugin s'encallava i no el tornava a fer.

## v233
- **Escultura blanca en lloc del maniquí de botiga:** el cap en forma d'ou semblava d'un marcià. Ara l'opció és «Una escultura blanca»: el mateix cos **amb la seva cara de debò**, blanc i una mica brillant, sense cabell ni colors, com les figures d'estudi de postures (pot portar roba si vols).
- **Ulls:** el cos realista ara té **globus oculars** (els de MakeHuman), amb el blanc, l'iris i la pupil·la. Abans les conques eren buides. A l'escultura són blancs com la resta.

## v232
- **Maniquí de botiga:** a l'inspector d'una figura amb cos realista, «Com es veu: Una persona / Un maniquí de botiga». El maniquí de botiga té el mateix cos (proporcions, edat, pes, postures, mans relaxades), però **blanc mat, sense cabell i amb el cap en forma d'ou, sense cara**, com els maniquins dels aparadors. Pot portar roba. És un bon punt mig per a la imatge realista: el cos i la postura són de debò i la cara la posen l'«Aspecte» i la foto.

## v231
- **Mans i braços menys rígids:** el cos realista té ara les **mans relaxades**, amb els dits una mica doblegats cap al palmell, com una mà en repòs (abans eren planes, amb els dits estirats). I la postura «Dreta» porta els **colzes una mica doblegats** i els braços una mica separats del cos, també al maniquí.

## v230
- Arreglat: al cos realista, **l'esquena quedava arquejada** (la panxa endavant i el cul enrere), més visible en els infants. L'esquena, el coll i el cap ara mantenen la corba natural del cos, i només els braços i les cames s'alineen amb el maniquí.

## v229
- Arreglat: **les figures amb cos realista (o amb personatge 3D) no es deixaven articular.** Amb «Posa articulacions» (P), clicar el cos no triava cap articulació (el maniquí, que és qui les té, queda amagat sota el cos) i, quan se'n triava una per la llista, el cos es tornava a fer a cada petit moviment i l'anella de girar se n'anava de sota el ratolí. Ara, clicant el cos es tria l'os més proper (avantbraç → colze, cuixa → maluc…); mentre arrossegues es veu el maniquí en la postura nova, i en deixar-lo anar el cos (amb la roba) s'hi torna a posar.

## v228
- **L'edat de les persones:** el cos realista ara té **edat** (d'1 a 90 anys) i les proporcions la segueixen: un nadó o un nen petit té el cap gran i les cames curtes, un nen de 10 anys ja és més allargat, i una persona gran també canvia. Són els cossos de MakeHuman per a cada edat (nadó, nen, jove i gran), barrejats any per any. A l'inspector hi ha «Edat» (l'alçada s'hi ajusta sola, segons les taules de creixement, i després la pots canviar) i, per als infants, **Nen / Nena**.
- «Una persona, descrita» entén l'edat: «una nena de 6 anys», «un nadó», «un avi», «un adolescent», «a 10-year-old boy». Els infants ara també surten amb cos realista.

## v227 (cal WanGP 24)
- **Retoca-la a WanDini:** a la finestra d'una imatge realista, un botó obre la imatge que mires com una **imatge nova de WanDini** (l'editor d'imatges de WanGP 24), en una pestanya nova. Allà pots seleccionar un objecte i girar-lo en 3D dins de la imatge («Quick 3D» o «Textured 3D»), moure'l o retocar-la.
- **Moviment d'un vídeo** (ActionMesh V2): a l'inspector d'una figura, «D'un vídeo…»: la figura es converteix en el subjecte d'un vídeo, amb la seva forma i colors (fets a partir del primer fotograma i pintats amb el texturitzador de «Models», o SUPRA-Tex), i **es mou com al vídeo**. Amb el lliscador **«Moment»** tries quin instant del moviment mostra. Si la figura ja té personatge 3D, el pot fer servir (el vídeo ha de començar amb la mateixa postura). «Torna al maniquí» ho desfà. ActionMesh V2 és només per a ús no comercial.

## v226 (cal WanGP 24)
- **Afinar la imatge realista sense canviar-ne la mida** (Kandinsky ImageSR 2.0 Flash ×1): a «Fes-la més realista» hi ha «I després afina-la…» (es recorda), amb la **Creativitat** (0 a 8: poca manté igual els textos petits i les línies fines; molta pot inventar textura). També hi ha «Només afina aquesta», que afina la versió tal com està i en fa una versió nova. Si l'afinat falla, la imatge més realista es queda igualment.

## v225 (cal WanGP 24)
- **Mobles d'una foto** (botó nou a l'esquerra): d'una sola foto d'una habitació, **cada moble surt com un objecte per separat**, amb la seva forma i els seus colors, al seu lloc i girat com a la foto. Magic Mask (SAM 3) troba cada moble pel nom (sofà, butaca, cadira, taula, escriptori, llit, armari, llibreria, calaixera, tauleta de nit, prestatge, televisor, llums, plantes, nevera, piano, pantalla, catifa…) i **SAM 3D Objects** en fa la malla on és. A «Busca també» hi pots afegir coses en anglès.
- Els mobles es posen drets sobre un terra pla (el que passa pels seus peus, encara que la foto estigui feta mirant avall) i **en metres**, segons el que solen fer aquestes coses (una cadira uns 88 cm, una taula 75…). Apareixen davant de la vista que tens.
- També s'hi afegeix la **càmera de la foto**, amb la foto per sobre de la seva vista, per comparar-los.

## v224 (cal WanGP 24)
- **Postura d'una foto:** a l'inspector d'una figura, «Com a la foto…»: tries una foto on es vegi el cos sencer i la figura n'agafa la postura (braços, cames, esquena, cap i mans), amb **SAM 3D Body**. Es queda on és i mirant cap on mirava. Si a la foto hi ha més gent, tries qui (0: la més gran; 1, 2, 3…: des de l'esquerra). Va amb el maniquí, amb el cos realista i amb la seva roba.
- **Gent d'una foto** (botó nou a l'esquerra): cada persona de la foto es converteix en una figura **amb la seva postura, el seu lloc respecte als altres i cap on mira**, davant de la vista que tens. Tenen cos realista i roba senzilla; l'alçada surt de la llargada dels ossos (una persona agenollada fa la seva alçada de dreta).
- Arreglat: la postura «Braços creuats» alçava les mans; ara les creua. I al cos realista el cap ja no mira amunt.

## v223
- **Roba, sabates i cabell per al cos realista** (la idea de GarmentCode i de mesh-2-hair, sense simuladors ni Blender): a l'inspector, amb «Cos realista» marcat, hi ha **Roba de dalt** (samarreta, màniga llarga, sense mànigues, jaqueta o abric), **Roba de baix** (pantalons, pantalons curts, faldilla, faldilla llarga o vestit), **Cabell** (curt, llarg, monyo, cua o calb) i **Sabates**, cadascun amb el seu color. La roba surt del mateix cos, una mica per fora, i per això **es doblega amb totes les articulacions** (asseguda, caminant, saludant…). La faldilla i el cabell llarg són una tela lligada als ossos.
- **«Una persona, descrita» ja la posa amb cos realista i vestida segons el que hi escrius:** «jaqueta vermella i texans, cabell llarg ros», «vestit gris», «faldilla llarga verda i samarreta blanca, monyo»… Si no hi dius res de la roba, li posa samarreta, pantalons i sabates. Només són formes per a la càmera i la imatge realista; l'«Aspecte» i la foto diuen la resta.
- Arreglat: al cos realista, el cap anava lligat al coll i no feia cas de l'articulació del cap.

## v222
- **Cos realista amb esquelet de debò (primer pas del «charbaby» dins de Previs 3D):** a l'inspector d'una figura, «Cos realista» canvia el maniquí per un **cos humà** (de dona o d'home, a l'alçada de la figura) que agafa **totes les postures i articulacions**. El cos i el seu lligat amb l'esquelet són els de MakeHuman (MPFB2, el mateix cos base que fa servir charbaby), de domini públic (CC0), i el plugin els fa servir **sense Blender**. Amb dos lliscadors, «Pes» i «Musculatura», se'n canvia la complexió. És un cos neutre, com el maniquí: la imatge realista el vesteix segons l'«Aspecte» i la foto de la persona.

## v221
- **Imatges realistes des de Showrunner (i des de Deepy):** llistar els fotogrames capturats d'un plató (`frames`), fer-ne la **imatge realista** (`realistic`, a la manera de «Textura + realisme», amb P-H3-Image per defecte i un text d'ambient opcional, com «golden hour, cinematic») i la **«més realista»** (`more_realistic`). Cada encàrrec respon de seguida, i `job_status` torna la imatge com un fitxer que Showrunner pot fer servir: imatge inicial d'un pla o imatge de la localització.
- Els fotogrames nous es continuen capturant a Previs 3D, perquè és la pàgina de l'editor la que dibuixa el 3D.

## v220
- **Previs 3D des de Showrunner (i des de Deepy):** el Deepy de Showrunner pot demanar a Previs 3D que **munti un plató a partir d'una descripció**, que **faci una casa, un pis, una oficina o una botiga a partir dels plànols** o que **faci una habitació a partir de fotos**, amb fitxers de la producció. Cada encàrrec engega una feina i respon de seguida; quan Deepy acaba el torn, Previs 3D ho fa. Després, «com va el plató?» (`job_status`) diu com va, i el pots obrir a Previs 3D per revisar-lo i corregir-lo amb els PSD.
- **El plató com a decorat del guió 3D de Showrunner:** `screenplay_set` dona el plató en el format de decorat del guió 3D: terra, parets, cada paret i cada moble com un objecte amb la seva descripció i mides, i llocs amb nom (cada habitació, cada porta i cada moble). Showrunner ja el pot fer servir tal com és.

## v219
- «Una casa a partir dels plànols» torna a funcionar com abans. La pregunta del plànol té unes 8.700 lletres, i a la conversa de Deepy es veia que no la podia copiar sencera per passar-la al model de visió: no hi havia cap crida ni cap resposta, i el torn s'acabava. Ara només es dicten les preguntes curtes (fins a 4.000 lletres: els trossos de mobles, les fotos d'una habitació, la façana, la comprovació amb fotos…). Les llargues es fan com sempre.

## v218
- «S'ha aturat» amb la pregunta dictada: segons el registre, Deepy acabava el torn com a interromput (cancel·lat sense que ningú l'aturés) i el plugin s'aturava. Ara, si passa això, el plugin torna a fer la pregunta com abans de la v217 (amb Deepy escrivint la seva pregunta al model de visió) i continua. Al registre de WanGP queda una línia «[Previs 3D] Deepy ended the dictated question by itself» amb el principi de la resposta de Deepy, per poder-ho ensenyar a deepbeepmeep.

## v217
- **Lectures de Deepy més fiables, seguint el consell del seu autor (deepbeepmeep).** Fins ara, Deepy reescrivia la pregunta del plugin abans de passar-la al seu model de visió, i a vegades només li demanava una descripció i s'inventava les posicions. Ara el plugin **li dicta la pregunta**, entre `<question>` i `</question>`, sense pensament previ, i Deepy la passa al model de visió paraula per paraula, amb totes les imatges, i en retorna la resposta tal qual. Ho fan totes les lectures d'imatges: plànols, mobles, habitacions a partir de fotos, façanes, comprovació amb fotos i canvis amb paraules. A les proves de deepbeepmeep la pregunta hi va arribar 18 vegades de 18, amb les caixes a 1–2 cm.

## v216
- **Personatge 3D a partir de fotos:** a l'inspector d'una figura, «Personatge 3D» → «A partir de fotos…». Amb **quatre fotos** (davant, dreta, darrere i esquerra) WanGP fa la malla amb **Pixal3D Multi-View** i la pinta a partir de les mateixes fotos. Amb **una sola foto** fa servir el model de malla triat a «Models» (TRELLIS.2, FLiTo…).
- **Articulat:** la malla es posa sobre l'esquelet del maniquí i en segueix totes les postures i articulacions (asseguda, caminant, saludant…). És un lligat automàtic: va bé per al cos i les cames, però on un braç toca el cos a les fotos la pell es pot estirar.
- «Gira el personatge» (si mira cap enrere) i «Torna al maniquí». La foto de davant passa a ser la foto real de la figura per a la imatge realista.

## v215
- **«Textura + realisme» ja fa servir la foto real de les persones.** Aquest mètode fa la imatge en una sola passada que no rebia cap imatge de referència, i la foto de la persona s'ignorava. Ara, quan hi ha persones amb foto, s'hi afegeix una passada final: es tornen a posar els maniquins al seu lloc i cada persona agafa la cara, els cabells i la roba de la seva foto. Amb Qwen Image 2.1, només es repinten les persones. A la finestra de realisme surt el text d'aquesta passada («Text per a les persones»), que es pot retocar.

## v214
- **«Una persona, descrita»** (al menú d'afegir): escrius qui és i què fa (p. ex. «una dona asseguda a la cadira de l'escriptori») i el plugin en treu el cos (dona, home, nen) i la postura (asseguda, estirada, dreta, caminant…). Amb **«Posa-la-hi»** busca la cadira, el sofà o el llit que has dit; si dius «de l'escriptori» o «de la taula», tria el que hi ha al costat d'un escriptori o d'una taula. També pots fer **«Clica on al 3D…»** i triar la peça a la malla: en una cadira o un sofà s'hi asseu mirant cap endavant i a l'alçada del seient, en un llit s'hi estira, i a terra s'hi queda dreta.
- **Foto real de la persona:** es pot posar en crear-la o després, a l'inspector de la figura. Es guarda amb ella i, en fer la imatge realista, ja surt com la referència d'aquesta persona.
- A l'inspector d'una figura: **«Posa-la en un seient o en un lloc…»** per tornar-la a col·locar clicant al 3D.

## v213
- Error «name 'borrowed' is not defined» en fer una imatge realista: a la v207, una línia es va posar a la funció equivocada (`_look_of` en lloc de `set_look`). Ja està arreglat.
- Les peces que es van marcar a la foto d'una altra habitació (les del PSD de mobles, sense habitació pròpia) ara també es troben en fer la imatge realista.

## v212
- «La casa que ha llegit Deepy», abans de muntar la casa: el botó **«L'estructura en Photoshop»** baixa un PSD amb el plànol i, a sobre, les capes **Murs**, **Límits**, **Portes**, **Finestres** i **Mampares**, tal com les llegeix el plugin. El corregeixes i el tornes a carregar amb **«Estructura corregida…»**. Les parets del fitxer passen a ser les de la planta, les marques passen a ser les portes, les finestres i les mampares, i les habitacions es tornen a trobar entre les parets, amb els noms que va llegir Deepy.
- **Límits:** una línia on s'acaba una zona i en comença una altra sense paret (la redacció, l'eix central i la cafeteria d'una oficina oberta). Hi separa les habitacions, però deixa el pas obert.

## v211
- Plànols de fons fosc (plànols tècnics blaus amb línies clares) a «Una casa a partir dels plànols»: CubiCasa, el detector d'estructura, el de mobles i la lectura de parets del plugin reben el plànol passat a línies negres sobre blanc. Deepy continua veient-lo tal com és. Les habitacions s'ajusten a les parets de veritat, les lectures han de sortir molt més iguals, i «Ajusta a les parets del plànol» i «Troba les habitacions per les parets» tornen a funcionar.

## v210
- Les pantalles dels escriptoris de l'oficina surten ja a la revisió de «La casa que ha llegit Deepy», com un moble més (es poden moure o treure), i no només en muntar la casa. Ara també compten les taules que Deepy anomena «desk», «workstation» o «bench».

## v209
- «La casa que ha llegit Deepy»: a la taula de portes i finestres s'hi pot triar **«Mampara de vidre»**. Es construeix de terra a sostre, amb vidres grans i perfil negre. Al plànol surt com un punt turquesa. Si va en un costat obert, el vidre s'hi posa i la resta queda oberta.
- Una mampara que ja havia trobat Deepy ja no es perd quan es revisen les habitacions.
- La finestra avisa que els PSD de parets i de mobles es fan quan la casa ja està muntada, i diu on trobar-los.

## v208
- Models d'objectes amb **FLiTo** (WanGP 22): a «Models» → «Malles dels objectes» hi ha FLiTo d'1 pas (el més ràpid), FLiTo de 4 passos MeanFlow i FLiTo FM de 4 passos DMD. La textura continua sent la que triïs (SUPRA-Tex, Hunyuan3D Paint…), o **els materials propis de FLiTo** (experimental, només amb FLiTo).
- **Detall afegit a la malla** amb **Direct3D-V3** (WanGP 22): opcional, a 512, 1024 o 1536. Afegeix els relleus i les arestes de la imatge a la malla nova abans de pintar-la. Funciona amb qualsevol model de malla, menys amb els materials propis de FLiTo.

## v207
- Error «Acceso denegado» en desar l'escena (Windows): quan una altra cosa té `scene.json` obert un moment (la pàgina que el llegeix, l'antivirus), el plugin ho torna a provar durant uns 3 segons en lloc de fallar.
- «Una habitació a partir de fotos»: una peça que no venia de les fotos (dels mobles del PSD, o posada a mà) ja es pot marcar a la foto de l'habitació. Abans sortia «This object is not part of a room made from photos» i es quedava sense marcar.
- El PSD de mobles de «Una casa a partir dels plànols» té les capes en català («Cadires», «Escriptoris», «Pantalles», «Llums penjants»…), encara que Deepy hagi escrit els noms en anglès.

## v206
- Peces noves per a una oficina: **mampara de vidre** (perfil d'acer negre de terra a sostre, amb travesser i, si es vol, persiana), **ordinador** (pantalla i teclat sobre la taula), **biga de gelosia** sota el sostre i **llum penjant** (barra llarga o campana). Les finestres poden tenir **molts vidres petits** (finestral industrial) o **vidres grans** (mampara), triat a l'inspector.
- «Una casa a partir dels plànols»: Deepy ja pot escriure una mampara de vidre com a obertura «glass», que es construeix de terra a sostre i substitueix la paret, i els finestrals industrials amb «panes: grid». Si l'oficina té tres o més escriptoris, a cada escriptori sense pantalla se li'n posa una (cada 1,2 m en un banc llarg).
- PSD de mobles: les capes «Pantalles»/«Ordinadors», «Arxivadors», «Mampares», «Bigues» i «Llums penjants» s'entenen. Les bigues i els llums es pengen del sostre a l'alçada de la planta, i les pantalles es posen sobre l'escriptori.

## v205
- «Una casa a partir dels plànols» deixa ara, per a cada planta, dos fitxers de Photoshop sobre el plànol: les parets (capes «Murs», «Portes» i «Finestres») i els mobles (una capa per tipus, cadascuna amb el seu color). Es baixen des de «Parets dibuixades al plànol» i «Mobles del plànol».
- Si alguna cosa ha sortit malament, corregeix el fitxer i torna'l a carregar a la mateixa finestra. Les parets o els mobles del fitxer substitueixen els que s'havien fet, al mateix lloc i a la mateixa escala, sense haver de posar l'amplada de la casa. Si refàs les parets, els mobles i les escales es queden.
- Plànols de fons fosc (com un plànol tècnic blau amb línies clares): la proposta de parets els passa primer a línies fosques sobre blanc, i ja troba els murs.
- Les parets que tanquen del tot una habitació sense porta ja no es tornen un bloc massís: l'habitació queda buida a dins.

## v204
- Un plànol sobre fons blau (com un plànol tècnic d'oficina) ja no surt amb «piscina». Abans, les línies i lletres blaves, juntes, es prenien per l'aigua d'una piscina que ocupava tot l'edifici. Ara una piscina o una terrassa trobades pel color han de ser una taca pintada plena, i si el paper mateix és blau (o marró), aquest color no compta.

## v203
- Deepy mira el plànol per trossos ampliats: 2 × 2, o 3 × 3 si el plànol és gran. Els trossos se solapen una mica i s'amplien fins a 1024 píxels, perquè un vàter o una cadira no quedin en quatre píxels. Les caixes de cada tros es tornen a portar al plànol sencer.
- Un moble tallat per la vora d'un tros es pren del tros del costat, on surt sencer. Si un moble és més gran que un tros (una catifa gran), els seus talls s'uneixen.
- Les peces que estan sobre o sota d'una altra (fogons a l'illa, pica al taulell, catifa sota el sofà) ja no es prenen per duplicats.
- La resposta de Deepy de cada tros es desa a `exports/furniture_deepy_reply.txt`, i les imatges dels trossos, a `exports/tiles/`.

## v202
- Sofà amb chaise longue: un sofà dibuixat en L es parteix en el sofà i la chaise. La chaise es fa com un seient llarg i baix, sense respatller ni braços, davant del sofà i mirant cap al mateix costat. Si és un sofà de racó, amb respatller als dos trossos, posa «racó» al nom de la capa.
- Qualsevol peça que no sigui un rectangle (en L o en U) es parteix en rectangles, i els trossos miren tots cap al mateix costat.
- Les cadires i els tamborets queden a mida de cadira (40–65 cm i 30–50 cm), encara que el rectangle només agafi el seient o, com que la cadira està dibuixada de biaix, sigui més gran.

## v201
- Peces noves de cuina: «Fogons» (placa negra amb els focs) i «Piques de cuina» (pica d'acer amb aixeta). Fes-les en capes a part. Si una cau sobre un taulell o una illa, es posa sola a sobre, a l'altura del taulell.
- El «moble tele» és un moble baix (50 cm). Si no té cap tele a sobre, se n'hi posa una. Una tele marcada a sobre d'un moble també s'hi posa a sobre.
- El detector posa els seus «fogons» a la capa «Fogons» (abans anaven a taulells). Una pica que troba dins d'un moble de cuina passa a ser pica de cuina, no un lavabo de bany.
- Arreglat: «Piques de cuina» s'entenia com a taulell perquè conté la paraula «cuina».

## v200
- A la proposta de mobles, cada capa té el seu color. Cada tipus té sempre el mateix (vàters cian, cadires taronja, llits rosa, sofàs lila, plantes verd…). Si dues capes són del mateix tipus («Taules» i «Tauletes») o el tipus no es coneix, s'agafa un color lliure, el més diferent dels que ja hi ha al fitxer.

## v199
- La proposta de mobles fa servir primer el detector de mobles que el plugin ja tenia (el YOLOv8 de FYP-Floorplan, entrenat amb plànols). Treballa sense Deepy i troba taules, cadires, llits, sofàs, vàters, lavabos, banyeres, cuines, neveres, armaris, teles, escriptoris, rentadores i mobles de cuina.
- Després Deepy (si està disponible) afegeix el que el detector no coneix (bicicletes, plantes, catifes…), sense repetir el que ja s'ha trobat.
- El PSD que en surt té una capa per tipus («Llits», «Cadires», «Sofàs»…) amb tots els d'aquell tipus a dins.
- Si no tens el detector, el pots baixar a «Una casa a partir dels plànols» (botó Baixa, al costat).

## v198
- Arreglat: Deepy mirava el plànol però el plugin no entenia la seva resposta («Deepy found no furniture»). Ara:
  - li demana les caixes de 0 a 1000, que és com les dona el seu model de visió;
  - entén les formes habituals de resposta (llista, `bbox_2d`, `label`, entre ```json…);
  - desa sempre la resposta a `exports/furniture_deepy_reply.txt`, i si no troba res, l'error mostra el que ha dit.

## v197
- «Mobles del plànol» reconeix qualsevol objecte, no només mobles. Cada capa visible del PSD és un tipus de cosa, i cada cosa dibuixada a dins és un objecte a part. Una capa «Bicicletes» amb dues bicicletes dona dues bicicletes; també serveix per a una barbacoa, una rentadora, una moto, un para-sol…
- Els mobles coneguts surten amb la seva forma. La resta surten com un bloc amb el seu nom, la mida del dibuix i una alçada versemblant (bicicleta 1,05 m, barbacoa 1 m, para-sol 2,3 m…). Després li pots donar la forma real des de l'inspector, amb «Marca’l a la foto».
- S'ignoren les capes amagades, el plànol, els murs, les portes, les finestres, la terrassa i la piscina.

## v196
- Una capa per a cada tipus de moble: «Llits» amb tots els llits, «Armaris» amb tots els armaris, «Tauletes de nit», «Cadires», «Sofàs»… Cada cosa dibuixada a la capa és un moble a part, numerat («Llits 1», «Llits 2»). Els noms en plural es reconeixen en català, castellà i anglès.
- Arreglat: quan la façana ajustava la planta de dalt a la foto (més estreta), els mobles, la terrassa i la piscina d'aquella planta s'haurien posat a la mida antiga, desplaçats. Ara l'ajust queda apuntat i tot el que s'hi posa després el segueix.

## v195
- Nou botó «Mobles del plànol (PSD)». Els mobles d'una planta, marcats al PSD del plànol, es posen a la planta ja muntada, a la seva escala.
- Dues maneres de marcar-los al Photoshop:
  - una capa per moble, amb el nom del que és («Llit», «Sofà», «Taula», «Armari», «Vàter»…), i el moble dibuixat a dins, contornejat o pintat;
  - una capa «Mobles» amb un rectangle per moble i el nom escrit a dins amb l'eina de text.
  Els noms es reconeixen en català, castellà o anglès (unes 30 menes: llit, sofà, butaca, cadira, taula, tauleta, escriptori, armari, prestatgeria, taulell, illa, nevera, vàter, lavabo, banyera, dutxa, tele, catifa, planta, gandula…).
- Cada moble surt amb la mida i el gir del dibuix, l'altura habitual del que és, i l'esquena a la paret més propera: pel costat llarg els sofàs, armaris i taulells; pel curt el llit (el capçal) i el vàter.
- «Encara no tens les capes? El plànol»: Deepy mira el plànol, proposa els mobles i et fa el PSD amb una capa per moble perquè el corregeixis.
- A la finestra pots canviar el nom d'un moble, treure'l o girar-lo un quart (↻) abans de posar-los, sense passar pel Photoshop.

## v194
- Terrassa i piscina més fàcils. Si el fitxer té terrassa o piscina i aquella planta ja està muntada, la casella «Només la terrassa i la piscina» ja surt marcada, i el botó passa a dir «Posa la terrassa i la piscina». Les parets que ja tens (i la façana) no es toquen.

## v193
- «Una finestra entre aquesta paret i una altra»: selecciones una paret, cliques el botó i després cliques la paret de l'altre costat del buit. Tries què hi va:
  - una finestra, amb paret a sota i a sobre;
  - un finestral, de terra a sostre;
  - una porta;
  - un pas, sense res a dins.
  L'amplada és la del buit, i el que hi havia abans (una porta, una finestra, l'ampit o la llinda) es treu. També funciona si la segona paret és perpendicular, en una cantonada.

## v192
- «Hi va una finestra» / «Hi va una porta». Selecciones una paret al 3D, cliques el botó (a l'inspector) i després el punt de la paret on la vols. Poses l'amplada, l'alçada i a quina altura comença, i el plugin talla la paret al voltant (també els trossos de paret que hi ha en la mateixa línia) i hi posa la finestra o la porta.
- Terrassa i piscina:
  - al PSD de la planta, unes capes «Terrassa» i «Piscina» (pintades o contornejades) es munten com una plataforma de fusta de 12 cm amb el forat de la piscina, i la piscina amb l'aigua una mica més avall;
  - la proposta automàtica les troba pel color (la fusta i el blau de l'aigua) i les afegeix al PSD com a capes, perquè les retoquis;
  - la casella «Només la terrassa i la piscina» les afegeix a una planta ja muntada sense tocar-ne les parets ni la façana, amb la mateixa escala.

## v191
- També es fa el costat de la planta de dalt que es veu a la foto. Si la planta de dalt és més estreta i se'n veu el costat, el plugin el retalla, el redreça i hi posa el que hi vas marcar (fusta, finestres), amb el mateix volum que la façana. A la teva casa: el costat dret de dalt, amb fusta, una finestra estreta i més fusta. Es pot desactivar amb una casella.
- Les fustes i els vidres s'ajunten per dalt i per baix amb la vora del buit fins a 35 cm de distància. En un costat vist de biaix les marques queden inclinades, i abans hi quedaven franges grises.

## v190
- Arreglat: la fusta de la dreta de la finestra de dalt no sortia. Ara la façana de cada planta arriba fins a la cantonada exterior de la casa, i una fusta o un vidre a tocar de la cantonada ja no es perd.
- Cada planta muntada amb «Parets dibuixades» té sostre: un forjat fins a la planta de sobre o, si no n'hi ha, una coberta de 30 cm. La part de la planta baixa que sobresurt de la de dalt ja no queda oberta.

## v189
- La planta de dalt s'adapta a la foto. Si a la foto és més estreta que la de sota (la línia vermella de dalt s'acaba abans), el plugin la fa d'aquella amplada: manté la forma del seu plànol, les parets amb el mateix gruix i la façana alineada amb la de sota. El forjat també s'hi adapta. Es pot desactivar amb una casella.
- S'han acabat les franges i les «columnetes» grises dins els buits del marc:
  - si una fusta o un vidre queda a menys de 15 cm d'un altre o de la vora del buit, s'hi ajunta, tant de costat com per dalt i per baix;
  - les parets interiors que arriben a la façana (entre dos dormitoris) s'aturen al vidre entrat en lloc de sortir fins a fora.

## v188
- «Façana des d'una foto (PSD)» llegeix el PSD tal com el vas fer: capes «murs» (vermell), «finestres» (blau) i «fustes» (verd). Pots contornejar o pintar. La silueta de la façana surt de totes les línies juntes, i el costat de la casa que es veu de biaix es descarta.
- La façana té volum: el marc d'arrebossat sobresurt, i dins de cada buit, entrats (30 cm per defecte, es pot canviar), hi ha els vidres i els panells de fusta, de color fusta. On no hi ha ni vidre ni fusta es posa paret entrada.
- En refer la façana es treu tot el que el plànol havia posat dins el gruix d'aquella paret, encara que fos més prim (portes i llindes antigues que es quedaven darrere el vidre nou).
- Les plantes muntades amb «Parets dibuixades» queden unides: sota cada planta de dalt es fa un forjat, des de dalt de les parets de sota fins al terra de la planta.

## v187
- Nou botó «Façana des d'una foto (PSD)». Marques al Photoshop una foto real d'un costat de la casa:
  - a la capa «Façana», tota la cara de la casa, d'una cantonada a l'altra (si la foto és de biaix, pinta-la inclinada tal com es veu);
  - a «Finestres», cada vidre fins on arriba;
  - a «Portes», cada porta.
- El plugin redreça la façana i posa les obertures al costat de la casa que triïs (el de baix, el de dalt, l'esquerra o la dreta del plànol), amb la mida i l'altura que tenen a la foto. A cada planta, treu la paret d'aquell costat amb les finestres i portes que venien del plànol, i la torna a fer al voltant de les obertures de la foto. Si una obertura arriba a terra, es fa un «Finestral».
- Abans d'aplicar-ho, veus la foto amb la façana marcada i, al costat, la façana redreçada amb les obertures. Clicant-ne una, la canvies: finestra → porta → treure-la.
- Funciona sobre les parets muntades amb «Parets dibuixades al plànol (PSD)».

## v186
- Quan tries una planta al selector de plantes (a dalt de la llista d'objectes), ara només es veu aquella planta. Abans s'amagaven les de sobre però es continuaven veient les de sota. Amb «Totes les plantes» es tornen a veure totes.
- Després de muntar parets dibuixades, el visor passa sol a la planta que acabes de muntar.

## v185
- Arreglat: si esborraves el rectangle taronja de l'escala a la capa «Portes», el plugin tornava a decidir que allà hi havia una porta. Ara, si el PSD té capes «Portes» o «Finestres», aquestes capes manen del tot: un buit que no està pintat a cap de les dues queda buit.
- L'escala es detecta millor encara que el PSD no tingui aquestes capes: es miren les línies a diverses altures del buit. Els graons de l'escala en donen quatre o més a diverses files, i una porta, com a molt tres.

## v184
- Les portes es reconeixen pel seu dibuix al plànol: la fulla i l'arc. Si el plugin troba l'arc en una obertura, és una porta, encara que sigui a la façana. Així surten la porta d'entrada i la del darrere de la planta baixa, que abans sortien com a finestres.
- El PSD que prepara el plugin porta dues capes més: «Portes» (taronja) i «Finestres» (blau), amb un rectangle a cada obertura. Si n'hi ha alguna malament, al Photoshop l'esborres d'una capa i la pintes a l'altra.
- Quan llegeix un PSD amb capes «Portes» o «Finestres» (també valen els noms en castellà o en anglès), allò que hi ha pintat mana sobre tota la resta.

## v183
- Una obertura que no ho és (com el buit al peu de l'escala) ara es pot deixar **buida** o **tapar amb paret**. El clic fa porta → finestra → pas → buit → paret. Abans, l'última opció deia «hi va paret» però deixava el buit obert.
- Si el PSD porta el plànol a sota, el plugin hi mira cada porta. Si el buit el creuen tres línies o més (els graons d'una escala), el deixa buit d'entrada.
- Cada camp de fitxer té una × per desfer la tria.
- La planta s'endevina pel nom del fitxer: «baixa» → Planta baixa, «primera» → Primera planta, i així.

## v182
- Si encara no tens la capa «Murs», a «Parets dibuixades al plànol (PSD)» pots triar només la imatge del plànol. El plugin hi busca les parets i et prepara un fitxer de Photoshop amb el plànol a sota i la capa «Murs» en vermell semitransparent a sobre.
- Al Photoshop només cal retocar-la: esborrar amb la goma el que no és paret i pintar el que falti. Després el tornes a triar i el muntes. Si ja està bé, el pots muntar directament.
- La detecció es queda les zones on predominen el gris de la trama o el negre, i descarta les lletres, la barana i els marcs de finestra. Al teu plànol de la primera planta ha trobat les 4 portes, 4 de les 5 finestres i la mateixa mida que amb la capa feta per tu.

## v181
- Nou botó «Parets dibuixades al plànol (PSD)». Tries el fitxer de Photoshop amb les parets dibuixades en una capa pròpia damunt del plànol, anomenada «Murs» (també serveix «Parets» o «Walls»), i el plugin munta les parets tal com les has dibuixat.
- Pots contornejar cada paret, pintar-la plena o fer-la amb una línia gruixuda. El plugin l'omple, redreça els traços fets a mà i alinea les parets que han de quedar en línia.
- Els buits entre parets són obertures: a les parets exteriors, finestres; a dins, portes. Abans de muntar-ho, ho veus damunt del plànol (portes en taronja, finestres en blau) i, clicant cada obertura, la canvies: porta → finestra → pas → res.
- La mida es calcula a partir de les portes (uns 0,85 m cadascuna). La pots corregir posant l'amplada de la casa en metres.
- Es munten les parets a tota alçada, amb una llinda i una porta a cada porta, l'ampit i la llinda a cada finestra, el terra de dins i una càmera des de dalt amb el plànol al darrere. Si la tornes a muntar, substitueix l'anterior de la mateixa planta.
- El Photoshop es llegeix sense cap programa ni paquet extra (8 o 16 bits, RGB o escala de grisos). També serveix una imatge .png de la capa sola.

## v180
- Eina «Línies»: vas fent clic a cada cantonada seguint les parets d'una habitació, amb línies rectes. Quan tornes a la primera cantonada (o prems Enter), aquelles línies ja són l'habitació, amb la forma exacta (en L, amb racons…). No cal cap altra eina.
- Si la dibuixes damunt d'una habitació de Deepy, la substitueix i en conserva el nom.
- Al plànol, una habitació en L es veu com una sola forma: ja no surten dos rectangles amb la ratlla verda al mig, i si la tries s'il·lumina sencera.
- «Calca el plànol» té passos més curts: Escala → Línies → Porta/Finestra → Munta-la sense mobles.

## v179
- Arreglat: amb el plànol ampliat, «Dibuixa la forma» no feia cas. Cada clic tornava a desplaçar el plànol, les cantonades queien lluny d'on clicaves i la forma no es tancava mai. Ara el plànol es queda quiet i la forma (una L, per exemple) es tanca clicant la primera cantonada.
- En tancar la forma, la finestra ja no salta a la taula: el plànol es queda on era i pots escriure el nom de l'habitació igualment.
- El mateix problema afectava el calc de parets amb el plànol ampliat; també queda resolt.

## v178
- La revisió del plànol té zoom: la roda del ratolí amplia el plànol sota el cursor (fins a 800 %), amb els botons «−», «+» i «Plànol sencer».
- El plànol es mou arrossegant amb el botó del mig del ratolí, o amb l'espai premut i arrossegant.
- «Plànol gran» fa que el plànol ocupi tota l'amplada de la finestra i que les taules passin a sota. Quan calques, ja surt així d'entrada, unes quatre vegades més gran que abans.
- Les línies calcades i la línia que estàs tirant són més fines i deixen veure el plànol de sota.

## v177
- **Calca el plànol tu mateix.** Al diàleg «Una casa a partir dels plànols» hi ha el botó **Calca-ho jo**. Puja els plànols sense cap lectura de Deepy, i cada plànol s'obre buit a la revisió, amb aquestes eines:
  1. **Calca parets.** Cliques al llarg de les parets: cada clic acaba un tram recte i en comença un altre. Els trams van en horitzontal o vertical (amb Maj, en qualsevol angle) i s'enganxen als extrems dels altres. Mentre calques, la mida del tram es veu en metres. Doble clic o Esc acaba la línia, Retrocés desfà l'últim tram i un clic dret sobre un tram l'esborra.
  2. **Escala.** Cliques els dos extrems d'una paret de la qual saps la mida, escrius els metres, i tota la planta s'hi ajusta.
  3. **Porta** i **Finestra.** Cliques sobre una paret calcada i s'hi posa una porta de 0,9 m o una finestra d'1,2 m (a la taula li pots canviar l'amplada).
  4. **Troba les habitacions per les parets.** Fa servir les teves línies, sense mirar el dibuix: troba cada espai tancat i el converteix en habitació. Després els poses el nom.
  5. **Munta-la sense mobles.** Les parets es construeixen amb el gruix estàndard i ho veus en 3D. Els mobles es poden llegir després.

## v176
- **«Troba les habitacions per les parets» fa servir les parets de CubiCasa.** Quan llegeixes un plànol amb CubiCasa o el detector d'estructura marcats, el plugin desa les parets que han trobat els models i que coincideixen amb el dibuix. Són parets netes, sense mobles. El botó les fa servir, i les habitacions surten senceres: el Bany amb la banyera, el Dormitori principal complet, el Dormitori 2 amb l'armari. Si el plànol s'havia llegit sense els models, fa servir el dibuix com a la v175, i l'avís et diu quin dels dos ha fet servir.
- Els plànols llegits abans d'aquesta versió no tenen les parets desades: cal tornar-los a llegir un cop.

## v175
- **Troba les habitacions per les parets.** Botó nou a la revisió de la casa, sota l'alçada de la planta. Ara la forma de les habitacions la treu el plugin mirant les parets dibuixades al plànol, en píxels reals, i no Deepy a ull. Deepy només hi posa el nom: cada espai es diu com l'habitació que Deepy havia llegit en aquell lloc.
  - Per trobar cada espai, el plugin tanca les portes un moment, perquè una habitació no es vessi a la del costat, i després la fa créixer fins a les parets.
  - Una forma en L surt en parts que formen un sol espai. Un espai obert de debò (escales i distribuïdor, o saló, cuina i menjador) surt com un de sol.
  - Només compten com a paret les línies gruixudes i rectes. Els mobles dibuixats en gris (la banyera, els armaris, els llits) no tanquen habitacions.
  - Les terrasses, les piscines i les habitacions que has dibuixat a mà es queden com estan. El botó **Torna a les habitacions de Deepy** desfà el canvi.
  - Si alguna habitació no es troba (per exemple, un bany molt petit i ple de peces), l'avís en diu el nom, perquè la dibuixis amb «Dibuixa la forma».

## v174
- **Una casa com la de la foto.** Al diàleg **Una casa a partir d'una descripció** hi ha el camp **Com aquesta casa**, on poses fins a 4 fotos d'una casa vista des de fora. El text és opcional. Deepy en fa una de semblant, sense haver de llegir cap plànol:
  - tantes plantes com té, cadascuna amb l'amplada i la fondària que es veuen a la foto;
  - la planta de dalt més petita, reculada o sobresortint, al lloc on la mostra la foto;
  - les vidrieres, correderes i finestres a les parets on surten;
  - la terrassa, la piscina i els arbres.
  La distribució de dins la decideix Deepy, i la pots corregir a la revisió de la casa abans de construir-la.
- **Les plantes d'una casa dissenyada conserven la seva posició.** Abans, en construir, cada planta es centrava pel seu compte i es perdia que la de dalt estigués reculada. Ara es manté tal com l'ha dibuixat Deepy.
- **La façana, sola.** Amb la casella «Un cop construïda, la façana amb els materials de la primera foto», quan la casa està muntada s'obre la revisió de la façana amb els materials llegits d'aquella foto.

## v173
- **Marcar una escala.** Cada fila d'habitació de la revisió té el botó **Escales**, que hi posa un tram d'escala que ocupa l'habitació i puja pel costat llarg. Amb l'eina **Davant** cliques l'extrem cap on puja, i n'arrossegues els costats fins a la mida real. En construir la casa, puja fins a la planta de sobre. Serveix, per exemple, per a una escala que has dibuixat a mà amb «Dibuixa la forma».
- Per a una escala que gira (en U), dibuixa cada tram amb l'eina **Requadre** i, a la taula, posa'l com a «Escala que puja».

## v172
- **Mateixa escala per a totes les plantes.** Els plànols sense cap mida escrita s'escalen cadascun pel seu compte, a partir dels llits i les banyeres que hi ha dibuixats. Per això, en la teva casa la planta de dalt havia sortit un 23 % més gran que la de baix (9,94 × 9,08 m contra 8,12 × 7,54 m), quan a la foto és la més petita, i cap moviment de planta no ho podia arreglar. Ara, a la revisió de la casa, cada planta té el botó **Mateixa escala que: …**, que la redibuixa a l'escala d'una altra planta. Amb la teva casa, la de dalt queda de 8,08 × 7,38 m sobre una de baix de 8,12 × 7,42 m.
- **Comprovació amb fotos més fiable:**
  - **Mana la teva etiqueta.** Si nomena una habitació del plànol, la foto és d'aquella habitació i Deepy només hi pot canviar coses a ella. Abans, Deepy havia pres la foto «Dormitori 3» pel Dormitori principal i n'havia canviat la finestra. Si Deepy pensa que és una altra habitació, la revisió t'ho diu.
  - **Costats de la foto.** Deepy diu «la façana», «a l'esquerra de la foto» o «a la dreta de la foto», i el plugin ho tradueix al plànol segons quina façana és. Abans, l'esquerra de la foto es podia prendre per l'esquerra del plànol.
  - **Sentit comú.** Si un moviment deixaria la planta penjant més de 60 cm fora de la de sota, no es proposa, i la revisió explica per què. Un moviment de més d'1 m surt desmarcat, amb un avís.
- **Dibuixar habitacions:**
  - s'eliminen els esglaons de menys de 25 cm, que apareixien quan la línia s'enganxava al gruix d'una paret i trossejaven l'habitació en moltes parts;
  - en acabar una habitació nova, el cursor va al camp del nom, perquè les fotos troben l'habitació pel nom («Bany», «Saló»).

## v171
- **Dibuixa la forma de cada habitació.** A la revisió de la casa hi ha l'eina nova **Dibuixa la forma**.
  - Cliques les cantonades de l'habitació sobre el plànol, seguint les parets. Cada línia va recta, en horitzontal o en vertical, i s'enganxa a les parets que ja hi ha. Per tancar, tornes a clicar la primera cantonada o fas doble clic. Retrocés desfà una cantonada i Esc torna a començar.
  - La forma pot ser una L, una habitació amb el racó de l'armari, una U… El plugin la parteix en els rectangles que necessita per construir, units sense paret entre ells, i el resultat és la forma exacta que has dibuixat.
  - Si la dibuixes sobre el requadre que havia llegit Deepy, n'ocupa el lloc i se'n queda el nom.
  - Les habitacions dibuixades a mà conserven totes les parets de fora, encara que el plànol no les marqui.
  - Amb la lectura en dues passades, primer dibuixes o corregeixes les habitacions i després prems «Les habitacions estan bé: llegeix els mobles».

## v170
- **Una foto de diverses habitacions.** Una etiqueta com «menjador-cuina» ara va a totes dues habitacions. Abans només anava a la de nom més llarg, i els mobles de l'altra es proposaven com a nous, duplicats.
  - Els noms es comparen per paraules, en qualsevol ordre i sense accents, majúscules ni paraules petites. Així, «Terrassa fusta-piscina» reconeix la «Terrassa de fusta» i la «Piscina», i «menjador-cuina» reconeix tant «Menjador» + «Cuina» com una sola «Cuina-menjador».
  - Si cap nom no hi és sencer, però una sola habitació comparteix una paraula amb l'etiqueta («la cuina» amb «Cuina-menjador»), és aquella. «Dormitori» sol, en una casa amb tres dormitoris, no s'assigna a cap.
  - Deepy també pot dir que una foto mostra més d'una habitació.
- **Mobles en una foto de dues habitacions.** Es comparen amb els mobles de totes dues, de manera que la taula del menjador i el taulell de la cuina agafen l'aspecte de la foto. Una peça nova va a l'habitació del moble que té més a prop a la foto: la cadira, al costat de la taula, va al Menjador.

## v169
- **Les portes ja es construeixen.** Si el plànol deixava un costat d'una habitació «obert» (les línies verdes o blau verdoses de punts) i hi havia una porta, la porta quedava engolida pel pas obert i no es construïa. Era el cas del Distribuïdor amb els dormitoris. Ara una porta sempre va en una paret: el tros obert que la travessa desapareix, i la paret es construeix al voltant de la porta.
- **Porta oberta o tancada.** A la revisió de la casa, la taula «Portes i finestres» té la columna **Oberta**. Una porta oberta es construeix amb la fulla girada cap a dins de l'habitació, com la dibuixa el plànol. Si no la marques, queda tancada.
- **Habitacions que no són un rectangle.** Cada habitació de la revisió té el botó **+ Part**. Afegeix un tros nou, per exemple el racó de l'armari del Dormitori principal o el braç d'una L, que forma un sol espai amb l'habitació. L'arrossegues al seu lloc al plànol.
- La revisió explica què vol dir cada línia del plànol: taronja és paret, discontinu és obert, punt blau és finestra i punt taronja és porta.

## v168
- **Plànols i fotos, tot seguit.** Al diàleg «Una casa a partir dels plànols» poses els plànols i les fotos reals, i sota cada foto el nom de l'habitació tal com surt al plànol («Menjador», «Dormitori 1») o «façana del jardí». A partir d'aquí:
  1. Deepy llegeix els plànols, tu revises la taula i es construeix la casa.
  2. La comprovació amb les fotos arrenca sola: plantes, parets, finestres i espais. La revises.
  3. Amb la mateixa revisió, la casella **Després, mobla aquestes habitacions amb les mateixes fotos** fa que, un cop refetes les habitacions, es moblin amb les fotos de dins. Els mobles del plànol agafen el tipus i l'aspecte de la foto, i es proposa el que el plànol no té (una planta, una bicicleta). Les revisions de cada habitació van sortint una darrere l'altra.
  - Cada foto va a l'habitació que diu Deepy en mirar-la; si no ho diu, a la que nomena la teva etiqueta. Les fotos de fora van a la terrassa o el jardí.
- **Mobles nous marcats quan toca.** Una peça nova només surt desmarcada si alguna peça de l'habitació que no surt a les fotos hi podria correspondre (del mateix tipus, de la mateixa família, un seient per un altre seient o una peça sense tipus). Una planta ja no surt desmarcada només perquè el taulell no surt a la foto.

## v167
- **Comprova la casa amb fotos.** Botó nou a la llista d'eines. També hi ha un camp **Fotos reals** al diàleg «Una casa a partir dels plànols»: si hi poses fotos, la comprovació es fa sola quan la casa està construïda.
  - Hi poses fotos de la casa real, de fora i de dins, i sota cada foto escrius què és (per exemple, «la façana del jardí» o «la cuina des de la porta»).
  - Per a cada foto, Deepy rep la foto, els plànols i el resum de la casa construïda (cada planta, les habitacions, què hi ha darrere de cada paret, portes i finestres) i diu en què és diferent.
  - **De fora:** com seu cada planta sobre la de sota a cada costat (alineada, reculada o sobresortint, amb els metres), i les finestres de la façana.
  - **De dins:** les portes, finestres i vidres de l'habitació.
  - A la revisió marques què vols aplicar. Primer es mouen les plantes, amb tot el que tenen a sobre, el plànol del terra i les càmeres de les habitacions. Ja no queden centrades a cegues. Després es refan les habitacions amb els canvis.
  - Les respostes de Deepy queden a la carpeta `deepy` (`check_reply_N.txt`).

## v166
- **No queden forats entre habitacions.** Si en llegir el plànol queda una franja estreta entre dues habitacions (com l'armari entre el Dormitori principal i el Dormitori 2), ara es tanca amb un mur massís de paret a paret, tan alt com les habitacions. Abans, aquesta franja es veia com un forat a la façana. En les cases noves es fa sol. Per a les cases que ja tens, ho fa el botó **Uneix les plantes**, que també afegeix els forjats.
- **La façana també vesteix aquests murs.** Si n'hi poses un material propi (per exemple, la fusta que es veu entre les finestres, amb «Textura → Retalla d'una foto»), el conserva.
- **Canvia-ho amb paraules ja no fa canvis que no li has demanat.** Abans, quan li vas demanar que tanqués el forat, va treure una finestra. Ara Deepy només toca les obertures que esmentes. Si li demanes una cosa que no sap fer (moure o unir parets, tancar un buit, canviar un material), t'ho diu a la revisió.

## v165
- **«Aquesta paret».** Si tens una paret seleccionada (o la seva pell de façana) quan obres **Canvia-ho amb paraules**, el diàleg diu quina és, per exemple «la paret del davant de Cuina (darrere: Habitació 1; fa 3,94 m)». Deepy sap que «aquesta paret», «la paret» o «aquí» és aquella. Ja pots escriure simplement «aquesta paret té una finestra molt gran, com a la imatge». Una casella et permet desfer-ho i descriure la paret amb paraules.
- A l'inspector de qualsevol paret hi ha el botó **Canvia aquesta paret amb paraules**.

## v164
- **Façana.** Botó nou a la llista d'eines. Puges una foto de la casa des de fora, real o de l'aspecte que vols.
  - Deepy diu de quin material són les parets de cada planta (per exemple, estuc gris a baix i llistons de roure a dalt) i en marca una mostra a la foto.
  - A la revisió veus les mostres sobre la foto. Pots canviar a quina planta va cada material, tornar a marcar la mostra arrossegant, dir quants metres de paret fa la mostra, posar només el color o afegir materials. Sense Deepy, també ho pots marcar tu («Ho marco jo»).
  - El material es posa com una pell fina per la cara de fora de les parets exteriors, repetit sense costures, amb els forats de portes i finestres. Per dins, les parets queden igual.
  - També es vesteix el tros de paret que queda a l'aire quan una habitació és més ampla que la del costat. El forjat entre plantes agafa el material de la planta de sota. Si tornes a posar la façana, substitueix l'anterior.
  - Es veu amb «Colors de les fotos» activat, i entra a les captures i al pas a realista.

## v163
- **Canvia-ho amb paraules.** Botó nou a la llista d'eines. Escrius què vols canviar de la casa, per exemple «la paret del saló cap a la terrassa és tota de vidre, amb una porta corredera ampla», i hi pots afegir fins a 5 imatges de com ha de quedar.
  - Deepy rep aquestes imatges i la vista actual del plató, juntament amb totes les habitacions de la planta: les seves parets, què hi ha darrere de cadascuna (una altra habitació o l'exterior) i les portes i finestres que ja tenen.
  - Deepy proposa quines portes, finestres, vidres fins a terra, correderes i obertures cal afegir, canviar o treure. Revises la llista i marques el que vols.
  - Les habitacions afectades es refan una després de l'altra, i el que hi havies col·locat es queda on és.
  - Una paret entre dues habitacions es canvia pels dos costats al mateix lloc. Si no, el vidre quedaria tapat per la paret de l'habitació del costat.

## v162
- **Les plantes ja no queden separades.** Entre el sostre d'una planta i el terra de la de sobre hi havia 30 cm buits: es veia una franja oberta a tota la façana. Ara cada habitació de dalt té el seu forjat, que va del capdamunt de les parets de baix fins al seu terra. Per a les cases que ja tens fetes, el botó **Uneix les plantes** hi afegeix els forjats sense tocar res més.
- **«Fang a partir de la foto» per a qualsevol cosa.** Ara també funciona amb els arbres, els arbustos i qualsevol objecte rodó. Un arbre (tronc i copa) es converteix en un sol bloc, de terra fins a dalt de la copa, i després la seva forma es fa a partir de la foto, igual que un moble. «Marca'l a la foto» també funciona amb les coses que no surten a la taula de l'habitació.
- **Correcció:** les parets, els terres i els pilars de la casa ja no es poden confondre amb mobles quan es passen fotos. Abans, en guardar l'escena, perdien la marca que els distingia.

## v161
- **La terrassa i la piscina són un sol lloc.** Les fotos passades a «Piscina» no veien les cadires, perquè eren de «Terrassa de fusta». Per això afegien les tumbones com a noves, i com que l'espai lliure de la piscina és l'aigua, les hi posaven. Ara, en un espai exterior, compten les peces de tots els espais exteriors de la mateixa planta (terrassa, piscina, jardí), i les fotos queden lligades a tots.
- **Res de nou a dins de l'aigua.** Quan les fotos són de la piscina, el que falta va a l'espai sec més gran del voltant (la terrassa), a un lloc lliure fora de la piscina.

## v160
- **Un seient de les fotos substitueix el que hi havia.** Si les fotos mostren dues tumbones on el plànol tenia dues cadires, les cadires passen a ser les tumbones: al mateix lloc, amb el nom i la mida de tumbona. Abans s'afegien a part perquè la mida era massa diferent. Això val per a tots els seients: cadira, tamboret, butaca, sofà, puf, banc i tumbona. Una peça mesurada (la d'un escaneig) conserva la seva mida si s'assembla a la del tipus nou.
- **El que no és de cap tipus de la llista ja no es força.** Abans, una bicicleta sortia com a «Banc». Ara Deepy la marca com a «una altra cosa», amb la mida que calcula (per exemple 1,7 × 0,5 × 1,0 m), i entra com un bloc amb el seu nom. Després, amb «Fes el model», se'n fa el 3D a partir de la foto.
- **Una peça que ja té el mateix nom** que la cosa de la foto (per exemple, «dark bicycle» de la passada anterior) s'aparella amb ella, sigui del tipus que sigui. Així, si es torna a passar, el «Banc» bicicleta es corregeix.

## v159
- **Les fotos de l'habitació ara veuen la piscina, els arbres i els arbustos.** Deepy només podia triar entre els tipus de mobles d'interior, i per això no anomenava la piscina. Ara també pot dir piscina, arbre, arbust i gandula.
  - Si la planta ja té la piscina com a espai propi (una habitació «Piscina» o amb aigua a terra), la de les fotos és aquella: no se n'afegeix cap altra, i la revisió ho diu.
  - Si no hi és, s'afegeix com la piscina del plànol. L'arbre i l'arbust també es fan com els del plànol: un tronc amb copa i una bola verda.
- **L'escena recorda quines peces són del jardí.** Així, si tornes a passar les fotos, la piscina o l'arbre que ja hi són s'actualitzen en lloc de duplicar-se.

## v158
- **Les peces noves no van a la piscina.** Quan s'afegeix una peça que falta a partir de les fotos, el lloc lliure ara evita també els altres espais de la mateixa planta que queden a dins de l'habitació: la piscina dins la terrassa, una jardinera, etc. També evita les peces de qualsevol habitació, no només les de la seva.

## v157
- **Fotos d'una habitació: ja no es dupliquen ni es posen en fila.** Abans, una cosa de la foto només s'aparellava amb una peça de l'habitació si eren exactament del mateix tipus. Les peces d'un escaneig tenen el tipus endevinat per la mida (un sofà pot sortir com a «cadira»), i per això tot el que es veia a la foto semblava nou i s'afegia en fila al mig. Ara cada cosa de la foto s'aparella amb la peça més semblant que ja hi ha, per aquest ordre: el mateix tipus, la mateixa família (armari o moble) i, si no n'hi ha, la mida. La peça no es mou: agafa l'aspecte i, si cal, el tipus correcte. Només s'afegeix el que hi falta, i va a un lloc lliure arran de paret. Si l'habitació té peces que les fotos no han aparellat, les peces noves surten desmarcades, perquè potser són alguna d'aquelles.
- **Revisió més gran.** Cada objecte surt retallat i ampliat al costat de la foto sencera. Si cliques qualsevol de les dues imatges, la foto s'obre a mida gran amb el requadre (Esc o un clic per tancar).

## v156
- **Les plantes s'apilen sobre la casa, no sobre la parcel·la.** Abans, cada planta es centrava a partir de tot el que hi havia dibuixat. Així, si la planta baixa inclou la terrassa i la piscina, la primera planta quedava desplaçada cap a la piscina. Ara cada planta es centra només amb les habitacions de dins de casa. Queden fora els espais marcats com a exteriors i els que es diuen piscina, terrassa, pati, jardí, porxo, balcó, deck, etc. La primera planta queda just sobre la casa, i la terrassa i la piscina, a fora.

## v155
- **Plànols il·lustrats en color**, com els fets amb IA, amb terra de fusta i parets en gris. Les parets no es trobaven: com que el fons no és blanc, el plugin només comptava les línies molt fosques, i aquestes parets són franges d'un gris neutre (entre 180 i 205 sobre 255). Ara, en un plànol amb color, el gris sense color, més fosc que els terres clars i amb gruix de paret, també compta com a paret. Els plànols en blanc i negre no canvien.
- **Plànols sense cap mida escrita.** Abans fallava amb «Deepy found no size on the plan». Ara, si no hi ha cap mida, àrea, cota ni escala, la mida es calcula a partir dels mobles de mida coneguda que Deepy hi veu: un llit fa 2 m de llarg, una banyera 1,7 m per 0,75 m, un vàter 0,7 m, un sofà 0,9 m de fons. És una aproximació, i la consola ho avisa. Si saps una mida real, posa-la a les notes i manarà aquella.

## v154
- **Plànols exportats del Photoshop.** Amb el plànol retocat, cada lectura petava amb «too many values to unpack»: el WanGP donava la imatge amb tres canals quan el plugin la demanava en gris, i fallaven les parets, la còpia per a Deepy i la segona passada dels mobles. Ara el plugin llegeix els plànols i les fotos amb Pillow, que ho passa tot a gris o a color: CMYK, 16 bits, paletes i qualsevol lletra a la ruta. Les zones transparents queden blanques i no negres, perquè no semblin parets. Els dos detectors (estructura i mobles) també reben la imatge ja llegida.

## v153
- **Els models dels plànols ja no es perden en actualitzar el plugin.** CubiCasa, el RT-DETR i el detector de mobles es baixaven dins de la carpeta del plugin. En copiar una versió nova damunt de la vella, sobretot si abans esborraves la carpeta, desapareixien i calia tornar-los a baixar. Ara es desen fora, a `settings\previs3d\models\plans\`, al costat del Difix.
- Si encara en tens algun a la carpeta del plugin, en engegar el WanGP es mou sol al lloc nou. A la consola surt «moved out of the plugin's folder».

## v152
- **El plànol a partir d'escanejos de Grog3D** (idea teva). Cada habitació s'escaneja per separat amb Grog3D, que encaixa les fotos en 3D. Les fotos que no es veuen entre elles no fan falta.
  1. **Posa'l a escala real i recte** (inspector de l'escaneig, apartat «Escaneig d'una habitació»). Grog3D no dona metres. El plugin troba el terra i el sostre de l'escaneig, l'escala perquè hi hagi l'alçada que posis (2,6 m per defecte), el gira perquè les parets quedin rectes i el posa a terra de la planta.
  2. Mou i gira els escanejos al plató fins que les habitacions es toquin. Posa'ls nom («Cuina i sala», «Dormitori»…): les habitacions del plànol el faran servir.
  3. **Plànol dels escanejos** (botó de l'inspector o a la llista d'eines). Els escanejos de la planta, vistos des de dalt, donen:
     - els espais (en rectangles units i oberts entre ells si són un mateix espai);
     - les parets, que són les superfícies que arriben fins a dalt;
     - les portes, que són els forats a la paret fins a terra;
     - les finestres, que són els forats amb paret a sota;
     - els mobles, que són el que s'aixeca de terra lluny de les parets, amb un primer nom segons la mida i l'alçada.
  4. S'obre la revisió de la casa, amb la vista des de dalt com a plànol, en metres reals. Corregeixes els noms i el que calgui, i muntes la casa.
- Els llums penjats i els armaris alts de la cuina no compten com a mobles de terra (no toquen a terra). Un taulell en L o en U surt en trams rectes.

## v151
- **El plànol a partir de fotos fallava al final**, amb el missatge «Deepy did not write the design». Les 21 mirades havien anat bé, però Deepy no pot escriure més de 8.192 tokens en una resposta, i la casa sencera amb tots els mobles no hi cabia: la resposta quedava tallada. Ara l'últim pas es fa en dues parts:
  1. **La distribució sola**: les habitacions, les portes, les finestres, les escales i quines fotos són de cada habitació. És una resposta curta.
  2. **Els mobles, habitació per habitació**: una crida curta per a cada habitació, amb només les fotos d'aquella habitació. Una habitació sense fotos queda buida (a la revisió hi pots afegir peces).
- Si una resposta de Deepy surt tallada igualment, el plugin aprofita la part que ha arribat sencera en lloc de fallar. Això també val per a «Una casa a partir d'una descripció».
- A `deepy/` queden també `house_layout.txt` (la distribució) i `house_room_N.txt` (els mobles de cada habitació).

## v150
- **El plànol d'una casa a partir de fotos** (botó nou, sota «Una casa a partir d'una descripció»). Puja-hi les fotos d'una casa real, de dins i de fora; 20 o més no són cap problema. A sota de cada foto pots dir quina habitació és, o deixar-ho a Deepy, i a les notes, el que sàpigues (plantes, superfície, mides reals).
  1. Deepy mira cada foto per separat i escriu què hi veu: quina habitació és, quina mida té més o menys (a partir de portes, llits, taulells o rajoles), què hi ha a cada paret, les portes i finestres i on porten, els mobles i els detalls que la distingeixen d'altres de semblants.
  2. Amb totes aquestes descripcions, Deepy dibuixa un sol plànol que encaixi amb totes les fotos: una habitació per a cada habitació diferent (si n'hi ha diverses fotos, les ajunta), les habitacions que es veuen entre elles una al costat de l'altra, els espais oberts com a oberts, les portes i finestres a la paret on surten, i els mobles que s'hi veuen.
  3. S'obre la revisió de la casa amb el plànol dibuixat al costat, per corregir-lo i muntar-lo.
- Les respostes queden a `deepy/`: `house_photo_N.txt` (una per foto), `house_from_photos_request.txt` (tot el que ha rebut per fer el plànol) i `house_design.txt` (el plànol).

## v149
- **La revisió de la casa, amb el plànol al costat** (idea teva). El plànol queda a l'esquerra i no es mou; el dibuix, les taules d'habitacions, portes, finestres i mobles, i les notes van a la dreta i es desplacen soles. El plànol es fa tan gran com hi càpiga sencer a la pantalla.
- Plànol i taules enllaçats: la fila de la cosa seleccionada s'il·lumina. Si la tries al plànol, la seva fila es desplaça fins que es veu; si fas clic a una fila, la tens ressaltada al plànol del costat.
- En una finestra estreta (menys de 900 px), tot torna a anar un sota l'altre.

## v148
- **Vareta per corregir la mida d'un moble.** Selecciona el moble (a la llista o al plànol), tria **Vareta** i fes clic dins del seu dibuix: agafa la mida exacta del contorn dibuixat i conserva el nom, la forma i cap on mira. Abans, cada clic de Vareta en feia una peça nova. Sense cap moble seleccionat, o si el clic cau lluny del moble seleccionat, se'n fa una de nova, com abans. Amb Maj+clic s'hi afegeix la part del costat (els coixins d'un sofà, el respatller).
- Per què falla la mida: Deepy dona una caixa aproximada de cada moble, sovint amb un error de 30 a 50 cm. S'ha provat d'ajustar sola cada caixa a les línies del plànol, però als teus mobles hi ha línies a dins (coixins, la tassa del vàter, rètols), i n'espatllava tants com n'arreglava. No s'ha inclòs.
- Al menjador, la Vareta no tanca la taula perquè el rètol «10'-0" x 15'-0"» té el fons blanc i en talla el contorn. Fes-la amb **Requadre**.

## v147
- **Parets inventades pels models.** Amb CubiCasa o el RT-DETR, el plugin substituïa les parets del dibuix per les dels models, i els models en posen on no n'hi ha. Ho vas veure a la cuina: una paret de banda a banda per sota de la cuina, i la franja d'1 m entre la cuina i la sala familiar, que no era de cap habitació, perquè la cuina no podia créixer més enllà d'aquella paret. El RT-DETR marca cada paret amb un rectangle, i amb dos trossets de paret alineats (el racó del porxo i el del congelador) en fa una de sola que travessa la cuina. CubiCasa està entrenat amb pisos on la cuina i la sala estan separades. Ara una paret dels models només compta si el plànol també en té una de dibuixada allà mateix.
- A cada lectura es desa `deepy/house_plan_N_walls.png`: en negre, les parets que es fan servir; en vermell, les que només veien els models i s'han descartat; en gris, les que només veu el dibuix. A la consola, `[Previs 3D] Plan walls: …` diu quantes se'n descarten.

## v146
- **Plànols en dues passades** (idea teva). Al diàleg «Una casa a partir dels plànols», a **Com**: «En dues passades: primer parets i habitacions, després els mobles (recomanat)» o «Tot alhora» (com abans). Es recorda.
  1. Primera passada: Deepy llegeix i revisa només les parets, les habitacions, les portes, les finestres, les escales i els pilars. No es miren els trossos ampliats ni el detector de mobles, i per tant va més de pressa. A la revisió, corregeixes l'edifici.
  2. Amb **Les habitacions estan bé: llegeix els mobles**, Deepy llegeix els mobles tros a tros sobre el plànol ampliat (i el detector, si el tens), i els posa dins les habitacions tal com les has deixat. Les parets, les portes, les finestres i els trams oberts no es toquen. Després s'obre la mateixa revisió, amb els mobles, per muntar la casa.
  - També hi ha **Munta-la sense mobles**, si només vols l'edifici.

## v145
- **Parets on el plànol no en té.** El plugin muntava cada habitació com un rectangle amb quatre parets, i només deixava obert el costat entre dues habitacions que detectava com un sol espai. Ara segueix cada costat de cada habitació al llarg de les parets del plànol (les de CubiCasa i el RT-DETR, o les del dibuix). On no hi ha paret en un tram d'almenys 0,6 m, i no hi ha cap porta ni finestra, ho deixa obert de terra a sostre. A la teva planta baixa: la cuina, el menjador, la sala familiar i el passadís dels armariets ja són un sol espai, i el vestíbul s'obre a la sala.
- Les façanes no s'obren mai per això: un forat a la paret exterior d'una habitació interior és una finestra o una porta que no s'ha vist, no un espai obert.
- Una «habitació» que és gairebé tota fora de l'edifici (la franja de fora de l'esquerra, el porxo) passa a ser exterior: parets baixes i paviment.
- **Una obertura sobre una altra.** Quan una paret tenia dos forats que se solapaven (el pas de 2,7 m de Deepy i l'obertura de tota la unió), es quedava el primer i hi quedava paret al costat. Ara s'ajunten en un de sol. Era la paret que tallava la cuina i la sala familiar.
- **L'escala tornava a faltar.** Una escala anomenada «staircase (UP/DN run)» es prenia per una que baixa (i no es construeix) perquè el nom porta DN. Ara, si el nom diu UP, puja i es construeix, encara que Deepy l'hagi marcat com a escala que baixa.
- A la revisió, els trams oberts es veuen ratllats en blau verd, i a la taula d'habitacions la columna **Sense paret** permet desmarcar-ho en una habitació perquè hi tingui totes les parets. «Ajusta a les parets del plànol» també els torna a calcular.

## v144
- Lectura dels plànols: els mobles ja no surten duplicats ni en fila fora de la casa. A la teva planta baixa, de 72 peces es passa a 48: fora la columna de frigorífic, congelador, banc i armaris encastats repetits que quedava a la dreta de la casa.
- Per què passava: al plànol sencer, Deepy llegeix la casa més ampla del que és (a la teva, un 17 %). Les habitacions es corregien soles perquè s'ajusten a les parets, però els mobles i les portes que Deepy hi havia llegit no. Ara, a partir de com s'han mogut les habitacions, el plugin calcula quant s'ha estirat i hi porta també els mobles i les portes.
- En ajuntar el que Deepy veu als trossos ampliats amb el que veu al plànol sencer, una peça ja vista en un tros no es torna a afegir encara que no se solapi: n'hi ha prou que n'hi hagi una de la mateixa mena a prop. El mateix passa després de la revisió.
- Fora de la casa es mantenen les peces que poden ser d'exterior (cadires, taules, gandules, escales, pilars...). En canvi, ja no s'hi deixa res que sempre va a dins (armaris, frigorífics, piques, vàters, banyeres, teles, llits...), ni una còpia d'una peça de la mateixa mena que ja és dins, a menys de 2 m.

## v143
- Nou: botó **Baixa** per als models de lectura de plànols. Al diàleg «Una casa a partir dels plànols», al costat de CubiCasa, RT-DETR i el detector de mobles, si el fitxer no hi és surt «Baixa (208 MB)», «Baixa (66 MB)» o «Baixa (6 MB)». El plugin el baixa d'on el publiquen els autors (Google Drive o GitHub) i el deixa a la seva carpeta amb el nom que toca. El progrés surt a la llista de feines i al mateix diàleg; quan acaba, la casella s'activa i diu «✓ baixat».
- Es baixa com a `.part` i només es reanomena si ha arribat sencer i és un model de debò: una pàgina web, un punter de GitHub LFS o una baixada tallada no ocupen mai el lloc del model. Si una font falla, prova la següent; si no en surt cap, diu per què i d'on el pots baixar a mà.
- Sense el model, la casella queda desactivada (abans es podia marcar i no feia res). Si el detector necessita Ultralytics i aquest WanGP no el té, ho diu.

## v142
- Nou: detector d'estructura RT-DETR-L (article Architect-Ant, uns 66 MB). Si és a la carpeta `structure/` del plugin amb el nom `rtdetr_l_autoresearch_60ep.pt`, "Una casa dels plànols" en fa servir les parets i les finestres perquè les habitacions creixin fins a elles, i en pren les portes i les finestres. Si també hi ha CubiCasa, CubiCasa hi afegeix les parets, portes i finestres que l'altre no ha vist, i els aparells (wàter, pica, armaris...).
- Les finestres que el detector talla a trossos al llarg d'una paret s'ajunten en una de sola.
- Nova casella al diàleg per activar-lo o no. Sense el model, tot funciona com abans.

## v141
- Nou: detector de mobles (YOLOv8 del projecte FYP-Floorplan, uns 6 MB). Si és a la carpeta `furniture/` del plugin amb el nom `yolov8_best.pt`, "Una casa dels plànols" el fa servir després de Deepy: els mobles de Deepy que el detector també veu (sofàs, butaques, taules, cadires, llits, wàters, piques, banyeres, neveres, armaris, tele...) es col·loquen on són dibuixats, i hi afegeix els que Deepy no havia vist. Les "taules" que cauen sobre un altre moble o un rètol no s'afegeixen (el detector en confon moltes).
- Nova casella al diàleg per activar-lo o no. Sense el model, tot funciona com abans. Fa servir Ultralytics, que WanGP ja instal·la.

## v140

- **CubiCasa5K per llegir els plànols.** És un model entrenat expressament amb 5.000 plànols. Ara troba les parets, les portes i les finestres, i Deepy hi posa els noms de les habitacions, les mides escrites i els mobles.
  - **Parets:** les de CubiCasa (amb les finestres i les baranes) substitueixen el detector propi, i les habitacions hi creixen a sobre.
  - **Portes i finestres:** les de CubiCasa, on són dibuixades i amb la seva amplada, en lloc de les de Deepy, que eren a ull. Les obertures sense porta de Deepy es mantenen.
  - **Aparells:** els armaris, els electrodomèstics, els vàters, les piques, les banyeres i les xemeneies que Deepy no ha apuntat s'hi afegeixen.
  - Fa servir la gràfica si n'hi ha, i triga uns segons.
- **Cal el seu model:** s'ha de posar `model_best_val_loss_var.pkl` (uns 200 MB) a la carpeta `cubicasa` del plugin. Ho explica `cubicasa/README.txt`. Si no hi és, el plugin llegeix com abans. Al diàleg hi ha una casella per no fer-lo servir. La llicència és CC BY-NC 4.0, només per a ús no comercial.
- **Habitacions solapades:** quan dues habitacions se solapen (el requadre del rebedor ficat dins la sala), la gran es queda igual i la petita es retalla pel costat que li deixa més espai.
- **Resultat amb la lectura real de l'usuari:** 19 portes i finestres sobre les parets, totes les habitacions ajustades i una puntuació de 0,98 (abans, 0,83).

## v139

- **Ara es veuen tots els botons de cada habitació.** A la llista «Al plató», els botons de cada habitació (Només, Amaga, Mou, Mides, Fotos) quedaven tallats per la dreta perquè el tauler és estret, i «Mides» i «Fotos» no es veien. Ara el nom de l'habitació va en una línia i els botons a sota, i si no hi caben, passen a la línia següent.

## v138

- **Tecla Supr a la revisió.** Esborra el que tens seleccionat: una peça, una porta o una finestra, o una habitació. També funciona amb la tecla de retrocés. Mentre escrius en una casella, esborra el text, com sempre.
- **Tornem al que anava millor.** Amb 16 trossos (v137), la prova real de l'usuari no va sortir millor, i la lectura trigava el doble: tornem a parts d'uns 900 píxels, fins a 3×3. La segona mirada de Deepy torna a manar com a la v133, que l'usuari considera la millor versió. La primera lectura només es fa servir si la segona és molt pitjor (si perd més de 0,2 de puntuació, com quan l'escala queda fora de la casa).
- Sobre el límit de ~900 píxels: el posa el WanGP al Deepy (`shared/deepy/vision.py`, `VISION_MAX_VISUAL_TOKENS_PER_IMAGE = 1024`) per estalviar memòria de la gràfica i temps. El model en podria mirar més, però la prova de la v137 indica que la resolució no és el que falla.

## v137

- **Trossos més petits per als mobles** (prova que va demanar l'usuari). Els plànols grans es tallen en parts d'uns 800 píxels, fins a 4×4 = 16 (abans, de 900 i fins a 3×3 = 9). Amb el plànol de l'usuari a 3000×4194, cada part fa 840×1174 en lloc de 1120×1565, i Deepy la redueix molt menys (Deepy no mira més d'uns 900×900 píxels per imatge). Un plànol de 1843×2576 continua sortint en 6 parts. La lectura dels mobles d'un plànol gran triga gairebé el doble.

## v136

- **Ens quedem amb la millor lectura.** A les tres lectures reals de l'usuari, la segona mirada de Deepy havia desplaçat les habitacions més que no les havia corregides, i a la tercera, que va sortir dolenta, tant la primera com la segona eren dolentes. Ara el plugin puntua totes dues lectures (quanta superfície de les habitacions cau dins la casa, menys el que se solapen) i, si la segona és pitjor, es queda amb la primera i només n'aprofita els mobles nous.
- **Eina «Habitació» a la revisió.** Quan Deepy situa malament les habitacions, ara es poden posar bé amb un clic cadascuna. La revisió diu quina toca («Ara fes clic al plànol on és aquesta habitació: Menjador»); fas clic dins seu al plànol, el plugin la fa créixer fins a les parets i passa a la següent de la llista. Les que ja has col·locat aturen les següents. En un espai obert, la mida escrita al plànol (10'×15') marca on s'acaba cada zona. Per corregir-ne una altra, la tries a la llista; sense cap de triada, el clic en fa una de nova.
- Comprovat amb la lectura real: menjador 3,03×4,57 m, cuina 5,20×5,18, sala 5,73×4,69 i bany 1,63×2,15 (al plànol, 3,05×4,57, 5,18×5,18, 5,79×4,57 i 1,68×2,21).

## v135

- **El que és a fora es queda a fora.** L'usuari va veure que, a la v134, també es perdrien les gandules, les taules o els testos d'una terrassa que no és dibuixada com a habitació. Ara les peces que queden fora de la casa no es descarten, sinó que es munten allà on són al plànol, a fora. Abans s'arrossegaven dins de l'habitació més propera, i d'aquí sortien els armaris fantasma arrambats a la paret. Si alguna peça de fora és un error de lectura, l'esborres a la revisió.
- Les peces d'un passadís que no és cap habitació (les taquilles, per exemple) continuen anant a l'habitació més propera.

## v134

- **Peces fora de la casa.** A la revisió, l'usuari va veure peces lila a fora, a la dreta de la paret exterior. Eren els finestrals que s'obren cap enfora i el rètol «EMERGENCY» del plànol, que Deepy havia llegit com a armaris en mirar les parts ampliades. També hi havia un tram d'escala que havia situat fora de la casa. En muntar la casa, el plugin les entrava a l'habitació més propera. Ara, una peça que no és dins de cap habitació ni dins de l'edifici es descarta. Les peces d'un passadís que ningú no ha marcat com a habitació (les taquilles, per exemple) es mantenen, i les de jardí (arbres, piscina, tanca, cotxe, plantes) també.
- Els punts blaus de fora (finestres que no s'han pogut situar sobre cap paret) no es munten.

## v133

- **Una casa a partir d'una descripció.** Botó nou al tauler de l'esquerra: escrius com vols la casa («una casa moderna amb 3 habitacions, dos banys, terrassa, el menjador amb la cuina i garatge») i Deepy la dissenya com un arquitecte: habitacions en metres, portes i finestres, quines zones són un sol espai obert, i tots els mobles amb mides reals i ben col·locats (llits amb el capçal a la paret, tauletes als costats, el sofà mirant la tele, la taula amb les cadires, el taulell amb la pica i els fogons, el cotxe al garatge). També pot fer diverses plantes amb l'escala.
- El plugin **en dibuixa el plànol**: parets, portes amb l'arc d'obertura, finestres, el terra de la terrassa, els mobles amb les seves marques i el nom i les mides de cada habitació. La casa s'obre a la mateixa revisió que un plànol llegit, i hi pots moure, afegir o treure el que vulguis abans de muntar-la. El plànol també es pot posar a terra sota la casa en 3D.
- Les parets que Deepy volia que es toquessin i que ha deixat una mica separades s'ajunten soles, i els seients es giren cap a la seva taula o cap a la tele.

## v132

- **Corregit: els mobles encastats sortien per l'altra banda de la paret.** Ho va veure l'usuari a la sala de família: els armaris «BUILT-IN» i el moble de la tele i la xemeneia quedaven a fora de la casa. Un armari encastat d'una habitació feta amb fotos es fica en un forat de la paret (perquè les portes quedin a ras), però en un plànol l'armari encastat ja és dibuixat dins l'habitació, davant de la paret. El plugin hi feia el forat igualment i l'empenyia cap a fora. Ara, els mobles que surten d'un plànol es queden arrambats a la paret per dins.
- Una peça llegida una mica massa gran (una catifa, per exemple) no passa mai de la mida de la seva habitació.
- Comprovat amb la lectura real de l'usuari: no queda cap moble fora de la seva habitació (abans, els tres de la paret de la tele).

## v131

- **Les línies grises, en negre per a Deepy.** La idea és de l'usuari. Molts plànols dibuixen els mobles i els aparells en gris molt clar, i quan Deepy redueix la imatge a uns 900 píxels gairebé desapareixen. Ara Deepy rep una còpia del plànol amb aquestes línies en negre i una mica més gruixudes (més com més gran és el plànol). Les parets, els textos i les cotes no canvien. La còpia es fa amb un ajust de nivells, com les «Corbes» del Photoshop, i no amb un model d'imatge, de manera que no es mou ni s'inventa cap línia.
- La fan servir la primera lectura, les parts ampliades i la segona mirada. Es guarda a `deepy/house_plan_N_lines.png`. Al diàleg hi ha una casella per desactivar-la. Les parets es continuen detectant sobre el plànol original, i la revisió continua mostrant l'original.

## v130

- **Eines sobre el plànol de la revisió**, com en un programa de dibuix:
  - **Mou**: com fins ara.
  - **Vareta**: fas clic dins el dibuix d'un moble i el seu contorn es converteix en la peça, amb la mida exacta del plànol. Maj+clic hi afegeix la part del costat (els coixins d'un sofà, el capçal d'un llit). Els mobles es dibuixen en gris clar, i per això la vareta separa el gris del blanc. Si una línia té un petit tall, el tanca. Si el dibuix no és tancat (un rètol que talla la taula) o el clic cau al terra de l'habitació, t'avisa.
  - **Requadre**: arrossegues sobre el plànol per dibuixar una peça.
  - **Davant**: fas clic a la vora de la peça que n'és la part de davant.
- Les peces noves surten com a «Peça» sense forma: tria-la a la taula. Un seient nou al costat d'una taula es gira sol cap a ella en muntar la casa. Si la part de davant l'has triat tu (amb Davant, a la taula, amb la nansa o amb la R), el plugin no la toca.

## v129

- **Segona prova real** (plànol a més resolució, 9 parts). Les habitacions segueixen les parets i el menjador, la cuina i la sala de família són un sol espai. Amb les parts, Deepy ha trobat de 44 a 64 peces: tamborets, cadires, aparells, butaques.
- **Orientació dels seients.** Deepy encerta poc cap on miren. Ara el plugin les gira segons per a què serveixen:
  - una cadira o un tamboret mira la taula, l'escriptori o el taulell que té a menys de 0,8 m (els tamborets, cap a l'illa);
  - un sofà, una butaca o un puf miren la tauleta de centre que tenen a menys d'1,8 m o, si no n'hi ha, la tele que tenen a menys de 5 m.
- Un tram que Deepy anomena «going down», «DN» o «baixa» és l'escala que baixa (no es munta), i els rètols «UP» i «DN» que llegeix com a trams es descarten.
- Tot el que va per sobre del cap (armaris alts, «cabinets above», campanes, bigues) no es munta a terra.

## v128

- **Les habitacions creixen fins a les parets.** Amb la primera lectura real del Deepy de l'usuari (Qwen4 35B-A3B) es va veure el problema de fons: Deepy dibuixa el requadre d'una habitació al voltant del rètol i dels mobles, sovint molt més petit que l'habitació. El menjador va quedar a 3 m de la cuina i, en un espai obert, no hi ha cap paret a prop per enganxar-hi el requadre. Ara el plugin calcula on és l'interior de l'edifici (el que no queda a l'exterior un cop tancades les portes i els forats) i fa créixer alhora el requadre de cada habitació fins que toca una paret o una altra habitació. Un requadre que sobresurt de l'edifici es retalla primer. Els espais petits (menys de 2,5 m², com un rebost o un armari) no creixen. Els que són fora de l'edifici (un porxo obert) es queden com els va llegir Deepy.
- Quan una habitació toca una altra zona en lloc d'una paret, la mida escrita al plànol (10'×15') decideix on acaba. La forma real de l'habitació també decideix cap a on va cada mida (Deepy havia girat el menjador).
- Amb la lectura real: menjador 3,02×4,62 m (al plànol, 3,05×4,57), cuina 5,21×5,28 (5,18×5,18) i família 5,56×4,65 (5,79×4,57). Menjador–cuina i cuina–família són oberts, i el bany queda tancat.
- Una paret entre dues habitacions es considera de veritat si cobreix com a mínim el 45 % del costat que comparteixen (abans, el 30 %). Al plànol de l'usuari, les parets reals (fins i tot amb una porta) cobreixen el 55 % o més, i els espais oberts, el 31 % o menys.

## v127

- **Els mobles, mirats de prop i per parts.** El codi del WanGP limita cada imatge que veu Deepy a uns 1.024 trossets visuals, l'equivalent a uns 900×900 píxels. Un plànol de 1.843×2.576 es veu reduït a menys de la meitat, i cadires, tamborets i aparells hi queden en pocs píxels. Ara, després de la primera lectura, el plànol es talla en parts que se solapen (de 2 a 9, d'uns 900 píxels cadascuna), i Deepy apunta tots els mobles i aparells de cada part vista a la seva mida real.
- Els mobles que surten en dues parts, o al plànol sencer i en una part, es compten una sola vegada. Es conserva el de la part on queda més lluny de la vora: un moble que la vora talla es veu sencer a la part del costat. Dels mobles que només ha trobat la lectura del plànol sencer, no se'n perd cap.
- La segona mirada (la revisió) ja no pot esborrar els mobles trobats de prop: com que mira el plànol sencer reduït, no els veu.
- Al diàleg hi ha una casella per desactivar-ho. Les parts i les respostes es guarden a `deepy/house_plan_N_part_M.png` i `.txt`.

## v126

- **Espais oberts amb rectangles mal encaixats.** Va passar amb el Deepy real: a la planta baixa de l'usuari, el menjador va quedar separat de la cuina uns 35 cm, i la cuina se solapava uns 60 cm amb la sala de família. Com que no hi ha paret on enganxar-los, no es consideraven habitacions que es toquen i no es podien unir. Ara dues habitacions es toquen si els costats estan a menys de 0,9 m, tant si queden separades com si se solapen (menys del 40 % de la més petita). Per decidir si hi ha paret, es mira tota la franja entre els dos costats.
- Quan una unió és oberta, totes dues habitacions **s'ajusten a la línia del mig**: ni queda un forat al terra ni se'n munten dos de sobreposats. També passa amb les unions que obres a mà a la revisió.

## v125

- **Escales en L i en U.** Els trams d'una mateixa escala s'encadenen sols: cada tram comença on acaba l'anterior, a l'altra banda del replà. L'alçada entre plantes es reparteix entre els trams segons els graons de cadascun, i cada tram comença a l'alçada on acaba l'anterior. Entre tram i tram es munta el **replà**.
- **Per saber l'ordre dels trams**, el plugin fa servir, per aquest ordre de prioritat:
  1. La numeració de Deepy: ara numera els trams des d'on comença la fletxa «UP».
  2. El tram que no té cap altre tram al darrere.
  3. Si es munten diverses plantes alhora, **el plànol de la planta de dalt**: l'últim tram és el que acaba sota el tram «DN» d'aquella planta. En una escala en U, que és simètrica, és la manera més segura de saber-ho.
- També es fa servir la diferència d'alçada real entre plantes (sostre + forjat).

## v124

- **Escala a partir de cotes i superfícies.** Molts plànols no porten la mida de cada habitació, sinó cotes («3.40», «425») o la superfície («S: 11,85 m²»). Ara Deepy apunta les cotes més llargues (`dimensions`), la superfície de cada habitació (`area`) i l'escala gràfica (`scale_bar`), i tot això serveix per calcular l'escala. Les cotes compten el doble, perquè són mesures directes. Converteix centímetres i mil·límetres a metres. Una escala escrita sola («E 1:100») no serveix, perquè no se sap a quina mida s'ha impès la imatge.
- **Nivells.** Les marques de nivell («+0.45», «-0.60», «N.P.T. +0,30») o uns graons per entrar en una habitació donen el `floor_level`: la sala enfonsada, la terrassa elevada o el jardí més baix es munten a la seva alçada. A la revisió, columna **Nivell (m)**.
- **Golfes i sostres inclinats.** Una habitació sota coberta (carener en línia de punts i ratlles, línies d'alçada lliure tipus «h = 1.50», o el títol: golfes, sotateulada, bajo cubierta, attic, loft) porta `roof`:
  - **A dues aigües:** amb el carener ↔ o ↕, parets baixes (els genolls), els dos vessants i els capçals triangulars.
  - **A una aigua:** amb el costat baix, la paret alta i els dos triangles laterals.

  El pendent per defecte és de 35°, i els genolls fan 1 m si no hi ha cap mida escrita. A la revisió, columna **Sostre**. Al plató hi ha dues formes noves: **Capçal** (`gable`) i el triangle d'una aigua (`slope`).
- **Forat de l'escala.** Quan es munta la casa, el terra de la planta de sobre es talla allà on hi ha cada tram d'escala, i l'escala arriba al pis de dalt sense travessar el terra.
- Llegenda d'exterior: una quarta fila amb nivells, cotes i superfícies, golfes i escala gràfica.

## v123

- **Segona làmina de llegenda: exteriors, jardins i pisos** (`legend/plan_legend_outside.png`). Deepy rep les dues làmines amb cada plànol. Hi ha: arbres (capçada ondulada o amb radis i una creu al tronc), arbustos i tanques vegetals, testos i jardineres, els terres d'exterior (gespa, rajola, fusta i grava), piscines, tanques, baranes i portes de jardí, buits («open to below», doble alçada, celobert) i claraboies, ascensors i patis d'instal·lacions, cotxes i entrades de vehicles, pèrgoles i porxos, rampes i escales exteriors, i la línia de parcel·la (que no és una paret).
- **El jardí en 3D.** Arbre: tronc i capçada, de l'amplada que té al plànol. També arbust, tanca vegetal, piscina (l'aigua), tanca i cotxe. Es munten amb els seus colors (verd, blau, fusta…) quan està activat «Colors de les fotos».
- **Habitacions de tres tipus.** A la revisió, la columna **Espai** té tres opcions:
  - **Interior**.
  - **Exterior**: una paret baixa d'1 m al voltant. Els mobles, els arbres i els cotxes hi conserven la seva alçada. El terra pot ser paviment, gespa, fusta, grava, sorra o aigua (columna **Terra**).
  - **Buit (doble alçada)**: un espai obert a la planta de sota, sense terra i amb una barana al voltant.
- Pisos: el replà, l'ascensor i l'escala comunitària són habitacions. Els patis d'instal·lacions i els conductes són pilars.

## v122

- **Corregit: les portes amples s'encongien.** Des de la v121, les portes es mesuren sobre el plànol, però en muntar-les tota porta de més d'1 m sense estil quedava a 1 m (unes corredisses de 4,26 m, per exemple). Ara, una porta d'1,05 a 1,9 m es munta doble i una de més d'1,9 m corredissa; les corredisses, les plegables i les de garatge conserven sempre l'amplada.
- **Garatges.** Deepy marca la porta del garatge com a `style: garage`, que conserva l'amplada i fa 2,3 m d'alt. El garatge, el traster, la sala de calderes o el cobert són habitacions normals.
- **Patis, terrasses, balcons, porxos i jardins**: habitacions **exteriors**. Les marca Deepy (`outdoor`), o el plugin les reconeix pel nom (pati, terrassa, balcó, porxo, jardí…). En lloc de parets fins al sostre, porten una paret baixa d'1 m al voltant. Una finestra que hi dona és de la paret de la casa, i una porta cap a fora té el full a la banda de dins. A la revisió hi ha la columna **Exterior** per marcar-ho o desmarcar-ho.
- Les golfes es reconeixen com una planta més («attic»), però encara es munten amb el sostre pla.

## v121

- **Detector de parets nou.** Abans només es veien les parets més fosques: es perdien les parets exteriors grises i tots els trams amb finestres. Ara compta com a paret tot el que és gruixut i més fosc que el paper, sigui quin sigui el to o la trama. Al plànol de l'usuari surt tot el perímetre de les tres plantes. Les habitacions s'ajusten millor a les parets, i les unions obertes es continuen detectant bé.
- **Portes i finestres sobre el dibuix.** Deepy en dona un punt aproximat i una amplada a ull. Ara el plugin busca la paret que passa per aquell punt i la resegueix: una porta o una obertura és el forat de la paret, i una finestra és el tram on la paret té paper entre dues línies fines (el vidre); els muntants entre vidres compten com una sola finestra. Hi posa la porta o la finestra amb la seva amplada real, i les corredisses i les vidrieres es tracten com a portes. Exemple: la finestra del menjador ha passat d'1,5 m a 2,68 m, la de la sala fa 4,57 m i les corredisses 4,26 m. Les que no troba es queden com les va llegir Deepy. **Ajusta a les parets del plànol** també ho fa.
- **Segona mirada de Deepy.** Després de la primera lectura, el plugin dibuixa sobre el plànol el que s'ha entès (habitacions numerades en taronja, portes en verd, finestres en blau, obertures en groc, mobles en lila amb un punt a la cara de davant) i ho dona a Deepy amb el plànol net i la llegenda. Deepy ho repassa punt per punt, com un arquitecte que revisa un plànol, i torna a escriure la lectura corregida. Si a la correcció hi falten habitacions, es queda la primera. Hi ha una casella al diàleg per no fer-la, perquè triga el doble. El dibuix es guarda a `deepy/house_plan_N_check.png` i la resposta a `house_plan_N_checked.txt`.

## v120

- **Electrodomèstics a la llegenda**, a partir de les làmines que va aportar l'usuari (redibuixades, no copiades). Sisena fila: **lletres dins un requadre** (W rentadora, D assecadora, C armari, DW rentaplats, CNTP taulell, REF nevera, MW microones); **cuina, fogons i campana** (els fogons són taulell, la campana discontínua no és cap peça); **forn de columna, rebost i mòduls alts** (un requadre amb una X discontínua o amb prestatges: es munten com a armari alt); **illa, mòduls en L i nevera amb un floc de neu**.
- El text per a Deepy diu el mateix: W, D, C i CNTP són peces, el microones i la campana no, i el rebost o el forn de columna són un mòdul alt (forma armari, 2,2 m) en lloc d'un moble baix.

## v119

- **Llegenda més completa**, amb la làmina de símbols d'arquitectura de Los Alamos (Appendix I) que va aportar l'usuari. S'hi afegeix una cinquena fila: **trames de paret** (metall, maó, fusta, aïllant… qualsevol trama entre dues línies continua sent una paret); **etiquetes**, que no són objectes (número de porta en un cercle, tipus de finestra en un hexàgon, número d'habitació en un requadre, tipus de paret en un triangle); **marques de vista i de secció**, que tampoc són objectes; i **pilars**.
- **Pilars.** Un quadrat o un cercle petit i ple és un pilar (`column`). Es munta de terra a sostre on el dibuixa el plànol. A la revisió hi ha l'opció «Columna».
- El text per a Deepy també explica les etiquetes, les marques i les trames, perquè no les apunti com a mobles.

## v118

- **Llegenda de símbols per a Deepy.** Amb cada plànol, Deepy rep també una làmina amb els símbols habituals dels plànols d'arquitectura (`legend/plan_legend.png`): parets mestres i envans, porta (amb el full i l'arc d'obertura), porta doble, corredissa, encastada, plegable, obertura sense porta, finestra (línies fines a la paret, sense forat), porta vidriera a la terrassa, escala que puja (UP) i que baixa (DN), línies discontínues (coses per sobre del cap, no parets), bany, cuina, llit, sofà, armari, fletxa del nord i cotes. Al diàleg hi ha una casella per no enviar-la.
- **Els símbols dels teus plànols**: a `legend/plan_legend.txt`, a la carpeta del plugin, hi pots escriure una línia per símbol (en català o anglès). Deepy les rep i tenen prioritat sobre la làmina. Si el plànol porta la seva pròpia llegenda, mana aquesta.
- **Escales.** Cada tram recte és una peça de tipus «Escala que puja», orientada cap on apunta la fletxa i amb els graons comptats. Es munta en 3D, des del terra fins al pis de dalt, o fins a l'alçada dels graons comptats si és un tram parcial. «Escala que baixa» és l'escala de la planta de sota vista des de dalt: es marca, però no es munta. A la revisió els trams es dibuixen amb els graons i una fletxa.
- **Portes**: Deepy indica si la porta és doble, corredissa, plegable o de garatge (`style`). Les dobles es munten amb dos fulls.
- Comprovat amb la planta baixa de l'usuari: tram de 9 graons que puja cap al fons (1,56 m), tram DN que no es munta, porta doble i la làmina enviada com a segona imatge.

## v117

- **Espais oberts.** Una cuina, un menjador i una sala que són un sol espai ja no queden separats per parets. Deepy continua llegint un rectangle per zona, però el plugin mira al plànol si hi ha paret dibuixada on dues habitacions es toquen. Si no n'hi ha, aquell costat queda obert, sense paret, de terra a sostre a totes dues bandes. Les habitacions en forma de L o irregulars es fan igual: diversos rectangles units sense paret.
- A la revisió de la casa, l'apartat **Habitacions que es toquen** llista cada parell, amb una casella per fer-ne un sol espai obert o separar-lo amb paret. Les unions obertes es dibuixen en verd discontinu sobre el plànol i al dibuix a mida. **Ajusta a les parets del plànol** també torna a mirar quines unions són obertes.
- Es demana a Deepy que, en un espai obert, posi un rectangle per zona, que es toquin just on s'acaba cada zona i que segueixin les parets dibuixades.
- Comprovat amb la planta baixa de l'usuari: cuina-menjador i cuina-família obertes, i el bany separat de la família per la paret.

## v116

- **Completar cada habitació amb les seves fotos reals** (idea de l'usuari). A la llista **Al plató**, cada habitació té el botó **Fotos**. Hi poses fins a 8 fotos reals d'aquella habitació, i Deepy fa la llista del que surt a cada foto, mirant-les una a una i sense saber què hi ha a l'habitació, perquè no hi encaixi el que espera.
  - El plugin aparella el que ha vist amb els mobles de l'habitació del mateix tipus. Cada moble n'agafa la descripció i queda **marcat a la foto**, de manera que ja serveix per al retall, per a **Dibuixa'l sol** i per a Colors de les fotos.
  - Els mobles que hi falten es proposen com a **nous**.
  - Abans de canviar res, una revisió mostra cada proposta amb la foto i el requadre, i pots desmarcar les que no són bones. Els mobles nous es posen al mig de l'habitació, l'un al costat de l'altre, per moure'ls al seu lloc. També es diu quins mobles no surten a les fotos.
- **Mobles del plànol que es perdien:** un moble amb el centre una mica fora de totes les habitacions (per una caixa llegida desplaçada) ja no es descarta: va a l'habitació més propera (fins a 1 m) i s'hi fica a dins. Al registre surten els que encara queden fora.
- **Error corregit:** el botó **Ajusta a les parets del plànol** (v113) no funcionava al WanGP. Les classes de les peticions creades dins de `create_app` no les veia FastAPI, perquè les anotacions es resolen tard. Ara són al nivell del mòdul.

## v115

- **Grog3D a «Escaneja un lloc»** (WanGP v21.21, del 12/12/2026). Fa una malla tancada i texturitzada de tota l'habitació a partir d'1 a 16 fotos o d'un vídeo, i s'inventa les parts que no es veuen. El plugin la tracta com un escaneig: busca el terra, l'endreça (anivella la inclinació de la càmera) i li dona la mida real a partir de l'alçada dels ulls de qui va fer les fotos (1,55 m). Després la posa al plató com un model que s'aguanta a terra, i la càmera del plató es mou on es va fer la primera foto.
- Fa servir la textura PBR (2048), 12 passos, «indoor» i l'anivellament activat. Agafa 8, 12 o 16 fotogrames del vídeo segons la **Mida del lloc**.
- Si el WanGP encara no té el Grog3D, avisa que cal actualitzar-lo.
- Comprovat amb una habitació de prova inclinada 10° i a una altra escala: torna a sortir recta, amb el terra a 0 i a la mida bona (4 x 2,6 x 5 m).
- Llicència no comercial (ús personal, com la resta del plugin).

## v114

- **Mobles més grans o més petits i girats, directament sobre el plànol.** A la revisió de la casa, si arrossegues una vora d'un moble, el fas més gran o més petit (la vora del davant es queda on és). Amb la **nansa blanca** que apareix davant del moble seleccionat, el gires cap al punter, de 15 en 15 graus (amb Maj, lliure). La tecla **R** el gira un quart (Maj+R, cap a l'altre costat).
- Els mobles es poden posar en angle, com les butaques en diagonal del plànol: la columna **Gir (°)** de la taula guarda el gir que hi ha a més de la direcció principal (de -45 a 45). Un moble girat es munta lliure, amb aquell angle, i l'orientació automàtica segons les parets no el toca.

## v113

- **Ajustar les línies al plànol amb el ratolí.** A la revisió de la casa, sobre el plànol: si arrossegues el costat d'una habitació, mous aquella paret; si l'arrossegues pel mig, mous l'habitació sencera; també pots moure portes, finestres i mobles. El cursor indica què agafaràs, i les taules s'actualitzen en deixar anar el botó.
- **Les habitacions s'enganxen soles a les parets dibuixades.** Quan es llegeix el plànol, cada costat de cada habitació es mou fins a la cara de la paret més propera, detectada a la imatge (els traços gruixuts i foscos). En cada direcció, si els dos costats han trobat paret, mana el dibuix; si només n'ha trobat un, la mida escrita es compta des d'aquest costat. El botó **Ajusta a les parets del plànol** ho torna a fer després de moure coses a mà (fins a 40 cm).
- **Fer cas de les paraules del plànol:** es demana a Deepy que cada etiqueta (TV, FIREPLACE, REF, FRZ, DW, PANTRY, LOCKERS, BANQUETTE, SHELVES, LINEN, BUILT-IN…) sigui un moble amb aquell nom i la seva forma (REF i FRZ nevera, DW armari baix, TV tele…), i que també ho siguin els aparells dibuixats amb símbol (vàter, lavabo, banyera, dutxa, pica de cuina), amb el contorn dibuixat.
- **Orientació dels mobles segons les parets:** un moble a menys de 30 cm d'una paret queda d'esquena a la paret, mirant cap a l'habitació (el llit i el vàter, pel costat curt; la resta, pel llarg). Si Deepy ja l'havia orientat així, es manté.
- Es va provar una alineació global de totes les caixes de Deepy amb les parets, però amb la planta baixa de l'usuari estirava les habitacions en el sentit equivocat. Queda al codi, desactivada.

## v112

- **El plànol a terra, com un full de paper.** Una casa feta a partir dels plànols guarda el plànol de cada planta a la seva escala i al seu lloc. El botó **Plànol** de la barra del visor el mostra o l'amaga a terra de cada planta, i les parets queden just damunt de les del dibuix. Quan es treballa en una sola planta, només es veu el plànol d'aquella planta. No surt mai als fotogrames, i el navegador recorda si el tenies activat.
- A la revisió de la casa, cada habitació mostra també la mida en peus i polzades (12'-0" x 10'-0"), com als plànols americans, al costat dels metres.

## v111

- **Els mobles del plànol.** Deepy llegeix també els mobles i elements dibuixats al plànol (llits, sofàs, butaques, taules, cadires, armaris, taulells i illes de cuina, nevera, vàter, pica, banyera, dutxa…), amb el seu contorn i cap a on mira cada un. El plugin els posa al plató a l'escala del plànol, cadascun a l'habitació que el conté, com a mobles de fang de la seva forma. Si l'esquena és a menys de 35 cm d'una paret, el moble va arran de paret; si no, es queda on és al plànol.
- Com que el plànol no dona les alçades, se'n fan servir les habituals de cada tipus (llit 0,55 m, sofà 0,85 m, armari 2,2 m, taulell 0,9 m…). La tele es penja a 1 m.
- A la revisió, una taula **Mobles** per planta (què és, forma, cap a on mira, posició i mida), amb **+ Moble** i botó per esborrar. Els mobles es dibuixen en lila sobre el plànol, amb un punt al costat del davant.
- Comprovat amb el WanGP de proves i el pis de l'usuari (simulant Deepy): tres llits, sofà, dues banyeres, vàter i tauleta, a les habitacions i parets correctes.

## v110

- **Tota la casa de cop: «Una casa a partir dels plànols».** Es poden triar tots els plànols alhora, un per planta. Per a cada plànol es tria la planta (soterrani, planta baixa, planta 1, planta 2) o es deixa en **Automàtic**: Deepy llegeix el títol i l'escala (un soterrani només té escala que puja) i diu quina planta és.
- La **revisió** té una pestanya per planta, amb el plànol i la casa dibuixada a sobre, la planta i l'alçada del sostre de cada una. **Munta tota la casa** les munta totes alhora.
- Cada planta va al seu nivell, una sobre l'altra (totes centrades al mateix punt). Les plantes noves es creen soles amb el seu nom, i l'alçada de cada una és la del sostre de la de sota més 30 cm de forjat (el soterrani, a sota de la planta baixa).
- Si dues plantes tenen una habitació amb el mateix nom (Bath, Family…), la de fora de la planta baixa porta la planta al darrere, per exemple «Family (soterrani)». Cada planta té la seva càmera de plànol.
- Comprovat amb el WanGP de proves: tres plànols, plantes assignades soles i casa de tres plantes muntada en 3D (a -2,9, 0 i 2,9 m).

## v109

- **Una casa a partir d'un plànol, planta per planta.** A **Planta** es pot triar també **Una planta nova a sota (soterrani)** o **Una planta nova a sobre**. Cada plànol va a la seva planta (3 m per planta, el soterrani a -3 m). Com que cada planta es centra al mateix punt, les plantes amb la mateixa planta exterior queden una sobre l'altra.

## v108

- **Una casa a partir d'un plànol, més fiable amb plànols reals.** Deepy ja no calcula les posicions en metres. Ara dona on és cada habitació dins de la imatge (una caixa) i la mida que hi ha escrita, i el plugin en treu l'escala (metres per píxel) a partir de totes les habitacions amb mida, i amb aquesta escala hi col·loca la resta. Les habitacions sense mida escrita (passadissos, escala, armaris, replà) prenen la mida de la caixa amb aquesta escala.
- **Peus i polzades:** se li demana a Deepy que passi les mides com 12'-0" x 10'-0" a metres (3,66 x 3,05). Ho va demanar l'usuari, amb un plànol americà.
- **A la revisió, la casa es dibuixa sobre el plànol**, en taronja, a l'escala llegida. Si un contorn no segueix el plànol, els números d'aquella habitació estan malament. En clicar una fila, es marca a tots dos dibuixos.
- Les parets llegides de caixes que queden a menys de 35 cm (separades o encavalcades) es tornen una sola paret, i les portes i finestres s'assignen a la paret més propera a menys de 0,46 m.
- Comprovat amb el plànol de l'usuari, simulant la resposta de Deepy: escala de 0,0068 m/px (12,65 m d'amplada) i habitacions que coincideixen amb el dibuix.

## v107

- **Una casa a partir d'un plànol** (nou botó, sota «Una habitació a partir de fotos»). Deepy llegeix el plànol de l'habitatge, amb les mides, i en treu totes les habitacions (el rectangle interior de cadascuna, en metres) i les portes, obertures i finestres.
- Abans de muntar, una **revisió**: el plànol a un costat, la casa dibuixada a mida a l'altre, i taules editables (habitacions amb x, z, amplada i fondària; portes i finestres amb el tipus, la posició i l'amplada), amb botons per afegir-ne i esborrar-ne. També hi ha l'alçada del sostre i **Torna a llegir** amb notes. No es tanca amb un clic fora ni amb Esc, es desa sola i es pot recuperar.
- **Munta la casa**: totes les habitacions alhora, unides com al plànol. Dues habitacions a menys d'un gruix de paret (12 cm) comparteixen una sola paret. Cada porta es talla a les dues habitacions (amb la fulla només a una). Cada habitació és pròpia (amb la seva càmera i el seu registre), de manera que **Només aquesta habitació**, **Mides** i, després, **Una habitació a partir de fotos** amb el mateix nom (per afegir-hi els mobles) hi funcionen, i aquesta última la substitueix al mateix lloc. També hi ha una càmera «House (plan)» que mira la casa des de dalt amb el plànol de fons.
- Les habitacions en forma de L es fan com a dos rectangles units per una obertura.
- Comprovat amb un WanGP fals (FastAPI i Playwright) i un Deepy simulat: lectura, revisió, recuperació i casa muntada en 3D.

## v106

- **La revisió de «Una habitació a partir de fotos» ja no es perd.** Un clic fora del diàleg (o la tecla Esc) ja no el tanca: només es tanca amb els seus botons. A l'usuari se li va tancar sense voler i va perdre tota la revisió.
- Mentre la revisió és oberta, i també quan es tanca sense muntar, es desa al navegador (cada 5 segons i en tancar-la): taula, lectures de les fotos, inventari i notes. En obrir de nou **Una habitació a partir de fotos**, hi surt **Recupera la revisió de … (fa N min)**, que la torna a obrir tal com estava. Quan es munta l'habitació, la revisió desada s'esborra.

## v105

- **El LoRA del 2511 també es tria a «Fes-la més realista».** Amb el **Qwen Image Edit 2511** triat, el diàleg mostra el camp **LoRA de realisme** i el lliscador **Pes dels LoRAs**. Abans el fitxer només es podia posar al diàleg Realista, i si no n'hi havia cap, el lliscador no sortia.
- L'usuari no tenia cap LoRA configurat: els seus resultats tan realistes amb el 2511 eren **sense LoRA**. Ara, quan no n'hi ha cap, el diàleg ho diu. El nom del model passa a ser «Qwen Image Edit 2511 (+ el LoRA de realisme, si n'hi ha)».

## v104

- **Anteriors** a la revisió objecte per objecte: mostra les fotos soles que es conserven d'un objecte (les quatre últimes, la més nova primer, amb la que es fa servir marcada). En clicar-ne una, torna a ser la que es fa servir.
- Motiu: l'usuari ha vist que, amb el Qwen, l'armari encastat s'ajustava millor a la seva zona abans de redreçar la foto sola. El Qwen encaixa més fàcilment una foto feta des d'un angle semblant al de la càmera que un davant pla. La foto redreçada va millor per a l'H3 i el P-H3 (v100), i la de costat pot anar millor per al Qwen. Ara es pot triar quina fer servir en cada cas.

## v103

- **Amb el Qwen, l'armari encastat es torna a pintar com abans de la v100.** La foto sola enganxada en perspectiva (v100) feia que el Qwen 2.1 Turbo, que parteix d'aquesta imatge amb un canvi de 0,6, deixés l'armari pla i mal ajustat, quan abans l'encaixava bé a la seva zona. Ara l'enganxat previ dels armaris encastats només es fa amb l'H3 i el P-H3, que no tenen màscara i el necessiten. Amb el Qwen, els quadres, les portes i les teles també tornen a fer servir el contorn, com abans.

## v102

- **Deepy passa a l'anglès el que escrius en català** (idea de l'usuari). Abans de generar, el text de **Detalls de l'escena** i de **Correccions** (a **Fes-la més realista**, i els detalls també a **Textura + realisme**) s'envia a Deepy perquè el tradueixi, si no és ja en anglès. Els models d'imatge segueixen millor l'anglès.
- Cada text es tradueix un sol cop, i després es reaprofita. Si Deepy no hi és o falla, s'envia el text tal com és.
- Al registre surt `[Previs 3D] Into English: '…' -> '…'`, i el text final queda a l'etiqueta de la versió.

## v101

- **Pes dels LoRAs (%)** a **Fes-la més realista**: un lliscador de 0 a 150 % que multiplica, només en aquest intent, el pes que tenen els LoRAs a la configuració (el de realisme del 2511 i els de l'acabat del Qwen 2.1). A sota mostra el pes que tindrà cada LoRA. Amb 0 %, l'intent es fa sense LoRA. El valor es recorda.
- **Correccions**: un camp per dir què s'ha de canviar o treure, per exemple «remove the lamp on the right; the wardrobe is matt wood, not glass: no reflections on it». S'afegeix al text com a correcció que s'ha de fer, i la resta es manté igual. Funciona millor amb el 2511 i l'Ideogram, perquè el Qwen 2.1 amb poc canvi gairebé no pot treure res.
- **Detalls de l'escena** diu ara també que no hi ha d'aparèixer cap llum nova (només es poden encendre els llums que ja hi són) i que la fusta i les superfícies mates no fan reflexos. A l'usuari, «night» amb el 2511 li va inventar un llum i va fer brillar l'armari com si fos de vidre.

## v100

- **El P-H3 i l'armari encastat.** L'H3 no fa servir màscara: rep el tros de la imatge tal com és i el redibuixa, de manera que si l'armari mal pintat hi és, el conserva encara que tingui la foto sola recta al costat. El Qwen, en canvi, pinta de nou dins de la màscara, i per això a l'usuari li sortia bé amb el Qwen Turbo i no amb el P-H3.
- Ara, abans de repintar un armari encastat (com ja es feia amb quadres, portes, teles…), **la seva foto sola recta s'hi enganxa en perspectiva**, i l'H3 rep l'ordre de mantenir el que hi veu i només fer-ho real.
- **La perspectiva surt del plató, no del contorn:** amb la càmera de la captura i la caixa de l'objecte, el plugin calcula on queden les quatre cantonades del davant (`face_quad`, igual que three.js). Així, un davant tallat per la vora de la imatge o tapat en part rep la foto sencera amb la perspectiva correcta. Abans, la foto s'estirava dins del tros visible.
- Comprovat: la projecció coincideix al píxel amb la de three.js, i un armari vist de costat i tallat per la vora rep les portes escurçades com toca.

## v99

- **Les fotos soles es dibuixen de cara i rectes** (petició de l'usuari: l'armari encastat va sortir dibuixat de costat, i així no es pot ajustar a l'objecte des d'una altra posició). **Dibuixa'l sol** ara demana una vista frontal recta.
  - Per a les coses que són sobretot el seu davant (armaris, encastats, calaixeres, aparadors, prestatgeries, neveres, portes, teles, quadres i tauletes), un alçat frontal pla: càmera perpendicular al davant, sense perspectiva, amb el davant com un rectangle recte.
  - Per a la resta (llit, taula…), de cara i una mica des de dalt.
  - **Fang a partir de la foto**, que fa la malla, manté la vista d'abans (de cara i una mica des de dalt), perquè TRELLIS en vegi la fondària.
- **Redreça-la** a la revisió objecte per objecte, en una fila que ja té foto sola. Si la foto ha sortit de costat o torta, marques les quatre cantonades del davant amb **Línies** i es redreça en un rectangle amb les proporcions que l'objecte té al plató (l'amplada més gran entre amplada i fondària, dividida per l'alçada). Queda com a nova foto sola, i l'anterior es conserva entre les quatre últimes. `straighten_quad()` és ara la funció comuna amb **Imatge del llenç**.
- Comprovat amb un davant de quatre portes vist de costat: surt recte i amb les quatre portes iguals.

## v98

- **Redreça** a l'inspector (sota la Rotació): treu la inclinació de l'objecte, de manera que queda dret i girat com estava. Un gir a menys de 12° d'un quart (0°, 90°, 180°…) queda exacte.
- **Torna on era**: torna a posar l'objecte on era i com estava girat abans que el moguessis o el giressis a mà per primer cop. Aquesta posició es desa sola el primer cop que l'arrossegues amb Mou, Gira o Escala (camp `home` de l'objecte). El botó surt a partir d'aquest primer moviment, de manera que en un objecte que encara no s'ha mogut no hi apareix.
- Petició de l'usuari, després de tombar l'armari sense voler.

## v97

- **Els models 3D amb textura ja no surten negres al plató.** Molts GLB generats surten marcats com a «metall». Al glTF, el `metallicFactor` és 1 si el fitxer no diu el contrari, i un texturitzador pot fer un mapa de metall clar per tot arreu. El plató no té res al voltant perquè el metall s'hi reflecteixi, i per això el model es veia negre amb només una mica de llum a la part de dalt (la calaixera de l'usuari).
- Ara els materials dels models es dibuixen mats: sense metall i sense superfícies de mirall. A la consola del navegador surt `[Previs 3D] <nom>: its model's material was metallic …` per a cada model que es corregeix.
- Comprovat amb Playwright i un GLB texturat amb `metallicFactor` 1: amb la v96 surt negre, i amb la v97 surt amb la seva textura.

## v96

- **Els diàlegs ja no es tanquen quan selecciones text.** Si arrossegaves per seleccionar paraules en un camp i deixaves anar el botó fora del diàleg, el navegador ho prenia per un clic al fons i el diàleg es tancava (ho va trobar l'usuari a **Fes-la més realista**). Ara només es tanca amb un clic que comença i acaba al fons enfosquit. Comprovat amb Playwright: abans es tancava i ara no; un clic de debò al fons el continua tancant.

## v95

- **Detalls de l'escena** (petició de l'usuari: mantenir el text mínim i poder dir «és de nit, els llums estan encesos»). Un camp curt a **Textura + realisme** i a **Fes-la més realista** que s'afegeix al text, també al mínim. Només hi canvien la llum i el moment del dia, i el text continua demanant que no s'afegeixi ni es mogui res.
  - Botons ràpids que escriuen el text en anglès: **De nit**, **Llums enceses**, **Capvespre**, **Dia ennuvolat**, **Matí** i **Cortines tancades**. També s'hi pot escriure a mà (millor en anglès).
  - Quan hi ha detalls, el text de base deixa de dir «llum natural de dia» perquè no es contradiguin (passa amb l'H3).
  - Funciona amb el Qwen 2.1, l'H3, el 2511, l'acabat de «Tot seguit» i l'Ideogram 4.6 (com a canvi d'estil).
  - El camp es recorda entre fotogrames.

## v94

- **Els quadres, les teles, les catifes, les portes i les finestres ja no tenen els botons de model 3D.** En lloc de **Marca'l a la foto** i **Fang a partir de la foto**, l'inspector explica que són plans i que la imatge s'hi posa amb **Imatge del llenç** → **Retalla d'una foto**, marcant les quatre cantonades amb **Línies**. L'usuari va prémer el botó amb el retrat de l'home i el plugin el refusava amb un missatge antic que parlava de «Restaura».
- El missatge del servidor també s'ha actualitzat.
- Ara «retrat», «retrato» i «portrait» es reconeixen com a quadre en el nom dels objectes.

## v93

- **L'avís de la foto sola que falta ja no espanta quan l'objecte és un model 3D amb textura.** El model no la fa servir, i ara l'avís ho diu: si el model es veu bé, no cal fer res. Amb **Oblida-la**, l'objecte deixa d'apuntar al fitxer que falta, i l'avís desapareix.
- **Les fotos soles d'abans es guarden** (les quatre últimes), i **Marca'l a la foto** ja no les esborra. La tauleta de l'usuari tenia un identificador curt, de manera que l'error de la v92 no l'explicava. La causa més probable és que **Dibuixa'l sol** esborrava la foto anterior i després un **Desfés** o una còpia vella del plató al navegador tornava a posar el nom antic.

## v92

- **El davant negre de la tauleta: la seva foto sola ja no existia.** Quan un objecte apunta a una imatge que no és a la carpeta del plató, el navegador la pintava negra (una textura buida és negra), i només al davant, perquè la caixa tenia color blanc. Ara la caixa es dibuixa sense aquella imatge (amb el seu color) i l'inspector avisa que cal tornar-la a fer.
- **Per què es perdia: dos objectes compartien el nom dels fitxers.** Els fitxers de cada objecte (foto sola, contorn, textura, retalls) es deien amb els 20 primers caràcters del seu identificador. En una habitació amb un nom llarg, tots els objectes començaven igual («dormitori_principal_…»), de manera que **Dibuixa'l sol** d'un objecte esborrava la foto sola dels altres, i la revisió podia agafar la foto o el retall d'un objecte per un altre. Ara cada objecte fa servir el seu identificador sencer, i només s'esborren els seus propis fitxers. Els objectes amb identificadors curts continuen trobant els fitxers d'abans.

## v91

- **El botó «Torna a la forma de fang» es diu ara «Treu el model 3D» i demana confirmació.** L'usuari el feia servir pensant que feia el fang: el log mostrava que el model de la tauleta es feia bé i texturitzat (SUPRA-Tex) fins a sis vegades, però cada cop el botó el treia. Llavors la tauleta tornava a ser la **Caixa** amb la seva foto sola pintada només al davant: el davant negre i els costats amb el color blanc.
- **Els seus models 3D**: una caixa de fang que ja ha tingut models fets a partir de la foto els mostra a l'inspector, amb la data i si tenen textura. **Torna'l a posar** el recupera sense tornar-lo a generar.
- A l'inspector estret, el botó de cada fila de malles passa a sota en lloc de quedar tallat.

## v90

- **La imatge del llenç d'un quadre, des de qualsevol foto, redreçada** (petició de l'usuari: posar la imatge al quadre 3D i que encaixi amb la seva forma). Els objectes amb cara pròpia (**quadres**, **teles**, **portes** i **armaris**) porten la imatge en un llenç, i la Textura de la v73 (repetida per tot l'objecte) no s'hi aplicava. A l'inspector, aquests objectes tenen ara la fila **Imatge del llenç**, **de la pantalla**, **de la porta** o **de la façana**, amb tres opcions:
  - **Retalla d'una foto**: si marques les **4 cantonades amb Línies**, el tros es redreça (es corregeix la perspectiva) i queda un rectangle amb les proporcions exactes de la cara de l'objecte (`face_picture`); amb un rectangle, es fa servir tal com és.
  - **Puja'n una**: una imatge teva.
  - **Treu**.
- Es desa a `textures/` i el navegador la posa a l'objecte, de manera que no hi ha conflictes en desar.

## v89

- **H3 a la revisió objecte per objecte** (petició de l'usuari, després que l'H3 fes les imatges més reals sense inventar). Al desplegable de model de la revisió hi ha **H3-Image** i **P-H3-Image**. Com que l'H3 no accepta màscares, es retalla la zona de la cosa (amb marge), l'H3 la redibuixa amb la foto sola com a `<Picture 2>` i el tros torna a enganxar-se només dins del contorn exacte. Fora del contorn la imatge queda igual píxel a píxel (`_repaint_h3`). Funciona amb «Repinta els marcats» i amb «Cada foto a la seva zona».
- **Actualitza les textures també torna a fer el mapa d'objectes i el de profunditat**, des de la mateixa càmera. En un fotograma de vista lliure, la captura amb textures podia ser d'una càmera una mica diferent de la del mapa d'objectes original, i a la revisió els contorns no encaixaven (la «paret esquerra» s'enduia el llit i el Klimt).

## v88

- **Textura + realisme amb MiniMax H3** (l'usuari va trobar a la fitxa de l'H3-Image un exemple de render gris convertit en foto). Segons la fitxa, l'H3 vol una descripció detallada de tota la imatge en anglès, crida les imatges `<Picture N>`, accepta fins a 16 imatges i un dels seus exemples compon una habitació buida amb nou mobles. Al desplegable **Model** de Textura + realisme:
  - **H3-Image (16 megapíxels)**: fins a 16 imatges, 6 passos.
  - **P-H3-Image** (nou; el WanGP el descriu com el més fort en fotorealisme): fins a 8 imatges, uns 8 megapíxels, 8 passos.

  `<Picture 1>` és la captura amb textures (o la preparada). Després hi van les fotos soles o els retalls de cada cosa visible (primer les planes i després les més grans), i al final la foto d'estil o la mostra de l'AnyAngle. El text segueix l'estil de l'H3: «The image is a real photograph of exactly the scene of <Picture 1>…», amb la **descripció de la captura** del Deepy si n'hi ha, i una línia per objecte («The bed in the middle is exactly the one in <Picture 2>…»). Es fa directament, sense «Quant pot canviar» (`_texture_realism_h3`).

## v87

- **Per fases, pas a pas o tot seguit** (idea de l'usuari: LoRAs diferents per fases i tractar la imatge de la captura; poder anar pas a pas o fer-ho tot d'una).
  - **Fase 0: Prepara la captura** (sense cap model, no es pot inventar res; `prepare_capture()`):
    - **Ombres als racons i sota les coses**: una oclusió ambiental calculada a partir del mapa de profunditat; els racons, les arestes i els buits sota els mobles tenen ombra.
    - **El color d'una foto real**: el to, el contrast i el balanç de blancs d'una foto de l'habitació, amb una transferència de color en Lab.
    - **Gra i vinyetatge**.
  - **Com ho faig**:
    - **Pas a pas**: «Prepara-la ara» fa la captura preparada i la mostra a la miniatura. «Fes-lo realista» parteix d'ella (casella «Parteix de la captura preparada»). Després, a la versió, hi ha «Fes-la més realista», la revisió…
    - **Tot seguit**: una sola feina fa la preparació, la mostra de l'AnyAngle (si n'hi ha), el realisme i l'**Acabat al final** (Fes-la més realista, per defecte a 0,3; amb 0 no es fa). Cada fase surt com a pas a Compara.
  - **LoRAs per fase**: els de **Textura + realisme** (`qwen21_loras`) i els de l'**acabat**, a «Fes-la més realista» (`polish_loras`, camp nou «LoRAs de l'acabat»; per exemple, un LoRA de textura de pel·lícula de 35 mm). Ja no es comparteixen.
- Actualitza les textures esborra la captura preparada anterior, perquè ja no correspondria.

## v86

- **Primer, una mostra amb l'AnyAngle** (idea de l'usuari: fer servir l'AnyAngle com a mostra de composició i realisme). A Textura + realisme hi ha l'apartat nou **Primer, una mostra amb l'AnyAngle**: tries una foto real de l'habitació (o **Cap**) i la **força de l'angle**. Abans del pas de realisme, l'AnyAngle redibuixa aquella foto des de la càmera del fotograma, amb la captura amb textures com a guia. El resultat és una mostra de com quedaria, amb la llum i els materials reals de l'habitació des d'aquell costat. El pas de realisme la rep com a referència: n'agafa l'aspecte (llum, ombres, colors, materials), però les coses, els llocs i les mides venen de la captura, que mana. Substitueix la foto d'Estil de. La mostra surt a Compara com a «Foto girada». Si no tens el LoRA de l'AnyAngle, el botó per descarregar-lo surt en el mateix apartat.

## v85

- **LoRAs per al Qwen Image 2.1** (l'usuari va trobar Anything2Real per al Qwen 2.1). A Textura + realisme, amb el model Qwen Image 2.1 (Turbo o complet), hi ha el camp **LoRAs per al Qwen Image 2.1**: un o diversos fitxers (o URLs) separats per comes, cadascun amb `:força`. Es desen a la configuració i també els fa servir **Fes-la més realista**, que els mostra. Exemples trobats:
  - **Anything2Real per al Qwen 2.1** (Civitai, «Anything2RealCharacters», `Qwen2.1_Anything2RealCharacters.safetensors`): frase d'activació «transform the image to realistic photograph», força 0,8–1, 8–10 passos, CFG 1. Fet sobretot per a persones; no consta si va bé amb habitacions.
  - **Qwen Image 2.1 Consistency LoRA** (`qwen-image-2.1-consistency.safetensors`, força 1): fa que l'edició no mogui res ni canviï la mida.
- Els textos de Textura + realisme (mínim i descripció de la captura) i de Fes-la més realista comencen amb la frase d'activació dels LoRAs de realisme: «Transform the image to realistic photograph».

## v84

- **La captura descrita amb detall** (idea de l'usuari: «definir-la molt bé, amb tot detall, perquè la faci exactament igual que la captura»). A Textura + realisme hi ha el camp **La captura, descrita amb detall** i el botó **Descriu la captura (Deepy)**. El Deepy mira la captura amb textures i escriu, d'esquerra a dreta, cada cosa que s'hi veu (on és, el seu color, el seu material, què mostra cada quadre) i res que no s'hi vegi. Tu el pots corregir. Si el camp té text, s'envia amb la plantilla dels LoRAs de realisme: «Change the picture 1 to a realistic photograph, [descripció] Keep everything exactly where it is; add nothing and remove nothing.» El text es recorda per a cada fotograma.
- **Qwen Image Edit 2511 amb un LoRA de realisme** (trobat a la web: Anything2Real per al Qwen Edit 2511, de lrzjason, amb la plantilla «change the picture 1 to realistic photograph, [description]» i força de 0,75 a 1; i també Reality Transform). Nova opció de model **Qwen Image Edit 2511 (amb el LoRA de realisme)** a Fes-lo realista i a Fes-la més realista. Té un camp **LoRA de realisme** per al nom del fitxer (a la carpeta de LoRAs del Qwen Image Edit al WanGP) o una URL, i la seva força, que es desen a la configuració. Amb aquest model, l'edició és normal (sense «Quant pot canviar»).

## v83

- **El text mínim ja canvia l'aspecte.** Amb la v81-82, el text mínim («conserva-ho tot exactament, no canviïs res») feia que el model ho conservés tot, aspecte de render inclòs, i gairebé no alterava la imatge, ni tan sols a 1. Ara demana el canvi d'estil sense anomenar cap objecte: «converteix aquest render en una foto real: materials i textures reals, llum i ombres reals, detall fotogràfic; tot queda al seu lloc amb la seva mida, forma i color, des de la mateixa càmera, i no s'hi afegeix ni s'hi treu res». A Fes-la més realista, el mateix.
- **Estil de a Textura + realisme** (petició de l'usuari). Com a Fes-la més realista: **Cap**, una foto de l'habitació o **+ Foto teva**. Va com a darrera imatge de referència, i el text diu que n'agafi només l'aspecte fotogràfic (llum, color, contrast, gra, materials), mai el contingut ni l'enquadrament.

## v82

- **Amb el text mínim, les descripcions s'amaguen.** A Fes-lo realista → Textura + realisme, amb «Text mínim» marcat, els textos «El lloc» i «L'habitació, en poques paraules» no s'envien, però es continuaven veient i semblava que sí. Ara s'amaguen i surt un avís: «El text mínim està activat: les descripcions no s'envien». Desmarcant la casella, o canviant a un altre mètode, tornen a sortir.

## v81

- **Text mínim: més fidel, no inventa** (idea de l'usuari). El text detallat anomenava coses («una vista real per la finestra», «marcs als quadres», «roba als llits, seients i coixins»), la descripció de tota l'habitació i la de cada objecte. Des d'un angle on no es veuen, el model les afegia. Ara, a **Textura + realisme** i a **Fes-la més realista**, hi ha la casella **Text mínim**, marcada per defecte i que es recorda. Amb aquesta casella, el text és només «fes-la fotorealista, conserva-ho tot (les mateixes coses, als mateixos llocs, amb la mateixa mida, forma i color, des de la mateixa càmera) i no afegeixis, treguis ni canviïs res». A Textura + realisme s'hi afegeix només a quina foto correspon cada quadre o finestra. Desmarcant-la es torna al text detallat. També val per a l'Ideogram 4.6.

## v80

- Els botons de les finestres ja no queden tallats. A la finestra d'una versió, amb «Fes-la més realista», no hi cabien tots: «Desa aquesta imatge» quedava tallat per l'esquerra i «Fes una altra versió» es partia en quatre línies. Ara, quan no hi caben, passen a una segona fila, amb el text sencer.

## v79

- **Fes-la més realista amb l'Ideogram 4.6** (petició de l'usuari). Al desplegable **Model** hi ha una tercera opció, **Ideogram 4.6 (edició amb instruccions)**. L'Ideogram no té «Quant pot canviar» (aquest control s'amaga). Rep la versió com a imatge 1 i el text en el seu format d'edició (`instruction_caption`): un canvi d'estil cap a foto real (llum uniforme, ombres suaus i de contacte, textures reals, gra) i que conservi la càmera, l'enquadrament i cada cosa amb la seva forma, el seu color i la imatge de cada quadre. Si hi ha una foto a **Estil de**, va com a imatge 2 («només l'aspecte, no el contingut»). Casella **Snapback** (per defecte desactivada): torna a enganxar els píxels que no ha editat. Si el WanGP no té l'Ideogram 4.6, ho diu.

## v78

- **Les malles tornen a tenir textura malgrat l'error del WanGP.** Causa trobada: el WanGP del 10 de desembre de 2026 (commit «vidu-s3, ideogram 4.8, CodecOPSD») buida el texturitzador de tota generació en mode imatge (`temporal_upsampling if not (is_image or audio_only) else ""`), i els seus models 3D (TRELLIS.2, Hi3D, SUPRA-Tex…) funcionen en mode imatge. Per això les malles sortien sense textura i sense cap avís. A la versió d'avui (13/12, 02:57) l'error encara hi és.
  - **Segon pas automàtic**: si la malla surt sense textura tot i haver demanat un texturitzador, el plugin la texturitza amb el post-processat del WanGP (`submit_media_postprocessing`, mode `edit_postprocessing`), que no passa per aquesta línia, amb la mateixa foto. Quan el WanGP ho arregli, la textura tornarà a venir en un sol pas i el segon no caldrà.
  - **Texturitza aquesta malla**: a l'inspector, quan la malla que es fa servir no té textura, aquest botó la pinta a partir de la seva foto sense tornar a fer la forma.
- La llista **Les seves malles** és més compacta (fins a 8) i ja no talla el botó.

## v77

- **En fer una malla amb texturitzador, es guarda la que té textura.** Si la generació lliura diversos fitxers (la forma sola i la malla texturada), el plugin agafa la que té textura (`glb_textured`). Abans agafava el primer `.glb`, i si el WanGP canviava l'ordre, podia quedar-se la forma sense textura. El log diu quins fitxers ha rebut i si tenen textura («[Previs 3D] Shape of …»). Si el texturitzador no en dona cap amb textura, la feina ho diu.

## v76

- **Les malles de cada objecte, i tornar a la bona** (problema de l'usuari: el llit tenia la textura de SUPRA-Tex i, després de tornar-lo a marcar, va sortir una malla sense textura). A l'inspector d'un objecte amb malla, l'apartat nou **Les seves malles** mostra totes les malles que s'hi han fet, de la més nova a la més antiga, amb **amb textura** o **sense textura**, i un botó **Fes servir aquesta**. Si la malla que es fa servir no té textura pròpia, un avís ho diu (`object_meshes`, `glb_textured`).
- Recordatori: **Marca'l a la foto** de l'inspector torna a fer la malla. Si en surt una sense textura, ara es pot tornar a l'anterior.

## v75

- **Sense color: només la foto i la textura** (petició de l'usuari: «no vull cap color, només el color de la textura que toca»). Si un objecte **no té color**, la seva foto (la foto sola, o la foto d'on es va fer la malla) es projecta per **tot** l'objecte, la part de dalt i els costats inclosos, en lloc d'anar només a les cares que miren endavant i deixar la resta gris o del color triat. Si té **Textura**, la textura el cobreix sencer, com a la v73.
- Al camp **Color** de l'inspector, el botó «Fang» passa a dir-se **Sense color**. Sense color, s'hi llegeix «cap: la seva foto i textura».
- Es treu el color automàtic que posava la v74 a partir de la foto sola: era un color que l'usuari no volia.

## v74

- **Les malles ja no queden grises.** El llit de l'usuari (una malla sense textura pròpia) es veia negre per la seva foto sola, projectada al davant, i pel color de les fotos. **Marca'l a la foto** esborra la foto sola antiga, i si el color també s'havia perdut, la malla quedava gris fang. Ara:
  - una malla sense textura pròpia porta al davant **la foto a partir de la qual es va fer** quan no té cap foto sola;
  - en posar una foto sola a una cosa **sense color**, el color s'agafa de la foto (el color principal, sense el fons gris), i així els costats i la part de dalt tampoc queden grisos.
- A l'inspector, el camp de la v72 es diu **Descripció** (hi havia dos camps «Com és»; l'altre és el text per fer el model 3D).

## v73

- **Textura de l'objecte 3D a partir d'una foto** (petició de l'usuari: «posar la textura que toca a l'objecte 3D: textura, color i descripció»). A l'**inspector** hi ha un camp nou **Textura** per a qualsevol objecte, paret o terra:
  - **Retalla d'una foto**: tries qualsevol foto (de l'habitació o una de teva) i marques el tros del material (el cuir del pouf, la fusta, les rajoles).
  - **Puja'n una**: una foto de textura teva.
  - **Treu**, i **Mida de la textura** (els metres que ocupa cada repetició). Per defecte és 1,5 m per a parets i terra i 0,5 m per a les coses.

  El plató la repeteix **per totes les cares** de l'objecte (projecció per les tres direccions, `withSurfaceTexture`). Si l'objecte també té una foto sola, aquesta continua anant al davant. El **color** es posa sol, amb el color mitjà de la textura. Amb la **descripció** de la v72 (camp «Com és»), cada objecte té textura, color i descripció.
- A la revisió, les coses també tenen **Textura d'una foto**. En una paret o el terra, «Retalla d'una foto» els posa la textura al plató.
- Les captures i **Textura + realisme** (després de prémer «Actualitza les textures») mostren el material real.
- **Error corregit**: quan el servidor canviava un objecte (en pujar una foto, fer un retall o marcar a la foto des de la revisió), el següent desat del plató topava amb un conflicte i el darrer canvi es perdia, amb l'avís que «Deepy havia canviat el plató». Ara es desa abans i, després, es recarreguen els objectes del servidor (`serverChange`).

## v72

- **La descripció de cada cosa es desa** (petició de l'usuari). El que escrius al camp de text d'una fila de la revisió (per exemple «a black leather pouf») queda desat com a descripció de l'objecte al plató. També es desa en triar un acabat de paret o de terra. A la propera revisió hi surt escrit, i el fan servir:
  - **Textura + realisme** («What things are: the pouf: a black leather pouf»);
  - **Objecte per objecte** i el repintat;
  - les captures des d'altres angles.
- **Inspector**: camp nou **Com és** per a tots els objectes (no només les figures), per escriure-hi o corregir-hi la descripció, en anglès.
- Corregit: el servidor només desava la descripció de les figures; ara la desa per a tots els objectes.

## v71

- **Fes-la més realista amb l'estil d'una foto** (idea de l'usuari). Apartat nou **Estil de**: **Cap**, una de les fotos de l'habitació o **+ Foto teva** (qualsevol foto amb la llum que t'agradi, encara que sigui d'un altre lloc). La foto va com a `<image2>`, i el text diu que n'agafi només l'aspecte fotogràfic (llum, color, contrast, gra, materials), mai el contingut ni l'enquadrament. Com que el pas parteix de la mateixa imatge amb poc canvi, l'estructura no es mou; es recomana de 0,3 a 0,45. L'estil es recorda entre intents.
- Corregit: al costat de «Inicial» sortia la paraula «null» quan encara no hi havia cap intent.

## v70

- **Fes-la més realista, pas a pas i només quan diguis d'acord** (idea de l'usuari). Quan acaba un intent, s'obre al costat de la imatge inicial (clicant la imatge es passa de l'una a l'altra) amb aquestes opcions:
  - **Torna-ho a provar des de la inicial**: l'intent no es desa i se'n fa un altre a partir de la mateixa imatge. Es pot canviar «Quant pot canviar» abans.
  - **Torna a la inicial**: l'intent no es desa.
  - **D'acord, aquesta**: es queda, i el proper intent parteix d'aquí.
  - **Tanca**: l'intent es desa com a versió.

  Els intents que no es desen s'esborren de les versions, i així no s'hi acumulen proves (`remove_last_realistic`, només la més nova).
- Aclariment: «Fes-la més realista» només rep la imatge de la qual parteix, cap altra referència. La captura amb textures no s'hi fa servir expressament, perquè tornaria a estirar cap a l'aspecte de render.

## v69

- **Retalla d'una foto** (idea de l'usuari: «agafar una textura d'una foto»). A **Revisa objecte per objecte**, qualsevol fila pot fer servir un tros de qualsevol foto (de l'habitació o una de teva amb «+ Foto teva») com a foto seva. Es pot marcar amb un rectangle, línies, a mà alçada o pel nom (SAM 3).
  - **Coses**: només es desa el que queda dins del contorn, sobre gris clar, i es posa al davant de l'objecte al plató.
  - **Parets i terra**: el tros es desa tal com és, com a **textura** (la fusta, les rajoles…). El plató agafa el seu color mitjà, i el repintat diu al model que la superfície és aquell material i prepara la zona amb aquell color.
  - On diu «sense imatge» ara hi ha dues opcions: **+ puja'n una** i **✂ retalla'n una**.
- «+ Foto teva» també funciona per a objectes que no són d'una habitació feta a partir de fotos.

## v68

- **Fes-la més realista** (idea de l'usuari). Botó nou a la finestra de cada versió: una passada lleugera més sobre aquella versió, partint d'ella mateixa. Demana una llum uniforme a tota la imatge, ombres suaus i ombres de contacte, textures reals i vores netes entre les coses, sense moure res. Té el seu propi «Quant pot canviar» (de 0,15 a 0,9, per defecte 0,4) i es pot triar el model. En surt una versió nova, i a Compara hi ha el pas «Abans de «més realista»». Es pot repetir sobre el resultat.
- **Quant pot canviar va de centèsima en centèsima** (0,86, 0,87…), amb una casella per escriure el número. A Textura + realisme el valor per defecte ara és 0,85, que és el que ha funcionat a l'usuari.

## v67

- **Textura + realisme ara fa fotos, no renders.** Amb la v66 el resultat era el mateix render 3D, tant a 0,5 com a 0,6 amb 40 passos. Hi havia dos motius:
  - el text demanava al model «conserva-ho tot exactament, els mateixos colors», i un model d'edició ho entén com «no ho canviïs», aspecte de render inclòs;
  - partint del render amb poc soroll, n'heretava l'aspecte pla.

  Ara el pas es demana com un canvi d'estil, «converteix aquest render 3D en una foto real». Diu material per material què ha de ser real (fusta, roba, guix, vidre, marcs) i quina llum ha de tenir. La distribució es demana a part: la mateixa càmera i cada cosa al seu lloc i de la seva mida.
- **Quant pot canviar** va de 0,3 a 1, i per defecte és 0,9. A 1 es fa una edició normal (el render com a imatge 1, sense partir del soroll), que és la més real.
- Només van com a referència les fotos de les coses planes (quadres, finestra), fins a 3: més fotos estiren l'enquadrament.

## v66

- **Textura + realisme** (idea de l'usuari: «com quan apliques una textura realista a una imatge 3D»). Mètode nou a **Fes-lo realista → Respecta les posicions → Com es fa l'aspecte**. És el mètode per defecte en els fotogrames amb mapa d'objectes i colors de les fotos.
  - El punt de partida és la **captura amb textures**: el plató amb cada cosa amb la seva foto i el seu color (la foto sola posada al davant de cada objecte, els models amb textura, el color de les parets i el terra).
  - Un sol pas del Qwen Image 2.1 (Turbo per defecte) parteix d'aquesta imatge amb només una part del soroll. El control és **Quant pot canviar**, de 0,2 a 0,8, i per defecte 0,5. Amb poc canvi no té marge per moure, afegir ni treure res: només posa materials, llum i ombres. Les fotos de fins a 6 coses (primer les planes, com quadres i finestres) hi van com a referència, perquè els detalls surtin nets.
  - **Actualitza les textures**: torna a fer la captura d'aquell fotograma amb la càmera tal com era, però amb el plató tal com és ara, amb les fotos i els colors que hi has posat després (`captureAs`). No cal tornar a capturar.
  - A Compara surt el pas «Captura amb textures».
- **Error corregit al repintat amb màscara** (des de la v45). El WanGP ja posa la imatge a editar com a `<image1>`, i el plugin la tornava a enviar entre les referències: tots els números del text anaven desplaçats una posició, i «és la de `<image3>`» (la foto sola) era en realitat la guia de colors. Ara cada número apunta a la imatge correcta. Afecta el repintat de la revisió, «Cada foto a la seva zona» i «Objecte per objecte».
- La foto pujada per a una paret o el terra dona el seu color mitjà al plató, en lloc d'estirar-se sencera damunt de la paret.
- La captura desa la càmera exacta (`camera_data`) i desa l'escena abans de capturar: en vista lliure, la còpia de l'escena del fotograma podia tenir la càmera on era abans.

## v65

- **La zona es neteja abans de repintar** (`prefill()`). El model rep la imatge tal com és i torna a copiar el que hi veu: les cares de la finestra (4) i la fusta fosca on la paret és blanca (12) no marxaven. Ara, abans de repintar:
  - **coses planes** (quadres, finestres, portes, catifes; `is_flat()`) amb foto: la seva foto s'enganxa dins del contorn, en perspectiva, com una textura, i el model només la fa real (llum, marc, vidre) amb 0,6 de canvi;
  - **parets i terra** amb un acabat triat («Paret blanca», el color): la zona i la guia de colors es pinten d'aquell color abans, amb 0,7 de canvi;
  - **zones per treure**: s'omplen amb el que les envolta, amb 0,85 de canvi.

  Val per al repintat de la revisió, per a «Cada foto a la seva zona» i per a «Objecte per objecte». Es veu a Compara com un pas més.
- **Puja'n una també on diu «sense imatge»**: el requadre buit de cada fila serveix per pujar-hi una foto teva. Les **parets i el terra** també poden tenir foto (la fusta, les rajoles…) amb el botó «La seva foto».
- **Marca'l a la foto** té l'eina **Línies**: es clica cantonada per cantonada i es tanca clicant la primera, amb doble clic o amb Retorn. La tecla de retrocés treu una cantonada i Esc torna a començar.
- Els fitxers de cada pas tenen noms curts (abans s'allargaven a cada pas i podien passar del límit de ruta del Windows).

## v64

- **Cada foto a la seva zona** (idea de l'usuari: «al mateix esbós dir-li això és un quadre, aplica la referència 1; això un moble, la referència 2…»). A **Revisa objecte per objecte**:
  - **Números**: cada cosa té un número a la imatge, amb el seu color, i el mateix número a la llista. Es pot amagar.
  - Botó nou **Cada foto a la seva zona (N)**: sobre la versió oberta (la que t'agrada), repinta d'una tirada cada cosa que té foto (sola o retall). Cada una es pinta dins del seu contorn exacte del mapa d'objectes i amb la seva foto: la 1 amb la seva, la 2 amb la seva… Va de la més gran a la més petita, fins a 16 coses. Les parets i el terra només entren si estan marcats (per exemple amb «Paret blanca»). Fora de cada contorn no canvia res.
  - A **Compara** el primer pas és el **Mapa de referències**: l'esbós amb cada zona acolorida i numerada i, a sota, cada número amb el seu nom i la foto amb què s'ha pintat (`reference_map()`).
- Per què no es fa en una sola imatge amb números: els models no llegeixen números ni etiquetes dins d'un esbós. La manera segura de dir-los «aquí va la referència 1» és una màscara per zona, i això és el que fa.

## v63

- **L'estructura a partir d'un esbós** (idea de l'usuari). A **Respecta les posicions** hi ha un apartat nou, **L'estructura segueix**, amb dues opcions: **Un esbós (línies)** (per defecte en els fotogrames amb mapa d'objectes) o **El mapa de profunditat**. El mapa de profunditat no veu el que és pla damunt d'una paret (quadres, finestres, portes): té la mateixa profunditat que la paret, i el Z-Image s'ho inventava (un Klimt doble, finestres on no n'hi ha). L'esbós (`sketch_guide()`) són línies blanques sobre negre amb:
  - el contorn exacte de cada objecte, tret del mapa d'objectes de la captura (cada marc, la finestra, les portes, l'armari, cada paret i el terra);
  - les vores de les formes del fang (calaixos, coixins, potes).

  El Z-Image el rep com a imatge de control (`V`). A **Compara** surt el pas «Esbós (línies)». Serveix per a tots els mètodes de Respecta les posicions.

## v62

- **El repintat queda exactament dins el requadre.** L'usuari va repintar un tros de paret i el canvi no s'ajustava al requadre. El Qwen 2.1 treballa la màscara en blocs de 16×16 píxels, el plugin l'eixamplava una mica, i a més el descodificador canvia lleugerament tota la imatge. Per això el repintat se sortia del requadre o hi quedava curt, i tocava el voltant. Ara, després de cada repintat amb màscara (revisió, Pas a pas, Objecte per objecte), `paste_inside()` enganxa el resultat només dins la forma exacta de l'objecte o la zona, amb 0,4% de marge i una vora suau d'1,5 píxels. Fora d'aquesta forma, la imatge d'abans queda idèntica, píxel a píxel.

## v61

- **Dir de què és una paret o el terra.** A **Revisa objecte per objecte**, les files de parets i terra tenen botons ràpids: **Paret blanca**, **Panell de fusta fosca** i **Paret gris clar**; **Parquet clar**, **Parquet fosc** i **Rajola**. També tenen un selector de color. En triar-ne un, el text en anglès s'escriu sol («a plain white painted wall...») i la fila queda marcada per repintar. A l'usuari, el tros de paret de sobre la finestra havia agafat el color del panell fosc de tota la paret del fons, i en realitat és blanc.
- **El color es desa al plató.** El color triat a la revisió passa a l'objecte (`color`). Així, les captures noves, la guia de colors i tots els mètodes ja el fan servir.
- **Color a l'inspector**, per a qualsevol objecte: el color que té amb **Colors de les fotos**, amb un botó **Fang** per treure'l.

## v60

- **Ideogram 4.6: comprovació abans de començar.** Al WanGP de l'usuari, la v59 feia la foto de l'estructura i després fallava amb «Unknown model type: ideogram4_6», perquè aquell WanGP encara no porta l'Ideogram 4.6 (s'hi va afegir el desembre del 2026). Ara el plugin pregunta al WanGP si té el model (`_has_model`, amb `get_model_def` de la sessió, si n'hi ha) abans de començar. Si no hi és, avisa de seguida que cal actualitzar el WanGP des de Pinokio. Si l'error arriba igualment, el missatge diu el mateix.

## v59

- **Nou mètode: Ideogram 4.6 (referències)**, a **Com es fa l'aspecte** (idea de l'usuari). És una sola edició de l'Ideogram 4.6 del WanGP (`ideogram4_6`, mode `KI`):
  - **Imatge 1:** la foto de l'estructura (Z-Image), amb cada cosa al seu lloc. Fixa la forma de la sortida.
  - **Imatges 2, 3...:** la imatge de cada objecte sol (o el seu retall), fins a 10, reduïdes a 1024 px.
  - **Instrucció:** el plugin escriu la instrucció d'edició pròpia de l'Ideogram (`instruction_caption`), en el format de la seva guia: un `object_reference:object_modify` per a cada cosa («Replace the bed in the bottom-center of image 1 with the one from image 3...»), les parets i el terra amb els colors de les fotos en paraules (`colour_words`), i l'enquadrament, la càmera i el lloc de cada cosa com a `content_that_stay_the_same`.
  - **Snapback** (marcat per defecte): torna a posar els píxels de la imatge 1 que l'edició no ha canviat.
  - En aquest mode les posicions van amb paraules (`cardinal`): la guia d'edició de l'Ideogram no admet caixes, que només són per crear una imatge des de zero.
  - Després es pot fer servir la revisió objecte per objecte per al que quedi.
- `_ideogram_edit()`, `IDEOGRAM_MAX_REFS`, `IDEOGRAM_REF_SIDE`, `cardinal()`, `colour_words()` a `service.py`. Paràmetre `snapback` a la petició realista.

## v58

Després de la v57 l'usuari va obtenir un resultat pitjor (un Klimt doble, tauletes i làmpades de més, retrats on hi havia l'armari, una tele, una calaixera). Hi havia dues causes, i hi ha un mode nou que va proposar l'usuari:

- **La màscara protegeix del tot l'exterior.** Els repintats amb màscara passaven `masking_strength = 0.85`. Al codi del Qwen 2.1 del WanGP, això vol dir que durant l'últim 15% dels passos es pot tocar tota la imatge, no només la màscara. Amb onze passades seguides, tota la imatge es degradava i hi anaven apareixent coses. Ara és 1,0: fora de la màscara, la imatge es manté igual a cada pas.
- **Les parets i el terra ja no es pinten des de zero.** Són mitja imatge, i començant de soroll pur el model les omple de quadres, teles i mobles, encara que se li digui que estiguin buides. Ara parteixen de la foto de l'estructura amb 0,7 de soroll (`ROOM_DENOISE`): canvien de color i d'acabat, però mantenen el que hi ha.
- **Nou mode: Pas a pas (tu tries cada cosa)**, a **Com es fa l'aspecte**. Només fa la foto de l'estructura (cada cosa al seu lloc) i obre la revisió:
  - Marques una cosa, la repintes i, quan acaba, la revisió es torna a obrir sola amb la versió nova.
  - Les coses ja pintades surten marcades com a «pintat», i la comprovació automàtica no les torna a marcar.
  - **← Versió N** torna a la versió anterior si l'últim repintat no és bo.
  - No es pinta res que no hagis triat tu.

## v57

Per poder dir «això no existeix» abans de pintar (a l'usuari li sortia una finestra al costat de l'armari):

- **No hi queda res d'inventat.** A **Objecte per objecte**, tot el que no és cap objecte del plató (més enllà de les parets de l'habitació, o un forat que deixa el plató) es pinta a la passada de parets i terra. Abans no ho cobria cap màscara i s'hi quedava el que havia inventat el Z-Image: una finestra, la tele de fora de l'habitació. Les vores fines entre dos objectes no hi entren.
- **Abans de pintar: el que no és així.** Al diàleg **Fes-lo realista** (Objecte per objecte) hi ha la captura per dibuixar-hi zones, amb **Rectangle**, **Línies** o **A mà alçada**. Cada zona pot ser **Aquí no hi ha res** (paret i terra buits; es treu de tots els objectes) o **Omple-la amb: [una cosa]** (aquella cosa ocupa tota la zona, per exemple l'armari fins a la cantonada). Es guarden per a cada fotograma en aquest navegador.
- **No hi ha a l'habitació.** Un quadre on escrius coses com «no window on the left wall», una per línia. Es diu a l'estructura (Z-Image), a cada passada amb màscara i a la passada final (`absent_line`).
- **Aparta una foto.** Al tauler de **Marca'l a la foto**, la × d'una miniatura aparta aquella foto. Ja no s'ofereix ni se'n fan retalls. És per a les fotos que mostren coses que no són així, com la finestra a la paret equivocada de les fotos fetes amb IA. No s'esborra res i es pot recuperar (↩). Es desa a `hidden_pictures` a `rooms/<prefix>.json` i es fa amb la ruta `POST .../objects/{obj}/hide-photo`.
- `zoneDrawer()` a `app.js` (l'editor de zones, reutilitzable); `zones` i `absent` a la petició realista; `_inpaint_objects(..., zones, absent)`.

## v56

- **Marca'l a la foto: a mà alçada i pel nom (SAM 3).** El tauler de marcar (a la revisió i a l'inspector) té tres eines:
  - **Rectangle**, com abans.
  - **A mà alçada**: dibuixes el contorn de l'objecte amb el botó premut.
  - **Pel nom (SAM 3)**: escrius el nom en anglès (ja surt escrit a partir de la forma: bed, wardrobe...) i prems **Busca**. El SAM 3 del WanGP (el de l'eina «Magic Mask», que es baixa sol la primera vegada) marca cada objecte que troba amb un color, i cliques el que vols. Ruta: `POST /api/scenes/{id}/find-in-photo` (feina de tipus `look`, `find_in_photo`).
- **El retall té la forma de l'objecte.** Amb el contorn a mà alçada o amb el SAM 3 es desa una màscara (`look.mask`, a `looks/mask_*.png`). El retall per dibuixar l'objecte sol, i les referències, només contenen l'objecte, sobre fons gris clar, sense res del voltant (`look_crop`).
- A l'inspector, **Marca'l a la foto** surt per a tots els mobles d'una habitació, encara que no tinguin fotos pròpies (pots pujar-ne una). **Fang a partir de la foto** funciona també només amb el que s'ha marcat.

## v55

- **Nou mètode: Objecte per objecte (inpainting)**, a **Respecta les posicions** → **Com es fa l'aspecte**. Surt per defecte en els fotogrames amb mapa d'objectes del fang de colors. Ho vam acordar amb l'usuari: en lloc d'una sola passada amb totes les referències (on el model duplica, mou o reenquadra), cada pas fa una sola feina:
  1. **Estructura:** el Z-Image amb ControlNet de profunditat fa la foto, i cada cosa ja és al seu lloc.
  2. **Parets i terra:** una passada amb màscara (tot el que és paret o terra al mapa d'objectes), amb els colors de la captura i sense res a sobre.
  3. **Cada cosa, de la més gran a la més petita:** una passada amb la seva màscara i la seva imatge de l'objecte sol (o el seu retall). Fora de la màscara no es pot canviar res. Les coses que ocupen menys del 0,4% del fotograma es queden com les ha dibuixat l'estructura. Com a màxim n'hi ha 12.
  4. **Coherència final:** una passada suau sobre la imatge acabada (0,3 de soroll per defecte, regulable de 0 a 0,5), sense referències d'objectes, per unificar la llum, les ombres i les vores sense canviar res.
  - Si hi ha persones, la seva passada va al final, com sempre.
  - A **Compara** surten tots els passos: «Estructura (abans de les parets)», «Abans de l'objecte N», «Tots els objectes (abans de la coherència)».
  - Al registre del WanGP surt l'ordre i la referència de cada cosa: `[Previs 3D] Object by object: ...`.
  - **Tot d'una passada** continua disponible: és el mètode de la v54.
- `_inpaint_objects()` a `service.py`; `OBJECT_MIN_SHARE`, `OBJECT_MAX_PASSES`, `COHERENCE_DENOISE`, `COHERENCE_PROMPT`. Paràmetres `pipeline` i `coherence` a la petició realista.

## v54

- **Fixa l'enquadrament** (nou a **Respecta les posicions**, marcat per defecte). A l'usuari, una captura de pla tancat (armari, finestra amb plantes, Klimt, mig llit) va sortir com un pla obert de tota l'habitació, amb un retrat, una tele i una calaixera de més. El segon pas, el del Qwen amb la foto de l'estructura i els retalls, «redibuixava» l'habitació seguint els retalls i les fotos.
  - Ara, aquest segon pas pinta damunt de la mateixa foto de l'estructura, amb una part del soroll (`LOCKED_DENOISE` = 0,78; és el camí `denoise` de `_edit_chain`). En canvia l'aspecte, però l'enquadrament i el lloc de les coses no es poden moure.
  - Desmarcat, funciona com abans: més lliure, però pot reenquadrar.
- **Si les tres provatures perden l'enquadrament**, ara hi ha una quarta passada que pinta damunt de la imatge (també amb el soroll a 0,78). Abans es quedava la menys dolenta de les tres. Al registre del WanGP surt la puntuació de cada provatura: `[Previs 3D] Framing of pass ...`.
- He provat una mesura d'enquadrament entre el fang i la foto realista per avisar a la revisió, però no distingia bé els casos bons dels dolents i no s'ha posat.

## v53

- **+ Foto teva** al tauler de **Marca'l a la foto**, tant a l'inspector com a la revisió: pots pujar qualsevol foto on es vegi clar l'objecte, i hi marques l'objecte a sobre. La foto es guarda amb les de l'habitació, en una llista a part (`extra_pictures` a `rooms/<prefix>.json`), per poder-la tornar a fer servir. Les fotos amb què es va fer l'habitació, i el que se'n va llegir, no canvien. Ruta: `POST /api/scenes/{id}/objects/{obj}/room-photo`.
- A la revisió, **Marca'l a la foto** surt encara que l'habitació no tingui fotos.

## v52

- **Marca'l a la foto, també des de l'inspector.** A l'inspector d'un moble d'una habitació feta a partir de fotos hi ha el botó **Marca'l a la foto**: tries la foto on es veu bé, hi arrossegues un rectangle i se'n fa el fang directament. El Turbo dibuixa l'objecte sol a partir d'aquell tros i TRELLIS.2 en fa la malla, amb textura si està activada. A l'usuari, el llit li sortia de la imatge d'una tauleta. Ruta nova: `GET /api/scenes/{id}/objects/{obj}/photos`, amb les fotos de l'habitació i on està marcat ara.
- A l'inspector, la imatge d'on surt el model d'un moble fet a partir de fotos es mostra amb una nota: «No és el que toca? Marca'l a la foto».
- Un moble fet a partir de fotos ja no mostra **Fes un model nou**. Aquell botó tornava a fer el model a partir del text i de la imatge equivocada. Ara es refà amb **Fang a partir de la foto**.
- El tauler per marcar a la foto és el mateix a la revisió i a l'inspector (`photoPicker` a `app.js`).

## v51

- **Primer el Turbo, a tot arreu** (a petició de l'usuari: el Qwen sencer triga massa). El model sencer queda com a opció a cada lloc:
  - **Fes-lo realista** (Restaura i segona passada de Respecta les posicions): **Qwen Image 2.1 Turbo** surt primer i triat per defecte. El que triïs es recorda (`edit_model`).
  - **Dibuixa'l sol** i **Fang a partir de la foto**: Turbo per defecte, i es pot canviar al diàleg **Models** (**Objecte sol**, `photo_model`).
  - **Revisa objecte per objecte**: Turbo per defecte des de la v50 (`repaint_model`).
- Les configuracions desades abans de la v51 passen al Turbo una sola vegada (`turbo_first`). Després, el que triïs es respecta.
- AnyAngle continua amb el Qwen sencer, perquè la seva LoRA es va entrenar amb aquest model.

## v50

- **Model per repintar.** A **Revisa objecte per objecte** hi ha un selector al costat dels botons: **Qwen Image 2.1 Turbo** (8 passos, ràpid; per defecte) o **Qwen Image 2.1** (40 passos, el millor). El que triïs es desa a la configuració (`repaint_model`) i és el que fa servir la revisió a partir d'aleshores. Abans sempre es repintava amb el Qwen sencer. El Turbo també admet màscara (només la variant DWD no l'admet).

## v49

- **Fang a partir de la foto fa servir el que ja sap la revisió** i només pregunta a Deepy si no sap res:
  1. Si l'objecte té imatge de l'objecte sol (dibuixada, pujada o d'una malla anterior), en fa la malla directament.
  2. Si no en té però sap on és a les fotos (marcat a mà amb **Marca'l a la foto**, o de la revisió de l'habitació), en retalla el tros, el dibuixa sol i en fa la malla.
  3. Només si no hi ha cap de les dues coses busca l'objecte amb Deepy, com abans.

  Abans es demanava sempre a Deepy, que amb el llit tornava a marcar la tauleta.
- **Marca'l a la foto** oblida la imatge de l'objecte sol que hi hagués abans, perquè venia del lloc equivocat: esborra `looks/alone_*` i buida `image` i `look_image`.

## v48

- **Malles amb textura.** El WanGP actual separa la forma i la textura: els models de forma (TRELLIS.2 Shape, Hunyuan3D 2.1 Shape, TripoSG) fan una malla sense textura, i un «Texturer» la pinta a la mateixa generació (la pestanya Post Processing, `temporal_upsampling`). El plugin ara fa servir aquest pas:
  - Al diàleg **Models** hi ha l'opció nova **Textura de les malles**, amb quatre possibilitats:
    - **SUPRA-Tex PBR**, per defecte: la més fidel, manté els colors i els estampats de la imatge. Fa servir Qwen Image 2.1 i és d'ús no comercial.
    - **Hunyuan3D 2.1 Paint**: pinta tot al voltant, però els estampats surten borrosos.
    - **TRELLIS.2 Texture**: la més ràpida, amb colors aproximats.
    - **Cap**: només fang.
  - Els paràmetres són els dels presets del WanGP (`profiles/trellis2_shape_presets`). Al servidor, `TEXTURERS` i `shape_texture` a `DEFAULT_CONFIG`.
  - **Fang a partir de la foto** i **Fer models** surten amb textura, perquè es pinten a partir de la mateixa imatge de l'objecte sol.
  - Amb **Colors de les fotos** activat, el plató mostra la malla amb els seus materials, en lloc del fang, i la captura de colors porta l'objecte real. Sense, es veu de fang com sempre.
  - Les malles fetes abans no tenen textura: cal tornar a fer **Fang a partir de la foto**.

## v47

Propostes de l'usuari després de provar la v46 (la imatge de l'objecte sol del llit sortia com una tauleta, hi havia un Klimt repetit i l'armari no omplia la paret):

- **Marca'l a la foto.** A la revisió, cada cosa té un botó per marcar a mà on és a les fotos de l'habitació: tries la foto on es veu millor i arrossegues un rectangle al voltant. El retall de Deepy pot apuntar a una altra cosa (el del llit era la tauleta), i a partir d'ara el retall i **Dibuixa'l sol** surten d'aquí. Es desa a la `look` de la fila a `rooms/<prefix>.json` (`set_look`, `POST /api/scenes/{id}/objects/{obj}/look`).
- **Zones amb línies o a mà alçada.** **Dibuixa una zona:** amb **Rectangle**, **Línies** (cliques cantonada per cantonada i tornes a clicar la primera, o fas doble clic o prems Retorn per tancar; la tecla d'esborrar treu l'última cantonada i Esc torna a començar) o **A mà alçada**.
- **Què hi va a la zona.** Pots triar **Treu-ho** (paret i terra buits: per a les coses que s'inventa, com el segon Klimt o la tele) o **Omple-la amb: [una cosa de l'habitació]**, amb la seva imatge de l'objecte sol o el seu retall. Per exemple, l'armari que ha d'ocupar tota la paret: dibuixes la zona fins on ha d'arribar i surt «omplint tota la zona». Al servidor es fa amb `zone_mask()` (polígon) i el camp `fill`.
- **L'objecte porta la seva imatge al plató.** Quan un objecte té imatge de l'objecte sol (de la revisió, pujada o de **Fang a partir de la foto**) i **Colors de les fotos** està activat, el plató la pinta a la cara de davant, tant en els mobles de fang com en les malles (`withFrontPicture` a `stage.js`, camp `look_image`). Així la captura de colors ja mostra el llit negre amb els coixins, i la guia de la passada realista s'hi acosta molt més. El damunt i els costats es queden amb el color de les fotos.
- Les imatges de l'objecte sol es retallen al contorn de l'objecte (`trim_to_object`): el fons gris llis es treu.

## v46

- **L'objecte sol com a model a la revisió** (idea de l'usuari). **Fang a partir de la foto** fa dibuixar l'objecte sol i sencer, net, abans de fer-ne la malla. Ara aquesta mateixa imatge es pot fer servir per dir-li «aquest objecte ha de ser així».
  - A cada cosa de **Revisa objecte per objecte**, tries com ha de semblar: **Objecte sol**, **Retall de la foto** o **Cap**. La imatge triada surt al costat de com ha sortit.
  - **Dibuixa'l sol:** fa la imatge de l'objecte sol a partir del retall de les fotos, amb el mateix prompt que **Fang a partir de la foto**. No passa per Deepy (la revisió ja sap on és a la foto) ni fa la malla. Triga cosa d'un minut.
  - **Puja'n una:** una imatge teva de com ha de ser (per exemple, la foto d'un puf negre de botiga).
  - En repintar amb **Objecte sol**, la imatge va al Qwen com a imatge 3, amb «és exactament aquest, vist des d'aquesta càmera». La màscara mana on va i quina mida té.
- La imatge es desa a `looks/alone_<objecte>_*`. **Fang a partir de la foto** també hi desa la seva. Si no n'hi ha cap, es fa servir la `image` de l'objecte.
- La primera passada de **Fes-lo realista** objecte per objecte també fa servir l'objecte sol, quan n'hi ha, en lloc del retall de la foto.
- Rutes `POST /api/scenes/{id}/objects/{obj}/alone` (feina de tipus `look`) i `.../alone-picture` (pujar). `draw_alone`, `upload_alone`, `_alone_of`, `ALONE_PROMPT` a `service.py`. A la petició de repintar, `ref`: `alone` / `crop` / `none`.

## v45

- **Revisa objecte per objecte.** Nou botó a **Compara** per als fotogrames capturats des de la v44. Obre la versió que estàs mirant amb la llista de tot el que es veu: primer les coses, després les parets i el terra.
  - Cliques una cosa a la imatge o a la llista i surt marcada en groc (fa servir el mapa d'objectes de la captura). Al costat hi ha com ha sortit i el retall de les fotos de l'habitació.
  - Marques el que no quadra i escrius com ha de ser (per exemple, «un puf de pell negre»). El text mana sobre els colors de la guia. Pots triar si es fa servir el retall de les fotos o no.
  - **Dibuixa una zona:** arrossegues un rectangle al voltant d'una cosa que no hi hauria de ser (la tele inventada). Per defecte es torna paret i terra buits, i també pots escriure què hi ha d'anar.
  - **Repinta:** cada cosa marcada es repinta sola, dins la seva màscara, amb Qwen Image 2.1. El resultat és una versió nova, i a **Compara** surten els passos «Abans de la revisió» i «Després del repàs N».
  - Les que la comprovació automàtica troba malament ja surten marcades.
  - Rutes `GET /api/scenes/{id}/frames/{fid}/review` i `POST .../repaint` (`frame_review`, `repaint_objects`, `_repaint` a `service.py`; `reviewDialog` a `app.js`).
- **La comprovació automàtica ja no toca les coses planes** (quadres, tele, portes, finestres, catifes: `FLAT_SHAPES`). El seu color al fang és el mig d'una imatge i no diu si han sortit bé. A la v44 havia repintat els dos retrats, que estaven bé, com un de sol.

## v44

- **Objecte per objecte.** A la v43 el resultat era realista, però a la vista de la «Camera 1» va treure l'armari encastat, va repetir els retrats a la paret de l'esquerra i hi va afegir la tele i la calaixera, que són a la paret de darrere de la càmera. Passava perquè les fotos senceres de l'habitació portaven coses que des d'aquesta càmera no es veuen, i el model les copiava. Ara funciona així:
  1. **La captura sap quin objecte hi ha a cada píxel.** En capturar, el plató dibuixa a més un mapa amb un color pla per a cada objecte (`ids`, `ids_legend` al fotograma). Fa la feina d'un SAM 3, però sense model ni errors: el plató ja sap exactament on és cada cosa.
  2. **Retalls en lloc de fotos senceres.** A la segona passada no s'envien les fotos de l'habitació, sinó un retall de cada cosa que es veu (fins a 6, les més grans), tret de la revisió (`look`). El prompt diu què surt al fotograma, d'esquerra a dreta, cadascuna una sola vegada i res més, i quin retall correspon a cada cosa.
  3. **Comprovació i repàs.** Després, el resultat es compara amb la captura de colors objecte per objecte:
     - Una cosa amb un color molt diferent del de la guia (l'armari pintat de paret blanca) es torna a pintar sola, amb una màscara i el seu retall (fins a 3).
     - Un tros de paret llisa a la guia on ha sortit alguna cosa (quadres, tele, un moble) es torna a pintar com a paret buida.
     - Al registre del WanGP surt què ha trobat: `[Previs 3D] Object-by-object check: ...`.
  - Casella **Objecte per objecte**, marcada per defecte amb el fang de colors. La comprovació necessita Qwen Image 2.1 (H3-Image no pot pintar amb màscara).
  - **Cal tornar a capturar el fotograma**: els d'abans de la v44 no porten el mapa d'objectes.
  - A **Compara** surten els passos «Abans de la comprovació objecte per objecte» i «Després del repàs N».

## v43

- **On és cada cosa, de la captura; com és, de les fotos.** Amb «Copia l'aspecte de les fotos del lloc» el resultat era realista però tot fora de lloc: dues teles, dues calaixeres, els retrats a la paret del capçal i sense armari. Amb «Agafa els colors de la captura» les coses eren al seu lloc, però amb colors plans. Ara, al fang de colors, les dues opcions surten marcades i cadascuna fa una feina:
  - La imatge 2 (la captura de colors, des de la mateixa càmera) diu **on** és cada cosa.
  - Les fotos reals diuen **com és** cada cosa (la fusta, la roba del llit, els quadres), però mai on va.
  - Es demana que cada moble, quadre, pantalla, porta i finestra surti una sola vegada, només allà on la imatge 2 en té un, i que no se n'afegeixi ni se'n repeteixi cap.

## v42

- **Respecta les posicions + els colors de la captura** (com un ControlNet amb una referència alineada). En un fotograma d'una habitació feta a partir de fotos, amb els colors de les fotos activats:
  1. **Respecta les posicions** surt triat per defecte. Z-Image dibuixa una foto que segueix el mapa de profunditat de la captura, i les posicions no es mouen.
  2. Una segona passada (Qwen Image 2.1 o H3-Image) rep la **captura de colors com a guia**, alineada píxel a píxel, amb l'opció nova **Agafa els colors de la captura (mateix angle, no mou res)**, marcada per defecte. Dona a cada paret, moble i quadre el color, el material i la imatge que té al mateix lloc de la guia, sense copiar-ne l'aspecte d'imatge 3D.
  - És la mateixa via que ja tenien els escanejos («Agafa els colors de l'escaneig»), ara també per al fang de colors.
  - Les fotos de l'habitació hi són com a referència, però no s'envien a la segona passada si no marques «Copia l'aspecte de les fotos del lloc», perquè, fetes des d'un altre angle, poden fer moure coses.
- Motiu: amb Restaura, a fidelitat 0 el resultat era realista però no conservava les posicions, i a més fidelitat gairebé no canviava.

## v41

- **Restaura amb el fang de colors.** Amb la v40, Restaura gairebé no canviava res: la captura ja tenia els colors correctes, i el text demanava «mantenir els colors», de manera que el model deixava l'aspecte d'imatge 3D plana. Ara el text diu que la imatge 1 és una imatge 3D plana i sense textures, que només serveix de guia de disposició i de color, i que s'ha de convertir en una foto de debò: materials, llum suau, ombres, reflexos i profunditat.
- La fidelitat comença a 0, i una nota explica que, amb els colors de les fotos, convé deixar-la entre 0 i 0,2. Més amunt, el model parteix de la imatge plana i en conserva l'aspecte.

## v40

- **Colors de les fotos al fang.** Una habitació feta a partir de fotos pren els colors de les seves fotos, sense haver d'alinear cap càmera:
  - Cada peça, porta i finestra pren el color de la seva caixa a la foto: el llit negre, les tauletes blanques, el puf, la calaixera… Es fa servir la mediana del centre de la caixa, perquè les vores sovint són la paret del darrere.
  - **Les coses planes porten la seva imatge** retallada de la foto: el quadre (el Klimt, els retrats), la pantalla de la tele, la fulla de les portes i les portes de l'armari.
  - Cada paret pren el color de la seva franja a les fotos, i el terra, el de la part de baix de les fotos. Es deixen de banda les caixes de les coses que hi ha davant.
  - A la revisió, cada fila de la taula s'aparella amb la seva caixa a la foto que la mostra millor (les coses del mateix tipus en una paret, per ordre d'esquerra a dreta).
  - Al tauler del plató hi ha una casella nova, **Colors de les fotos**: desmarcada, tot torna a ser de fang gris.
  - Restaura la captura ho sap: diu al model que la imatge 1 ja té els colors i les imatges de les fotos, i que els mantingui.
  - En canviar les mides (**Mides**), els colors es tornen a calcular.
- Una cosa només canvia de paret per les fotos si alguna foto mostra la paret on és i no s'hi veu. Abans, si no hi havia cap foto d'aquella paret, s'hi podia moure igualment (els retrats havien anat a parar a la paret del Klimt).

## v39

- **Avís quan cal reiniciar el WanGP.** Les pàgines del plugin es llegeixen del disc cada vegada, però el codi Python només es carrega quan s'engega el WanGP. Si copies una versió nova i no reinicies, la pàgina ja és nova però el servidor encara és l'antic, i el que és nou (com el botó **Mides** de la v38) respon «Not found». Ara el servidor diu quina versió té carregada, i si no és la de la pàgina, a dalt surt un avís: «Reinicia el WanGP…».
- El botó **Mides** també ho diu clarament si el servidor encara no el coneix.

## v38

- **Canvia les mides d'una habitació ja feta.** A la capçalera de cada habitació feta a partir de fotos hi ha un botó nou, **Mides**, que obre un tauler petit amb l'amplada, la fondària i l'alçada. En prémer **Aplica**, l'habitació es torna a fer amb les mides noves:
  - Cada peça, porta i finestra manté la distància a la seva cantonada, i la posició i la mida que li hagis donat a mà en 3D. Si una paret es mou, el que hi ha arrambat es mou amb ella.
  - Les càmeres de l'habitació (la de la foto i la del plànol) es queden on les vas alinear.
  - Funciona també si has mogut l'habitació sencera amb **Mou**.
- **Mesurar l'habitació amb les fotos.** El tauler no tapa el plató, i té un botó per **mirar a través de la foto**. Primer ajusta la càmera amb alguna cosa de mida coneguda (una porta fa uns 2,1 m d'alt). Després canvia l'amplada i la fondària fins que les parets i les cantonades de fang caiguin sobre les de la foto.
- En muntar una habitació, el plugin en desa la descripció (`rooms/` a la carpeta del plató), i cada objecte recorda de quina fila de la taula prové.

## v37

- **Projecta la imatge sobre el fang** (projecció de càmera, com es fa en previs). A l'inspector d'una càmera que té una imatge per calcar hi ha una opció nova: un cop la càmera i la imatge quadren amb el plató, la imatge es llança des de la càmera sobre les parets, el terra i els mobles que veu, com un projector.
  - Cada superfície que la càmera veu de cara, i que no queda amagada darrere d'una altra cosa, pren els colors de la foto. La foto hi encaixa exactament com la imatge per calcar, amb la mida i el desplaçament que hi hagis posat.
  - El plató es veu com el lloc real des de prop d'aquesta càmera, i des d'altres angles la foto continua enganxada a cada cosa (el quadre a la paret, el llit, el panell). El que cap foto no veu queda de fang.
  - **Els fotogrames ho porten.** Restaura la captura rep un fang que ja té els colors reals, i s'inventa molt menys.
  - Fins a 4 càmeres alhora. Els maniquins no reben la foto.
  - Per a una habitació feta a partir de fotos: obre la càmera «(photo)», ajusta-la amb la imatge per calcar fins que les parets i les cantonades quadrin, i marca **Projecta la imatge sobre el fang**. Per a les altres fotos, afegeix una càmera, posa-li la foto com a imatge per calcar, ajusta-la i marca-la també.

## v36

- **Restaura la captura, també per a habitacions de fang fetes a partir de fotos.** Fins ara només es podia fer servir amb escanejos, i **Respecta les posicions** s'inventava l'aspecte de l'habitació: parets grises, cap panell fosc, tauletes de fusta, sense armari. Ara, en un fotograma d'una habitació feta a partir de fotos:
  - **Restaura la captura** surt triat per defecte.
  - Les fotos de l'habitació (les que guarden els seus mobles) s'afegeixen soles com a fotos del lloc, fins a quatre.
  - La imatge 1 és la captura de fang tal com és, i el text explica al model que és un model de fang gris: ha de pintar cada forma com és a les fotos (el panell, l'armari encastat, el quadre pla al seu marc) i treure els colors de les fotos, no del gris.
  - La fidelitat comença a 0, perquè el fang ha de canviar molt. Difix només es fa servir amb escanejos.
- **Fang a partir de la foto** ja no es pot fer amb quadres, miralls, teles, catifes, portes ni finestres: són plans, i la malla 3D en sortia com un relleu esquinçat (el Klimt). Els pinta **Restaura** a partir de les fotos.

## v35

- **Portes i finestres que falten.** Si les fotos mostren una porta o una finestra en una paret on la taula no en té cap, s'afegeix a la taula, al lloc on surt a la foto, o al costat del que té al costat a la foto. Va ser el cas de la porta d'entrada, al costat de l'armari. Si l'esborres de la taula, no es torna a afegir.
- Una «porta de l'armari» compta com a armari, no com a porta d'entrada.
- **Una porta ja no pot anar damunt d'un moble.** Si a la taula una porta toca un moble de la mateixa paret (un moble baix, una tele penjada a la seva alçada…), es posa al costat del moble, per la banda on surt a les fotos. En muntar, si encara en toca algun, el plugin la mou al lloc lliure més proper.
- **Mides possibles.** Cada tipus de peça té unes mides raonables: un llit fa com a màxim 2 m d'ample i 1,3 m d'alt (amb el capçal), una porta fa entre 0,6 i 1 m d'ample, una tauleta, una tele, un puf… tenen les seves. Si Deepy en dona una d'impossible (un llit de 2,4 m d'alt, una porta d'1,6 m d'ample), s'ajusta, i en acabar de muntar surt un avís amb què s'ha canviat. Si l'amplada i la llargada d'un llit estan intercanviades, es giren.

## v34

- **Fins a sis fotos** per a «Una habitació a partir de fotos» (abans eren quatre). Deepy mira cada foto per separat, i per tant cada foto afegeix una passada i una mica de temps. El text d'ajuda del camp ho recorda: millor fotos que mostrin cada paret sencera, amb les dues cantonades, i que coincideixin entre elles.

## v33

- **L'armari encastat ja no surt sobresortint per culpa d'una porta.** Quan una porta tocava un armari encastat, el plugin no feia el nínxol i deixava l'armari dret davant la paret. Ara mou la porta al costat de l'armari, cap a la banda on era, si hi cap sense tocar cap altra obertura. Les finestres no es mouen: si un armari en toca una, es continua deixant davant la paret.
- **Al costat del que té al costat a la foto.** Quan una cosa canvia de paret per les fotos i cap foto no mostra les dues cantonades d'aquella paret, abans es posava al mig. Ara es posa al costat de la cosa que té més a prop a la foto, i per la mateixa banda: si la porta surt a l'esquerra de l'armari, va just a l'esquerra de l'armari.

## v32

- **El plugin posa les taules d'acord amb les fotos.** Fins ara, les correccions que feies a les fotos (per exemple, pintar la finestra de groc) no arribaven a la taula de portes, finestres i mobles. **Fes l'habitació** construïa amb la taula que Deepy havia escrit abans, i per això la finestra quedava a la paret de l'armari. Ara el plugin ho calcula a partir de les fotos, i no s'ho ha de creure de Deepy:
  - **La paret:** si una cosa és a la taula en una paret on cap foto no la mostra, va a la paret on la mostren les fotos. Amb dues portes, si a les fotos n'hi ha una a l'esquerra i una a baix, s'hi posen, una a cada paret.
  - **L'extrem de la paret:** la part esquerra d'una paret en una foto és l'extrem esquerre d'aquella paret mirant-la des de dins. Quan una foto mostra les dues cantonades d'una paret, el lloc on hi surt cada cosa diu a quin extrem és més a prop. Si la taula diu el contrari (la tele, el moble o la porta a l'altra punta), es gira. Si una cosa canvia de paret, es col·loca on surt a la foto.
  - Es fa en obrir la revisió, cada cop que corregeixes una foto i en prémer **Fes l'habitació**. Les files que canvien es pinten de groc, i a sobre de les taules hi ha la llista del que s'ha canviat.
  - Si a la taula canvies la paret o la cantonada d'una fila a mà, aquella fila es queda com l'has deixat.
- A la taula, l'amplada i la fondària ja es diuen amb els noms del plànol.

## v31

- **Deepy mira cada foto sense idees prèvies.** Fins ara, abans de mirar cada foto rebia l'inventari sencer de l'habitació («el Klimt sobre el llit, una tauleta i una llum a cada costat»), i hi encaixava això en lloc del que veia. A la foto de la tele, va dir «El besó» als dos retrats, «retrats» a la tele i a la porta, i hi va posar dues tauletes que no hi són. Ara:
  - Només rep la llista de parets de l'inventari, i només per posar-los nom.
  - Ha d'anomenar cada cosa pel que es veu en aquella foto («retrat gran en blanc i negre d'una dona», «tele plana a la paret», «moble baix de fusta»).
  - Ha de deixar fora el que no es veu a la foto, i comptar el que hi ha: dues làmpades només si n'hi ha dues.
- **Torna a mirar aquesta foto.** Cada foto de la revisió té un botó per tornar-la a mirar sola, amb una nota sobre el que ha llegit malament («els retrats són a la paret dreta, la tele a la de baix»). La revisió no es tanca, i les altres fotos i les taules es queden tal com les tenies.

## v30

- **Les parets es diuen com al plànol vist des de dalt:** ↑ Dalt, ↓ Baix, ← Esquerra i → Dreta. S'ha acabat el «darrere» i el «davant» segons la foto 1, que confonia. El plànol petit de la revisió és la referència, i si li dones un plànol de l'habitació (o una foto feta des de dalt) es dibuixa a dins.
- **Cada paret, pintada del seu color a cada foto.** Deepy diu quines parets surten a cada foto, d'esquerra a dreta, i on és la cantonada entre elles. La revisió les pinta senceres, amb transparència:
  - Arrossega els extrems de cada línia de cantonada, a dalt i a baix de la foto, fins a la cantonada de debò. La línia es pot inclinar.
  - Sota la foto tries el nom de cada paret, afegeixes una cantonada (**+ cantonada**) o la treus (**⟩×**).
  - **Cada cosa pren la paret que té pintada al darrere.** En moure una cantonada o canviar el nom d'una paret, totes les coses d'aquella foto canvien de paret soles, i també la paret que mira la foto.
  - Les coses que hi ha a terra, al mig de l'habitació (un puf), es queden a **Terra**. Si a una cosa li tries la paret a mà, es queda la que has triat.
- **Gira el plànol 90°:** si tot ha sortit girat, cada paret passa a ser la següent en el sentit de les agulles del rellotge, a les fotos, a les taules i a les mides de l'habitació.
- Si hi ha plànol, Deepy també anomena les parets pel plànol, encara que la foto 1 no miri la paret de dalt.

## v29

- **Finestres com les de debò.** Una finestra pot tenir:
  - **Ampit ample:** una repisa per dins, d'uns 25 cm, per posar-hi testos. Les plantes de la finestra s'hi queden a sobre.
  - **Persiana:** una persiana de làmines al terç de dalt.
  - Deepy ho diu de cada finestra (`ledge`, `blind`). A la taula de revisió hi ha les columnes **Ampit ample** i **Persiana**, i a l'inspector de la finestra també es poden canviar.
- Provat amb el dormitori de les fotos, muntat a mà: armari encastat a ras de la porta, finestra a la paret del fons amb ampit ample i persiana, llit, tauletes, Klimt, retrats, tele i calaixera.

## v28

- **Armaris encastats.** Un armari encastat ja no es posa com una caixa davant la paret:
  - La paret té un nínxol tan fondo com l'armari, i l'armari hi queda ficat, amb les portes a ras de la paret.
  - Si fa més de l'alçada del sostre menys 25 cm, arriba fins al sostre. Si és més baix, la paret continua per sobre.
  - L'armari es reconeix com a encastat si el nom diu «encastat», «empotrat», «built-in»... o si Deepy hi posa l'estil `built_in`. Ara se li demana que digui si cada armari és encastat.
  - A la taula de revisió hi ha una columna nova, **Encastat**, per marcar-ho o desmarcar-ho a cada armari. A l'inspector també hi ha l'opció **Encastat**.
  - El nínxol es fa en muntar l'habitació a partir de fotos. Si canvies l'opció després, a l'inspector, la paret no es torna a fer.
  - Si l'armari tallés una porta o una finestra, es deixa dret davant la paret com abans, perquè vol dir que alguna cosa s'ha llegit malament.
- **Quina paret és quina.** A la revisió hi ha un plànol petit amb les quatre parets, cadascuna amb el seu color i nom, i una fletxa numerada que mostra cap on mira cada foto. Les parets es diuen sempre des de la foto 1: Darrere és la que mira la foto 1, Davant la del darrere del fotògraf, i Esquerra i Dreta les de l'esquerra i la dreta de la foto 1.

## v27

- **Corregeix què veu Deepy a cada foto.** A la revisió, el que Deepy ha reconegut a cada foto ja no només es mira, ara es pot corregir:
  - A sota de cada foto hi ha la llista del que hi ha vist. Cada línia té el nom, que pots canviar, i la paret, que pots triar (esquerra, dreta, darrere, davant o terra). El color de la caixa canvia amb la paret.
  - Pots canviar quina paret mira cada foto i des d'on està feta.
  - Arrossega una caixa per moure-la, o la seva cantonada per canviar-ne la mida. Amb × la treus.
  - Arrossega sobre una part buida de la foto per marcar una cosa que Deepy no ha vist, i escriu-ne el nom.
  - En passar per sobre d'una caixa s'il·lumina la seva línia, i al revés.
  - El text que Deepy ha escrit sobre les fotos ara també es pot editar.
- **Torna a escriure:** Deepy torna a escriure l'habitació a partir de les teves correccions i notes, **sense tornar a mirar les fotos**. Fa una sola volada de text, i per això és molt més ràpid que **Torna a mirar**. Les teves correccions manen sobre l'inventari: l'ordre d'esquerra a dreta de les caixes en una foto li diu com van les coses al llarg de cada paret.
- **Torna a mirar** també fa servir les teves correccions, i ja no torna a mirar foto per foto: es queden les caixes que has corregit.
- Les correccions es desen a `deepy/photos_checked.txt`.

## v26

- **Què veu Deepy a cada foto.** A la revisió abans de muntar hi ha ara, a dalt, cada foto de referència amb el que Deepy hi ha reconegut:
  - Caixes de colors sobre cada porta, finestra, armari, moble, quadre, llum o planta, amb el nom que li ha posat. El color indica a quina paret creu que és.
  - A sota de cada foto, quina paret creu que mira i des d'on està feta.
  - Així es veu a l'instant què s'ha entès malament, per exemple una porta d'armari que ha pres per porta de l'habitació.
  - Hi ha un quadre de **notes per a Deepy**: si una foto s'ha llegit malament, ho expliques i prems **Torna a mirar**. Les mides es corregeixen a les taules.
- Cada foto es mira per separat (una sola imatge cada vegada), de manera que la resposta de Deepy de cada foto es desa a la carpeta `deepy` com `photo_N.txt`.

## v25

- **Revisa els objectes i dóna'n les mides abans de muntar.** Amb la casella activada, Deepy mira les fotos i escriu l'habitació. En comptes d'un text, ara se't mostra una **taula** per corregir:
  - Habitació: ample, fondària i alçada.
  - Portes i finestres: paret, tipus, des de quina cantonada, on comença, ample, ampit i alçada.
  - Cada peça: nom, forma, paret, cantonada, distància, ample, alçada, fondària i alçada de sota. Es poden esborrar i afegir.
  - El text que Deepy ha escrit sobre les fotos queda desplegable.

  **Munta l'habitació** la fa a partir de la taula, sense tornar a preguntar a Deepy. També hi ha **Torna a mirar**.
- A la taula ja no es veuen els mobles repetits, i l'alçada de sota és al seu lloc.

## v24

- Es mira el que Deepy escriu quan es confon. Amb el teu inventari real:
  - La llista de mobles quedava sense tancar abans de `"camera"`, la qual cosa feia el JSON invàlid. El plugin ho repara i conserva la càmera.
  - Deepy escrivia l'alçada d'un moble (`bottom`) dins de `style`. Ara es llegeix d'allà.
- **Llums sobre mobles:** una làmpada o una planta petita que Deepy deixa a terra, però que és a sobre d'una tauleta o un moble, passa a ser a sobre. Ho mateix passa amb una planta a prop d'una finestra: es posa a l'ampit.
- Un quadre o un mirall sense alçada es pengen a 1,2 m, en lloc d'estar a terra.
- Deepy ha d'escriure l'amplada de l'habitació igual que la longitud de les parets de darrere i de davant. A l'inventari anterior les havia intercanviat.
- **Avís de solapaments:** si dos mobles de terra es creuen més de 8 cm, en acabar apareix un avís amb els noms. Normalment vol dir que Deepy ha llegit malament una mida o una paret.

## v23

- **Revisa què veu Deepy abans de muntar l'habitació.** A **Una habitació a partir de fotos** hi ha una casella nova, activada per defecte.
  - Deepy mira les fotos i escriu l'inventari (en català).
  - Se't mostra en un quadre que pots editar: portes, finestres, parets, mides, mobles.
  - Quan prems **Munta l'habitació**, es munta a partir d'aquest text, sense tornar a mirar les fotos. També hi ha **Torna a mirar**.
- Si Deepy escriu un moble dues vegades (el mateix a la mateixa paret, a menys de 40 cm), el plugin en conserva un de sol.
- Una planta, un llum o una caixa petita (de menys de 60 cm) sota una finestra es posa sobre l'ampit, no a terra.

## v22

- Deepy torna a veure les fotos. La v19 i la v21 li treien les eines, però Deepy mira les imatges amb una eina, l'inspector visual, i sense eines responia que no veia res. Ara les conserva, però se li demana que miri cada foto **una sola vegada i sencera**, sense retallar-la ni ampliar-la, i que no faci servir cap altra eina. Això val per a **Una habitació a partir de fotos** i per a **Fang a partir de la foto**.

## v21

- **Variants de les formes de fang.** Alguns mobles tenen ara opcions d'aspecte, a més de la mida:
  - llit: capçal alt, baix o sense; encoixinat o llis; amb potes o massís fins a terra
  - armari: nombre de portes, calaixos a baix i llistons verticals
  - calaixera: calaixos o portes, quants, i sòcol o potes
  - tauleta de nit: tancada amb calaix o amb prestatges oberts
  - taula: un o dos pisos, quatre potes o un peu central, quadrada o rodona
  - sofà i butaca: amb braços o sense
  - puf: rodó o quadrat
  - tele: a la paret o amb peu

  Es canvien a l'inspector, sota **Forma**. A **Una habitació a partir de fotos**, Deepy descriu com és cada moble i en tria les opcions sol.
- **Fang a partir de la foto** (botó opcional a l'inspector):
  1. Deepy troba el moble a les fotos de l'habitació.
  2. El plugin en retalla el tros.
  3. Qwen Image el dibuixa sol i sencer, completant les parts tapades.
  4. TRELLIS.2 en fa la forma 3D.

  La forma omple exactament la caixa del moble, de manera que la distribució no canvia. Si el model surt girat, es pot girar de 90 en 90 graus. **Torna a la forma de fang** el desfà.
- Cada moble d'una habitació feta a partir de fotos guarda quines fotos té. Els objectes fets a mà fan servir les imatges per calcar de les càmeres.

## v20

- **Una habitació a partir de fotos**: Deepy distingeix millor les portes de l'habitació de les portes d'un armari encastat.
  - Una porta de l'habitació té marc, maneta i sovint pany.
  - Les portes d'un armari encastat van en fila, tenen el mateix acabat que l'armari i tiradors llargs, o cap. Formen part de l'armari i no fan cap forat a la paret.
- Les plantes, els quadres i els llums es mantenen sempre, encara que siguin petits. Una planta a l'ampit de la finestra es posa a la paret de la finestra, a l'alçada de l'ampit.
- El que escrius a **Notes** mana per sobre del que Deepy creu que veu a les fotos.

## v19

- **Una habitació a partir de fotos** ja no s'atura al segon pas. Cada moble de la llista començava per `{"name": ...}`, que és com Deepy reconeix una crida a una eina, i per això la resposta es tallava just a `"items": [`. Ara cada moble es diu `"what"`.
- Si la resposta de Deepy surt tallada, el plugin aprofita el que està sencer i construeix l'habitació, les parets, les portes i les finestres, i els mobles que hagi tingut temps d'escriure.
- Les distàncies al llarg d'una paret es mesuren des d'una cantonada amb nom («des de la cantonada de la paret de davant»), en lloc de «des de l'extrem esquerre mirant la paret». Deepy ho entenia d'una manera en un intent i de l'altra en el següent.
- Quan Deepy mira les fotos:
  - Se li demana que no retalli ni amplïi les imatges. Abans ho feia una vegada i una altra i trigava uns 20 minuts.
  - Si el client de Deepy permet treure-li les eines, se li treuen. El registre mostra què permet.
  - Ha de comptar cada porta una sola vegada, encara que surti en dues fotos.
  - Ha de comprovar que el que va a cada paret hi cap sense sobreposar-se.
  - Ha de deixar de banda les coses petites (interruptors, comandaments, testos petits).
- El text de des d'on està feta cada foto ara és **opcional**. Deepy ja dedueix sol quina paret mira cada foto.

## v18

- **Una habitació a partir de fotos**, molt més fiable:
  - Deepy ja no escriu coordenades. Només descriu la mida de l'habitació, les portes, finestres i passos de cada paret, i contra quina paret va cada cosa i a quina alçada. Les parets, els forats i la posició i el gir de cada moble els calcula el plugin. Per això les parets sempre toquen a terra, els mobles queden d'esquena a la seva paret i els quadres pengen a la seva alçada.
  - A cada foto pots escriure des d'on està feta i què mira (per exemple, «des del llit, mirant la paret de la tele»), perquè Deepy no confongui una paret amb una altra. Deepy anomena les parets pel que tenen i diu quina és davant de quina abans de col·locar res.
  - Les portes i finestres surten de veritat: un forat a la paret, la paret de sota i de sobre i, a dins, una porta amb el seu marc o una finestra.
- Formes noves: **quadre o mirall**, **puf**, **porta** i **finestra**. Els armaris encastats es fan com un armari contra la seva paret.

## v17

- **Una habitació a partir de fotos** es fa ara en dos passos. Primer Deepy mira les fotos i escriu un inventari amb mides i posicions. Després, sense les fotos, el passa al format del plató. Si la resposta no és un JSON correcte, ho torna a provar una vegada, i tolera comentaris i comes finals. Les respostes es desen a la carpeta del plató, dins de `deepy/`, per poder veure què ha fallat.
- **Plànol (vista de dalt)**, opcional: un plànol, un dibuix o un esbós de l'habitació vista des de dalt, amb mides si en tens. Deepy hi agafa les parets, les portes, les finestres i on va cada moble, i de les fotos treu què és cada cosa i quina alçada té. També es crea una càmera «[habitació] (plan)» que mira cap avall, amb el plànol de fons per calcar-hi.

## v16

- **Una habitació a partir de fotos** (a l'esquerra, a sota d'Afegeix): dones a Deepy d'una a quatre fotos reals d'una habitació i la refà en fang. Hi posa el terra, les parets amb les portes i finestres i cada moble com una de les formes de fang, amb les mides estimades a partir de les fotos. Pots demanar només les parets i posar tu els mobles, i afegir notes amb mides que coneguis.
- L'habitació es posa al costat de les que ja hi ha a la planta triada, o al lloc d'una que tingui el mateix nom. Es col·loca amb **Mou**.
- Es crea una càmera «[habitació] (photo)» situada on es va fer la primera foto, amb la foto de fons per calcar. En acabar, l'habitació es mostra sola. Mira a través d'aquesta càmera i arrossega cada moble damunt de la foto.

## v15

- Sofà nou: braços prims i rectes, un coixí de seient amb el seu panell frontal per plaça, un coixí de respatller per plaça i potes curtes. El nombre de places surt del nom («Sofà 3 places», «sofá de dos plazas», «3-seater»); si el nom no el diu, es calcula per l'amplada.

## v14

- Els mobles col·locats de costat ja no es deformen. Si Deepy dona a un sofà 0,9 m d'amplada i 2,2 m de fons, o a un llit més ample que llarg, en lloc de girar-lo, el moble es construeix girat un quart dins la mateixa mida. L'esquena queda contra la paret més propera. Afecta sofàs, bancs, taulells, armaris, calaixeres, escriptoris, televisors, prestatgeries, llits, cotxes, banyeres i gandules.

## v13

- **Mobles de fang**: les caixes es dibuixen com el moble que són, ajustades exactament a la seva mida. Hi ha 24 formes: cadira, butaca, sofà, tamboret, banc, taula, escriptori, llit, tauleta de nit, armari, calaixera, prestatgeria, taulell de cuina, nevera, vàter, pica, banyera, dutxa, televisor, cotxe, làmpada de peu, planta, gandula i catifa. La forma es dedueix del nom («Cadira menjador 3», «Llit doble», «Nevera»…), també en castellà o anglès, i es pot canviar a l'inspector (**Forma**). Funciona amb els plats que ja tens fets, sense GPU, i el mapa de profunditat ja mostra què és cada cosa.
- Els objectes descrits que encara no tenen model, com el cotxe, també es mostren amb la seva forma mentre esperen.
- Deepy coneix les formes i les fa servir en lloc dels models 3D per als mobles corrents.

## v12

- «Només aquesta habitació» funciona com una casa de nines: les parets de l'habitació que queden entre tu i el centre de l'habitació s'amaguen soles mentre gires la vista, i es pot mirar a dins des de qualsevol costat.
- El sostre també s'amaga, encara que Deepy l'hagi posat a la mateixa planta o a una altra habitació: qualsevol peça plana i ampla a partir de 2,2 m sobre el terra.
- Els fulls vermells dels talls d'una càmera només surten quan aquella càmera està seleccionada. La càmera «Vista lliure» només es dibuixa quan la tries.
- Una captura des de la vista lliure mirant just cap avall (vista de planta) ja no surt girada.

## v11

- **Captura el fotograma** des de la vista lliure captura exactament el que hi veus: el plugin posa una càmera anomenada «Vista lliure» on és la vista i captura a través seu. Abans es capturava des de la càmera activa, que podia ser una altra. Si tens activat «Només aquesta habitació», el fotograma també surt retallat a l'habitació.
- Una càmera nova feta amb el botó **Càmera** mentre veus només una habitació es queda amb el mateix retall. Passa a ser la càmera activa i surt de seguida al selector de vistes.
- Botó **Només [habitació] en aquesta càmera** a l'inspector de la càmera, per aplicar el retall a una càmera que ja existeix.

## v10

- **Només aquesta habitació**: clica el nom d'una habitació (o el botó **Només**) a la llista del plató. S'amaga la resta de la casa i les plantes de dalt, la vista es retalla a les parets de l'habitació i la càmera la mira des de dalt. Torna-hi a clicar, o prem **Mostra-ho tot**, per veure-ho tot. Les parets compartides amb l'habitació del costat es mantenen encara que Deepy les hagi posat a l'altra habitació. Els fotogrames i les càmeres de pla no canvien.

## v9

- Al diàleg Realista ja no surt «null» al costat dels mètodes quan el plató no té escaneig.

## v8

- Mentre Deepy munta el plató, l'estat ja no mostra el text intern de la petició ("If you cannot call that tool…"). Ara diu que Deepy està pensant.

## v7
- Cases senceres: plantes (planta baixa, planta 1…, soterranis) amb la seva alçada; cada objecte té planta i habitació.
- Selector de planta: mentre edites, les plantes de dalt s'amaguen (als fotogrames hi són). «+ Planta» n'afegeix una 3 m més amunt.
- La llista d'objectes s'ordena per plantes i habitacions; cada habitació es pot amagar mentre edites o moure sencera.
- Els objectes nous van a la planta i l'habitació on treballes. Canviar l'alçada d'una planta mou els seus objectes.
- Deepy sap muntar cases: habitacions, forjats, escales, portes, terrassa, piscina i garatge.

## v6
- La imatge per calcar es pot escalar (Mida) i desplaçar (Esquerra / dreta, Amunt / avall); «Torna a la seva mida».

## v5
- «Imatge per calcar» a cada càmera: una imatge semitransparent damunt la vista de la càmera per fer coincidir la càmera amb la
  imatge i calcar-hi els objectes (camera matching). No surt mai als fotogrames.

## v4
- «Neteja de fantasmes» a l'inspector dels escanejos de splats: amaga els splats tènues, la capa doble transparent que deixa la
  reconstrucció (quadres o coixins repetits). Es veu en directe i s'aplica a les captures.
- Fidelitat a la captura per defecte al 30% amb splats (el valor que millor ha funcionat a les proves reals).

## v3
- «Fidelitat a la captura» a «Restaura la captura»: Qwen parteix de la captura mateixa amb una part del soroll (imatge a imatge) i
  només en millora l'aspecte; les parets, el llit i els quadres no es mouen. 70% per defecte amb escanejos de splats, 0% amb punts.

## v2
- WorldMirror 2.0 com a model d'escaneig (per defecte): Gaussian splats, vistes que semblen fotos.
- Els splats es veuen i es capturen amb Spark; els punts queden per al mapa de profunditat, els talls i la màscara.
- «Treu el que tapa» i els talls també amaguen els splats.
- three.js actualitzat a r187 (necessari per a Spark).
- Difix (NVIDIA, ús no comercial, opcional): neteja la captura abans de «Restaura la captura». Es descarrega un cop des del diàleg.

## v1
- Restaura la captura (Qwen 2.1 / H3): l'habitació, després els maniquins enganxats i les persones amb màscara.
- Comprova que l'habitació mantingui l'enquadrament de la captura; si no, la torna a fer (fins a 3 cops).
- Respecta les posicions: Z-Image sobre el mapa de profunditat igualat, i després Qwen o H3 per als colors i les persones.
- Màscara de les figures en capturar; cames i braços mesurats; postura i mirada al prompt.
- Comparació per passos (Habitació, Habitació amb maniquins, Composició final) i botons per desar-los.
- Maniquins articulats: home, dona, nen o nena.
- Treu el que tapa (parets, sostre, envans) i clica per treure.
- Arreglat: "A workspace with this name already exists" en descriure el lloc o muntar.
