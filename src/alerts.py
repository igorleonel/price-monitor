"""Monta o texto do e-mail de alerta a partir das linhas da view price_latest_change.

Este modulo e "puro": nao acessa banco, internet nem AWS. Recebe dicionarios
(as linhas da view) e devolve texto. Por isso e facil de testar.
"""

from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))  # o Brasil nao tem horario de verao desde 2019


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


def when(iso_timestamp) -> str:
    """'2026-11-26T12:00:18+00:00' -> '26/11 09:00' (horario de Brasilia)"""
    if not iso_timestamp:
        return "-"
    moment = datetime.fromisoformat(iso_timestamp).astimezone(BRASILIA)
    return moment.strftime("%d/%m %H:%M")


def days(value) -> str:
    """0.5 -> '0,5 dia'   |   12 -> '12,0 dias'"""
    number = float(value or 0)
    return f"{number:.1f}".replace(".", ",") + (" dia" if number < 2 else " dias")


# ---------------------------------------------------------------------
# Montagem do e-mail
# ---------------------------------------------------------------------
def describe_change(row: dict) -> str:
    """Bloco de texto de UM produto que mudou de preco."""
    change = row.get("cash_change_pct")
    if change is not None and float(change) < 0:
        headline = f"🔻 {row['product_name']} — baixou {pct(change)[1:]} no Pix"
    elif change is not None and float(change) > 0:
        headline = f"🔺 {row['product_name']} — subiu {pct(change)[1:]} no Pix"
    else:
        headline = f"🔁 {row['product_name']} — mudou o parcelado"

    lines = [
        headline,
        f"   Pix:        {brl(row.get('previous_cash_price'))} → {brl(row.get('displayed_cash_price'))} "
        f"({pct(row.get('cash_change_pct'))})",
        f"   Parcelado:  {brl(row.get('previous_installment_price'))} → {brl(row.get('displayed_installment_price'))} "
        f"({pct(row.get('installment_change_pct'))})",
    ]

    if row.get("displayed_reference_price"):
        lines.append(f"   Riscado no site: {brl(row['displayed_reference_price'])}")

    if row.get("has_offer"):
        lines.append(f"   Em oferta: {row.get('offer_name')} (termina {when(row.get('offer_ends_at'))})")
    else:
        lines.append("   Sem oferta no momento")

    # Comparacao com o menor preco do periodo (o criterio do Procon)
    history = days(row.get("history_days"))
    if row.get("is_lowest_cash_60d"):
        lines.append(f"   ✅ Menor Pix do período (histórico disponível: {history})")
    else:
        lines.append(
            f"   ⚠️ Não é o menor Pix do período: o menor foi {brl(row.get('lowest_cash_price_60d'))} "
            f"em {when(row.get('lowest_cash_price_60d_at'))} (histórico disponível: {history})"
        )

    if row.get("url"):
        lines.append(f"   {row['url']}")

    return "\n".join(lines)


def build_alert(rows: list[dict]) -> tuple[str, str] | None:
    """Recebe TODAS as linhas da view e devolve (assunto, corpo).

    Devolve None se nenhum produto mudou de preco: nesse caso, nao ha e-mail.
    """
    changed = [row for row in rows if row.get("price_changed")]
    if not changed:
        return None

    if len(changed) == 1:
        subject = f"[price-monitor] Preço mudou: {changed[0]['product_name']}"
    else:
        subject = f"[price-monitor] {len(changed)} produtos mudaram de preço"

    body = "\n\n".join(describe_change(row) for row in changed)
    body += (
        "\n\n—\n"
        "\"Menor do período\" = menor preço exibido nos últimos 60 dias (critério do Procon-SP).\n"
        "Enquanto o histórico for menor que 60 dias, a comparação vale só para o período coletado."
    )
    return subject[:100], body  # o SNS aceita no maximo 100 caracteres no assunto
