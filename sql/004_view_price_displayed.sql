-- =====================================================================
-- price-monitor | 004_view_price_displayed.sql
-- View com os precos COMO O SITE MOSTRA em cada coleta.
--
-- A tabela price_history guarda todas as camadas de preco (dado bruto).
-- Esta view escolhe, para cada coleta, qual camada o consumidor viu:
--   com oferta  -> precos da oferta
--   sem oferta  -> precos normais
-- =====================================================================

create or replace view public.price_displayed
with (security_invoker = true)  -- a view respeita as permissoes/RLS de quem consulta
as
with base as (
    select
        h.id,
        h.product_id,
        p.name                                      as product_name,
        h.collected_at,
        h.offer_name,
        h.offer_ends_at,

        -- Ha oferta valida? Precisa existir E ainda estar no prazo no momento da coleta.
        (h.offer_cash_price is not null
            and (h.offer_ends_at is null or h.offer_ends_at > h.collected_at)) as has_offer,

        h.reference_price,
        h.list_price,
        h.cash_price,
        h.offer_list_price,
        h.offer_cash_price
    from public.price_history h
    join public.products p using (product_id)
)
select
    id,
    product_id,
    product_name,
    collected_at,
    has_offer,
    case when has_offer then offer_name end         as offer_name,
    case when has_offer then offer_ends_at end      as offer_ends_at,

    -- O que o site mostra
    reference_price                                                     as displayed_reference_price,     -- riscado
    case when has_offer then offer_list_price else list_price end       as displayed_installment_price,   -- parcelado
    case when has_offer then offer_cash_price else cash_price end       as displayed_cash_price,          -- Pix

    -- Desconto ANUNCIADO: quanto o site diz que voce economiza em relacao ao riscado
    round(100 * (reference_price - case when has_offer then offer_list_price else list_price end)
              / nullif(reference_price, 0), 1)                          as advertised_discount_installment_pct,
    round(100 * (reference_price - case when has_offer then offer_cash_price else cash_price end)
              / nullif(reference_price, 0), 1)                          as advertised_discount_cash_pct
from base;

comment on view public.price_displayed is
    'Precos como exibidos no site em cada coleta (oferta quando houver, senao preco normal) e o desconto anunciado sobre o preco riscado.';

grant select on public.price_displayed to service_role;
