-- =====================================================================
-- price-monitor | 003_add_reference_and_offer_list_price.sql
-- Adiciona os dois precos descobertos na exploracao (notebook 01):
--   reference_price  : o preco RISCADO do site ("de R$ ...")
--   offer_list_price : o PARCELADO da oferta relampago
-- =====================================================================

alter table public.price_history
    add column if not exists reference_price  numeric(12, 2),  -- descricao/v1 -> preco_antigo
    add column if not exists offer_list_price numeric(12, 2);  -- catalog/v2   -> offer.price

comment on column public.price_history.reference_price  is
    'Preco riscado exibido no site ("de R$ ..."). Fonte: descricao/v1 preco_antigo. Pode ser maior que o preco real.';
comment on column public.price_history.offer_list_price is
    'Preco parcelado da oferta relampago. Fonte: catalog/v2 offer.price. Null quando nao ha oferta.';
