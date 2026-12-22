r"""QGIS side of the step package (rows docs\block_rows\KIT_step_package_rows.md SP3, SP4, SP8, SP10). Run with QGIS's
own Python by step_package.py:

    python-qgis-ltr.bat step_package_qgis.py <spec.json>

mode "build": every own vector layer copied into <step>.gpkg (its subset applied) with its style saved inside as the
default; inputs and rasters referenced in place; <step>.qgz written (relative paths); <step>_package.json written.
mode "project": only the project, for an earlier package moved to _packages\<date>\ (SP10).
Styles come from the live listener's functions (qgis_listener.style_vector / style_raster), so the package looks as
the live QGIS window does. The QGIS window is not involved.
"""
import json
import os
import re
import sys

from qgis.core import (Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsProject, QgsRasterLayer, QgsRectangle,
                       QgsReferencedRectangle, QgsVectorFileWriter, QgsVectorLayer)

sp = json.load(open(sys.argv[1], encoding="utf-8"))
qa = QgsApplication([], False)
qa.initQgis()
sys.path.insert(0, sp["listener_dir"])
os.environ.pop("DSM_VIEW_QUEUE", None)             # the listener's module only, not its window loop
import qgis_listener as LS  # noqa: E402

pr = QgsProject.instance()
if sp.get("epsg"):
    pr.setCrs(QgsCoordinateReferenceSystem(f"EPSG:{sp['epsg']}"))
pr.setFilePathStorage(Qgis.FilePathType.Relative)
pr.setTitle(sp["title"])
root = pr.layerTreeRoot()
gpkg = sp["gpkg"]
build = sp.get("mode") == "build"
if build and os.path.exists(gpkg):
    os.remove(gpkg)


def _group(name, cache={}):  # noqa: B006
    if name not in cache:
        cache[name] = root.addGroup(name)
    return cache[name]


def _table(x):
    t = re.sub(r"[^A-Za-z0-9_]+", "_", str(x.get("id") or x.get("name") or "layer")).strip("_")[:60] or "layer"
    return t


def _add(lyr, x, group):
    pr.addMapLayer(lyr, False)
    node = _group(group).addLayer(lyr)
    if x.get("visible") is False and node is not None:
        node.setItemVisibilityChecked(False)


def _style(lyr, x):
    kind, style = x.get("kind"), x.get("style") or ""
    try:
        if kind in ("raster", "surface"):
            LS.style_raster(lyr, style or ("terrain" if kind == "surface" else ""))
        elif kind == "vector" and style:
            LS.style_vector(lyr, style)
    except Exception as e:  # noqa: BLE001
        print(f"style not applied to {x.get('name')}: {e}")


ext, first, done = None, True, []
vec = [x for x in sp["layers"] if x.get("kind") == "vector"]
ras = [x for x in sp["layers"] if x.get("kind") in ("raster", "surface")]
for x in vec + ras:                                   # SP4: vectors (top first, by block), then the surfaces
    rec = dict(x)
    rec.setdefault("source", x["path"])
    try:
        if x.get("kind") == "vector":
            if build and x.get("copy"):
                src = QgsVectorLayer(x["path"], x.get("name", ""), "ogr")
                if not src.isValid():
                    raise RuntimeError("QGIS could not open it")
                t = _table(x)
                o = QgsVectorFileWriter.SaveVectorOptions()
                o.driverName, o.layerName, o.fileEncoding = "GPKG", t, "UTF-8"
                o.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteFile if first
                                          else QgsVectorFileWriter.CreateOrOverwriteLayer)
                err = QgsVectorFileWriter.writeAsVectorFormatV3(src, gpkg, pr.transformContext(), o)
                if err[0] != QgsVectorFileWriter.NoError:
                    raise RuntimeError(f"not copied: {err[1]}")
                first = False
                lyr = QgsVectorLayer(f"{gpkg}|layername={t}", x.get("name", t), "ogr")
                _style(lyr, x)
                lyr.saveStyleToDatabaseV2(x.get("name", t)[:30], "cowork step package style", True, "") if hasattr(lyr, "saveStyleToDatabaseV2") else lyr.saveStyleToDatabase(x.get("name", t)[:30], "cowork step package style", True, "")
                rec.update(copied_as=t, path=f"{gpkg}|layername={t}", features=lyr.featureCount())
            else:
                lyr = QgsVectorLayer(x["path"], x.get("name", ""), "ogr")
                _style(lyr, x)
            if not lyr.isValid():
                raise RuntimeError("not valid")
            if rec.get("copied_as") or x.get("copied_as"):
                e = lyr.extent()
                if not e.isEmpty():
                    ext = QgsRectangle(e) if ext is None else (ext.combineExtentWith(e) or ext)
        else:
            lyr = QgsRasterLayer(x["path"], x.get("name", ""))
            if not lyr.isValid():
                raise RuntimeError("not valid")
            _style(lyr, x)
        _add(lyr, x, x.get("group") or "Layers")
        rec["ok"] = True
    except Exception as e:  # noqa: BLE001
        rec.update(ok=False, why=str(e))
        print(f"left out: {x.get('name')}: {e}")
    done.append(rec)

for x in sp.get("base") or []:                        # SP4: the Reference group last
    try:
        lyr = (QgsRasterLayer(x["path"], x["name"], "wms") if x.get("kind") == "xyz" else
               QgsRasterLayer(x["path"], x["name"]) if x.get("kind") in ("raster", "surface") else
               QgsVectorLayer(x["path"], x["name"], "ogr"))
        if not lyr.isValid():
            raise RuntimeError("not valid")
        _style(lyr, x)
        _add(lyr, dict(x, visible=x.get("visible", x.get("kind") != "xyz")), "Reference")
    except Exception as e:  # noqa: BLE001
        print(f"reference layer left out: {x.get('name')}: {e}")

if ext is not None:
    ext.grow(100)
    pr.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext, pr.crs()))
ok = pr.write(sp["qgz"])
print(("project written: " if ok else "project FAILED: ") + sp["qgz"])
if build:
    meta = {k: v for k, v in sp.items() if k not in ("mode",)}
    meta["layers"] = done
    with open(os.path.join(sp["folder"], f"{sp['step']}_package.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1, ensure_ascii=False)
    n_ok = sum(1 for r in done if r.get("ok"))
    print(f"{n_ok} of {len(done)} layers in the project, {sum(1 for r in done if r.get('copied_as'))} copied into "
          f"{os.path.basename(gpkg)}")
qa.exitQgis()
sys.exit(0 if ok else 1)
