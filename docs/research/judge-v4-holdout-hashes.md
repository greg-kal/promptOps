# Frozen judge v4 holdout hashes

These SHA-256 hashes were recorded on 2026-11-28. The manifest, source, and
predictions are byte-for-byte archival copies. The frozen manifest still records
the original run path. The offline checker reads the archive paths directly,
checks the label and source integrity, and rebuilds the saved report from the
recorded predictions.

```bash
python3 verify_final_artifacts.py
```

| File | SHA-256 |
| --- | --- |
| [Freeze manifest](../../data/judge-v4-fresh-holdout-v1/manifest.json) | `6b0e8b401ec1fb80c4e142857c6f7376cd1b48e710dea983f01df5dac731a71e` |
| [Source pairs](../../data/judge-v4-fresh-holdout-v1/source.jsonl) | `730bef3480e1dbce64f891640e7daf29d1a22701644db634ab3b8b3beebe06ad` |
| [Predictions](../../data/judge-v4-fresh-holdout-v1/predictions.jsonl) | `9a7b0f3171a8388a4653eca6ddbf8af9e179ec15379d3e1dbd3c21017de0952f` |
| [Report](../../runs/judge-v4-fresh-holdout-v1-report.json) | `c492103bd397967a98aba222d07ac033302fb3b280306277a8bf78209e221cbf` |
| [Human labels](../../data/judge-v4-fresh-holdout-v1-labeled.csv) | `29833d886bda7cead1838795e762149a6fdc73361def5473d090c996b97c08b6` |
