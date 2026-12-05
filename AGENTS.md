# finBI 実装契約

目的は [MISSION](MISSION.md)、共通の作業規約は [Kafstyler](https://github.com/KAFKA2306/kafstyler/blob/main/AGENTS.md)。金融分析の品質は [CFA Institute Standard V(A)](https://www.cfainstitute.org/standards/professionals/code-ethics-standards/standards-of-practice-v-a) を参照する。

## データと計算

- 比較対象・基準日・期間・市場・単位・通貨・定義・出典を揃える。観測値、算定値、推計、仮定、解釈を区別する。欠損・古い値・出典の矛盾を隠さない。
- 利用者が出典と算定条件から同じ結果を再現できるようにする。年率換算方法、観測頻度、レバレッジ方式、バックテスト期間と必要な感応度を明示する。
- 欠損保有額をゼロにしない。実際のスワップを政策金利差で代用しない。日次・月次平均・四半期代理値を混同しない。推計・代理値は明示する。
- 既存の計算正本を再利用する。独自計算は表示・比較に必要なものだけ。FXは [investor2の仕様](https://github.com/KAFKA2306/investor2/blob/main/docs/specs/fx_overlay_contract.md) に従い、[算定結果](https://kafka2306.github.io/investor2/artifacts/api/v1/portfolio/fx-overlay.json) と状態をそのまま表示する。国債利回りの比較は `code/static_bi.py`、ETFの入力契約は `web/screener-core.mjs`。
- 金融Issueと `data/questions/catalog.v1.json` は要件の根拠であり、製品データではない。取引・調査エンジン・Issue管理・第二のデータ基盤を作らない。

## 表示

- [fin-styler](https://github.com/KAFKA2306/kafstyler/blob/main/skills/didactization/references/fin-styler.md) を金融表現の正本とする。全語彙を置換対象とし、原資料の定着語と通常の訳語を選ぶ。財務分析の3表・3図は同じ入力データから生成する。他の分析は指標に適した図を選ぶ。表示名とCSV・APIの識別子を分離する。
- 最初に対象・時点・結果・状態、次に比較、出典・条件を示す。重複する説明やナビゲーション、利用不能な画面を増やさない。サンプルを実績と表示しない。
- [design](https://github.com/KAFKA2306/design) を視覚表現の正本とする。 `design.config.json`・`design.lock.json`・`web/.kafka-design/` の採用版を使用し、`--k-*` トークンで実装する。同期は上流の `pnpm sync --consumer <consumer-path>` に従い、生成ファイルを手編集しない。

## 公開・運用

- 公開リポジトリとPagesに口座番号、取引明細、税務書類、認証情報、個人識別子、非公開残高を置かない。許諾済み公開データのみ公開し、非公開入力は利用者の環境に留める。取引・送金・申告・口座変更を実行しない。
- `main` を実装、[Issues](https://github.com/KAFKA2306/finBI/issues) を仕事、[Pages](https://kafka2306.github.io/finBI/) を公開先とする。既存のCI・公開経路を使い、変更の反映と実際の公開を区別する。安全・データ保全に必要な制御を維持する。
- 作業は目的に寄与する最小の変更に絞り、利用者が使える結果を残す。未取得・未実行・未公開を完了としない。
