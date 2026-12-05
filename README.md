# finBI

[金融分析を開く](https://kafka2306.github.io/finBI/)

| 分析 | 入力・出典 |
| --- | --- |
| [ETF比較](https://kafka2306.github.io/finBI/screener.html) | 同一基準日のCSV。最大20,000銘柄、8MB。ブラウザ内で絞り込み・比較・CSV出力 |
| [財務3表](https://kafka2306.github.io/finBI/statements.html) | fin-styler形式のMarkdown。表と3図をブラウザ内で自動表示 |
| [米国債利回り](https://kafka2306.github.io/finBI/#rates-desk) | [FRED DGS2](https://fred.stlouisfed.org/series/DGS2)・[DGS10](https://fred.stlouisfed.org/series/DGS10) の保存データ |
| [米ドルエクスポージャー](https://kafka2306.github.io/finBI/#fx-desk) | [investor2算定結果](https://kafka2306.github.io/investor2/artifacts/api/v1/portfolio/fx-overlay.json)。欠損時は表示しない |

CSV・Markdownは外部送信しない。入力仕様は各画面に記載する。

[MISSION](MISSION.md) · [実装契約](AGENTS.md) · [用語・データモデル](ontology/project.yaml) · [Issues](https://github.com/KAFKA2306/finBI/issues) · [公開状況](https://github.com/KAFKA2306/finBI/actions)
