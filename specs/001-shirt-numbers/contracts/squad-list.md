# Contract: Squad (optional)

JSON file, local next to the raw data (e.g. under `data/raw/…`), not checked in.

```json
{ "own": [1, 4, 5, 7, 11, 15, 66], "opponent": [] }
```

- Keys `own` and `opponent`, each a list of integers 1–99, without duplicates.
- Missing key or empty list: all numbers 1–99 are possible for this team.
- Other keys, names or values outside 1–99: abort with a message before the evaluation (validation at the
  boundary, after that the code trusts the type).
