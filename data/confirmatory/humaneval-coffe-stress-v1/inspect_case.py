import json
import sys
from pathlib import Path
from worker import attempt
job = json.loads(Path(sys.argv[1]).read_text())
print(json.dumps({arm: attempt(job, arm, 1, 10) for arm in ("reference", "original", "rewrite")}))
