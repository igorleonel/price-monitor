# =====================================================================
# Envio do relatorio por e-mail com o SNS (Simple Notification Service).
#
# Como o SNS funciona:
#   - Um TOPICO e uma "caixa de correio" com um endereco (ARN).
#   - ASSINATURAS dizem para onde vai o que chega no topico (e-mail, SMS, ...).
#   - A Lambda PUBLICA uma mensagem no topico; o SNS entrega a cada assinante.
#
# A Lambda nao sabe qual e o seu e-mail: ela so conhece o topico.
# Para trocar ou adicionar destinatarios, muda-se a assinatura, nao o codigo.
# =====================================================================

resource "aws_sns_topic" "reports" {
  name = "${var.project_name}-reports"
}

# Assinatura por e-mail. Depois do apply, a AWS manda um e-mail
# "AWS Notification - Subscription Confirmation": e preciso clicar em
# "Confirm subscription". Ate la, a assinatura fica "PendingConfirmation"
# e nada e entregue. (Isso impede que alguem inscreva o e-mail de terceiros.)
resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.reports.arn
  protocol  = "email"
  endpoint  = var.report_email
}

# Porta 3 da Lambda: publicar neste topico (e em nenhum outro).
data "aws_iam_policy_document" "lambda_publish_report" {
  statement {
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.reports.arn]
  }
}

resource "aws_iam_role_policy" "lambda_publish_report" {
  name   = "publish-report"
  role   = aws_iam_role.lambda.id
  policy = data.aws_iam_policy_document.lambda_publish_report.json
}
