Structure detector for Previs 3D (v142)

Put the trained model here, with this name:
    rtdetr_l_autoresearch_60ep.pt
(download, about 66 MB: https://github.com/OldDeLorean/rtdetr-floorplan-detector/raw/main/weights/rtdetr_l_autoresearch_60ep.pt )

It is the RT-DETR-L of the Architect-Ant paper (arXiv 2606.10953), trained on CubiCasa5K: it finds the walls, doors and windows of a
floor plan as boxes. "A house from its plans" uses it for the walls the rooms grow up to and for the doors and windows; with CubiCasa
too, CubiCasa adds the walls, doors and windows it did not see and the fixtures. It runs with Ultralytics, which WanGP already installs.
Without it, the plugin works as before.

v143: you do not need to download it by hand. In «A house from its plans», press Download next to it: the plugin puts it here.
v153: the plugin keeps it in settings/previs3d/models/plans/structure/ (outside the plugin, so that a new version does not lose it); one left here is moved there when WanGP starts.
