"""Manifesto do runtime pertencente à instalação, sem credenciais."""
from pathlib import Path
import json,sys,os
ROOT=Path(__file__).resolve().parent

def registrar():
    base=Path(sys.base_prefix).resolve()
    if not base.is_relative_to((ROOT/'.python').resolve()):raise RuntimeError('O Python base não pertence ao projeto.')
    path=ROOT/'config/runtime.json';path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(dict(python_local=True,base_python=str(base),playwright_local=True,navegador_local=str(ROOT/'.browsers')),indent=2),encoding='utf-8')

def preparar():
    if (ROOT/'config/runtime.json').exists():os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(ROOT/'.browsers')
