"""Restore the store from a backup.  python scripts/restore_backup.py FILE [--prefix wiki:] [--yes]"""
import argparse
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv

from utils import backup
from utils.arcade.store import cmd

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("file")
parser.add_argument("--prefix", default="", help="only keys starting with this")
parser.add_argument("--yes", action="store_true", help="write; without it, only lists what would change")
args = parser.parse_args()
load_dotenv()

with gzip.open(args.file, "rt", encoding="utf-8") as handle:
    data = json.load(handle)
keys = [k for k in data if k.startswith(args.prefix)]
if not args.yes:
    print("\n".join(keys))
    print(f"{len(keys)} keys would be replaced. Add --yes to do it.")
else:
    print(f"Restored {backup.restore(cmd, data, args.prefix)} keys.")
