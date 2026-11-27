# Valores exibidos no fim do "terraform plan/apply".

output "aws_account_id" {
  description = "Conta AWS em que o Terraform esta operando. Confira antes de qualquer apply!"
  value       = data.aws_caller_identity.current.account_id
}

output "aws_region" {
  description = "Regiao em uso."
  value       = var.aws_region
}

output "sns_topic_arn" {
  description = "Topico SNS do relatorio (a Lambda publica aqui)."
  value       = aws_sns_topic.reports.arn
}

output "lambda_function_name" {
  description = "Nome da Lambda (para usar no aws lambda invoke)."
  value       = aws_lambda_function.collector.function_name
}
