-- =====================================================================
-- price-monitor | 007_latest_change_add_reference_history.sql
-- Acrescenta a price_latest_change o HISTORICO DO VALOR CHEIO (preco riscado).
--
-- Por que? Um golpe comum e inflar o riscado sem mudar o preco cobrado:
--   dia normal:     riscado R$ 10, Pix R$ 5  -> "50% de desconto"
--   Black Friday:   riscado R$ 15, Pix R$ 5  -> "67% de desconto!"
-- O preco pago e o mesmo; so o "desconto" cresceu. Para perceber isso,
-- e preciso comparar o riscado de hoje com os riscados ja registrados.
--
-- Colunas novas (no final, como exige o "create or replace view"):
--   previous_reference_price     -> riscado da coleta anterior
--   reference_changed            -> o riscado mudou desde a coleta anterior?
--   lowest_reference_price_60d   -> menor riscado registrado em 60 dias
--   highest_reference_price_60d  -> maior riscado registrado em 60 dias
--
-- O restante da view e identico a 006.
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

        -- (3) Historico do valor cheio (riscado). min/max ignoram null (coletas sem riscado).
        lag(d.displayed_reference_price)   over w   as previous_reference_price,
        min(d.displayed_reference_price)   over w60 as lowest_reference_price_60d,
        max(d.displayed_reference_price)   over w60 as highest_reference_price_60d,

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
    round(extract(epoch from r.collected_at - r.first_collected_at_60d) / 86400, 1) as history_days,

    -- ---------- (3) comparacao com o valor cheio (preco riscado) ----------
    -- Quanto o site diz que voce economiza. null quando nao ha preco riscado (ex.: PS5).
    -- Atencao: e o desconto que a LOJA anuncia; o historico (bloco 2) e que diz se e real.
    r.advertised_discount_installment_pct,
    r.advertised_discount_cash_pct,

    -- ---------- (4) historico do valor cheio ----------
    -- Se o riscado de hoje esta acima do menor riscado registrado, o "desconto"
    -- anunciado pode estar inflado: o site aumentou o preco de referencia.
    r.previous_reference_price,
    (r.previous_collected_at is not null
        and r.displayed_reference_price is distinct from r.previous_reference_price) as reference_changed,
    r.lowest_reference_price_60d,
    r.highest_reference_price_60d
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
    'Ultima coleta de cada produto comparada com a anterior (price_changed), com o menor preco exibido dos ultimos 60 dias (is_lowest_*_60d), com o preco riscado (advertised_discount_*_pct) e com o historico do riscado (*_reference_price_60d).';

grant select on public.price_latest_change to service_role;
