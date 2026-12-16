"""Preflight de publicación. Nunca imprime valores secretos. Sin proveedores externos."""
import argparse
import re
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXCLUDED={'.git','.venv','.secrets','data','__pycache__'}
PRIVATE_NAMES=re.compile(r'^(?:\.env(?:\..*)?|credentials.*\.json|client_secret.*\.json|token.*\.json|.*service[-_]account.*\.json|config\.local\.json)$',re.I)
PATTERNS=[
    re.compile(rb'AIza[0-9A-Za-z_-]{30,}'),
    re.compile(rb'(?:gh[pousr]_|github_pat_)[0-9A-Za-z_]{25,}'),
    re.compile(rb'sk-[0-9A-Za-z_-]{25,}'),
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(rb'["\x27](?:client_secret|refresh_token|access_token|private_key)["\x27]\s*:\s*["\x27](?!null|CHANGE_ME|YOUR_|EXAMPLE|PLACEHOLDER)[^"\x27\r\n]{12,}',re.I),
]

def public_sample(path):
    value=Path(path).as_posix()
    return bool(re.fullmatch(r'data/entrada/(?:[a-z0-9-]+/)?(?:snapshot\.json|periods\.json|media/[A-Za-z0-9_-]+\.jpg)',value))

def private_path(path):
    p=Path(path)
    return (any(part in {'.secrets','.venv'} for part in p.parts) or 'data' in p.parts and not public_sample(path)) or (p.name!='.env.example' and bool(PRIVATE_NAMES.match(p.name))) or p.suffix.lower() in {'.pem','.key','.p12','.pfx','.log','.zip'}

def findings(path,content):
    reasons=[]
    if private_path(path):reasons.append('archivo privado o derivado no publicable')
    if any(p.search(content) for p in PATTERNS):reasons.append('patrón de credencial detectado')
    return reasons

def source_files():
    for p in ROOT.rglob('*'):
        if p.is_file() and (not any(part in EXCLUDED for part in p.relative_to(ROOT).parts) or public_sample(p.relative_to(ROOT))) and p.suffix!='.pyc':
            yield p.relative_to(ROOT).as_posix(),p.read_bytes()

def git_files(staged):
    # Inspect exact index/HEAD bytes, including files accidentally force-added.
    command=['git','diff','--cached','--name-only','--diff-filter=ACMR','-z'] if staged else ['git','ls-files','-z']
    result=subprocess.run(command,cwd=ROOT,capture_output=True,check=True)
    for raw in result.stdout.split(b'\0'):
        if not raw:continue
        path=raw.decode('utf-8')
        content=subprocess.run(['git','show',':'+path],cwd=ROOT,capture_output=True,check=True).stdout
        yield path,content

def check(files):
    failed=False;count=0
    for path,content in files:
        count+=1
        reasons=findings(path,content)
        if reasons:
            print('BLOQUEADO:',path,'; '.join(reasons))
            failed=True
    print(f'Revisados {count} archivos. '+('No publicar: corrige los hallazgos.' if failed else 'Sin patrones detectados. Revisa también el historial antes de publicar.'))
    return 1 if failed else 0

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--staged',action='store_true');parser.add_argument('--tracked',action='store_true');args=parser.parse_args()
    try:return check(git_files(args.staged) if args.staged or args.tracked else source_files())
    except subprocess.CalledProcessError:
        print('No se pudo revisar el índice Git. No publiques hasta ejecutar el control dentro del repositorio correcto.')
        return 2

if __name__=='__main__':raise SystemExit(main())
