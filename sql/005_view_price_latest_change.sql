-- =====================================================================
-- price-monitor | 005_view_price_latest_change.sql
-- Para cada produto, a coleta MAIS RECENTE com dois tipos de comparacao:
--
--   1. com a coleta ANTERIOR       -> "o preco mudou?"   (gatilho do alerta)
--   2. com o MENOR dos ultimos 60d -> "hoje e um bom dia?" (criterio do Procon)
--
-- A Lambda le esta view logo depois de gravar, para decidir se manda alerta.
--
-- Usa funcoes de janela (window functions):
--   lag()        -> pega o valor da linha anterior dentro do mesmo produto
--   min() over   -> menor valor dentro de uma janela de 60 dias
--   row_number() -> numera as coletas de cada produto (1 = mais recente)
-- =====================================================================

create or replace view public.price_latest_change
with (security_invoker = true)
as
with ranked as (
    select
        d.*,

        -- (1) Valores da coleta ANTERIOR do mesmo produto
        lag(d.collected_at)                over w as previous_collected_at,
        lag(d.displayed_installment_price) over w as previous_installment_price,
        lag(d.displayed_cash_price)        over w as previous_cash_price,

        -- (2) Menor preco exibido nos 60 dias que antecedem esta coleta (incluindo ela)
        min(d.displayed_installment_price) over w60 as lowest_installment_price_60d,
        min(d.displayed_cash_price)        over w60 as lowest_cash_price_60d,
        min(d.collected_at)                over w60 as first_collected_at_60d,  -- inicio do historico disponivel

        -- 1 = coleta mais recente do produto
        row_number() over (partition by d.product_id order by d.collected_at desc) as recency_rank
    from public.price_displayed d
    window
        -- todas as coletas do produto, em ordem cronologica
        w   as (partition by d.product_id order by d.collected_at),
        -- so as coletas dos ultimos 60 dias ate a linha atual
        w60 as (partition by d.product_id order by d.collected_at
                range between interval '60 days' preceding and current row)
)
select
    r.product_id,
    r.product_name,
    p.url,
    r.collected_at,
    r.previous_collected_at,
    r.has_offer,
    r.offer_name,
    r.offer_ends_at,
    r.displayed_reference_price,

    -- ---------- (1) comparacao com a coleta anterior ----------
    r.previous_installment_price,
    r.displayed_installment_price,
    r.previous_cash_price,
    r.displayed_cash_price,

    -- Variacao em % (negativo = ficou mais barato)
    round(100 * (r.displayed_installment_price - r.previous_installment_price)
              / nullif(r.previous_installment_price, 0), 1) as installment_change_pct,
    round(100 * (r.displayed_cash_price - r.previous_cash_price)
              / nullif(r.previous_cash_price, 0), 1)        as cash_change_pct,

    -- Mudou? So faz sentido se existir uma coleta anterior.
    -- "is distinct from" trata null corretamente (null = null e "igual"; "<>" daria null).
    (r.previous_collected_at is not null
        and (r.displayed_installment_price is distinct from r.previous_installment_price
             or r.displayed_cash_price     is distinct from r.previous_cash_price)) as price_changed,

    -- ---------- (2) comparacao com o menor preco dos ultimos 60 dias ----------
    r.lowest_installment_price_60d,
    low_inst.collected_at                                     as lowest_installment_price_60d_at,
    r.lowest_cash_price_60d,
    low_cash.collected_at                                     as lowest_cash_price_60d_at,

    -- Hoje e o menor (ou empata com o menor) do periodo?
    r.displayed_installment_price <= r.lowest_installment_price_60d as is_lowest_installment_60d,
    r.displayed_cash_price        <= r.lowest_cash_price_60d        as is_lowest_cash_60d,

    -- Quantos dias de historico existem de fato na janela (no comeco, bem menos que 60).
    -- Importante para nao vender "menor preco em 60 dias" com 2 dias de dados.
    round(extract(epoch from r.collected_at - r.first_collected_at_60d) / 86400, 1) as history_days
from ranked r
join public.products p using (product_id)

-- Quando ocorreu o menor preco (a ocorrencia mais recente, se ele se repetiu)
left join lateral (
    select h.collected_at
    from public.price_displayed h
    where h.product_id = r.product_id
      and h.displayed_cash_price = r.lowest_cash_price_60d
      and h.collected_at between r.collected_at - interval '60 days' and r.collected_at
    order by h.collected_at desc
    limit 1
) low_cash on true
left join lateral (
    select h.collected_at
    from public.price_displayed h
    where h.product_id = r.product_id
      and h.displayed_installment_price = r.lowest_installment_price_60d
      and h.collected_at between r.collected_at - interval '60 days' and r.collected_at
    order by h.collected_at desc
    limit 1
) low_inst on true

where r.recency_rank = 1;

comment on view public.price_latest_change is
    'Ultima coleta de cada produto comparada com a anterior (price_changed) e com o menor preco exibido dos ultimos 60 dias (is_lowest_*_60d).';

grant select on public.price_latest_change to service_role;
