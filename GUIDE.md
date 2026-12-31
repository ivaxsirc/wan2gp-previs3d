# Previs 3D — Guide

*[Versió en català: GUIA.md](GUIA.md)*

Previs 3D is a **virtual film set** inside WanGP. You build a place in 3D, put people and objects in it, frame each shot with a
camera, and turn each frame into a **realistic picture** that keeps where everything is. Those pictures can be used as start or end
frames for a video, or sent to Showrunner.

It is a personal, non-commercial project and is still being tested: expect bugs. When something fails, see
[If something fails](#11-if-something-fails).

**Contents**

1. [Install](#1-install)
2. [The screen and the keys](#2-the-screen-and-the-keys)
3. [Your first set in five minutes](#3-your-first-set-in-five-minutes)
4. [Build the place](#4-build-the-place)
5. [Scan a real place](#5-scan-a-real-place)
6. [People](#6-people)
7. [Cameras and frames](#7-cameras-and-frames)
8. [The realistic picture](#8-the-realistic-picture)
9. [Models](#9-models)
10. [Showrunner and Deepy](#10-showrunner-and-deepy)
11. [If something fails](#11-if-something-fails)
12. [Licences and credits](#12-licences-and-credits)

---

## 1. Install

**From WanGP (the easy way):**

1. In WanGP, open the **Plugins** tab.
2. In **Install New Plugin**, paste this address and press **Download and Install Plugin**:
   `https://github.com/ivaxsirc/wan2gp-previs3d`
3. Tick **Previs 3D** in the list of plugins and press **Save Settings**.
4. Restart WanGP. A **Previs 3D** tab appears.

**By hand, from a zip:**

1. Unzip it and copy the `wan2gp-previs3d` folder into WanGP's `plugins` folder
   (with Pinokio: `pinokio\api\wan2gp.git\app\plugins`).
2. Restart WanGP. If the tab does not appear, enable it in **Plugins** as above.
3. To update it, replace the folder with the new one and restart WanGP again.

**Good to know:**

- The newest tools need **WanGP 24** or later. Everything else works on older versions.
- The first time you use a model, WanGP downloads it: that first run is slower.
- No Blender or any other program is needed.

## 2. The screen and the keys

- **Top**: **Your sets** (open, create or switch sets), the **Describe the set** sentence with the **Lay out** button,
  **People** (the cast, with photos), the language **CA / EN** and **Models**.
- **Left panel**: everything you can add (shapes, figures, cameras, houses, rooms, scans…) and, below it, the list of everything
  in the set.
- **Middle**: the 3D set. Drag to look around; scroll to zoom.
- **Right panel**: the settings of whatever is selected.
- **Bottom**: the captured frames and the jobs being done.

| Key | What it does |
|---|---|
| **W** / **E** / **R** | Move / rotate / scale the selection |
| **P** | Pose joints: click a part of the body (forearm → elbow, thigh → hip…) and turn it |
| **M** | Measure between two points |
| **F** | Centre the view on the selection |
| **C** | Look through the camera (and back to the free view) |
| **Space** | Capture the frame |
| **Ctrl+Z** / **Ctrl+Y** | Undo / redo |
| **Ctrl+D** | Duplicate |
| **Esc** | Stop what you are doing (a pending click, a measurement…) |

## 3. Your first set in five minutes

1. **Your sets → new set.**
2. In **Describe the set**, write the place, who is in it, where they are and what they do. For example:
   *"A small kitchen with a table in the middle; a woman sitting at the table reading and a man standing at the window."*
3. Press **Lay out**. Deepy places the walls, furniture, figures and a camera, in metres.
   With **Make models** ticked the furniture is made as real 3D models (slower); without it, they are simple shapes.
4. Press **C** to look through the camera, adjust it and press **Space** to capture the frame.
5. Open the frame at the bottom and press **Make it realistic**.

Everything Deepy makes can be moved, changed or deleted afterwards.

## 4. Build the place

### Shapes and objects

- **Box, Wall, Floor, Column, Sphere, Cone, Stairs**: simple shapes for sketching. Change their size in the right panel.
- **Described object**: write what it is (a red car, a statue, a boat) and it becomes a 3D model.
- **Import a model (GLB, PLY)**: a model of yours, or a scan made with another program.
- **Mark it in a photo**: any object takes the shape of a photo you give it. Mark it with a rectangle, its outline or its name.
  A building, or anything 6 m or bigger, is made **like a scanned place**.

### Houses and rooms

- **A house from its plans**: upload the floor plans; walls, doors, windows, glass and furniture are built.
  - A hand-drawn plan is redrawn clean before it is read. Check the measurements.
  - You can correct the structure in Photoshop before building: **Walls drawn on the plan (PSD)** (layer «Murs»)
    and **Furniture from the plan (PSD)**.
- **A house from a description**: the whole house from words (rooms, storeys, sizes).
- **Change with words**: "make the kitchen bigger", "put a window on the back wall"…
- **Façade from a photo (PSD)**: one side of the house built again with the windows and doors the photo shows
  (layers «Façana» and «Finestres»).
- **A room from photos**: photos of a real room become a 3D room, with the colours of the photos.
- **Furniture from a photo**: one photo of a room; each piece of furniture becomes its own object, standing on the floor, in metres.
  In **Also look for** you can add more things to find (hammock, piano…).
- **A house plan from photos**, **Check the house with photos**: compare the 3D house with real photos.
- **Storyboard** (at the top of the frames): downloads a PDF with every frame on A4 pages, in order and numbered. Each shot shows its
picture (the realistic one with the clay in a corner, only the realistic one or only the clay), the camera's name, lens, camera height,
who is in it and the **Notes for the storyboard** written in the camera. Choose 2, 3 or 4 shots per row.

**A tour of the house**: a camera in each room, in the order of a walk (see section 7).

### Storeys

In a house with several storeys you can choose which one shows (**Storey**, **All floors**), take the ceilings away to see inside
(**No ceilings**), move a whole storey, add one (**+ Floor**) and **Join the storeys** if there is a gap between them.

## 5. Scan a real place

**Scan a place from photos or video** turns photos or a video of a real place (a house, a garden, a pool) into a 3D model.

1. Upload the photos or the video. For a whole house, record one continuous video walking through every room.
2. Choose the model. **Grog3D** makes the cleanest mesh.
   - **Scene**: *A room or an object*, or *A building or a place seen from outside*.
   - **More detail**: more steps and a 4096 texture (slower).
   - **Put the photos' own pixels on the mesh** (ticked by default): the real photos are laid onto the model, much sharper.
   - **And each photo ×2 first, faithfully (WinkyUpscaler)**: each photo is made twice as big without inventing anything, for a sharper texture.
3. With a video, Previs picks the photos. You can check them: **✕** deletes repeated or blurry ones, **Add photos** adds yours
   and **Add more from the video** takes more.

**Only one photo of a building?** Open **Only one photo of a building? A video model goes round it for you**: a video model goes
round the building (an arc or the full circle, at 720p or 1080p) and that video is scanned. If you close the window while it runs,
the photos are there when you open it again.

### After scanning

Select the scan and, in the right panel:

- **Real size**: **To real scale with MoGe-2** measures the photo in metres and puts the scan at its size. If you know how tall
  something is, write it in **Or its real height (m)**. The floor stays on the floor.
- **The things in the scan → Split it into objects**: each piece of furniture or thing it finds becomes its own object, which you
  can move or take away. **Also look for** adds more things to find. Pictures you already had of those objects are kept.
- **Make the cameras**: a camera exactly where each ticked photo was taken, with the photo as its background. Put 3D people and
  things over it, look closer, sharpen it and make it more real.

## 6. People

### Adding a person

- **Figure**: an articulated mannequin. In the right panel choose the body (man, woman or child), the height and the pose.
- **A person, described**: write who it is, what they do and where. For example:
  - *"a 6-year-old girl sitting on the sofa"*
  - *"a woman in a swimsuit swimming in the pool"*
  - *"a man leaning on the railing with one elbow, looking at the sea"*

  Then:
  - press **Put her there** and let Previs place her: if you say where (*on the right edge of the pool*, *at the back*,
    *by the window*), it looks for that place in the camera's photo;
  - or **Click where on the 3D…** and click the exact point. On a chair, sofa or bed she sits or lies on it; on the floor she stands.

  **Pose**: if the sentence says a pose from the list (standing, walking, sitting, lying, swimming, kneeling, waving…), the figure
  takes it at once. For any other pose (*taking a photo with her phone*, *stretching after a run*…), with **Any other pose, from
  the sentence** ticked the figure appears standing and, a few seconds later, takes that pose: Previs draws a person in that pose
  and reads the body from it. If a joint is not right, fix it with **P**.
- **People from a photo**: each person in a photo becomes a figure, with their pose and their place.

### Figure settings

- **Pose**: the list of poses, or **P** to turn each joint by hand. **Off the floor** lifts it.
- **Like in a photo…**: the figure copies the pose of a person in a photo (arms, legs, back, head and hands).
- A figure's options are in five tabs: **Who it is**, **Body and clothes**, **Pose and place**, **Face** and **Movement**.
- **Invent someone…** (Who it is tab): a realistic person who does not exist, with their face, whole body and two turn videos.
- **Real photo**, **Photo of the face** and **Photo of the clothes** (Who it is tab): the whole person, the face large, and what they wear. The face is for the drawn styles and «See it on the photo».
- **Move like in a video**: the figure copies what the person of a video does, with its own body. Choose the video (one person, whole body in view, camera still, no cuts), where it begins and how long it lasts. Then choose the part, the speed, whether it repeats and whether it goes over the floor. You see it in **Moving shot**; **Moment** chooses how it stands in the set.
- **Say it in words** (beside it): write what the person does, H3 makes a small video of it and the figure copies it. **Its video** shows where the movement comes from. For punches and jumps, tick **Quick action**.
- **The face of a video**: the figure copies the expressions, lips, eyes and head of someone who talks or acts to the camera. You can record yourself with the phone, close and from the front. It is read in the browser itself: the video is not sent anywhere. **Expression strength** makes it softer or stronger. If the video of the body shows the face well too, tick **Its face too** there. It does not work with 3D characters made from photos. Press **See it move** to see it in the set; **Moving shot** films it.
- **With the real photo** (Face tab): **See it on the photo** shows the person's photo making the figure's face, and **Make it act the video** has it do the whole video. It is seen from the photo's angle only. **Use this face for the picture** gives it to the realistic picture and the drawing.
- **A moving 3D model**: another way, which turns the person of the video into a whole 3D model that moves; the slider chooses the moment shown. It does not move in «Moving shot».
- **Realistic body**: a real human body instead of the mannequin, with age, weight, muscle, clothes, hair and shoes.
  The clothes include a **bikini** and a **swimsuit**. They are a guide: the realistic picture draws the real clothes from
  **Clothes**, **Looks** and the photos.
- **Real photo**: a photo of the actual person. In the realistic picture that person is drawn from the photo (face, hair,
  clothes) in the figure's pose.
- **Clothes** and **Photo of the clothes**: to dress the person in other clothes than in their photo. The face is still the one of
  the real photo, and the clothes are the ones you write (*a red bikini*, *a black suit and tie*) or the ones in a photo (the garment
  alone or someone wearing it: only the clothes are taken). If you write a bikini or a swimsuit, the realistic body is dressed so too.
  You can also set them straight away in «A person, described».
- **3D character → Make the character**: a 3D character made from photos of someone, put on the figure.
- **Face that moves** (with **Realistic body**): uses Google's GNM body, with eyes, teeth and tongue. With it, the **Expression**
  shows in 3D too: in the set, the Portrait studio and the captures.
- **Expression**: neutral, smile, big smile, laughing, surprised, pucker, frown, sad, angry, squint, brows up, eyes closed or
  scrunch, or in your own words. It shows in the realistic picture (the 3D face does not change).
- **Eyes**: where the head looks, or at the camera.
- **Head turn**, **Head nod** and **Head tilt**: three sliders to move the head without using **P**.
- **My poses**: **Keep this pose…** keeps the figure's pose with a name, and **Use one…** puts it on any figure of any set.
- **Portrait studio → Open the studio…**: the figure alone, as it stands in the set, on a studio backdrop.
  - **View**: front, ¾ (right or left), profile (right or left) or back, with one click; drag to turn round it.
  - **Framing**: the whole body, or head and shoulders.
  - **How it looks**: as it is, white clay, wireframe or skeleton (the left side in blue, the right in red).
  - **Backdrop** grey, white, black or green (to cut out), the **lens**, where the light comes from and how high, the rim light and the shadow.
  - **Save this view**, or **Save every view (zip)**: the six views at once (or 24, in every way of seeing it), to use as references.
- **Object studio → Open the studio…** (in the inspector of any piece of furniture, car or model): the same for things, with views
  from above, four picture shapes and a **transparent** backdrop. **Its whole room…** shows everything in its room and, with nothing
  selected, **The whole set…** shows it all, without roofs or ceilings if you like. If a model faces another way, press **Its front is
  on another side**. The set does not change.

**People** (at the top) is the cast: give a photo of each person and Deepy gives each figure its photo.

## 7. Cameras and frames

1. **Camera** adds a camera where you are looking. Press **C** to look through it.
2. In the right panel: the **Lens** (mm), the position and where it looks.
3. **Picture to trace** (optional): a picture over the view, to match the set to a real photo. It never shows in the frames.
4. Cameras made from a scan's photos can use the photo **as the background**: what you put in 3D stays in front of the photo,
   and what is behind the scan is hidden. You can zoom in and sharpen the photo.
5. **Check the shot** (in the camera's panel): before making it realistic, shows the camera's view with a red circle at each problem:
   figures floating or sunk, hands, elbows, knees, feet or the head inside a piece of furniture, the head cut at the top, a cut right at
   the knees or the ankles, a figure half out at a side or with its head hidden behind something. Click a line to select that figure.
6. **Capture frame** (**Space**): saves the clay render, the depth map and where each person is.
   For a shot with movement, capture the start, change the poses and capture the end.

**Moving shot** (next to Storyboard): the clay set, animated.

1. Capture a frame. Move the people and change their poses, move the camera if you like, and capture another.
2. Press **Moving shot**, choose **From** and **To**, and the length (4.5 to 15 seconds). Whoever changes place walks there. To go round a
   table, capture a frame half way too and mark it in **Passing by**.
   With a figure that moves like a video, one frame is enough. For kicks, jumps and dancing, tick **Quick action**: it is filmed in slow
   motion and the realistic step brings it back to normal speed (a shot of 5 seconds gives 2.5).
   When you make it realistic, **What it follows** chooses between the volumes (wide shots) and the fine lines of the clay (close shots and
   faces that talk: a depth map hardly shows the mouth). If the clay's hair or clothes show too much, lower **Follow the set**.
3. **Preview** shows it at once. **Make the shot** gives two videos: the clay and its depth map.
4. **Make it realistic with H3…**: MiniMax H3 follows that movement. Make the first frame realistic before: the video takes its look.
   Try it first at 480p and in the fast mode.

With a single frame, **To** also offers camera moves: come closer, go round, rise, turn…

**A tour of the house**: a camera in each room, entering by its door, and a frame of each. Make the first one realistic with
"The same for every room of the tour" and then send them all to Showrunner.

## 8. The realistic picture

Open a frame and press **Make it realistic**.

- **Model**: the one that makes the picture (Qwen Image 2.1, Qwen Image Edit 2511, H3-Image, P-H3-Image…).
- **Reference pictures**: photos that show how each thing should look. Say whether each is a **person** (and which figure), the
  **place**, an **object**, a **style** (the whole look) or **only a part of the look**. With a photo of the real place, choose
  whether it takes only its light and look, or its content too.
  - **Only a part of the look**: mark what to take from it, one thing or several: the **light**, the **colours**, the **material** or
    the **atmosphere** (time of day, weather, mist). For the material, write what it goes on (“the sofa”, “the floor”); left empty, it
    goes where it matches.
  - **Do not take**: what must not be copied from that photo (“the furniture”, “the sign”).
  - It works best when each photo gives a different thing. If two give the light, you are told.
  - “Texture + realism” uses them too (except photos of the place). “Object by object”, “Step by step” and “Ideogram” do not: there
    each thing comes from its own picture, and the references look dimmed.
- **Respect the positions**: a photo is drawn on the depth map first, so walls, furniture and people stay in place. Very good for
  close shots.
- People with a **real photo** are drawn again from their photo, in the figure's pose.

On a realistic picture:

- **Make it more real**: one more pass of light, shadows and textures, without moving anything.
  - **Keep the people as they were (their faces)**: people with a real photo are laid back as they were, so their faces are not lost.
  - The **Anything2Real LoRA** makes it more photographic (download it with a button, see section 9).
- **Review object by object**: choose a photo of each object and use it as a reference, so it looks like the real one.
  If you look for "table" and three are found, **Give them all** gives each object its own.
- **Sharpen and enlarge**: **Only sharpen this one** or **Only enlarge this one ×2/×4, faithful (WinkyUpscaler)**, which makes the
  picture bigger without inventing anything.
- **Check it**: compares the realistic picture with the clay using SAM 3. A red box marks a figure missing or moved, a person who is
  not in the set and a large object missing or changed.
- **Fix only this**: paint with the brush over the part that is wrong (a little beyond it), write what is wrong or how it should
  be («this hand has six fingers», «the painting is a seascape») and, if you like, add a photo of how it should look. Only that
  part is redone; the rest of the picture stays the same and comes out as a new version, to compare with the slider.
- **Retouch the face** (download LivePortrait first in **Models → Faces with sliders**): move the picture's own face with sliders.
  If there is more than one person, click the face you want. Turn the head a little, open or close the eyes, wink, move the brows
  and the gaze, open the mouth, smile, show the teeth or pout; the buttons (smile, surprised, eyes closed…) give a starting point.
  The skin and the eyes stay the picture's. **Before** (hold it) shows it as it was, and **Keep it as a new version** saves it.
  Small turns look best; to turn the head a lot, turn the figure's head.
- **Retouch in WanDini**: opens the picture in WanDini (WanGP 24) to turn an object in 3D or retouch it.
- **Make another version**, compare versions with the slider, **Save this picture** or **Save every step**.

**Retouch a photo** (button at the top): open any photo from your computer and move its gaze, eyelids, head or mouth with sliders. It is saved in your downloads, as large as it was. It needs LivePortrait (*Models* → *Faces with sliders*).

### Draw it: anime, comic, watercolour

The **Style** button of each frame (or **Draw it…** while you look at a version) draws it in another style: **anime**, **simple anime** (clean
lines, flat colours), **comic**, **watercolour** or **3D cartoon**. It can start from the clay or from a finished realistic picture, which usually
comes out better. The drawing is kept as one more version. From the second one on, choose an earlier drawing in **Same hand and characters as**,
so that everyone is the same character in every shot. A **Moving shot** that begins on a drawing comes out drawn too.

To fix the faces, give each person a **Photo** in the **Style** window and press **Draw the character**: it comes out from the front,
three-quarters and in profile in that style. If you like it, every drawing in that style will use that face, also over a finished version.

With **Like a film (realistic)** the same frame comes out as if filmed, also from a drawing. Its people are **invented**: write how they are,
press **Invent someone**, then **Draw the character**, and they will be the same in every shot.

Faces seen from afar are redone by themselves: each one is painted large from its character and put back. You can also ask for it later,
with **Faces from close up**, while you look at a version.

If you already have your characters made with AI, press **I have their sheet…** in the **Style** window and give one wide picture with the three
views side by side: front, three-quarters and profile. With several people, the place is made first and then each person alone.

### People who are not standing

For people sitting, lying, swimming or posed by hand, the realistic picture uses **PoseStudio** or **P-H3**, which follow the
mannequin's pose. The **PoseStudio LoRA** is downloaded with a button, in the same window or in **Models**.

## 9. Models

The **Models** button (top right) shows which model each tool uses and which ones you have. Some download with one button,
straight into the right WanGP folder:

- **Anything2Real LoRA**: more photographic pictures with Qwen Image Edit.
- **PoseStudio LoRA** and **AnyAngle**: people from their photo, in any pose.
- **LivePortrait** (Faces with sliders): for **Retouch the face**. About 500 MB.
- **WinkyUpscaler 2** (Faithful enlarging): faithful ×2 or ×4 for camera photos, scans and realistic pictures.

The other models (Grog3D, MoGe-2, SAM 3, SAM 3D Body, Qwen…) are downloaded by WanGP the first time they are used.

## 10. Showrunner and Deepy

- Ask **Deepy** to lay out a set, add people, frame shots and return the realistic start and end pictures.
- **From Showrunner** (WanGP 24.10 or later): in **Cast**, every **place** card has an **Open in Previs 3D** button. The first time you
  choose how to begin: a new set with its description, a new one from its pictures, or one you already have. After that, the button always
  opens that place's set.
- **The cast**: with nothing selected, the set's panel shows the people of the production. **Put in the set…** makes a figure be that
  person, with the name, the photo and, if you like, the look in 3D. If you change the photo in Showrunner, press **↻**.
- If the set is a place of the production, that place's picture gives the realistic picture its look. You can take it off the list.
- **Send** (on each frame) takes the picture to a shot, as its start or end, or to a **place**'s card. "As its main picture" makes the
  shots of that place use it. You can undo it in Showrunner. If the card or the shot is locked, you are told.
- Previs can read Showrunner's 3D script and lay out its set.

## 11. If something fails

- Copy the lines of the WanGP log that have `[Previs 3D]` and `Traceback`, and send them.
- If a model is missing, **Models** tells you which one.
- Tips:
  - Describe people with their clothes in the sentence or the real photo; a bare body pushes the picture towards a naked person.
  - Give a figure a **real photo** when you want a specific person: it keeps their face and clothes.
  - If a person looks giant or tiny in a scan, put the scan to **Real size** first.
  - If a described pose looks odd, describe it a little more.

## 12. Licences and credits

Previs 3D is a personal, non-commercial project. Some WanGP models it uses (SAM 3D, ActionMesh and others) are for
**non-commercial use** only. The human body comes from MakeHuman / MPFB2 (CC0, public domain). WinkyUpscaler 2 and MediaPipe, Google's face reader, are Apache-2.0.
The details of each model are in the [README](README.md).
