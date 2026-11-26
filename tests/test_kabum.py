"""Testes do parse dos JSONs da Kabum.

Usam amostras reais das duas APIs, coletadas no mesmo momento e salvas
em tests/fixtures (os testes nao acessam a internet).

Rodar na raiz do repositorio:  python -m unittest -v
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import kabum  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
PRODUCT_ID = 1072442  # iPhone 18 Pro 256GB


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class ParseProductTest(unittest.TestCase):
    def setUp(self):
        self.catalog = load("kabum_iphone_18_pro.json")
        self.legacy = load("kabum_iphone_18_pro_v1.json")

    def test_preco_riscado_vem_da_api_antiga(self):
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertEqual(row["reference_price"], 13332.22)

    def test_precos_normais_e_da_oferta_separados(self):
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertEqual(row["list_price"], 13332.22)        # parcelado sem oferta
        self.assertEqual(row["cash_price"], 11999.0)         # Pix sem oferta
        self.assertEqual(row["offer_list_price"], 10444.43)  # parcelado da oferta
        self.assertEqual(row["offer_cash_price"], 9399.99)   # Pix da oferta

    def test_as_duas_apis_concordam_no_preco_da_oferta(self):
        # Com oferta, a API antiga mostra em preco/preco_desconto os valores da oferta.
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertEqual(row["offer_list_price"], self.legacy["preco"])
        self.assertEqual(row["offer_cash_price"], self.legacy["preco_desconto"])

    def test_datas_da_oferta_em_utc(self):
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertEqual(row["offer_name"], "OFERTAS KABUM")
        self.assertEqual(row["offer_ends_at"], "2026-12-01T13:00:00+00:00")

    def test_produto_sem_oferta(self):
        self.catalog["attributes"]["offer"] = None
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertIsNone(row["offer_list_price"])
        self.assertIsNone(row["offer_cash_price"])
        self.assertIsNone(row["offer_ends_at"])
        self.assertEqual(row["cash_price"], 11999.0)  # o preco normal continua la

    def test_api_antiga_falhou(self):
        # Sem a descricao/v1, a linha ainda e gerada, so sem o preco riscado.
        row = kabum.parse_product(PRODUCT_ID, self.catalog, None)
        self.assertIsNone(row["reference_price"])
        self.assertEqual(row["cash_price"], 11999.0)

    def test_sem_preco_riscado_vira_null(self):
        # A API devolve preco_antigo = 0.0 quando o site nao mostra preco riscado.
        self.legacy["preco_antigo"] = 0.0
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertIsNone(row["reference_price"])
        self.assertEqual(row["raw"]["descricao_v1"]["preco_antigo"], 0.0)  # o raw guarda o original

    def test_raw_guarda_recorte_das_duas_apis(self):
        row = kabum.parse_product(PRODUCT_ID, self.catalog, self.legacy)
        self.assertEqual(set(row["raw"]), {"catalog_v2", "descricao_v1"})
        self.assertEqual(set(row["raw"]["catalog_v2"]), set(kabum.RAW_CATALOG_FIELDS))
        self.assertEqual(set(row["raw"]["descricao_v1"]), set(kabum.RAW_LEGACY_FIELDS))

    def test_json_vazio_nao_quebra(self):
        row = kabum.parse_product(PRODUCT_ID, {}, {})
        self.assertIsNone(row["list_price"])
        self.assertIsNone(row["reference_price"])


if __name__ == "__main__":
    unittest.main()
