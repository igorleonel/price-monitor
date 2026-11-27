# Valores configuraveis do projeto.
# Quem clonar o repositorio pode mudar sem editar o resto do codigo.

variable "aws_region" {
  description = "Regiao da AWS onde tudo sera criado. Na nova experiencia da AWS, precisa ser a regiao do projeto."
  type        = string
  default     = "us-east-2" # Ohio
}

variable "project_name" {
  description = "Prefixo usado no nome de todos os recursos."
  type        = string
  default     = "price-monitor"
}

variable "supabase_url" {
  description = "URL do projeto no Supabase (https://xxxx.supabase.co). Nao e segredo, mas e diferente para cada pessoa."
  type        = string
  # sem default: cada pessoa informa a sua no terraform.tfvars
}

variable "schedule_expression" {
  description = "Quando a coleta roda (horario de Brasilia). Formato cron da AWS: minuto hora dia-do-mes mes dia-da-semana ano."
  type        = string
  default     = "cron(0 9 * * ? *)" # todo dia as 9h

  # Exemplos:
  #   "cron(0 9 * * ? *)"     todo dia as 9h
  #   "cron(0 */3 * * ? *)"   a cada 3 horas (bom para a semana da Black Friday)
  #   "rate(6 hours)"         a cada 6 horas, contando a partir da criacao
}

variable "report_email" {
  description = "E-mail que recebe o relatorio de precos (assinatura do topico SNS)."
  type        = string
  # sem default: cada pessoa informa o seu no terraform.tfvars (que nao vai para o Git)
}

variable "supabase_secret_key_param" {
  description = "NOME do parametro no SSM com a chave secreta do Supabase (criado a mao, fora do Terraform)."
  type        = string
  default     = "/price-monitor/supabase-secret-key"
}
