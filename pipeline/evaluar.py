"""Mide derivados locales; las reglas son opcionales y no cambian la demo."""
import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone, time
from pathlib import Path
from html import escape
from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--luminosidad-minima', type=float, choices=None)
    cli.add_argument('--desde', type=time.fromisoformat)
    cli.add_argument('--hasta', type=time.fromisoformat)
    opts = cli.parse_args()
    if opts.luminosidad_minima is not None and not 0 <= opts.luminosidad_minima <= 255:
        cli.error('La luminosidad debe estar entre 0 y 255.')
    if opts.desde and opts.hasta and opts.desde > opts.hasta:
        cli.error('La hora inicial debe ser anterior a la final.')
    if any(t and t.tzinfo for t in (opts.desde, opts.hasta)):
        cli.error('Usa horas de referencia sin zona horaria.')
    demo = ROOT / 'data/demo'
    snapshot = json.loads((demo/'snapshot.json').read_text(encoding='utf-8'))['snapshot']
    timestamp = datetime.now(timezone.utc)
    out = ROOT/'runs'/timestamp.strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True)
    rows = []
    for id_, record in snapshot['images'].items():
        f = demo/'media'/f'{id_}.jpg'
        row = dict(foto=id_, fecha=record['reference_date'], hora_referencia=record['reference_datetime'], luminosidad='', estado='incluida', motivo='Cumple las reglas activas')
        try:
            with Image.open(f) as image:
                lum = ImageStat.Stat(image.convert('L')).mean[0]
            row['luminosidad'] = round(lum, 2)
            reasons = []
            if opts.luminosidad_minima is not None and lum < opts.luminosidad_minima:
                reasons.append('Luminosidad bajo el mínimo')
            if opts.desde or opts.hasta:
                hour = datetime.fromisoformat(row['hora_referencia']).time()
                if (opts.desde and hour < opts.desde) or (opts.hasta and hour > opts.hasta):
                    reasons.append('Fuera de la franja horaria')
            if reasons:
                row.update(estado='excluida', motivo='; '.join(reasons))
            elif not any(vars(opts).values()) and opts.luminosidad_minima is None:
                row.update(estado='medida', motivo='Sin regla de selección')
        except (OSError, ValueError, TypeError) as exc:
            row.update(estado='error', motivo=type(exc).__name__)
        rows.append(row)
    coverage = {}
    for row in rows:
        coverage.setdefault(row['fecha'], Counter())[row['estado']] += 1
    report = dict(version_reglas=1, muestra='derivados demo Limoncito', proyecto_id=snapshot['project']['proyecto_id'], fecha_corrida=timestamp.isoformat(), reglas={k:str(v) if isinstance(v,time) else v for k,v in vars(opts).items()}, total=len(rows), estados=Counter(r['estado'] for r in rows), por_dia=coverage)
    (out/'resumen.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (out/'fotos.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    evidence = ['<!doctype html><meta charset="utf-8"><html lang="es"><title>Evidencia de la corrida</title><h1>Evidencia de la corrida</h1><p>Luminosidad media del derivado local (0 a 255). Las decisiones solo corresponden a esta corrida.</p><pre>'+escape(json.dumps(report,ensure_ascii=False,indent=2))+'</pre>']
    for row in rows:
        photo = escape(row['foto'])
        label = escape(f"{photo} · {row['hora_referencia']} · {row['luminosidad']} · {row['estado']} · {row['motivo']}")
        evidence.append(f'<figure><img width="240" loading="lazy" src="../../data/demo/media/{photo}.jpg" alt="Foto {photo}"><figcaption>{label}</figcaption></figure>')
    (out/'evidencia.html').write_text('\n'.join(evidence),encoding='utf-8')
    print(out)

if __name__ == '__main__':
    main()
