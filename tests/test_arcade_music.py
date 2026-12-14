import asyncio, re
from pathlib import Path
from unittest.mock import Mock

from cogs import arcade

GAMES = Path(__file__).resolve().parent.parent / "games"


def shell_text():
    cog = arcade.Arcade.__new__(arcade.Arcade)
    cog.bot = Mock(application_id=123)
    return asyncio.run(arcade.Arcade.shell(cog, None)).text


def test_shell_inlines_the_music_engine():
    text = shell_text()
    assert "__MUSIC__" not in text and "__ID__" not in text
    assert "const ArcadeMix=" in text and "window.ArcadeMusic=" in text


def test_music_script_is_not_listed_as_a_game():
    assert (GAMES / "arcademix.js").exists()
    assert "arcademix" not in arcade.games()


def test_every_game_tune_exists_in_the_engine():
    engine = (GAMES / "arcademix.js").read_text(encoding="utf-8")
    moods = set(re.findall(r"^  (\w+)\s*:\{pc:", engine, re.M))
    shell_moods = re.search(r"const MOOD=\{(.*?)\};", arcade.SHELL, re.S).group(1)
    wanted = set(re.findall(r'\["(\w+)"', shell_moods)) | {"bounce"}   # + the lobby
    assert wanted <= moods, wanted - moods
    # every game has a tune, and Deep Dive is the one underwater
    assert set(re.findall(r"(\w+):\[", shell_moods)) == set(arcade.games())
    assert re.search(r'deepdive:\["\w+","deep"\]', shell_moods)
