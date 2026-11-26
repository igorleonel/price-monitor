"""Ponto de entrada da Lambda: orquestra o pipeline Extract -> Transform -> Load.

1. Le do Supabase a lista de produtos ativos
2. Para cada produto, busca as duas APIs da Kabum e junta em uma linha
3. Grava todas as linhas em price_history de uma vez
"""

import json
import logging
import os
import time

import kabum
from storage import SupabaseClient

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SECONDS_BETWEEN_REQUESTS = 1  # educacao com a fonte: nao disparar tudo de uma vez


def collect_product(product_id: int) -> dict:
    """Busca as duas APIs de um produto e devolve a linha pronta para gravar.

    - catalog/v2 e obrigatoria: se falhar, o erro sobe e o produto fica sem linha.
    - descricao/v1 e opcional: se falhar, gravamos sem o preco riscado.
    """
    catalog = kabum.fetch_catalog(product_id)

    time.sleep(SECONDS_BETWEEN_REQUESTS)
    try:
        legacy = kabum.fetch_legacy(product_id)
    except Exception as error:
        logger.warning("AVISO %s | descricao/v1 falhou, gravando sem preco riscado: %s", product_id, error)
        legacy = None

    return kabum.parse_product(product_id, catalog, legacy)


def lambda_handler(event, context, dry_run: bool = False):
    db = SupabaseClient(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])

    products = db.get_active_products()
    logger.info("Produtos ativos: %d", len(products))

    rows, errors = [], []
    for index, product in enumerate(products):
        product_id = product["product_id"]
        if index > 0:
            time.sleep(SECONDS_BETWEEN_REQUESTS)
        try:
            row = collect_product(product_id)
            rows.append(row)
            logger.info(
                "OK %s | riscado=%s | normal: parcelado=%s pix=%s | oferta: parcelado=%s pix=%s",
                product_id, row["reference_price"],
                row["list_price"], row["cash_price"],
                row["offer_list_price"], row["offer_cash_price"],
            )
        except Exception as error:
            # Falha parcial: um produto com problema nao derruba os outros.
            logger.error("ERRO %s | %s: %s", product_id, type(error).__name__, error)
            errors.append({"product_id": product_id, "error": str(error)})

    if dry_run:
        logger.info("dry-run: nada foi gravado")
    else:
        db.insert_price_rows(rows)
        logger.info("Linhas gravadas: %d", len(rows))

    result = {"collected": len(rows), "errors": errors}

    # Se TODOS falharam, algo estrutural quebrou (API mudou, bloqueio...): a execucao falha.
    if products and not rows:
        raise RuntimeError(f"Nenhum produto coletado: {json.dumps(errors)}")

    return result
