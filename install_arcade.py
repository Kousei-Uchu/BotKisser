from pathlib import Path

main = Path("main.py")
src = main.read_text()
if "sync_commands" not in src:
    old, imp = "await bot.tree.sync()", "from utils.config_manager import ConfigManager\n"
    if src.count(old) != 1 or imp not in src:
        raise SystemExit("main.py differs from the report. Nothing changed.")
    Path("main.py.bak").write_text(src)
    main.write_text(src.replace(old, "await sync_commands(bot)").replace(imp, imp + "from utils.arcade.sync import sync_commands\n"))
req = Path("requirements.txt")
lines = req.read_text().splitlines()
req.write_text("\n".join("discord.py>=2.6" if x.strip() == "discord.py" else x for x in lines) + "\n")
print("Done. main.py backed up to main.py.bak")
