-- =====================================================================
-- price-monitor | 002_seed_products.sql
-- Cadastra os produtos iniciais. Todos vendidos pela propria Kabum.
-- "on conflict do nothing" deixa o script seguro para rodar mais de uma vez.
-- =====================================================================

insert into public.products (product_id, name, url) values
    (1081973,
     'PS5 com leitor + Marvel''s Wolverine',
     'https://www.kabum.com.br/produto/1081973/console-sony-playstation-5-com-leitor-de-discos-jogo-marvels-wolverine-ps5'),
    (1072442,
     'iPhone 18 Pro 256GB Prateado',
     'https://www.kabum.com.br/produto/1072442/iphone-18-pro-apple-256gb-camera-de-48mp-a20-pro-tela-6-3-super-retina-xdr-prateado'),
    (1014716,
     'MacBook Air 13" M5 512GB Estelar',
     'https://www.kabum.com.br/produto/1014716/macbook-air-apple-13-chip-m5-cpu-de-10-nucleos-gpu-de-8-nucleos-neural-engine-de-16-nucleos-512gb-estelar-mdha4bz-a')
on conflict (product_id) do nothing;
