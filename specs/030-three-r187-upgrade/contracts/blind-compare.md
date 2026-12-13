# Contract: `tools/blind_compare.py`

```
blind_compare.py build MANIFEST.json OUTPUT_DIR [--seed N]
    Writes OUTPUT_DIR/blind/ (index.html, neutral pair files) and OUTPUT_DIR/key.json. The seed defaults to a random one and is stored in the key.
blind_compare.py serve OUTPUT_DIR [--port 8030]
    Serves OUTPUT_DIR/blind on 127.0.0.1 only and saves the page's verdicts to OUTPUT_DIR/verdicts.json as they are given (no caching).
blind_compare.py reveal OUTPUT_DIR VERDICTS.json [--numbers NUMBERS.json]
    Joins verdicts with the key; prints and writes OUTPUT_DIR/reveal.md: verdicts per change, then the numbers, then the control answers.
```

Rules the tests check:
- No file name, page text, image or clip metadata, or file order inside `blind/` identifies the old or the new build, the change, or a control pair.
- Over many pairs the new build is on side A about half the time (seeded draw, balanced per run: the number of A sides differs by at most one from half).
- Control pairs exist whenever the manifest has them and look like any other pair in the page.
- `reveal` refuses to run when some pair has no verdict; the numbers file is only read by `reveal`, never by `build`.
- Both sides of a pair have the same size; a pair with different sizes is an error.
- Exit status 2 on a malformed manifest, 1 on a refused reveal.
