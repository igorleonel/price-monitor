"""Roda o pipeline no seu computador, simulando a Lambda.

Uso (na raiz do repositorio):
    python scripts/run_local.py            # coleta e grava no Supabase
    python scripts/run_local.py --dry-run  # coleta, mas NAO grava
"""

import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))  # deixa importar handler, kabum e storage


def load_env_file(path: Path) -> None:
    """Le um arquivo .env simples (CHAVE=valor) para as variaveis de ambiente."""
    if not path.exists():
        sys.exit(f"Arquivo {path.name} nao encontrado. Copie o .env.example para .env e preencha.")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


if __name__ == "__main__":
    # O terminal do Windows usa cp1252 por padrao e nao imprime emojis (o e-mail tem 🔻 ✅ ⚠️).
    # Na Lambda isso nao e necessario: la a saida ja e UTF-8.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_env_file(ROOT / ".env")

    from handler import lambda_handler

    result = lambda_handler({}, None, dry_run="--dry-run" in sys.argv)
    print(json.dumps(result, indent=2, ensure_ascii=False))
