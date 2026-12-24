"""Start worker.py, follow its output, and DM status updates."""
import asyncio, json, logging, os, shutil, signal, sys, time
from pathlib import Path

log = logging.getLogger("cogs.debrief")
WORKER = Path(__file__).with_name("worker.py")


async def render_in_process(bot, notify_id=None, **opts) -> dict:
    notify_id = int(os.environ.get("DEBRIEF_STATUS_USER_ID") or notify_id or 0)
    cmd = [sys.executable, "-u", str(WORKER), json.dumps(opts)]
    if shutil.which("nice"):
        cmd = ["nice", "-n", "10", *cmd]
    start = time.monotonic()
    last = "Starting up"
    changed = asyncio.Event()
    heard = start  # when the render last printed anything
    limit = int(os.environ.get("DEBRIEF_TIMEOUT_MIN") or 90)
    result = {"ok": False, "reason": "the render process stopped without a result"}

    async def dm(text):
        if not notify_id:
            return
        try:
            user = bot.get_user(notify_id) or await bot.fetch_user(notify_id)
            mins, secs = divmod(int(time.monotonic() - start), 60)
            await user.send(f"**Debrief** ({mins}m {secs:02d}s): {text[:1700]}")
        except Exception:  # noqa: BLE001  (a closed DM must not stop the render)
            log.warning("Could not DM the debrief status", exc_info=True)

    async def report():
        while True:
            try:
                await asyncio.wait_for(changed.wait(), 60)
            except asyncio.TimeoutError:
                pass
            changed.clear()
            quiet = int(time.monotonic() - heard) // 60
            await dm(f"⚠️ No progress for {quiet} minutes (PID {proc.pid}). Last: {last}" if quiet >= 10 else last)
            await asyncio.sleep(5)  # batch quick changes

    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.STDOUT, limit=2**20, start_new_session=True,
                                                env=dict(os.environ, PYTHONUTF8="1"))
    reporter = asyncio.create_task(report())
    changed.set()
    async def follow():
        nonlocal heard, last, result
        async for raw in proc.stdout:
            heard = time.monotonic()
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("RESULT:"):
                result = json.loads(line[7:])
                continue
            if not line:
                continue
            log.info("[render] %s", line)
            if any(k in line for k in ("Progress:", "STAGE:", "Read ", "Crawl finished", "Saving avatars", "Error")):
                last = line
                if "Progress:" not in line:
                    changed.set()
        await proc.wait()

    try:
        await asyncio.wait_for(follow(), limit * 60)
    except asyncio.TimeoutError:
        result = {"ok": False, "reason": f"stopped after the {limit} minute time limit, last step: {last}"}
    finally:
        reporter.cancel()
        if proc.returncode is None:
            os.killpg(proc.pid, signal.SIGKILL)  # takes any deploy subprocess with it
            await proc.wait()
    await dm("Finished ✨" if result.get("ok") else f"Failed: {result.get('reason')} (exit {proc.returncode})")
    return result
