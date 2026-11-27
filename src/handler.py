"""Ponto de entrada da Lambda: orquestra o pipeline Extract -> Transform -> Load.

1. Le do Supabase a lista de produtos ativos
2. Para cada produto, busca as duas APIs da Kabum e junta em uma linha
3. Grava todas as linhas em price_history de uma vez
"""

import json
import logging
import os
import time

import alerts
import kabum
from storage import SupabaseClient

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SECONDS_BETWEEN_REQUESTS = 1  # educacao com a fonte: nao disparar tudo de uma vez


def get_supabase_secret_key() -> str:
    """De onde vem a chave do Supabase depende de onde o codigo roda:

    - No seu computador: variavel SUPABASE_SECRET_KEY (lida do .env).
    - Na Lambda: variavel SUPABASE_SECRET_KEY_PARAM com o NOME do parametro
      no SSM Parameter Store; o valor e buscado e descriptografado na hora.
    """
    if "SUPABASE_SECRET_KEY" in os.environ:
        return os.environ["SUPABASE_SECRET_KEY"]

    import boto3  # ja vem instalado no ambiente da Lambda; localmente nao e necessario

    ssm = boto3.client("ssm")
    response = ssm.get_parameter(Name=os.environ["SUPABASE_SECRET_KEY_PARAM"], WithDecryption=True)
    return response["Parameter"]["Value"]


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


def publish_report(topic_arn: str, subject: str, body: str) -> None:
    """Publica o relatorio no topico SNS; o SNS entrega a quem assinou (o seu e-mail).

    Se o SNS recusar o assunto (InvalidParameter: emoji/acentos), tenta de novo
    com a versao ASCII. O corpo aceita UTF-8 normalmente.
    """
    import boto3  # ja vem instalado no ambiente da Lambda
    from botocore.exceptions import ClientError

    sns = boto3.client("sns")
    try:
        sns.publish(TopicArn=topic_arn, Subject=subject, Message=body)
    except ClientError as error:
        if error.response["Error"]["Code"] != "InvalidParameter":
            raise
        logger.warning("SNS recusou o assunto (%s); reenviando com assunto ASCII", error)
        sns.publish(TopicArn=topic_arn, Subject=alerts.ascii_subject(subject), Message=body)


def send_report(db: SupabaseClient) -> bool:
    """Le a view price_latest_change e manda o relatorio (a cada execucao).

    Uma falha aqui NAO derruba a execucao: os precos ja foram gravados,
    e o historico e mais importante do que o e-mail.
    """
    try:
        message = alerts.build_report(db.get_latest_changes())
        if message is None:
            logger.info("View vazia: nada para relatar")
            return False

        subject, body = message
        topic_arn = os.environ.get("SNS_TOPIC_ARN")
        if not topic_arn:
            # Rodando no seu computador (sem SNS_TOPIC_ARN no .env): o e-mail vai para o log.
            logger.info("RELATORIO (sem SNS_TOPIC_ARN, so no log)\nAssunto: %s\n\n%s", subject, body)
            return False

        publish_report(topic_arn, subject, body)
        logger.info("Relatorio enviado pelo SNS: %s", subject)
        return True
    except Exception as error:
        logger.error("ERRO no relatorio (os precos foram gravados normalmente): %s", error)
        return False


def lambda_handler(event, context, dry_run: bool = False):
    db = SupabaseClient(os.environ["SUPABASE_URL"], get_supabase_secret_key())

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

    report_sent = False
    if not dry_run and rows:
        report_sent = send_report(db)

    result = {"collected": len(rows), "errors": errors, "report_sent": report_sent}

    # Se TODOS falharam, algo estrutural quebrou (API mudou, bloqueio...): a execucao falha.
    if products and not rows:
        raise RuntimeError(f"Nenhum produto coletado: {json.dumps(errors)}")

    return result
