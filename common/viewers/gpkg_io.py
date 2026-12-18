"""Write a GeoPackage layer even while QGIS has the file open (2026-11-25).

Windows will not delete a file another program holds open, so `os.remove` + `to_file` fails while the layer is
shown in QGIS. SQLite allows a second writer, so the layer is overwritten inside the file instead (GDAL
OVERWRITE=YES); the QGIS listener reloads layers whose file changed.
"""
import os


def write_layer(gdf, path, layer):
    try:
        if os.path.exists(path):
            os.remove(path)
        gdf.to_file(path, layer=layer, driver="GPKG")
    except PermissionError:
        gdf.to_file(path, layer=layer, driver="GPKG", engine="pyogrio", layer_options={"OVERWRITE": "YES"})
