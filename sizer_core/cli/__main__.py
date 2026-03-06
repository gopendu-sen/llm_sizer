from __future__ import annotations
import sys
from .ingest import main as ingest_main
from .predict import main as predict_main
from .evaluate import main as eval_main

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.argv = [sys.argv[0]] + sys.argv[2:]
    if cmd == "ingest":
        ingest_main()
    elif cmd == "predict":
        predict_main()
    elif cmd == "evaluate":
        eval_main()
    else:
        print("Usage: python -m sizer_core.cli [ingest|predict|evaluate] <args...>")
