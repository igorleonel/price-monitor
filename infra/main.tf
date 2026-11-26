# Configuracao do provider AWS.
# As credenciais NAO ficam aqui: o provider le as mesmas do AWS CLI (aws login).

provider "aws" {
  region = var.aws_region

  # Tags aplicadas automaticamente a TODOS os recursos criados.
  # Facilitam achar os recursos do projeto no console e na fatura.
  default_tags {
    tags = {
      Project   = var.project_name
      ManagedBy = "terraform"
    }
  }
}

# Data source: apenas CONSULTA quem esta autenticado. Nao cria nada.
# Equivale ao "aws sts get-caller-identity".
data "aws_caller_identity" "current" {}
