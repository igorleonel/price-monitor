# Versoes exigidas do Terraform e dos providers.
# Fixar versoes evita que uma atualizacao automatica quebre o projeto.

terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws" # de onde baixar o provider (registry.terraform.io)
      version = "~> 6.0"        # qualquer 6.x, mas nunca 7.0 (que pode ter mudancas incompativeis)
    }
    archive = {
      source  = "hashicorp/archive" # gera o .zip com o codigo da Lambda
      version = "~> 2.7"
    }
  }
}
