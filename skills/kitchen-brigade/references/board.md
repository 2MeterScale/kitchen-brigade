# The board: two ways to make it

The board is one screen the owner opens on a phone: which stations have cooks, what they are doing, and what waits for the owner's decision. The shape of its contents is in SKILL.md ("板"): `stations/<id>`, `cooks/<id>`, `asks/<id>`, `meta/now`. The chef writes it; sub-agents never do.

## Any harness: board.json, board.md, board.html

`scripts/board.py` keeps the board in one JSON file (default `<kitchen dir>/board.json`, or `$KITCHEN_BOARD`). Same shape as above.

```
python3 tools/brigade/board.py put stations/words '{"name":"Words","order":1}'
python3 tools/brigade/board.py put cooks/ab12cd34 '{"station":"words","task":"fixing the phrase table","model":"mid","state":"running","started":"2026-12-12T10:00:00"}'
python3 tools/brigade/board.py put asks/q1 '{"title":"Which opening?","why":"two drafts differ in tone","options":["A","B"],"created":"2026-12-12T10:05:00","state":"open"}'
python3 tools/brigade/board.py put meta/now '{"updated":"2026-12-12T10:06:00","chefNote":"waiting on the owner for the opening"}'
python3 tools/brigade/board.py render
```

`render` writes `board.md` and a self-contained `board.html` next to the JSON. Open the HTML file directly, or point the owner to the markdown file in the repository. `put` merges into an existing entry, so `put cooks/ab12cd34 '{"state":"returned","ended":"...","result":"..."}'` closes a cook. `del <collection>/<id>` removes one. Pictures and audio: put the path or URL in `link`.

## Claude option: a live artifact

`templates/board.html` is a Claude artifact page backed by the artifact database. It updates while open and can show pictures and play audio. It does nothing outside claude.ai.

1. Publish the template as an artifact unchanged. Declare the database with `{"db":{"rules":[{"path":"","read":"view","write":"owner"}]},"assets":{}}`. The page holds no station names; everything comes from the database, so the same page serves every project.
2. Write the four collections with the database write tool, once per event, including `meta/now`. `model` takes `light|mid|strong` (older `haiku|sonnet|opus|fable` also show).
3. Pictures: upload the asset, put its id in `image` (a small card, bigger on tap). Audio: the asset store does not take mp3, so convert: `ffmpeg -i x.mp3 -vn -c:a aac -b:a 192k -movflags +faststart x.mp4`, upload, put the id in `audio`; a score PDF goes in `score`, the length ("2:49") in `duration`.
4. Write the board's location on the first lines of the roster.
