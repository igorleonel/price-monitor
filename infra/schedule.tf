# =====================================================================
# Agendamento: o EventBridge Scheduler dispara a Lambda sozinho.
# =====================================================================

# ---------------------------------------------------------------------
# Identidade do agendador: assim como a Lambda, ele tem o proprio "cracha".
# A unica permissao: invocar ESTA Lambda.
# ---------------------------------------------------------------------
data "aws_iam_policy_document" "scheduler_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${var.project_name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume_role.json
}

data "aws_iam_policy_document" "scheduler_invoke_lambda" {
  statement {
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.collector.arn]
  }
}

resource "aws_iam_role_policy" "scheduler_invoke_lambda" {
  name   = "invoke-collector"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler_invoke_lambda.json
}

# ---------------------------------------------------------------------
# O agendamento
# ---------------------------------------------------------------------
resource "aws_scheduler_schedule" "collector" {
  name        = "${var.project_name}-schedule"
  description = "Dispara a coleta de precos"

  schedule_expression          = var.schedule_expression
  schedule_expression_timezone = "America/Sao_Paulo" # o cron e interpretado no horario de Brasilia

  flexible_time_window {
    mode = "OFF" # dispara no horario exato (sem a "janela flexivel" da AWS)
  }

  target {
    arn      = aws_lambda_function.collector.arn
    role_arn = aws_iam_role.scheduler.arn

    retry_policy {
      maximum_retry_attempts = 2 # se a invocacao falhar, tenta mais 2 vezes
    }
  }
}
