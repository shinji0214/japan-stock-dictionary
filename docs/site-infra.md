# 簡易サイトの構築・公開手順(S3 + CloudFront / Terraform / GitHub Actions)

調査結果をブラウザで見るための簡易サイトです。Astro で本格的なサイトにするまでのつなぎで、
トップページ(銘柄一覧と絞り込み)から各銘柄の詳細ページ(基本情報・時点ごとのスナップショット)へ移動できます。

インフラ構成図辞書(infra-architecture-dictionary)の簡易サイトと同じ仕組みを流用しています。

このファイルは手順書と勉強メモを兼ねます。実施して詰まった点は 📝 学習メモとして追記してください。

## 全体像

```mermaid
flowchart LR
  dev[main へ push] --> gha[GitHub Actions]
  gha -- "site/build.py で HTML 生成" --> gha
  gha -- "OIDC で一時的な権限を取得<br/>aws s3 sync" --> s3[(S3 バケット<br/>非公開)]
  gha -- キャッシュ削除 --> cf
  user[ブラウザ] -- HTTPS --> cf[CloudFront<br/>xxxx.cloudfront.net]
  cf -- "OAC(署名付きで読む)" --> s3
```

| ファイル | 役割 |
|---|---|
| `site/build.py` | `items/` を読んで `dist/` に HTML を生成する(Python)。`--check` でスキーマ検証だけ行う |
| `terraform/bootstrap/` | 最初に1回だけ手元PCから apply。state バケット・OIDC プロバイダ・Actions 用 IAM ロール3つ |
| `terraform/main/` | サイト本体。S3 バケット + CloudFront(OAC・index.html 読み替えの CloudFront Function) |
| `.github/workflows/terraform.yml` | 構築・削除(plan → 承認 → apply / destroy) |
| `.github/workflows/site.yml` | PR でスキーマ検証とサイト生成、main への push で S3 へ公開 |
| `.github/workflows/oidc-whoami.yml` | OIDC の接続確認(何も作らない) |

手元でサイトを確認するだけなら AWS は不要です。

```powershell
python -m venv .venv
.venv\Scripts\pip install -r site\requirements.txt
.venv\Scripts\python site\build.py
python -m http.server 8000 -d dist   # http://localhost:8000/ を開く
```

## なぜ Terraform か(AWS CDK との比較)

- **まとめて消せる**: どちらも `destroy` 一発で消せる点は同じ。
- **すでに使っている型がある**: Terraform + GitHub Actions(OIDC・承認付き apply/destroy)の手順を流用でき、覚えることが少ない。
- **書いたものがそのまま作られる**: CDK は TypeScript などから CloudFormation を生成する仕組みで、初学者には「何が作られるか」が一段見えにくい。Terraform は HCL に書いたリソースがそのまま作られる。
- **注意点**: 下の「バージョン固定」のとおり、2026年12月の HashiCorp の侵害を受けて、Terraform 本体とプロバイダの版を完全一致で固定している。

## 費用と片付け方(先に読む)

- **S3**: 数MB のファイルだけなので月1円未満。state バケットも同様。
- **CloudFront**: 常時無料枠(毎月 1TB の転送・1,000万リクエスト・CloudFront Functions 200万回)の範囲なら 0円。個人で見る程度なら超えない。
- **独自ドメイン・証明書・WAF は使っていない**ので追加費用なし。公開URLは `https://xxxx.cloudfront.net/`。
- **片付け**: Actions で `destroy`(S3 の中身ごと消える)→ 手元PCで `terraform/bootstrap` を `terraform destroy`。詳しくは末尾。

⚠️ このリポジトリは private ですが、公開したサイトは URL を知っている人なら誰でも見られます(CloudFront に認証はかけていません。検索エンジンには登録していません)。
Actions は private リポジトリだと無料枠が月2,000分です(サイト生成は1回1〜2分程度)。アカウントIDはログでマスクしていますが、ログに秘密情報を出さないでください。

## バージョン固定(2026-12 の HashiCorp の侵害への対応)

2026年12月5日に HashiCorp の CI からリリース用の鍵や Terraform Registry の同期トークンが盗まれたと報じられ、
12月9日には HCP Terraform への不正アクセスでサービスが停止しました(HCSEC-2026-64)。
報道時点で不正なリリースは見つかっていませんが、次の対策をとっています。

| 対策 | どこで |
|---|---|
| Terraform 本体を **1.17.2**(2026-11-11 公開)に完全一致で固定 | `required_version = "= 1.17.2"`、`.github/scripts/install-terraform.sh` |
| AWS プロバイダを **6.74.0**(2026-11-23 公開)に完全一致で固定 | `version = "= 6.74.0"` |
| 12月5日より前に公開された版だけを使う | 上の2つ(最新の 1.17.3 / 6.75.0 も 12/2・12/3 公開だが、余裕をもって1つ前にした) |
| Actions で入れる Terraform の zip を SHA256 で照合 | `install-terraform.sh`(ハッシュをファイルに直書き。`hashicorp/setup-terraform` は使わない) |
| プロバイダのハッシュを `.terraform.lock.hcl` に記録してコミット(Windows と Linux) | `terraform/*/.terraform.lock.hcl`。Actions は `init -lockfile=readonly` で、記録と違えば失敗する |
| Terraform は Dependabot の自動更新から外す | `.github/dependabot.yml` |

### 手元PCに入れる Terraform

<https://releases.hashicorp.com/terraform/1.17.2/> から `terraform_1.17.2_windows_amd64.zip` を取得し、ハッシュを確かめてから使います。

```powershell
Get-FileHash .\terraform_1.17.2_windows_amd64.zip -Algorithm SHA256
# 2244B7A379EA8C4B224A2EAB411B7288F41EF36316FCA27AE4B51B1CF2A53024 なら OK
# (同じフォルダの terraform_1.17.2_SHA256SUMS の windows_amd64 の行とも一致すること)
```

zip を展開した `terraform.exe` を PATH の通ったフォルダに置き、`terraform version` が `v1.17.2` になることを確認します。
winget や Chocolatey は最新版が入ることがあるので使いません。

### バージョンの上げ方(HashiCorp が収束を発表してから)

1. 新しい版が GitHub のタグ・CHANGELOG・HashiCorp の告知のすべてにあることを確認する(署名が正しいだけでは不十分)
2. `required_version` / `version` と `install-terraform.sh` の `TF_VERSION`・`TF_SHA256` を書き換える
3. 手元PCで各スタックのフォルダに入り
   `terraform providers lock -platform=windows_amd64 -platform=linux_amd64` を実行し、`.terraform.lock.hcl` の差分ごとコミット
4. Actions で `plan` を流し、意図しない差分が出ないことを確認する

## 構築手順

`<OWNER>` `<REPO>` は GitHub のオーナー名・リポジトリ名、`<PROFILE>` は `aws configure sso` で作ったプロファイル名です。
プロジェクト名(リソース名の接頭辞)は `stock-dict` にしています。

### 1. bootstrap を手元PCで apply(1回だけ)

state バケット・OIDC プロバイダ・IAM ロールを作ります。この3つは Actions 自身が使うので、Actions からは作れません。

```powershell
$env:AWS_PROFILE = "<PROFILE>"
aws sso login --profile <PROFILE>        # 切れていれば
aws sts get-caller-identity              # AWSReservedSSO_AdministratorAccess_... なら OK

gh api repos/<OWNER>/<REPO> --jq '{id, owner_id: .owner.id}'   # tfvars に入れる数値ID

cd terraform/bootstrap
copy terraform.tfvars.example terraform.tfvars   # <OWNER> などを埋める(tfvars は .gitignore 済み)
terraform init
terraform apply
```

- このリポジトリは 2026-07-15 以降の作成なので、OIDC トークンの `sub` は ID 付き形式です。`github_owner_id` と `github_repo_id` を必ず埋めます。
- **OIDC プロバイダはアカウントに1つだけ**。インフラ構成図辞書などで同じ AWS アカウントに作成済みのはずなので、`terraform.tfvars.example` は `create_github_oidc_provider = false` にしてあります。別アカウントで初めて作るときだけ `true` にします。
- 逆に、プロバイダを作ったプロジェクトの bootstrap を destroy すると、このリポジトリの Actions も止まります。

| ロール | 使う場面 | 入れる条件 | できること |
|---|---|---|---|
| `stock-dict-gha-plan` | plan・whoami | main ブランチのワークフロー | 読み取りだけ(ReadOnlyAccess) |
| `stock-dict-gha-apply` | apply・destroy | Environment `stock-dict-apply` の承認済みジョブ | `stock-dict-*` の S3 と CloudFront |
| `stock-dict-gha-deploy` | サイト公開 | main ブランチのワークフロー | サイト用バケットへの書き込みとキャッシュ削除だけ |

### 2. GitHub に登録

Secrets(アカウントIDを含むので Variables ではなく Secrets)。PowerShell では**パイプで渡さず** `--body` を使います(パイプだと先頭に BOM が付いて失敗する)。

```powershell
# terraform/bootstrap フォルダで
gh secret set TF_STATE_BUCKET     --body (terraform output -raw tf_state_bucket)
gh secret set AWS_PLAN_ROLE_ARN   --body (terraform output -raw plan_role_arn)
gh secret set AWS_APPLY_ROLE_ARN  --body (terraform output -raw apply_role_arn)
gh secret set AWS_DEPLOY_ROLE_ARN --body (terraform output -raw deploy_role_arn)
gh variable set PROJECT --body "stock-dict"
```

Environment(Settings → Environments → New environment → `stock-dict-apply`):

- Required reviewers: 自分
- Deployment branches and tags: Selected branches → `main` のみ

### 3. actions.lock を作る

```powershell
gh extension install github/gh-actions-lock   # 初回だけ
gh actions-lock                               # .github/workflows/actions.lock を生成 → コミット
```

### 4. 動作確認 → 構築 → 公開

1. Actions → **接続確認(OIDC whoami)** → Run workflow。`assumed-role/stock-dict-gha-plan/...` が出れば OK
2. **構築・削除(Terraform)** → stack `main` / action `plan` → サマリーで差分(S3 と CloudFront 関連で 8 件の追加)を確認
3. 同じく `apply` → 承認待ちで Approve。CloudFront の作成に数分かかる
4. **サイトの生成・公開** → Run workflow(以後は `items/` などを main に入れるたびに自動で公開)
5. ジョブサマリーの「公開URL」を開く

## うまくいかない時

| エラー | 原因と対処 |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | sub の不一致。whoami の `sub` と tfvars の ID・Environment 名を比べる。main 以外から実行していないか |
| `Could not load credentials from any providers` | Secrets 名の打ち間違い |
| `the current dependency lock file` / `checksums` 関連 | `.terraform.lock.hcl` と違うプロバイダを取ろうとした。版を変えたなら手順「バージョンの上げ方」の3 |
| `sha256sum: WARNING: 1 computed checksum did NOT match` | Terraform の zip が記録と違う。**使わずに止める**。版を変えたなら `TF_SHA256` の更新漏れ |
| `AccessDenied ... cloudfront:...` / `s3:...` | apply / deploy ロールの権限不足。bootstrap を直して手元PCで再 apply |
| サイト公開で「サイト用バケットがまだありません」 | 先に Terraform の apply が必要 |
| ページが古いまま | 公開ジョブがキャッシュを消している。数分待つか、ブラウザを再読み込み |

## 片付け

1. Actions → 構築・削除(Terraform) → `destroy` → Approve(CloudFront の無効化・削除に十数分かかる)
2. 手元PCで `terraform/bootstrap` を `terraform destroy`(state バケットは中身ごと消える)。
   OIDC プロバイダを他のプロジェクトでも使っているなら、先に `create_github_oidc_provider` の扱いを確認する
3. GitHub の Secrets・Variables・Environment を削除
