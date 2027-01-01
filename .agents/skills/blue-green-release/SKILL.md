---
name: blue-green-release
description: Blue/Green の切り替えやロールバックを手伝うときに使う。クラスタを変更するので、実行前に必ず承認を取る。
---

1. 現在の状態を確認する: `terraform -chdir=terraform output -raw active_environment`、`kubectl get deploy,svc -n sample-app`
2. 切り替え先の Pod がすべて Ready であることを確認する。
3. 切り替え先、影響、戻し方をユーザーに示し、承認を得る。
4. `scripts/blue-green-switch.sh`(戻すときは `scripts/blue-green-rollback.sh`)。確認プロンプトに代理で `yes` を入力しない。
5. `kubectl get svc sample-app-main -n sample-app -o jsonpath='{.spec.selector}'` で反映を確認する。

切り替え先は `-var active_environment=...` で渡すだけなので、`terraform.tfvars` も同じ値にしないと次の apply で戻る。
