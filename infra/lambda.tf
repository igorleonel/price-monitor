# =====================================================================
# Lambda que coleta os precos.
#   1. empacota src/ em um .zip
#   2. cria a "identidade" da Lambda (IAM role) com as permissoes minimas
#      (a permissao de publicar no SNS fica em sns.tf, junto do topico)
#   3. cria o grupo de logs com prazo de validade
#   4. cria a funcao
# =====================================================================

# ---------------------------------------------------------------------
# 1. Pacote: zipa a pasta src/ (handler.py, kabum.py, storage.py)
# ---------------------------------------------------------------------
data "archive_file" "lambda_zip" {
  type        = "zip"
  source_dir  = "${path.module}/../src"
  output_path = "${path.module}/build/lambda.zip" # build/ e *.zip estao no .gitignore
  excludes    = ["__pycache__"]
}

# ---------------------------------------------------------------------
# 2. Identidade (IAM role)
#    Uma role e um "cracha" que a Lambda veste ao rodar.
#    O cracha so abre as portas listadas nas policies abaixo.
# ---------------------------------------------------------------------

# Quem pode vestir o cracha: apenas o servico Lambda.
data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  name               = "${var.project_name}-lambda"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

# Porta 1: escrever logs no CloudWatch (policy pronta da AWS).
resource "aws_iam_role_policy_attachment" "lambda_logs" {
  role       = aws_iam_role.lambda.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# Porta 2: ler UM parametro especifico do SSM (e nenhum outro).
data "aws_iam_policy_document" "lambda_read_secret" {
  statement {
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter${var.supabase_secret_key_param}"]
  }
}

resource "aws_iam_role_policy" "lambda_read_secret" {
  name   = "read-supabase-secret"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda_read_secret.json
}

# ---------------------------------------------------------------------
# 3. Logs: sem isto, a AWS cria o grupo sozinha com retencao INFINITA
#    (os logs se acumulam para sempre). Aqui eles expiram em 14 dias.
# ---------------------------------------------------------------------
resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.project_name}"
  retention_in_days = 14
}

# ---------------------------------------------------------------------
# 4. A funcao
# ---------------------------------------------------------------------
resource "aws_lambda_function" "collector" {
  function_name = var.project_name
  description   = "Coleta precos da Kabum e grava no Supabase"

  filename         = data.archive_file.lambda_zip.output_path
  source_code_hash = data.archive_file.lambda_zip.output_base64sha256 # muda o codigo -> novo deploy

  runtime = "python3.13"
  handler = "handler.lambda_handler" # arquivo handler.py, funcao lambda_handler

  role        = aws_iam_role.lambda.arn
  timeout     = 120 # segundos; a coleta leva ~15s, sobra margem para retries
  memory_size = 128 # o minimo; o trabalho e quase todo esperar a rede

  environment {
    variables = {
      SUPABASE_URL              = var.supabase_url
      SUPABASE_SECRET_KEY_PARAM = var.supabase_secret_key_param # o NOME, nunca o valor
      SNS_TOPIC_ARN             = aws_sns_topic.reports.arn     # para onde vai o relatorio
    }
  }

  # Garante que o grupo de logs (com retencao) exista antes da primeira execucao.
  depends_on = [
    aws_cloudwatch_log_group.lambda,
    aws_iam_role_policy_attachment.lambda_logs,
  ]
}
