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

variable "supabase_secret_key_param" {
  description = "NOME do parametro no SSM com a chave secreta do Supabase (criado a mao, fora do Terraform)."
  type        = string
  default     = "/price-monitor/supabase-secret-key"
}
