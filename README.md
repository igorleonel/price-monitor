# price-monitor

Monitor de preços da Kabum que guarda o **histórico** de cada produto e manda um **relatório por e-mail** a cada coleta, para responder à pergunta que o anúncio não responde: *esse desconto é de verdade?*

Roda sozinho na **AWS** (Lambda, EventBridge Scheduler, SNS, SSM), guarda os dados no **Supabase** (Postgres) e tem toda a infraestrutura descrita em **Terraform**.

![Arquitetura do price-monitor](docs/architecture.svg)

---

## Por que existe

Na Black Friday, um golpe comum é a **"metade do dobro"**: a loja sobe o preço semanas antes e depois anuncia um grande desconto em cima do preço inflado. Uma variação é **inflar o preço riscado** sem mexer no preço cobrado, só para o desconto parecer maior.

O Procon-SP recomenda comparar o preço da promoção com o **menor preço praticado nos últimos 60 dias**. Para isso, você precisa do histórico, e a loja não mostra o histórico. Este projeto coleta esse histórico.

## O que ele faz

1. **Coleta** os preços de uma lista de produtos **a cada 3 horas, todos os dias**. A frequência é configurável (veja [Escolher a frequência da coleta](#escolher-a-frequência-da-coleta)).
2. **Guarda** cada coleta no Postgres. Nada é sobrescrito: a tabela só recebe linhas novas.
3. **Compara** o preço de agora com três referências:

   | Pergunta | Compara com | Para quê |
   |---|---|---|
   | O preço mudou? | a coleta anterior | saber que algo aconteceu (🔔 no assunto do e-mail) |
   | Quanto de desconto a loja anuncia? | o **valor cheio** (preço riscado) | ver o desconto "de vitrine", e se o próprio riscado foi inflado |
   | Hoje é um bom dia para comprar? | o **menor preço registrado** em 60 dias | o critério do Procon: se já esteve mais barato, desconfie |

4. **Envia um relatório** por e-mail a cada execução, com Pix e parcelado separados, porque a loja anuncia os dois e eles mudam juntos.

Trecho real de um relatório (29/11/2026, 15h), depois que a oferta do iPhone voltou:

```
iPhone 18 Pro 256GB Prateado
🔻 BAIXOU 19,2% no Pix desde a coleta anterior (29/11 12:00)

Preço de hoje
   Pix:        R$ 9.699,00   (27,3% abaixo do valor cheio)
   Parcelado:  R$ 10.776,67   (19,2% abaixo do valor cheio)
   Valor cheio (riscado no site): R$ 13.332,22
   Histórico do valor cheio: sempre R$ 13.332,22 no período
   Oferta: OFERTAS KABUM, termina 01/12 10:00
   ...
Comparado com o menor preço registrado (3,7 dias de histórico)
   Pix:        menor R$ 9.399,99 em 27/11 15:00 → ⚠️ hoje está R$ 299,01 acima
   Parcelado:  menor R$ 10.444,43 em 27/11 15:00 → ⚠️ hoje está R$ 332,24 acima
```

O anúncio fala em "27,3% de desconto", mas dois dias antes o mesmo produto estava R$ 299 mais barato. O relatório põe as duas informações lado a lado.

---

## O que os dados mostraram na Black Friday 2026

A coleta começou em **25/11/2026**, dois dias antes da Black Friday, com três produtos. São poucos dias de dados, então **não dá para dizer se houve "metade do dobro"**: para isso seriam necessárias semanas de histórico antes do evento. Mesmo assim, os dados mostram coisas que o site não mostra:

**iPhone 18 Pro 256GB:**
- Menor preço do período: **R$ 9.399,99 no Pix**, às 15h do dia da Black Friday (27/11).
- Três horas depois, ainda **no dia da Black Friday**, já estava R$ 9.499,00.
- Na virada de 28 para 29/11 a oferta **sumiu**: o preço voltou a R$ 11.999,00 (+26,3%) e o riscado desapareceu do site.
- A oferta voltou na tarde de 29/11 por **R$ 9.699,00**, anunciando 27,3% de desconto, mas **R$ 299 acima** do menor preço que a própria loja tinha praticado dois dias antes.

**MacBook Air 13" M5 512GB:**
- A oferta **oscilou várias vezes**: sumia em uma coleta e voltava na seguinte (por exemplo, na manhã de 26/11 e às 9h de 28/11).
- O melhor preço **não foi na Black Friday**. Foi no **sábado seguinte (28/11)**: R$ 10.899,90 no Pix, contra R$ 10.959,99 na sexta.
- O prazo anunciado da oferta mudou mais de uma vez (01/12, depois 31/12, depois 01/12 de novo), e na tarde de 30/11 ela sumiu outra vez: o preço voltou a R$ 11.799,00.

**PS5 com leitor + Marvel's Wolverine:** R$ 4.999,00 durante todo o período, sem nenhuma oferta.

**Sobre o valor cheio:** nos três produtos, o riscado **não foi inflado** no período. Ele era sempre o preço parcelado sem oferta (R$ 12.420,00 no MacBook e R$ 13.332,22 no iPhone) e **só aparece enquanto há oferta**: quando ela some, o site deixa de mostrar o riscado.

**A lição:** o "menor preço" teve janelas curtas, de horas, e nem sempre caiu no dia da Black Friday. Quem olha o site uma vez só não percebe. Com o histórico, dá para perceber.

---

## Arquitetura

| Componente | Papel | Por que este |
|---|---|---|
| **EventBridge Scheduler** | Dispara a coleta no horário (cron com fuso `America/Sao_Paulo`) | Agendamento gerenciado, sem servidor ligado, com 2 novas tentativas se a invocação falhar |
| **AWS Lambda** (Python 3.13) | Coleta, grava, compara e monta o relatório | Roda ~15 s por execução; não faz sentido ter uma máquina ligada para isso |
| **SSM Parameter Store** | Guarda a chave do Supabase (`SecureString`) | O segredo não fica no código, nas variáveis da Lambda nem no state do Terraform |
| **Amazon SNS** | Entrega o relatório por e-mail | A Lambda só conhece o tópico: trocar ou acrescentar destinatários não mexe no código |
| **CloudWatch Logs** | Logs de cada execução | Retenção de 14 dias (o padrão da AWS é guardar para sempre) |
| **Supabase** (Postgres) | Histórico e as views de comparação | Postgres de verdade, com plano gratuito e API REST pronta |
| **Terraform** | Cria e versiona tudo o que está na AWS | Quem clonar o repositório recria o ambiente com um `terraform apply` |

### Uma execução, passo a passo

1. O **Scheduler** dispara a Lambda.
2. A Lambda lê a chave do Supabase no **SSM**, que entrega o valor já descriptografado.
3. Lê no Supabase a lista de produtos ativos e, para cada um, consulta **duas APIs** da Kabum, com 1 segundo de intervalo e até 3 tentativas com espera exponencial (2 s, 4 s) em falhas temporárias.
4. Grava todas as coletas em **uma** requisição e depois lê a view `price_latest_change`, que já traz as comparações prontas.
5. Monta o relatório e publica no **SNS**.
6. O SNS entrega o e-mail.

### Por que duas APIs da Kabum?

Nenhuma das duas tem tudo:

| | `catalog/v2` | `descricao/v1` |
|---|---|---|
| Preço normal (Pix e parcelado) | ✅ | ❌ (é sobrescrito pelo preço da oferta) |
| Preço da oferta, nome e prazo | ✅ | parcial |
| **Preço riscado** (valor cheio) | ❌ | ✅ (`preco_antigo`) |

A `catalog/v2` é obrigatória. A `descricao/v1` é opcional: se ela falhar, a coleta é gravada sem o riscado, em vez de perder o produto inteiro. A investigação que levou a essa decisão está no notebook [01_exploracao_kabum.ipynb](notebooks/01_exploracao_kabum.ipynb).

---

## Modelo de dados

```
products            1 linha por produto monitorado (dimensão)
price_history       1 linha por produto por coleta (fato, só acrescenta)
  └─ price_displayed        view: o preço que o site MOSTRAVA em cada coleta
       └─ price_latest_change   view: última coleta × anterior × menor de 60 dias × valor cheio
```

- **`price_history` guarda as camadas brutas**: preço normal, preço da oferta, riscado, estoque e um recorte do JSON original (`raw jsonb`). Assim, se a regra de negócio mudar, o histórico pode ser recalculado.
- **`price_displayed` aplica a regra do site**: se há oferta válida no momento da coleta, mostra o preço da oferta; senão, o preço normal.
- **`price_latest_change` usa funções de janela**: `lag()` para a coleta anterior, `min()` e `max()` numa janela `range between interval '60 days' preceding and current row`, e `row_number()` para ficar só com a mais recente.

O schema evolui por **migrações numeradas** em [`sql/`](sql/), de `001` a `007`. Uma migração aplicada não é editada: cada mudança vira um arquivo novo.

Outras escolhas:
- Dinheiro em `numeric(12,2)`, nunca `float`.
- Datas em `timestamptz`, guardadas em UTC e mostradas em horário de Brasília.
- RLS ligado em todas as tabelas, com permissões explícitas só para a `service_role`.
- Views com `security_invoker`.

---

## Como reproduzir

### Pré-requisitos

- Conta na **AWS**, com a **AWS CLI** configurada (`aws login` ou `aws configure`)
- Conta no **Supabase** (o plano gratuito basta)
- **Terraform** 1.10 ou mais recente
- **Python** 3.11 ou mais recente

### 1. Banco de dados (Supabase)

Crie um projeto e rode os arquivos de [`sql/`](sql/) **em ordem** (`001` → `007`) no SQL Editor.

Para escolher os produtos, edite o [`002_seed_products.sql`](sql/002_seed_products.sql). O ID é o número na URL do produto: `kabum.com.br/produto/`**`1014716`**`/...`

### 2. Rodar localmente

```bash
cp .env.example .env        # preencha SUPABASE_URL e SUPABASE_SECRET_KEY
python -m unittest -v       # 25 testes, sem acesso à internet
python scripts/run_local.py --dry-run   # coleta de verdade, sem gravar
python scripts/run_local.py             # coleta e grava; o relatório aparece no terminal
```

O código da Lambda usa só a biblioteca padrão do Python: não há `pip install` para rodar. O `requirements-dev.txt` é apenas para o notebook.

### 3. Guardar a chave no SSM

O segredo é criado **à mão**, fora do Terraform, para não ficar gravado no state:

```bash
aws ssm put-parameter \
  --name /price-monitor/supabase-secret-key \
  --type SecureString \
  --value "SUA_CHAVE_SECRETA_DO_SUPABASE"
```

> No Git Bash do Windows, coloque `MSYS_NO_PATHCONV=1` antes do comando. Sem isso, o `/price-monitor/...` é convertido em um caminho do Windows.

### 4. Subir a infraestrutura

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars   # preencha supabase_url e report_email
terraform init
terraform plan     # confira: só "to add" na primeira vez
terraform apply
```

Logo depois, chega um e-mail **"AWS Notification - Subscription Confirmation"**: clique em **Confirm subscription**. Até lá, o SNS não entrega nada. Essa confirmação existe para ninguém conseguir inscrever o e-mail de outra pessoa.

### 5. Testar

```bash
aws lambda invoke --function-name price-monitor resposta.json
cat resposta.json     # {"collected": 3, "errors": [], "report_sent": true}
```

### Escolher a frequência da coleta

Este projeto roda **a cada 3 horas**. Ao clonar, você escolhe a sua frequência pela variável `schedule_expression` no `terraform.tfvars`. O horário é interpretado no fuso de Brasília:

```hcl
schedule_expression = "cron(0 */3 * * ? *)"   # a cada 3 horas (como neste projeto)
schedule_expression = "cron(0 9 * * ? *)"     # uma vez por dia, às 9h (padrão se a variável não for definida)
schedule_expression = "rate(6 hours)"         # a cada 6 horas
```

Depois de mudar, rode `terraform apply`.

---

## Custos

Com 3 produtos e coleta a cada 3 horas (8 por dia, ~240 por mês), tudo fica dentro das cotas gratuitas. Os valores abaixo são da tabela pública da AWS em novembro de 2026; confira antes de usar.

| Serviço | Uso do projeto (mês) | Cota gratuita (mês) |
|---|---|---|
| Lambda | ~240 execuções de ~15 s, 128 MB | 1 milhão de requisições e 400 mil GB-s |
| EventBridge Scheduler | ~240 disparos | 14 milhões de invocações |
| SNS | ~240 e-mails | 1.000 e-mails |
| SSM Parameter Store | 1 parâmetro padrão | parâmetros padrão não são cobrados |
| CloudWatch Logs | poucos MB | 5 GB |
| Supabase | ~5 MB por ano de histórico | 500 MB de banco |

O limite que chega primeiro é o do **SNS**: com coleta a cada 3 horas, cabem até 4 destinatários de e-mail antes de passar dos 1.000 gratuitos.

---

## Limitações

- **Ainda não há 60 dias de histórico.** A coleta começou em 25/11/2026. Até o fim de janeiro de 2027, "menor preço registrado" significa menor **desde o início da coleta**, e o relatório mostra quantos dias de histórico existem. O projeto fica realmente útil para o Natal, para compras ao longo do ano e para a próxima Black Friday.
- **A API não é oficial.** É o JSON que o próprio site da Kabum usa. Não é documentada e pode mudar sem aviso. Se todos os produtos falharem, a execução termina com erro e aparece nos logs.
- **Uma foto por coleta.** Uma oferta que dura menos que o intervalo entre coletas pode passar despercebida, e as oscilações (oferta some e volta) geram um 🔔 a cada mudança.
- **Só a Kabum.** O pipeline foi escrito para essa loja; outra loja exige um novo módulo de coleta, no lugar do [`kabum.py`](src/kabum.py).
- **Planos gratuitos têm regras.** Projetos gratuitos do Supabase podem ser pausados por inatividade, e o plano gratuito de contas novas da AWS tem prazo. Confira as regras atuais de cada um.

## Próximos passos

- [ ] Consultas de análise em `sql/queries/`: evolução do preço, "está nesse preço desde quando?", quantas vezes a oferta oscilou
- [ ] Filtrar oscilações: só avisar se o preço novo se mantiver por 2 coletas
- [ ] Opção de relatório só quando há mudança (o modo atual envia a cada execução)
- [ ] Mais lojas

---

## Estrutura do repositório

```
price-monitor/
├── docs/
│   └── architecture.svg       # o diagrama acima
├── infra/                     # Terraform: Lambda, IAM, Scheduler, SNS, logs
├── notebooks/
│   └── 01_exploracao_kabum.ipynb   # como as APIs foram investigadas
├── scripts/
│   └── run_local.py           # roda o pipeline no seu computador
├── sql/                       # migrações 001 → 007 (tabelas, carga inicial e views)
├── src/                       # código da Lambda
│   ├── handler.py             #   orquestra: coleta → grava → compara → envia
│   ├── kabum.py               #   chamadas às APIs e parsing (com retry)
│   ├── storage.py             #   Supabase via REST (PostgREST)
│   └── alerts.py              #   monta o relatório (funções puras, sem rede)
└── tests/                     # testes com respostas reais gravadas (fixtures)
```

## Licença

[MIT](LICENSE): você pode usar, modificar e redistribuir o código, desde que mantenha o aviso de copyright.

## Uso responsável

Projeto pessoal e educacional, **sem relação com a Kabum**. A coleta é feita com baixa frequência (algumas requisições por dia, com 1 segundo de intervalo entre elas) e lê apenas informações públicas de preço. Os preços citados neste README são registros do período coletado e podem não refletir os valores atuais.
