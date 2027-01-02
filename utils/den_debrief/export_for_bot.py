#!/usr/bin/env python3
"""Run on the Mac after rendering the debrief: get den-debrief/ ready for the bot on the Raspberry Pi.

  python3 export_for_bot.py                         writes den-debrief/pages.json (who owns which page)
  python3 export_for_bot.py --to pi@raspberrypi.local:~/debrief/
                                                    ...and rsyncs the output to the Pi over SSH

The Pi never sees den_debrief.db or links.txt: only index.html, u/, assets/ and pages.json are sent.
Then, on the Pi, with DEBRIEF_DIR pointing at that folder:  venv/bin/python -m utils.arcade.publish && venv/bin/python -m utils.site.deploy
"""
import argparse, json, sqlite3, subprocess, sys
from pathlib import Path

here = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--db", default=here / "den_debrief.db", type=Path)
ap.add_argument("--out", default=here / "den-debrief", type=Path, help="rendered output folder")
ap.add_argument("--to", help="rsync destination on the Pi, e.g. pi@raspberrypi.local:~/debrief/")
a = ap.parse_args()

if not (a.out / "index.html").exists():
    sys.exit(f"{a.out}/index.html not found: render the debrief first")
if not a.db.exists():
    sys.exit(f"{a.db} not found (use --db)")

con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
rows = con.execute("SELECT id, token FROM users WHERE token IS NOT NULL").fetchall()
con.close()
pages = {str(uid): tok for uid, tok in rows if (a.out / "u" / f"{tok}.html").exists()}
(a.out / "pages.json").write_text(json.dumps(pages))
print(f"pages.json: {len(pages)} personal pages")

if a.to:
    dest = a.to if a.to.endswith("/") else a.to + "/"
    subprocess.run(["rsync", "-az", "--delete", "--exclude", "links.txt", "--exclude", "*.db",
                    f"{a.out}/", dest], check=True)
    print(f"Synced to {dest}")
