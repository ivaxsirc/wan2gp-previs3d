Furniture detector for Previs 3D (v141)

Put the trained model here, with this name:
    yolov8_best.pt
(download, about 6 MB: https://github.com/REIkd/FYP-Floorplan/raw/main/models/detection/yolov8_best.pt )

It is a YOLOv8 detector from the FYP-Floorplan project (Macao Polytechnic University; no licence stated: personal use) that finds
tables, chairs, beds, sofas, toilets, sinks, bathtubs, cookers, fridges, wardrobes, TVs, desks, washing machines and cupboards on a
floor plan. With it, "A house from its plans" puts Deepy's furniture where the detector sees it, and adds what Deepy missed. It runs
with Ultralytics, which WanGP already installs. Without it, the plugin works as before.

v143: you do not need to download it by hand. In «A house from its plans», press Download next to it: the plugin puts it here.
v153: the plugin keeps it in settings/previs3d/models/plans/furniture/ (outside the plugin, so that a new version does not lose it); one left here is moved there when WanGP starts.
