"""Exporta la consulta ciudadana sin Drive, credenciales, administración ni inferencia."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.storage import ROOT
from backend.server import snapshot
from backend.period_analysis import media_input
from backend.comparisons import comparison_result, saved_pairs

FRONT = ROOT / "frontend"
PROJECTS = ("limoncito", "puente-maria-aguilar")


def keep(obj, fields):
    return {name: obj[name] for name in fields.split() if name in obj}


def public_image(task):
    source, photo, code, path, width = task
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != photo["prepared_sha256"]:
        raise ValueError("Cambió el contenido de una fotografía")
    with Image.open(BytesIO(raw)) as original:
        im = original.convert("RGB")
        im.thumbnail((width, width), Image.Resampling.LANCZOS)
        im.save(path, "WEBP", quality=73, method=3, exif=b"")
    obj = keep(photo, "reference_datetime reference_date reference_source camera_id selected observations")
    obj.update(name="Toma " + photo["reference_datetime"].replace("T", " · "),
               imagen_id=code, media_url="./fotos/" + path.name)
    obj["analysis_review"] = keep(photo.get("analysis_review") or {}, "status")
    obj["analysis_provenance"] = keep(photo.get("analysis_provenance") or {},
        "kind model prompt_version generated_at photos_count requests usage_metadata reported_tokens_all_attempts requests_without_usage")
    return code, obj


def export_project(project, out, width):
    s = snapshot(project=project)
    if s["project"]["proyecto_id"] != project:
        raise ValueError("Proyecto incorrecto")
    days = s["gallery"]["days"]
    ids = {key: f"p{i:05}" for i, key in enumerate(dict.fromkeys(
        item for day in sorted(days) for item in days[day]), 1)}
    if not ids or len(ids) != s["gallery"]["counts"]["ready"]:
        raise ValueError("La galería no coincide con el conteo de fotos listas")
    data = {"project": keep(s["project"], "proyecto_id nombre"),
            "gallery": {}, "saved_pairs": [], "pairs": {}}
    data["project"]["generado_en"] = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    tasks = []
    for key, code in ids.items():
        item = s["images"][key]
        if item["quality"]["status"] != "approved" or item.get("duplicate_of"):
            raise ValueError("La galería contiene una foto no aprobada")
        source = media_input(s, key, ROOT)
        if not source:
            raise FileNotFoundError("Falta una copia local de " + code)
        tasks.append((source, item, code, out/"fotos"/(project+"-"+code+".webp"), width))
    with ThreadPoolExecutor(max_workers=5) as pool:
        data["images"] = dict(pool.map(public_image, tasks))
    for group in ("days", "months"):
        data["gallery"][group] = {date: [ids[key] for key in keys]
                                  for date, keys in s["gallery"][group].items()}
        data[group] = {}
        for date in data["gallery"][group]:
            item = s[group].get(date, {})
            entry = keep(item, "date month counts coverage summary status analysis_camera")
            if item.get("period_analysis"):
                entry["period_analysis"] = keep(item["period_analysis"], "kind model photos_count prompt_version")
                entry["summary_image_ids"] = [ids[key] for key in item["summary_image_ids"]]
                entry["progress"] = dict(item["progress"])
                entry["progress"]["photos"] = {k: ids[v] for k, v in entry["progress"]["photos"].items()}
            data[group][date] = entry
    for pair in saved_pairs(s):
        a, b = pair["before"], pair["after"]
        result = comparison_result(s, a, b)
        if result["status"] != "available":
            continue
        entry = keep(result, "status summary framing_notice comparison provenance")
        entry.update(before_id=ids[a], after_id=ids[b], can_analyze=False)
        data["pairs"][ids[a]+"|"+ids[b]] = entry
        data["saved_pairs"].append({"before": ids[a], "after": ids[b]})
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for forbidden in ("drive_", "source_uri", "source_folder", "input_key", "raw_response",
                      "drive.google.com", "AIza", "frame_decision", "access_token", "file://"):
        if forbidden in payload:
            raise ValueError("Revisar datos antes de exportar " + forbidden)
    (out/(project+".json")).write_text(payload, encoding="utf8")
    print(project, len(ids), "fotos", len(data["pairs"]), "pares", flush=True)


def between(text, start, end, replacement):
    first = text.index(start)
    last = text.index(end, first + len(start))
    return text[:first] + replacement + text[last:]


def frontend(out):
    for asset in ("style.css", "projects.js", "theme.js", "campus-background.png"):
        shutil.copyfile(FRONT/asset, out/asset)
    for src, dest in (("projects.html", "index.html"), ("index.html", "proyecto.html")):
        html = (FRONT/src).read_text(encoding="utf8")
        html = html.replace("Prototipo local", "Prototipo académico")
        html = html.replace("./index.html", "./proyecto.html").replace("./projects.html", "./index.html")
        html = re.sub(r'<p class="prototype-review-link">.*?</p>', '', html, flags=re.S)
        (out/dest).write_text(html, encoding="utf8")
    js = (FRONT/"app.js").read_text(encoding="utf8")
    js = js.replace('const preview = pageQuery.get("preview") === "1";', 'const preview = false;')
    js = js.replace('fetch("/api/snapshot" + suffix)', 'fetch(projectId === "puente-maria-aguilar" ? "./puente-maria-aguilar.json" : "./limoncito.json")')
    js = between(js, '    const response = await fetch("/api/comparison?', '    if (revision !== comparisonRevision',
                 '''    const value = data.pairs[before + "|" + after] || {
      status: "pending", can_analyze: false,
      summary: "Podés comparar estas fotos visualmente. Para leer un análisis, elegí una de las comparaciones guardadas."
    };
''')
    js = between(js, "  const same = runningPair?", "function updateComparisonSlider", "}\n")
    js = between(js, '  if (projectId) {\n      document.querySelectorAll', '    text(\n      "updated"', "")
    js = between(js, '    const link = document.createElement("a");\n    link.href = "/calidad"', "    framingNote.dataset", "")
    js = js.replace('document.createTextNode(notice.guidance + " "), link', 'document.createTextNode(notice.guidance)')
    js = between(js, 'const analyzeButton = document.createElement("button")', "comparisonCard.append(comparisonPeriodRow", "")
    js = js.replace("Actualización local de registros:", "Publicación del corte:")
    if any(marker in js for marker in ("/api/", "analyzeSelection", "/calidad", "review.html")):
        raise ValueError("Quedaron referencias a servicios internos")
    (out/"app.js").write_text(js, encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Carpeta nueva o vacía, separada de los datos privados")
    parser.add_argument("--width", type=int, default=768, choices=[480, 640, 768, 960])
    args = parser.parse_args()
    out = args.output.resolve()
    if (ROOT/"data") in [out, *out.parents] or (out.exists() and any(out.iterdir())):
        raise SystemExit("La salida debe estar vacía y fuera de data")
    out.mkdir(exist_ok=True, parents=True)
    (out/"fotos").mkdir()
    frontend(out)
    for project in PROJECTS:
        export_project(project, out, args.width)


if __name__ == "__main__":
    main()
