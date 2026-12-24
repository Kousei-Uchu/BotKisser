"""Runs one debrief render in its own process: python worker.py '<json options>'."""
import asyncio, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import discord
from utils.den_debrief.runner import build_args, render_debrief


def main():
    opts = json.loads(sys.argv[1])
    build_args()  # loads .env
    intents = discord.Intents.default()
    intents.message_content = intents.members = True
    client = discord.Client(intents=intents)
    started = []

    @client.event
    async def on_ready():
        if started:
            return
        started.append(1)
        try:
            result = await render_debrief(client, **opts)
        except Exception as e:  # noqa: BLE001
            result = {"ok": False, "reason": f"{type(e).__name__}: {e}"}
        result.pop("deploy_output", None)
        print("RESULT:" + json.dumps(result), flush=True)
        await client.close()

    client.run(os.environ["DISCORD_TOKEN"], log_handler=None)


if __name__ == "__main__":
    main()
