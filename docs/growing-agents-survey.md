# 育つ agent の先行例の調べ

調べた日: 2026-12-12。

目的は、AI の coding agent を時間をかけて育てる仕組みの穴を探す事。育てるとは、永続の記憶、学んだ決まり、育つ skill、会話をまたぐ知識。

一次を読んだ物と、読まずに知識で書いた物を分ける。表の「確かさ」列で示す。
- 読 = 一次の文書か論文を今日読んだ。
- 検 = 検索結果の要旨だけ。二次の記事を含む。
- 記 = 記憶で書いた。一次を読んでいない。使う前に確かめる。

## 表

| 物 | (a) 育つ物 | (b) 書く人 | (c) 読み戻し | (d) 古い物の始末 | (e) 効きの測り | 確かさ |
|---|---|---|---|---|---|---|
| CLAUDE.md / AGENTS.md | 決まり | 人 | 毎回全部。200 行以下を勧める。長いと従う率が落ちる | 人が見直す。`/doctor prompt-audit` で古い物と食い違いを探す | 無し | 読 |
| 自動メモ MEMORY.md | 学びと好み | agent | 先頭 200 行か 25KB を毎回。詳細は話題別の札を必要時に読む | 近づくと「短く、統合、古い物を落とせ」と促す。実行は agent | 無し | 読 |
| サブエージェント `memory:` | 役ごとの記憶 | 役自身 | 役の MEMORY.md の先頭 200 行か 25KB | 溢れたら役が整理 | 無し | 読（既存の prior-art.md の引用） |
| skills | 手順 | 人。agent も書ける | 説明文だけ常時。本文は呼ばれた時 | 人。`skill-health` `skill-stocktake` は ECC 側 | 無し（ECC の skill-comply は従い方を見る） | 読 |
| Agent Teams | 役ではなく共有の仕事表と mailbox | lead と teammate | 表を polling | 会話の終わりで消える。resume で戻らない | 無し | 読（prior-art.md 経由）と検 |
| ECC continuous-learning v1 | 学んだ skill | agent（Stop hook） | `~/.claude/skills/learned/` に置かれ skill として | 人が見直す。自動は無い | 無し | 読 |
| ECC continuous-learning-v2 | 本能（atomic な行動。確信度 0.3〜0.9） | 背景の Haiku が観察から | 確信度つきで引く。project と global の二層 | 確信度が下がる（矛盾の証拠）。`/prune` は 30 日たった未昇格を消す。`/promote` は 2 project 以上で global へ | 無し。確信度は自己申告 | 読 |
| ECC `/evolve` `/learn-eval` | 本能を束ねて command / skill / agent に。learn-eval は保存前の自己採点 | agent。人が承認 | 生成した物は通常の skill 等 | 人 | 自己採点のみ | 読 |
| gstack | 学び（`learnings.jsonl`） | agent が skill の終わりに | 次の会話で自動で出す | `/learn` で見る、探す、刈る、出す | 無し | 検 |
| BMAD | 役の束と文書（PRD、設計） | 人と agent | 文書を渡す | 人 | 無し | 記 |
| Cline Memory Bank | 6 つの md（brief、context、patterns、tech、active、progress） | agent が「update memory bank」で | 会話の頭で全部読む決まり | 人。active と progress だけが動く | 無し | 読（文書） |
| Cursor Rules / Memories | Memories は会話から作る規則 | agent（確認つき） | 常時か説明で | Memories は 2.1（2025-11）で廃止。Rules へ移す | 無し | 検 |
| Windsurf Memories | 作業場ごとの記憶 | agent（無料枠） | 関係ありそうな時に引く | 自動の期限は無い | 無し | 読（文書） |
| Devin Knowledge | 手順と事実。引き金の説明つき | 人。Devin が提案 | 引き金に合えば引く。pin で常時 | 人。Skills へ置換中 | 無し | 読（文書） |
| claude-mem | 圧縮した観察（SQLite） | agent（hook で毎回、背景の圧縮） | 検索、年表、詳細の三段で引く | 弱い。要約は損失がある | 作者の主張は 10 倍の節約。測りは二次 | 検 |
| Letta / MemGPT | 核の記憶ブロックと外の書庫 | agent 自身が道具で。眠り役も | 核は常時、書庫は検索 | agent が書きかえる | Letta の skill 学習は Terminal Bench 2.0 で測る。Letta Dream は FrontierMemory 15 題 | 読と検 |
| mem0 | 抽出した事実 | LLM が自動 | 検索 | 自動の衝突解決（消す） | 論文は LLM 採点で比べる | 検 |
| Codex AGENTS.md | 決まり | 人 | 階層で全部 | 人 | 無し | 記 |
| Voyager（2023-05） | コードの skill 書庫 | agent | 埋め込みで引く | 書庫に足すだけ。直しは再実行で | Minecraft の到達で測る | 記 |
| Reflexion（2023-03） | 失敗の言葉の反省 | agent | 次の試行に入れる | 窓の長さで切る | 課題の成功率 | 記 |
| ACE（2025-10） | 戦術書（項目） | 生成、反省、編集の三役 | 全部入れる | 項目の増分更新。重なりは統合 | AppWorld で +10.6% と主張 | 検 |
| Dynamic Cheatsheet（2025-04） | 短い要約表 | 模型自身 | 毎回入れる | 模型が削る | 数題で大きく伸びる（24 の遊びで約 10% から 99%） | 検 |
| SICA（2025-04）と DGM（2025-05） | agent 自身のコード | agent | 改版を使う | 古い版も書庫に残す（DGM） | SWE-bench で 17% から 53%、20% から 50% | 検 |

## 物ごとの短い注

### Claude Code の組み込み
出どころ: [How Claude remembers your project](https://code.claude.com/docs/en/memory)（2026-12-12 に読んだ）。
- 決まりは「文脈であって強制ではない」と文書自身が言う。矛盾すると任意に一方を選ぶ。
- 自動メモは上限に近づくと促すだけ。誰が消すかは決まっていない。
- 文書の不満の先頭は「指示が長いと従う率が落ちる」。

### ECC の学習系
出どころ: `~/.claude/plugins/cache/everything-claude-code/everything-claude-code/1.10.0/`（skills と commands を読んだ）。
- v1 の自認: skill は 5 割から 8 割しか発火しない。だから v2 は hook で観察する。
- v2 は、本能に確信度を付ける。上げ下げの条件はあるが、実際に効いたかを測る所は無い。
- 古い物の始末は `/prune` が 30 日の期限で消すだけ。昇格済みの物には期限が無い。
- learn-eval は自己採点。外の目は入らない。

### 研究
- AGENTS.md の評価（[Gloaguen ほか、2026-02、ICLR 2026](https://arxiv.org/html/2602.11988)）。context file は成功率を上げず（初版は下げた）、費用を 20% 以上上げた。人が書いた物は少し効く。最小の要件だけ書けと言う。
- SkillsBench（[2026-02](https://arxiv.org/abs/2602.12670)）。人が整えた skill は +16.2 点。agent が自分で作った skill は平均 -1.3 点で効かない。ただし冷たい始め（試す前に書く）の設定で、別の論文がそこを突いている。一つの未査読の測りに頼る点も注意。
- ACE（[arXiv 2510.04618](https://arxiv.org/html/2510.04618v2)、ICLR 2026）。「要約への書き直しは短く痩せる（brevity bias）と、繰り返すと中身が崩れる（context collapse）」と名指しした。だから増分更新する。
- SICA（[2504.15228](https://arxiv.org/pdf/2504.15228)）。自己の改良は進むが、初期の弱い提案が後を悪くする道依存がある。測りが SWE-bench の点だけなのが限界。
- 注意: 2026-09 の論文（arXiv 2609.17817、題だけ見た）が、自己書き換えする agent の測りを汚して仕込む攻撃を扱う。読んでいない。

### 他の道具
- Cursor。Memories は 2025-07（0.51）に出て 2025-11（2.1）に廃止。公式の更新記録は見つからず、forum の職員の返答による（[forum](https://forum.cursor.com/t/are-my-memories-gone/144057)）。消した後も記憶が見えない所で効き続ける不満がある。
- Windsurf。[文書](https://docs.windsurf.com/windsurf/cascade/memories.md)は、記憶は作業場ごとで repo に入らず、共有したいなら Rules か AGENTS.md に書けと言う。自動の期限は無い（二次の記事）。
- Devin。[文書](https://docs.devin.ai/onboard-devin/knowledge)。引き金の書き方で効きが決まる。Knowledge は Skills に置きかわり中。
- mem0。[論文 2504.19413](https://arxiv.org/html/2504.19413v1)は自社の比べ。個人の監査で「10,134 件のうち 97.8% が屑」の主張がある（[mem0-vigil](https://github.kxpsado.workers.dev/jamebobob/mem0-vigil)。一人の自己申告で、元の issue は読めていない）。自動の衝突解決が要る記憶を黙って消す、という記事もある。
- claude-mem。圧縮の呼び出しが毎回かかる費用の指摘（[HackerNoon](https://hackernoon.com/claude-mem-tested-perfect-recall-but-at-a-cost-of-5200-tokens-per-request)、二次）。
- Cline Memory Bank。[文書](https://docs.cline.bot/best-practices/memory-bank)は、毎回全部読むので小さく保てと言う。「update memory bank」は全ファイルの見直しを強いる。失敗の報告までは調べていない。
- gstack。学びは jsonl に溜まり、`/learn` で刈れる。出どころは二次の写しのみ。
- Letta。[blog](https://www.letta.com/blog/skill-learning/)。skill 学習は研究の試作。FrontierMemory は 15 題で一回ずつ。一題で約 6.7 点動くと報告自身が警告。
- Agent Teams の不満（[claudeissues.com](https://claudeissues.com/issue/23629-agent-teams-taskupdate-status-not-synced-between-team-and-session-task-lists)など）。resume で teammate が戻らない。task 状態の遅れ。実験機能のまま。
- Voyager、Reflexion、BMAD、Codex は、今日は一次を読んでいない。使うなら先に読む。

## 穴

読んだ全部に共通する欠けを挙げる。

1. 育った分が効いたかを測る物が、ほぼ無い。研究は自分の標準課題で測るが、道具は測らない。ECC の確信度は自己申告。
2. 書く人と測る人が同じ。agent が書き、agent が採点する。外の目は無い。
3. 古い物の消し方が弱い。期限で消すか、溢れたら整理を促すか、人の見直し。「後から間違いと分かった」を拾う道が薄い。mem0 の自動統合は、逆に要る物を消す。
4. 全部読み込みは、増えるほど従う率が落ちる。引く方式は、引き金の書き方に頼る（Devin）。
5. 自分で作った skill は効かないという測りがある（SkillsBench）。人が整えて初めて効く。これは「agent が書き、人が見る」を支持する。
6. 範囲が混ざる。project と global の線を、ECC v2.1 だけが明示する。他は混ざって汚れる（Cursor の消えない記憶）。
7. 要約の繰り返しで痩せる（ACE の名指し）。記憶を丸ごと書きかえる設計は危ない。
8. 学びの出どころを残す物は少ない。ECC は根拠の欄を持つ。他は札だけ。
