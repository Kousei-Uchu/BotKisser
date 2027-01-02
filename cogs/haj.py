import discord
from discord import app_commands
from discord.ext import commands

import asyncio
import json
import requests
import os


class Haj(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

        # Change this import to match your config setup

        self.falix_api_key = os.getenv("FALIX_API_KEY")
        self.server_id = os.getenv("SERVER_ID")


    # -------------------------
    # Mojang API
    # -------------------------

    def get_player_data(self, username):
        try:
            profile_url = (
                f"https://api.minecraftservices.com/minecraft/profile/lookup/name/{username}"
            )

            profile_response = requests.get(profile_url, timeout=10)
            profile_response.raise_for_status()

            profile = profile_response.json()

            uuid = profile["id"]
            actual_name = profile["name"]


            session_url = (
                f"https://sessionserver.mojang.com/session/minecraft/profile/{uuid}"
            )

            session_response = requests.get(session_url, timeout=10)
            session_response.raise_for_status()

            session = session_response.json()


            texture = None

            for prop in session.get("properties", []):
                if prop["name"] == "textures":
                    texture = prop["value"]
                    break


            if not texture:
                raise Exception("No texture found")

            return uuid, actual_name, texture


        except Exception as e:
            print(f"Mojang error: {e}")
            return None, None, None



    def uuid_to_int_array(self, uuid_hex):
        value = int(uuid_hex, 16)

        output = []

        for i in range(4):
            shift = 96 - (i * 32)

            part = (value >> shift) & 0xFFFFFFFF

            if part >= 0x80000000:
                part -= 0x100000000

            output.append(part)

        return output



    # -------------------------
    # Haj styles
    # -------------------------

    def get_haj_name(self, variant):

        variants = {

            "regular": [
                {"text": ""}
            ],

            "grey": [
                {"text": "Grey", "color": "gray"}
            ],

            "gray": [
                {"text": "Gray", "color": "gray"}
            ],

            "red": [
                {"text": "Red", "color": "red"}
            ],

            "orange": [
                {"text": "Orange", "color": "gold"}
            ],

            "yellow": [
                {"text": "Yellow", "color": "yellow"}
            ],

            "lime": [
                {"text": "Lime", "color": "green"}
            ],

            "green": [
                {"text": "Green", "color": "dark_green"}
            ],

            "cyan": [
                {"text": "Cyan", "color": "aqua"}
            ],

            "blue": [
                {"text": "Blue", "color": "blue"}
            ],

            "purple": [
                {"text": "Purple", "color": "dark_purple"}
            ],

            "pink": [
                {"text": "Pink", "color": "light_purple"}
            ],


            # Pride flags

            "pride": [
                {"text": "P", "color": "#E40303"},
                {"text": "r", "color": "#FF8C00"},
                {"text": "i", "color": "#FFED00"},
                {"text": "d", "color": "#008026"},
                {"text": "e", "color": "#004DFF"},
            ],


            "trans": [
                {"text": "T", "color": "#5BCEFA"},
                {"text": "r", "color": "#F5A9B8"},
                {"text": "a", "color": "#FFFFFF"},
                {"text": "n", "color": "#F5A9B8"},
                {"text": "s", "color": "#5BCEFA"},
            ],


            "pan": [
                {"text": "P", "color": "#FF218C"},
                {"text": "a", "color": "#FFD800"},
                {"text": "n", "color": "#21B1FF"},
            ],


            "bi": [
                {"text": "B", "color": "#D60270"},
                {"text": "i", "color": "#9B4F96"},
            ],


            "lesbian": [
                {"text": "L", "color": "#D52D00"},
                {"text": "e", "color": "#FF9A56"},
                {"text": "s", "color": "#FFFFFF"},
                {"text": "b", "color": "#D162A4"},
                {"text": "i", "color": "#B55690"},
                {"text": "a", "color": "#A30262"},
                {"text": "n", "color": "#740044"},
            ],


            "gay": [
                {"text": "G", "color": "#078D70"},
                {"text": "a", "color": "#26CEAA"},
                {"text": "y", "color": "#98E8C1"},
            ],


            "enby": [
                {"text": "E", "color": "#FCF434"},
                {"text": "n", "color": "#FFFFFF"},
                {"text": "b", "color": "#9C59D1"},
                {"text": "y", "color": "#2C2C2C"},
            ],


            "ace": [
                {"text": "Ace", "color": "#000000"}
            ],


            "aro": [
                {"text": "Aro", "color": "#3DA542"}
            ],


            "aroace": [
                {"text": "Aroace", "color": "#3DA542"}
            ],


            "genderfluid": [
                {"text": "Genderfluid", "color": "#FF75A2"}
            ],


            "genderqueer": [
                {"text": "Genderqueer", "color": "#B57EDC"}
            ],


            "intersex": [
                {"text": "Intersex", "color": "#FFD800"}
            ],

        }


        return variants.get(
            variant,
            [{"text": "Blåhaj", "color": "blue"}]
        )



    # -------------------------
    # Command builder
    # -------------------------

    def create_command(self, player, variant, uuid, texture):

        name = [
            {
                "color": "white",
                "player": {
                    "id": self.uuid_to_int_array(uuid),
                    "hat": True,
                    "properties": [
                        {
                            "name": "textures",
                            "value": texture
                        }
                    ]
                }
            },

            {
                "text": "'s "
            }
        ]


        name.extend(
            self.get_haj_name(variant)
        )


        name.append(
            {
                "text": " Blåhaj",
                "color": "white"
            }
        )


        custom_name = json.dumps(
            name,
            separators=(",", ":")
        )


        return (
            f'give {player} totem_of_undying['
            f'custom_name={custom_name},'
            f'equippable={{slot:"head",dispensable:true}},'
            f'damage=0,'
            f'consumable={{consume_seconds:30,animation:"eat",sound:"block.amethyst_block.resonate",on_consume_effects:[{{type:"minecraft:apply_effects",effects:[{{id:"minecraft:glowing",amplifier:255,duration:1200,show_particles:0b,show_icon:1b}}]}}]}},'
            f'lore=[{{"color":"gray","italic":true,"text":"A soft, huggable shark friend. Never leaves your side."}}]'
            f'] 1'
        )



    # -------------------------
    # Falix API
    # -------------------------

    def send_command(self, command):

        url = (
            f"https://client.falixnodes.net/api/v2/servers/{self.server_id}/commands"
        )

        headers = {
            "Authorization": f"Bearer {self.falix_api_key}",
            "Content-Type": "application/json"
        }

        response = requests.post(
            url,
            headers=headers,
            json={"command": command},
            timeout=10
        )

        return response.status_code in (200, 202)



    # -------------------------
    # Slash command
    # -------------------------


    async def haj_variant_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str
    ):
        variants = {
            "Regular Blåhaj": "regular",
            "Grey Blåhaj": "grey",
            "Gray Blåhaj": "gray",
            "Red Blåhaj": "red",
            "Orange Blåhaj": "orange",
            "Yellow Blåhaj": "yellow",
            "Lime Blåhaj": "lime",
            "Green Blåhaj": "green",
            "Cyan Blåhaj": "cyan",
            "Blue Blåhaj": "blue",
            "Purple Blåhaj": "purple",
            "Magenta Blåhaj": "magenta",
            "Pink Blåhaj": "pink",
            "Pride Blåhaj": "pride",
            "Trans Blåhaj": "trans",
            "Pan Blåhaj": "pan",
            "Bi Blåhaj": "bi",
            "Lesbian Blåhaj": "lesbian",
            "Gay Blåhaj": "gay",
            "Enby Blåhaj": "enby",
            "Ace Blåhaj": "ace",
            "Aro Blåhaj": "aro",
            "Aroace Blåhaj": "aroace",
            "Genderfluid Blåhaj": "genderfluid",
            "Genderqueer Blåhaj": "genderqueer",
            "Intersex Blåhaj": "intersex",
            "Agender Blåhaj": "agender",
        }

        return [
            app_commands.Choice(name=name, value=value)
            for name, value in variants.items()
            if current.lower() in name.lower()
        ][:25]


    @app_commands.command(
        name="haj",
        description="Give someone a custom Blåhaj totem"
    )
    @app_commands.describe(
        player="Minecraft username",
        variant="Blåhaj type"
    )
    @app_commands.autocomplete(variant=haj_variant_autocomplete)
    async def haj(
        self,
        interaction: discord.Interaction,
        player: str,
        variant: str
    ):

        await interaction.response.defer()


        uuid, real_name, texture = await asyncio.to_thread(
            self.get_player_data,
            player
        )


        if not uuid:
            await interaction.followup.send(
                "❌ Minecraft player not found."
            )
            return


        command = self.create_command(
            real_name,
            variant,
            uuid,
            texture
        )


        try:
            success = await asyncio.to_thread(self.send_command, command)
        except requests.RequestException:
            success = False

        variant_names = {
            "regular": {"fancy_name": "Regular Blåhaj", "is_pride": False},
            "grey": {"fancy_name": "Grey Blåhaj", "is_pride": False},
            "gray": {"fancy_name": "Gray Blåhaj", "is_pride": False},
            "red": {"fancy_name": "Red Blåhaj", "is_pride": False},
            "orange": {"fancy_name": "Orange Blåhaj", "is_pride": False},
            "yellow": {"fancy_name": "Yellow Blåhaj", "is_pride": False},
            "lime": {"fancy_name": "Lime Blåhaj", "is_pride": False},
            "green": {"fancy_name": "Green Blåhaj", "is_pride": False},
            "cyan": {"fancy_name": "Cyan Blåhaj", "is_pride": False},
            "blue": {"fancy_name": "Blue Blåhaj", "is_pride": False},
            "purple": {"fancy_name": "Purple Blåhaj", "is_pride": False},
            "magenta": {"fancy_name": "Magenta Blåhaj", "is_pride": False},
            "pink": {"fancy_name": "Pink Blåhaj", "is_pride": False},
            "pride": {"fancy_name": "Pride Blåhaj", "is_pride": True},
            "trans": {"fancy_name": "Trans Blåhaj", "is_pride": True},
            "pan": {"fancy_name": "Pan Blåhaj", "is_pride": True},
            "bi": {"fancy_name": "Bi Blåhaj", "is_pride": True},
            "lesbian": {"fancy_name": "Lesbian Blåhaj", "is_pride": True},
            "gay": {"fancy_name": "Gay Blåhaj", "is_pride": True},
            "enby": {"fancy_name": "Enby Blåhaj", "is_pride": True},
            "ace": {"fancy_name": "Ace Blåhaj", "is_pride": True},
            "aro": {"fancy_name": "Aro Blåhaj", "is_pride": True},
            "aroace": {"fancy_name": "Aroace Blåhaj", "is_pride": True},
            "genderfluid": {"fancy_name": "Genderfluid Blåhaj", "is_pride": True},
            "genderqueer": {"fancy_name": "Genderqueer Blåhaj", "is_pride": True},
            "intersex": {"fancy_name": "Intersex Blåhaj", "is_pride": True},
            "agender": {"fancy_name": "Agender Blåhaj", "is_pride": True},
        }

        variant_name = variant_names.get(variant)

        if variant_name:
            fancy_name = variant_name["fancy_name"]
            is_pride = variant_name["is_pride"]
        else:
            fancy_name = "Unknown Blåhaj"
            is_pride = False

        if success:
            ownership = "*proud* owner" if is_pride else "owner"

            await interaction.followup.send(
                f"`{real_name}` is now the {ownership} of a **{fancy_name}**!"
            )

        else:
            await interaction.followup.send(
                "❌ Falix API failed."
            )



async def setup(bot):
    await bot.add_cog(Haj(bot))