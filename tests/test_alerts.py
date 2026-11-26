"""Testes da montagem do e-mail.

As linhas usadas aqui sao copias reais da view price_latest_change
(coleta de 26/11/2026 as 9h).

Rodar na raiz do repositorio:  python -m unittest -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import alerts  # noqa: E402

MACBOOK_BAIXOU = {
    "product_name": 'MacBook Air 13" M5 512GB Estelar',
    "url": "https://www.kabum.com.br/produto/1014716",
    "has_offer": True,
    "offer_name": "OFERTAS KABUM",
    "offer_ends_at": "2026-12-01T13:00:00+00:00",
    "displayed_reference_price": 12420.0,
    "previous_cash_price": 11799.0,
    "displayed_cash_price": 10959.99,
    "cash_change_pct": -7.1,
    "previous_installment_price": 12420.0,
    "displayed_installment_price": 11536.83,
    "installment_change_pct": -7.1,
    "price_changed": True,
    "lowest_cash_price_60d": 10959.99,
    "lowest_cash_price_60d_at": "2026-11-26T12:00:18.166469+00:00",
    "is_lowest_cash_60d": True,
    "history_days": 0.5,
}

IPHONE_PARADO = {
    "product_name": "iPhone 18 Pro 256GB Prateado",
    "price_changed": False,
}


class FormatacaoTest(unittest.TestCase):
    def test_reais(self):
        self.assertEqual(alerts.brl(12420.0), "R$ 12.420,00")
        self.assertEqual(alerts.brl(9399.99), "R$ 9.399,99")
        self.assertEqual(alerts.brl(None), "-")

    def test_percentual_com_sinal(self):
        self.assertEqual(alerts.pct(-7.1), "-7,1%")
        self.assertEqual(alerts.pct(7.7), "+7,7%")

    def test_horario_em_brasilia(self):
        # 12:00 UTC = 09:00 em Brasilia
        self.assertEqual(alerts.when("2026-11-26T12:00:18.166469+00:00"), "26/11 09:00")


class BuildAlertTest(unittest.TestCase):
    def test_sem_mudanca_nao_gera_email(self):
        self.assertIsNone(alerts.build_alert([IPHONE_PARADO]))

    def test_so_produtos_que_mudaram_entram(self):
        subject, body = alerts.build_alert([MACBOOK_BAIXOU, IPHONE_PARADO])
        self.assertIn("MacBook", subject)
        self.assertIn("MacBook", body)
        self.assertNotIn("iPhone", body)

    def test_texto_de_baixa(self):
        _, body = alerts.build_alert([MACBOOK_BAIXOU])
        self.assertIn("baixou 7,1% no Pix", body)
        self.assertIn("R$ 11.799,00 → R$ 10.959,99", body)
        self.assertIn("✅ Menor Pix do período", body)

    def test_nao_e_o_menor(self):
        subiu = {**MACBOOK_BAIXOU,
                 "previous_cash_price": 10959.99, "displayed_cash_price": 11799.0, "cash_change_pct": 7.7,
                 "has_offer": False, "is_lowest_cash_60d": False,
                 "lowest_cash_price_60d_at": "2026-11-26T00:47:35+00:00"}
        _, body = alerts.build_alert([subiu])
        self.assertIn("subiu 7,7% no Pix", body)
        self.assertIn("Não é o menor Pix", body)
        self.assertIn("25/11 21:47", body)  # 00:47 UTC do dia 26 = 21:47 do dia 25 em Brasilia
        self.assertIn("Sem oferta", body)

    def test_varios_produtos_no_assunto(self):
        outro = {**MACBOOK_BAIXOU, "product_name": "PS5"}
        subject, _ = alerts.build_alert([MACBOOK_BAIXOU, outro])
        self.assertEqual(subject, "[price-monitor] 2 produtos mudaram de preço")


if __name__ == "__main__":
    unittest.main()
