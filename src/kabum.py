"""Coleta (extract) e interpretacao (parse) dos dados de produto da Kabum.

Usamos DUAS APIs, porque cada uma tem uma peca que a outra nao tem
(ver notebooks/01_exploracao_kabum.ipynb, secoes 8 a 11):

  catalog/v2   -> precos normais E precos da oferta, separados; estoque; parcelas
  descricao/v1 -> o preco RISCADO do site (preco_antigo)

Nenhuma das duas e oficial nem documentada, por isso o codigo e defensivo:
tenta de novo em falhas temporarias e trata campos ausentes como None.
"""

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

CATALOG_URL = "https://servicespub.prod.api.aws.grupokabum.com.br/catalog/v2/products/{product_id}"
LEGACY_URL = "https://servicespub.prod.api.aws.grupokabum.com.br/descricao/v1/descricao/produto/{product_id}"

USER_AGENT = "Mozilla/5.0 (compatible; price-monitor/1.0)"
TIMEOUT_SECONDS = 15
MAX_ATTEMPTS = 3

# Campos guardados na coluna "raw". O JSON completo chega a 50 KB
# (descricao em HTML, fotos...); estes campos somam poucas centenas de bytes.
RAW_CATALOG_FIELDS = (
    "price",
    "old_price",
    "price_with_discount",
    "discount_percentage",
    "offer",
    "max_installment",
    "available",
    "stock",
    "is_marketplace",
)
RAW_LEGACY_FIELDS = (
    "preco_antigo",
    "preco",
    "preco_desconto",
    "preco_prime",
    "preco_desconto_prime",
)


# ---------------------------------------------------------------------
# EXTRACT
# ---------------------------------------------------------------------
def _get_json(url: str) -> dict:
    """GET com ate MAX_ATTEMPTS tentativas em falhas temporarias."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            # 4xx = erro do cliente (produto nao existe, bloqueio): nao adianta tentar de novo.
            if error.code < 500 or attempt == MAX_ATTEMPTS:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == MAX_ATTEMPTS:
                raise
        time.sleep(2 ** attempt)  # espera 2s, 4s... (backoff exponencial)

    raise RuntimeError("inalcancavel")


def fetch_catalog(product_id: int) -> dict:
    """API catalog/v2: precos normais, oferta, estoque."""
    return _get_json(CATALOG_URL.format(product_id=product_id))


def fetch_legacy(product_id: int) -> dict:
    """API descricao/v1: preco riscado (preco_antigo)."""
    return _get_json(LEGACY_URL.format(product_id=product_id))


# ---------------------------------------------------------------------
# TRANSFORM
# ---------------------------------------------------------------------
def _epoch_to_iso(value) -> str | None:
    """Converte timestamp Unix (segundos) para ISO 8601 em UTC."""
    if not value:
        return None
    return datetime.fromtimestamp(int(value), tz=timezone.utc).isoformat()


def parse_product(product_id: int, catalog: dict, legacy: dict | None) -> dict:
    """Junta as duas APIs em uma linha da tabela price_history.

    legacy pode ser None (se a API antiga falhar): a linha e gravada mesmo
    assim, so que sem o preco riscado. Melhor um dado incompleto do que nenhum.
    """
    attrs = catalog.get("attributes") or {}
    offer = attrs.get("offer") or {}  # None (sem oferta) vira {} para os .get() abaixo
    legacy = legacy or {}

    return {
        "product_id": product_id,
        "title": attrs.get("title"),

        # Preco riscado ("de R$ ...") - so existe na API antiga.
        # A API usa 0.0 quando o site NAO mostra preco riscado: gravamos null ("nao existe"),
        # nao 0 ("custa zero"), senao medias e minimos calculados depois saem errados.
        "reference_price": legacy.get("preco_antigo") or None,

        # Precos normais (o que o site mostra quando NAO ha oferta)
        "list_price": attrs.get("price"),                     # parcelado
        "cash_price": attrs.get("price_with_discount"),       # Pix

        # Precos da oferta (o que o site mostra quando HA oferta)
        "offer_list_price": offer.get("price"),               # parcelado
        "offer_cash_price": offer.get("price_with_discount"), # Pix

        "offer_name": offer.get("name"),
        "offer_starts_at": _epoch_to_iso(offer.get("starts_at")),
        "offer_ends_at": _epoch_to_iso(offer.get("ends_at")),
        "offer_quantity": offer.get("quantity_available"),

        "available": attrs.get("available"),
        "stock": attrs.get("stock"),
        "is_marketplace": attrs.get("is_marketplace"),
        "max_installment": attrs.get("max_installment"),

        "raw": {
            "catalog_v2": {field: attrs.get(field) for field in RAW_CATALOG_FIELDS},
            "descricao_v1": {field: legacy.get(field) for field in RAW_LEGACY_FIELDS},
        },
    }
