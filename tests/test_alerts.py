"""Testes da montagem do relatorio por e-mail.

As linhas usadas aqui sao baseadas em linhas reais da view price_latest_change
(coletas de 26/11/2026).

Rodar na raiz do repositorio:  python -m unittest -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import alerts  # noqa: E402

# Coleta das 9h: a oferta voltou e o preco caiu
MACBOOK_BAIXOU = {
    "product_name": 'MacBook Air 13" M5 512GB Estelar',
    "url": "https://www.kabum.com.br/produto/1014716",
    "collected_at": "2026-11-26T12:00:18.166469+00:00",
    "previous_collected_at": "2026-11-26T10:13:02+00:00",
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
    "lowest_installment_price_60d": 11536.83,
    "lowest_installment_price_60d_at": "2026-11-26T12:00:18.166469+00:00",
    "is_lowest_installment_60d": True,
    "history_days": 0.5,
    "advertised_discount_cash_pct": 11.8,
    "advertised_discount_installment_pct": 7.1,
    "previous_reference_price": 12420.0,
    "reference_changed": False,
    "lowest_reference_price_60d": 12420.0,
    "highest_reference_price_60d": 12420.0,
}

# Sem preco riscado e sem mudanca
PS5_PARADO = {
    "product_name": "PS5 com leitor + Marvel's Wolverine",
    "url": "https://www.kabum.com.br/produto/1081973",
    "collected_at": "2026-11-26T12:00:18.166469+00:00",
    "previous_collected_at": "2026-11-26T10:13:02+00:00",
    "has_offer": False,
    "displayed_reference_price": None,
    "previous_cash_price": 4999.0,
    "displayed_cash_price": 4999.0,
    "cash_change_pct": 0.0,
    "previous_installment_price": 4999.0,
    "displayed_installment_price": 4999.0,
    "installment_change_pct": 0.0,
    "price_changed": False,
    "lowest_cash_price_60d": 4999.0,
    "lowest_cash_price_60d_at": "2026-11-26T12:00:18.166469+00:00",
    "is_lowest_cash_60d": True,
    "lowest_installment_price_60d": 4999.0,
    "lowest_installment_price_60d_at": "2026-11-26T12:00:18.166469+00:00",
    "is_lowest_installment_60d": True,
    "history_days": 0.5,
    "advertised_discount_cash_pct": None,
    "advertised_discount_installment_pct": None,
    "previous_reference_price": None,
    "reference_changed": False,
    "lowest_reference_price_60d": None,
    "highest_reference_price_60d": None,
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


class BuildReportTest(unittest.TestCase):
    def test_sem_linhas_nao_gera_email(self):
        self.assertIsNone(alerts.build_report([]))

    def test_sem_mudanca_tambem_gera_relatorio(self):
        subject, body = alerts.build_report([PS5_PARADO])
        self.assertEqual(subject, "[price-monitor] Relatório 26/11 09:00 · sem mudanças")
        self.assertIn("Nenhum dos 1 produtos mudou", body)
        self.assertIn("➖ Sem mudança desde a coleta anterior (26/11 07:13)", body)

    def test_mudanca_em_destaque_no_assunto(self):
        subject, body = alerts.build_report([MACBOOK_BAIXOU, PS5_PARADO])
        self.assertIn("🔔 Mudança: MacBook", subject)
        self.assertIn("1 de 2 produtos teve mudança", body)
        self.assertIn("PS5", body)  # o produto parado tambem aparece no relatorio

    def test_varios_produtos_mudaram(self):
        outro = {**MACBOOK_BAIXOU, "product_name": "iPhone"}
        subject, _ = alerts.build_report([MACBOOK_BAIXOU, outro])
        self.assertIn("🔔 2 produtos mudaram", subject)

    def test_desconto_sobre_o_valor_cheio(self):
        _, body = alerts.build_report([MACBOOK_BAIXOU])
        self.assertIn("R$ 10.959,99   (11,8% abaixo do valor cheio)", body)
        self.assertIn("Valor cheio (riscado no site): R$ 12.420,00", body)
        self.assertIn("Oferta: OFERTAS KABUM, termina 01/12 10:00", body)

    def test_sem_preco_riscado(self):
        _, body = alerts.build_report([PS5_PARADO])
        self.assertIn("o site não mostra preço riscado", body)
        self.assertNotIn("abaixo do valor cheio", body)
        self.assertIn("Oferta: nenhuma no momento", body)

    def test_baixa_em_relacao_a_anterior(self):
        _, body = alerts.build_report([MACBOOK_BAIXOU])
        self.assertIn("🔻 BAIXOU 7,1% no Pix", body)
        self.assertIn("R$ 11.799,00 → R$ 10.959,99 (-7,1%)", body)
        self.assertIn("✅ hoje é o menor", body)

    def test_acima_do_menor(self):
        subiu = {**MACBOOK_BAIXOU,
                 "previous_cash_price": 10959.99, "displayed_cash_price": 11799.0, "cash_change_pct": 7.7,
                 "is_lowest_cash_60d": False, "lowest_cash_price_60d_at": "2026-11-26T00:47:35+00:00"}
        _, body = alerts.build_report([subiu])
        self.assertIn("🔺 SUBIU 7,7% no Pix", body)
        # 00:47 UTC do dia 26 = 21:47 do dia 25 em Brasilia; 11.799 - 10.959,99 = 839,01
        self.assertIn("menor R$ 10.959,99 em 25/11 21:47 → ⚠️ hoje está R$ 839,01 acima", body)

    def test_valor_cheio_estavel(self):
        _, body = alerts.build_report([MACBOOK_BAIXOU])
        self.assertIn("Histórico do valor cheio: sempre R$ 12.420,00 no período", body)

    def test_valor_cheio_inflado(self):
        # O exemplo do golpe: riscado era R$ 10, virou R$ 15; o Pix continua R$ 5.
        inflado = {**PS5_PARADO,
                   "displayed_reference_price": 15.0, "previous_reference_price": 10.0,
                   "reference_changed": True,
                   "lowest_reference_price_60d": 10.0, "highest_reference_price_60d": 15.0,
                   "previous_cash_price": 5.0, "displayed_cash_price": 5.0,
                   "advertised_discount_cash_pct": 66.7}
        subject, body = alerts.build_report([inflado])
        self.assertIn("🔔 Mudança", subject)  # mudar so o riscado tambem e mudanca
        self.assertIn("🏷️ O VALOR CHEIO mudou: R$ 10,00 → R$ 15,00", body)
        self.assertIn("⚠️ O valor cheio SUBIU: o menor já registrado foi R$ 10,00.", body)
        self.assertIn("o Pix de hoje tem 50,0% de desconto, não 66,7%.", body)


    def test_assunto_ascii_de_reserva(self):
        subject, _ = alerts.build_report([MACBOOK_BAIXOU])
        self.assertEqual(alerts.ascii_subject(subject),
                         '[price-monitor] (!) Mudanca: MacBook Air 13" M5 512GB Estelar - 26/11 09:00')
        self.assertEqual(alerts.ascii_subject("Relatório · sem mudanças"), "Relatorio - sem mudancas")

    def test_assunto_com_menos_de_100_caracteres(self):
        longo = {**MACBOOK_BAIXOU, "product_name": "X" * 200}
        subject, _ = alerts.build_report([longo])
        self.assertLess(len(subject), 100)

    def test_primeira_coleta(self):
        novo = {**PS5_PARADO, "previous_collected_at": None, "price_changed": False}
        _, body = alerts.build_report([novo])
        self.assertIn("🆕 Primeira coleta", body)
        self.assertNotIn("Comparado com a coleta anterior", body)


if __name__ == "__main__":
    unittest.main()
