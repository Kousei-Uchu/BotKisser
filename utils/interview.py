"""Finding interview channels and their members.

Discord drops characters such as periods from channel names, so the member's ID is
kept in the channel topic and the name is only a fallback for older channels.
"""
import re

PREFIX = "interview-"


def channel_name(username: str) -> str:
    return PREFIX + re.sub(r"[^a-z0-9_-]", "", username.lower())


def topic(user_id) -> str:
    return f"interview:{user_id}"


def find_channel(guild, user):
    for channel in guild.text_channels:
        if channel.topic == topic(user.id):
            return channel
    name = channel_name(user.name)
    return next((c for c in guild.text_channels if c.name == name and not c.topic), None)


def find_member(guild, channel):
    marker = re.fullmatch(r"interview:(\d+)", channel.topic or "")
    if marker:
        return guild.get_member(int(marker.group(1)))
    return next((m for m in guild.members if channel_name(m.name) == channel.name), None)
