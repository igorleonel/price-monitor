"""Monta o relatorio por e-mail a partir das linhas da view price_latest_change.

Este modulo e "puro": nao acessa banco, internet nem AWS. Recebe dicionarios
(as linhas da view) e devolve texto. Por isso e facil de testar.

O relatorio e enviado a CADA execucao, mudando o preco ou nao. Quando algum
preco muda, isso aparece em destaque no assunto e no topo do e-mail.
"""

import unicodedata
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))  # o Brasil nao tem horario de verao desde 2019
SEPARATOR = "━" * 40


# ---------------------------------------------------------------------
# Formatacao no padrao brasileiro
# ---------------------------------------------------------------------
def brl(value) -> str:
    """12420.0 -> 'R$ 12.420,00'"""
    if value is None:
        return "-"
    text = f"{float(value):,.2f}"  # '12,420.00' (padrao americano)
    return "R$ " + text.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(value) -> str:
    """-7.1 -> '-7,1%'   |   7.7 -> '+7,7%'"""
    if value is None:
        return "-"
    return f"{float(value):+.1f}%".replace(".", ",")


def number(value) -> str:
    """11.8 -> '11,8' (sem sinal)"""
    return f"{float(value):.1f}".replace(".", ",")


def when(iso_timestamp) -> str:
    """'2026-11-26T12:00:18+00:00' -> '26/11 09:00' (horario de Brasilia)"""
    if not iso_timestamp:
        return "-"
    moment = datetime.fromisoformat(iso_timestamp).astimezone(BRASILIA)
    return moment.strftime("%d/%m %H:%M")


def days(value) -> str:
    """0.5 -> '0,5 dia'   |   12 -> '12,0 dias'"""
    amount = float(value or 0)
    return number(amount) + (" dia" if amount < 2 else " dias")


# ---------------------------------------------------------------------
# Blocos de um produto
# ---------------------------------------------------------------------
def has_change(row: dict) -> bool:
    """Mudou o preco cobrado OU o valor cheio (riscado) desde a coleta anterior?"""
    return bool(row.get("price_changed") or row.get("reference_changed"))


def _status_lines(row: dict) -> list[str]:
    """Primeiras linhas do produto: o que mudou desde a coleta anterior."""
    if not row.get("previous_collected_at"):
        return ["🆕 Primeira coleta deste produto"]
    since = when(row["previous_collected_at"])
    if not has_change(row):
        return [f"➖ Sem mudança desde a coleta anterior ({since})"]

    lines = []
    if row.get("price_changed"):
        change = row.get("cash_change_pct")
        if change is not None and float(change) < 0:
            lines.append(f"🔻 BAIXOU {pct(change)[1:]} no Pix desde a coleta anterior ({since})")
        elif change is not None and float(change) > 0:
            lines.append(f"🔺 SUBIU {pct(change)[1:]} no Pix desde a coleta anterior ({since})")
        else:
            lines.append(f"🔁 MUDOU o parcelado desde a coleta anterior ({since})")
    if row.get("reference_changed"):
        lines.append(f"🏷️ O VALOR CHEIO mudou: {brl(row.get('previous_reference_price'))} → "
                     f"{brl(row.get('displayed_reference_price'))} ({since})")
    return lines


def _reference_history_lines(row: dict) -> list[str]:
    """Como o valor cheio (riscado) se comportou no periodo.

    Se o riscado de hoje esta ACIMA do menor riscado registrado, o "desconto"
    anunciado pode estar inflado. Nesse caso, mostramos tambem o desconto
    calculado sobre o menor riscado (o desconto "honesto").
    """
    reference = row.get("displayed_reference_price")
    lowest = row.get("lowest_reference_price_60d")
    highest = row.get("highest_reference_price_60d")
    if lowest is None or highest is None:
        return []

    if float(reference) > float(lowest):
        cash = float(row.get("displayed_cash_price"))
        honest = 100 * (float(lowest) - cash) / float(lowest)
        return [
            f"   ⚠️ O valor cheio SUBIU: o menor já registrado foi {brl(lowest)}.",
            f"      Sobre ele, o Pix de hoje tem {number(honest)}% de desconto, "
            f"não {number(row.get('advertised_discount_cash_pct'))}%.",
        ]
    if float(lowest) == float(highest):
        return [f"   Histórico do valor cheio: sempre {brl(reference)} no período"]
    return [f"   Histórico do valor cheio: variou de {brl(lowest)} a {brl(highest)} no período"]


def _today_block(row: dict) -> list[str]:
    """Preco de hoje e o desconto anunciado em relacao ao valor cheio (riscado)."""
    reference = row.get("displayed_reference_price")

    def with_discount(price, discount) -> str:
        if reference and discount is not None:
            return f"{brl(price)}   ({number(discount)}% abaixo do valor cheio)"
        return brl(price)

    lines = [
        "Preço de hoje",
        f"   Pix:        {with_discount(row.get('displayed_cash_price'), row.get('advertised_discount_cash_pct'))}",
        f"   Parcelado:  {with_discount(row.get('displayed_installment_price'), row.get('advertised_discount_installment_pct'))}",
    ]
    if reference:
        lines.append(f"   Valor cheio (riscado no site): {brl(reference)}")
        lines.extend(_reference_history_lines(row))
    else:
        lines.append("   Valor cheio: o site não mostra preço riscado")

    if row.get("has_offer"):
        lines.append(f"   Oferta: {row.get('offer_name')}, termina {when(row.get('offer_ends_at'))}")
    else:
        lines.append("   Oferta: nenhuma no momento")
    return lines


def _previous_block(row: dict) -> list[str]:
    """Comparacao com a coleta anterior."""
    if not row.get("previous_collected_at"):
        return []
    return [
        "Comparado com a coleta anterior",
        f"   Pix:        {brl(row.get('previous_cash_price'))} → {brl(row.get('displayed_cash_price'))} "
        f"({pct(row.get('cash_change_pct'))})",
        f"   Parcelado:  {brl(row.get('previous_installment_price'))} → {brl(row.get('displayed_installment_price'))} "
        f"({pct(row.get('installment_change_pct'))})",
    ]


def _lowest_line(label: str, today, lowest, lowest_at, is_lowest) -> str:
    if is_lowest:
        return f"   {label} menor {brl(lowest)} → ✅ hoje é o menor"
    above = float(today) - float(lowest)
    return (f"   {label} menor {brl(lowest)} em {when(lowest_at)} → "
            f"⚠️ hoje está {brl(above)} acima")


def _lowest_block(row: dict) -> list[str]:
    """Comparacao com o menor preco registrado (criterio do Procon)."""
    return [
        f"Comparado com o menor preço registrado ({days(row.get('history_days'))} de histórico)",
        _lowest_line("Pix:       ", row.get("displayed_cash_price"), row.get("lowest_cash_price_60d"),
                     row.get("lowest_cash_price_60d_at"), row.get("is_lowest_cash_60d")),
        _lowest_line("Parcelado: ", row.get("displayed_installment_price"), row.get("lowest_installment_price_60d"),
                     row.get("lowest_installment_price_60d_at"), row.get("is_lowest_installment_60d")),
    ]


def describe_product(row: dict) -> str:
    """Bloco completo de UM produto."""
    sections = [
        [row["product_name"], *_status_lines(row)],
        _today_block(row),
        _previous_block(row),
        _lowest_block(row),
    ]
    if row.get("url"):
        sections.append([row["url"]])
    return "\n\n".join("\n".join(section) for section in sections if section)


# ---------------------------------------------------------------------
# Relatorio completo
# ---------------------------------------------------------------------
HOW_TO_READ = """Como ler este relatório
• Valor cheio: o preço riscado que a loja mostra. O desconto sobre ele é o que a LOJA anuncia.
  Se o valor cheio subiu em relação ao menor já registrado, o desconto pode estar inflado:
  o relatório mostra o desconto calculado sobre o menor valor cheio.
• Coleta anterior: a última vez que o robô olhou o preço. Serve para saber se algo mudou.
• Menor preço registrado: o mais barato que o robô já viu nos últimos 60 dias. É o critério
  do Procon-SP para saber se uma promoção é real. Se hoje não é o menor, desconfie do desconto.
• Histórico: a coleta começou em 25/11/2026. Enquanto houver menos de 60 dias de dados,
  "o menor" vale só para o período coletado."""


def build_report(rows: list[dict]) -> tuple[str, str] | None:
    """Recebe TODAS as linhas da view e devolve (assunto, corpo).

    Devolve None apenas se nao houver nenhuma linha (nada para relatar).
    """
    if not rows:
        return None

    changed = [row for row in rows if has_change(row)]
    # Horario da coleta mais recente. O max e feito no timestamp original (antes de
    # formatar): comparando o texto "dd/mm", "30/11" viria depois de "01/12".
    latest = max((row.get("collected_at") for row in rows if row.get("collected_at")),
                 key=datetime.fromisoformat, default=None)
    moment = when(latest)

    if not changed:
        subject = f"[price-monitor] Relatório {moment} · sem mudanças"
        summary = f"Nenhum dos {len(rows)} produtos mudou de preço desde a coleta anterior."
    elif len(changed) == 1:
        subject = f"[price-monitor] 🔔 Mudança: {changed[0]['product_name']} · {moment}"
        summary = f"1 de {len(rows)} produtos teve mudança: {changed[0]['product_name']}."
    else:
        subject = f"[price-monitor] 🔔 {len(changed)} produtos mudaram · {moment}"
        names = ", ".join(row["product_name"] for row in changed)
        summary = f"{len(changed)} de {len(rows)} produtos tiveram mudança: {names}."

    header = f"Relatório de preços da Kabum, {moment} (horário de Brasília)\n{summary}"
    products = "\n\n".join(f"{SEPARATOR}\n{describe_product(row)}" for row in rows)
    body = f"{header}\n\n{products}\n\n{SEPARATOR}\n{HOW_TO_READ}"
    return subject[:99], body  # o SNS exige assunto com MENOS de 100 caracteres


def ascii_subject(subject: str) -> str:
    """Versao do assunto so com ASCII, para o caso de o SNS recusar emoji/acentos.

    '🔔 Mudança: MacBook · 26/11 09:00' -> '(!) Mudanca: MacBook - 26/11 09:00'
    """
    text = subject.replace("🔔", "(!)").replace("·", "-")
    # NFKD separa a letra do acento ("ç" -> "c" + cedilha); o encode descarta o que nao e ASCII.
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(text.split())[:99]
