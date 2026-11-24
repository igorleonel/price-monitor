-- =====================================================================
-- price-monitor | 001_schema.sql
-- Cria as tabelas do monitor de precos.
-- Rodar uma vez no SQL Editor do Supabase.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. products: O QUE monitorar (dimensao / cadastro)
--    Para monitorar um produto novo, basta inserir uma linha aqui.
--    Nao precisa mexer no codigo nem fazer deploy.
-- ---------------------------------------------------------------------
create table if not exists public.products (
    product_id  bigint      primary key,            -- ID da Kabum (o numero da URL)
    name        text        not null,               -- nome curto, para leitura humana
    url         text        not null,               -- link da pagina do produto
    active      boolean     not null default true,  -- false = para de coletar sem apagar o historico
    created_at  timestamptz not null default now()
);

comment on table public.products is
    'Cadastro dos produtos monitorados. A Lambda coleta apenas os produtos com active = true.';

-- ---------------------------------------------------------------------
-- 2. price_history: O QUE aconteceu (fato / historico)
--    Cada execucao da Lambda insere 1 linha por produto.
--    Nunca fazemos UPDATE aqui: o historico e "append-only".
-- ---------------------------------------------------------------------
create table if not exists public.price_history (
    id                bigint        generated always as identity primary key,
    product_id        bigint        not null references public.products (product_id),
    collected_at      timestamptz   not null default now(),  -- quando coletamos (UTC)

    title             text,                    -- titulo como estava na Kabum no momento

    -- Os tres "precos" da Kabum (ver Aula 1)
    list_price        numeric(12, 2),          -- price: preco "cheio" (base do parcelado)
    cash_price        numeric(12, 2),          -- price_with_discount: a vista no Pix
    offer_cash_price  numeric(12, 2),          -- offer.price_with_discount: oferta relampago (null se nao houver)

    -- Detalhes da oferta relampago, quando existir
    offer_name        text,
    offer_starts_at   timestamptz,
    offer_ends_at     timestamptz,
    offer_quantity    integer,                 -- unidades disponiveis na oferta

    -- Contexto da venda
    available         boolean,
    stock             integer,
    is_marketplace    boolean,                 -- true = vendido por lojista terceiro
    max_installment   text,                    -- ex.: "10x de R$ 1294,73"

    -- Recorte bruto do JSON com os campos de preco, para reprocessar no futuro
    raw               jsonb
);

comment on table public.price_history is
    'Historico de precos (append-only). 1 linha por produto por coleta.';

-- Indice para a consulta mais comum: "historico do produto X, do mais recente ao mais antigo"
create index if not exists idx_price_history_product_time
    on public.price_history (product_id, collected_at desc);

-- ---------------------------------------------------------------------
-- 3. Seguranca (principio do menor privilegio)
--    RLS ligado e sem policies = a chave publica (anon) nao le nem grava nada.
--    So a service_role (usada pela Lambda) recebe acesso, e apenas o necessario.
-- ---------------------------------------------------------------------
alter table public.products      enable row level security;
alter table public.price_history enable row level security;

grant select         on public.products      to service_role;  -- Lambda le a lista de produtos
grant select, insert on public.price_history to service_role;  -- Lambda grava e le (p/ comparar com o ultimo preco)
