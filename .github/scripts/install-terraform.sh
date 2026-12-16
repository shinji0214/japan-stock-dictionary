#!/usr/bin/env bash
# Terraform CLI を releases.hashicorp.com から入れ、SHA256 をこのファイルに書いた値と照合する。
# hashicorp/setup-terraform アクションは使わない(2026-12 の侵害で HashiCorp の GitHub リポジトリに
# 不正な PR が送られたため、HashiCorp 配布物への依存を最小にし、ハッシュを自分で固定する)。
# バージョンを上げるときは docs/site-infra.md の「バージョンの上げ方」を参照。
set -euo pipefail

TF_VERSION="1.17.2"
# terraform_1.17.2_SHA256SUMS の linux_amd64 の行(2026-11-11 公開版)
TF_SHA256="e6f16b2f0b137ee5729caa8c4e79a3bae4ee261acd198a1fcfa8584a6296605b"

ZIP="terraform_${TF_VERSION}_linux_amd64.zip"
TMP="$(mktemp -d)"
curl -sSfL -o "${TMP}/${ZIP}" "https://releases.hashicorp.com/terraform/${TF_VERSION}/${ZIP}"
echo "${TF_SHA256}  ${TMP}/${ZIP}" | sha256sum -c -
unzip -q "${TMP}/${ZIP}" -d "${TMP}/bin"
sudo install -m 0755 "${TMP}/bin/terraform" /usr/local/bin/terraform
terraform version
