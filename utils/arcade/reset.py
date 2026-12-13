"""Wipe a game's players and questions, then restock: venv/bin/python -m utils.arcade.reset deepdive"""
import sys, json, time, asyncio
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
from utils.arcade import brain
from utils.arcade.store import cmd, load, save

async def main(slug):
    names = [slug, f"{slug}.sets", f"{slug}.picks", f"{slug}.daily.bank", f"{slug}.solo.bank"]
    Path("data").mkdir(exist_ok=True)
    out = Path(f"data/backup-{slug}-{int(time.time())}.json")
    out.write_text(json.dumps({n: load(n) for n in names}))
    print("Backed up old data to", out)
    seed = json.loads((brain.GAMES / f"{slug}.json").read_text())
    meta = {k: v for k, v in seed.items() if k != "questions"}
    for n in names:
        cmd("DEL", "arc:" + n)
    for pool in brain.POOLS:
        save(f"{slug}.{pool}.bank", {**meta, "questions": []})
    for pool in brain.POOLS:
        print("Generating", pool, "questions...")
        await brain.refill(slug, pool)
        print(" ", pool, "bank now has", len(brain.bank(slug, pool)["questions"]), "questions")

asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "deepdive"))
