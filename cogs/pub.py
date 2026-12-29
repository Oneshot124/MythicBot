import discord
from discord import app_commands


def build_pub_embed() -> discord.Embed:
    embed = discord.Embed(
        title="🌌 Bienvenue sur Mythic Adventure",
        description=(
            "Si tu cherches un coin tranquille sur Discord pour te poser après une longue journée, "
            "discuter de tout et de rien ou lancer quelques games sans prise de tête, tu viens peut-être "
            "de trouver ton nouveau serveur.\n\n"
            "Chez nous, pas de spam ni d'ambiance toxique : **Mythic Adventure**, c'est avant tout un "
            "espace chill où chacun peut venir à son rythme, que tu sois un grand bavard en vocal ou "
            "quelqu'un qui préfère lurker et jouer dans son coin."
        ),
        color=0x5865F2,
    )

    embed.add_field(
        name="🤖 Bot maison",
        value="Un bot développé par nos soins avec des mini-jeux, un système de niveaux et des commandes sympas.",
        inline=True,
    )
    embed.add_field(
        name="🎮 Gaming & Roblox",
        value="Toujours partant pour une partie en coop, découvrir de nouveaux jeux ou partager ses clips.",
        inline=True,
    )
    embed.add_field(
        name="☕ Vocal & Chill",
        value="Des salons ouverts pour discuter, écouter de la musique ou juste traîner sans obligation.",
        inline=True,
    )
    embed.add_field(
        name="🎉 Events & Giveaways",
        value="Des tournois et des giveaways réguliers pour pimenter la semaine et gâter la communauté.",
        inline=True,
    )
    embed.add_field(
        name="🛡️ Commu & Modération",
        value="Une équipe présente et juste pour garder une ambiance saine, respectueuse et agréable pour tous.",
        inline=False,
    )
    embed.add_field(
        name="🔗 Rejoins l'aventure",
        value="Clique sur le bouton ci-dessous ou copie : `https://discord.gg/NCYSbBzPAu`",
        inline=False,
    )
    embed.set_footer(text="Mythic Adventure • Installe-toi bien, la porte est grande ouverte !")
    return embed


def build_pub_view() -> discord.ui.View:
    view = discord.ui.View()
    view.add_item(
        discord.ui.Button(
            label="Rejoindre Mythic Adventure",
            url="https://discord.gg/NCYSbBzPAu",
            style=discord.ButtonStyle.link,
        )
    )
    return view


@bot.tree.command(name="pub", description="Affiche la pub de Mythic Adventure")
@app_commands.checks.has_permissions(administrator=True)
async def pub_command(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=build_pub_embed(),
        view=build_pub_view(),
    )
