# Third-party notes

No third-party code or text is included. Ideas and references:

- Kitchen brigade structure (brigade de cuisine): the role names follow Auguste Escoffier's system. Historical background was read from the English Wikipedia articles "Kitchen brigade" and "Auguste Escoffier" (text CC BY-SA 4.0). No Wikipedia text is reproduced; only general facts are paraphrased.
- `notes.py` ranks notes with BM25 (Robertson and Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond", Foundations and Trends in Information Retrieval, 2009). The implementation is original.

- rajvardhan19/brigade (MIT, Copyright (c) 2026 rajvardhan19, https://github.com/rajvardhan19/brigade, commit 739076c7726b84f25b6ce200c1bec3edbc66564a): ideas paraphrased in SKILL.md: deciding whether to split before exploring, and its measured cost; pieces cut by file ownership in waves with shared files owned by one piece; prompts written only for the next wave; model choice by damage and detection speed, with one-tier escalation; the reviewer's verdict line and ready fix prompt. No text copied.
