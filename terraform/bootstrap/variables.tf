variable "project" {
  description = "リソース名・タグの接頭辞(英小文字とハイフン)"
  type        = string
}

variable "region" {
  type    = string
  default = "ap-northeast-1"
}

variable "github_repo" {
  description = "<OWNER>/<REPO>"
  type        = string
}

variable "github_owner_id" {
  description = "オーナーの数値ID。gh api repos/<OWNER>/<REPO> --jq .owner.id。空なら従来形式の sub"
  type        = string
  default     = ""
}

variable "github_repo_id" {
  description = "リポジトリの数値ID。gh api repos/<OWNER>/<REPO> --jq .id"
  type        = string
  default     = ""
}

variable "apply_environment" {
  description = "apply/destroy ジョブの GitHub Environment 名(Required reviewers を設定)"
  type        = string
}

variable "create_github_oidc_provider" {
  description = "OIDC プロバイダを作るか。アカウントに既にあれば false(1アカウント1つ)"
  type        = bool
  default     = true
}
