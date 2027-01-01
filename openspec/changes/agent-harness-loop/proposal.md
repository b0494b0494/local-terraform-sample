## Why
現在の構成は役割と手順を文章で定めただけで、守られたかを機械で判定できない。`scripts/verify.sh` は引数を打ち間違えても成功し、未実施の検査があっても終了コード 0 になる。検証コンテナには秘密ファイルを含むリポジトリ全体が渡る。マージ済みの修正にも不具合が残っている。

## What Changes
- Phase 0: マージ済みコードの不具合を直す
- Phase 1: 検証の合否を信頼できるようにする(終了コード、結果の JSON、秘密ファイルを渡さない)
- Phase 2: ハーネス(PreToolUse / Stop hook、権限の補強、CI との一致)
- Phase 3: 実行ループ(停止条件、状態の引き継ぎ、テスト弱体化の検出)
- Phase 4: 外側ループ(評価課題と、失敗から学びを戻す手順)
- **BREAKING** `verify.sh` は未実施の検査があると終了コード 2 になる

## Capabilities
### New Capabilities
- `service-exposure`: アプリを既定でクラスタ外に公開しない
- `login-protection`: ログイン試行の制限
- `agent-harness`: エージェントが動く環境の制約
- `verification-loop`: 合否判定と反復の停止条件

### Modified Capabilities
なし

## Impact
`scripts/`、`.claude/`、`tests/`、CI、`docker-compose.yml`、`modules/blue-green/`、`auth_pkg/`。
