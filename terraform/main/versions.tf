terraform {
  # バージョンは完全一致で固定する(2026-12 の HashiCorp の侵害を受けて。docs/site-infra.md 参照)
  required_version = "= 1.17.2"

  # bucket / key / region は init 時に -backend-config で渡す
  backend "s3" {}

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.74.0"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project   = var.project
      ManagedBy = "terraform"
      Stack     = "main"
    }
  }
}

variable "project" {
  type = string
}

variable "region" {
  type    = string
  default = "ap-northeast-1"
}
