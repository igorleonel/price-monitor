# price-monitor

Monitor de preços da Kabum com histórico diário, construído na AWS (Lambda + EventBridge + SNS) e Supabase (Postgres), com a infraestrutura descrita em Terraform.

> 🚧 Em construção. Este README cresce a cada etapa do projeto.

## Por que existe

Na Black Friday, um golpe comum é a **"metade do dobro"**: a loja sobe o preço semanas antes e depois anuncia um grande desconto em cima do preço inflado. O Procon-SP recomenda calcular o desconto sobre o **menor preço dos últimos 60 dias**.

A única defesa é ter o histórico do preço. Este projeto coleta esse histórico.

## Limitações

- **O histórico começa no dia em que o projeto sobe.** Começando perto da Black Friday, não há 60 dias de dados para a comparação. O projeto é útil para o Natal, para compras ao longo do ano e para a próxima Black Friday.
- A fonte é a API JSON que o próprio site da Kabum usa. Ela **não é oficial nem documentada** e pode mudar sem aviso.

## Estrutura

```
price-monitor/
├── sql/      # schema do banco e carga inicial de produtos
├── src/      # código da Lambda (crawler)
├── infra/    # Terraform
└── tests/
```
