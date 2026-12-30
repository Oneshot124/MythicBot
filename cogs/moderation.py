import discord
from discord import app_commands
from discord.ext import commands


# Permissions par bloc (sans Administrateur sur les pôles)
PERMS_DIRECTION = discord.Permissions(administrator=True)

PERMS_ADMIN = discord.Permissions(
    manage_guild=True,
    manage_roles=True,
    manage_channels=True,
    manage_webhooks=True,
    manage_expressions=True,
    view_audit_log=True,
    moderate_members=True,
    kick_members=True,
    ban_members=True,
    manage_messages=True,
    mention_everyone=True,
    view_channel=True,
    send_messages=True,
    connect=True,
    speak=True,
    move_members=True,
)

PERMS_CHEF_SECURITE = discord.Permissions(
    view_audit_log=True,
    moderate_members=True,
    kick_members=True,
    ban_members=True,
    manage_messages=True,
    manage_threads=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    read_message_history=True,
    connect=True,
    mute_members=True,
    deafen_members=True,
    move_members=True,
)

PERMS_MODO = discord.Permissions(
    view_audit_log=True,
    moderate_members=True,
    kick_members=True,
    manage_messages=True,
    manage_threads=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    read_message_history=True,
    connect=True,
    mute_members=True,
    move_members=True,
)

PERMS_HELPER = discord.Permissions(
    view_channel=True,
    send_messages=True,
    read_message_history=True,
    manage_threads=True,
    connect=True,
)

PERMS_CHEF_ANIM = discord.Permissions(
    manage_events=True,
    manage_messages=True,
    manage_threads=True,
    mention_everyone=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
    connect=True,
    speak=True,
    priority_speaker=True,
    move_members=True,
)

PERMS_ANIM = discord.Permissions(
    manage_events=True,
    manage_threads=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
    connect=True,
    speak=True,
    move_members=True,
)

PERMS_CM = discord.Permissions(
    manage_threads=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
    connect=True,
    speak=True,
)

PERMS_DEV = discord.Permissions(
    manage_webhooks=True,
    manage_expressions=True,
    view_audit_log=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
)

PERMS_GRAPHISTE = discord.Permissions(
    manage_expressions=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
)

PERMS_REDAC = discord.Permissions(
    manage_threads=True,
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
)

PERMS_STAFF_TEST = discord.Permissions(
    view_channel=True,
    send_messages=True,
    read_message_history=True,
    connect=True,
)

PERMS_BOT = discord.Permissions(
    manage_roles=True,
    manage_channels=True,
    manage_webhooks=True,
    view_audit_log=True,
    moderate_members=True,
    manage_messages=True,
    embed_links=True,
    attach_files=True,
    read_message_history=True,
    connect=True,
    speak=True,
)

PERMS_VIP = discord.Permissions(
    view_channel=True,
    send_messages=True,
    embed_links=True,
    attach_files=True,
    use_external_emojis=True,
    read_message_history=True,
    connect=True,
    speak=True,
)

PERMS_NIVEAUX = discord.Permissions(
    view_channel=True,
    send_messages=True,
    read_message_history=True,
    connect=True,
)

PERMS_MEMBRE = discord.Permissions(
    view_channel=True,
    send_messages=True,
    read_message_history=True,
    connect=True,
    speak=True,
)

PERMS_SEPARATEUR = discord.Permissions.none()


# Ordre du HAUT vers le BAS (priorité décroissante)
HIERARCHIE_ROLES = [
    ("👑 Fondateur", 0xFF3B30, True, PERMS_DIRECTION),
    ("🛡️ Co-Fondateur", 0xFF6B4A, True, PERMS_DIRECTION),
    ("⚙️ Administrateur", 0xE67E22, True, PERMS_ADMIN),

    ("── PÔLE SÉCURITÉ ──", 0x2F3136, False, PERMS_SEPARATEUR),
    ("🚨 Chef Sécurité", 0xC0392B, True, PERMS_CHEF_SECURITE),
    ("🔨 Modérateur", 0xE74C3C, True, PERMS_MODO),
    ("👀 Helper / Sentinelle", 0xF1948A, False, PERMS_HELPER),

    ("── PÔLE ANIMATION ──", 0x2F3136, False, PERMS_SEPARATEUR),
    ("🎉 Chef Animation", 0x9B59B6, True, PERMS_CHEF_ANIM),
    ("🎤 Animateur", 0xBB8FCE, False, PERMS_ANIM),
    ("🤝 Community Manager", 0xD7BDE2, False, PERMS_CM),

    ("── PÔLE TECHNIQUE ──", 0x2F3136, False, PERMS_SEPARATEUR),
    ("💻 Développeur / Bot", 0x2ECC71, True, PERMS_DEV),
    ("🎨 Graphiste / Créa", 0x1ABC9C, False, PERMS_GRAPHISTE),
    ("📚 Rédacteur / Wiki", 0x52BE80, False, PERMS_REDAC),

    ("── TRANSVERSES ──", 0x2F3136, False, PERMS_SEPARATEUR),
    ("🎓 Staff en test", 0x95A5A6, False, PERMS_STAFF_TEST),
    ("🤖 Bots / AutoMod", 0x5865F2, False, PERMS_BOT),

    ("── COMMUNAUTÉ ──", 0x2F3136, False, PERMS_SEPARATEUR),
    ("⭐ VIP / Soutien", 0xF1C40F, True, PERMS_VIP),
    ("🏅 Niveaux / Rôles auto", 0x3498DB, False, PERMS_NIVEAUX),
    ("👤 Membre", 0xBDC3C7, False, PERMS_MEMBRE),
]


class RoleSetupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="newrole",
        description="Crée la hiérarchie complète des rôles (commandement, pôles, communauté) avec permissions.",
    )
    @app_commands.describe(
        separateurs="Créer aussi les rôles séparateurs visuels (défaut : Oui)",
        inclure_direction="Créer Fondateur / Co-Fondateur / Administrateur (défaut : Oui)",
    )
    @app_commands.default_permissions(administrator=True)
    async def newrole(
        self,
        interaction: discord.Interaction,
        separateurs: bool = True,
        inclure_direction: bool = True,
    ):
        if not interaction.guild:
            await interaction.response.send_message(
                "Commande utilisable uniquement sur un serveur.", ephemeral=True
            )
            return

        me = interaction.guild.me
        if not me or not me.guild_permissions.manage_roles:
            await interaction.response.send_message(
                "Il me manque la permission **Gérer les rôles**.", ephemeral=True
            )
            return

        await interaction.response.defer(thinking=True, ephemeral=True)

        direction_names = {"👑 Fondateur", "🛡️ Co-Fondateur", "⚙️ Administrateur"}
        roles_a_creer = [
            (nom, couleur, hoist, perms)
            for nom, couleur, hoist, perms in HIERARCHIE_ROLES
            if (separateurs or not nom.startswith("──"))
            and (inclure_direction or nom not in direction_names)
        ]

        crees = []
        erreurs = []

        # Création du bas vers le haut pour un rendu logique, puis repositionnement
        for nom, couleur, hoist, perms in reversed(roles_a_creer):
            try:
                role = await interaction.guild.create_role(
                    name=nom,
                    colour=discord.Colour(couleur),
                    hoist=hoist,
                    permissions=perms,
                    reason=f"Hiérarchie /newrole lancée par {interaction.user}",
                )
                crees.append(role)
            except discord.Forbidden:
                erreurs.append(f"{nom} (hiérarchie / droits insuffisants)")
            except discord.HTTPException as e:
                erreurs.append(f"{nom} ({e})")

        # Tentative de tri juste sous le rôle le plus haut du bot
        top_pos = max(1, me.top_role.position - 1)
        positions = {
            role: max(1, top_pos - idx)
            for idx, role in enumerate(reversed(crees))
        }

        if positions:
            try:
                await interaction.guild.edit_role_positions(positions=positions)
            except discord.Forbidden:
                erreurs.append("Repositionnement partiel refusé (rôles au-dessus du bot).")
            except discord.HTTPException:
                pass

        resume = [f"✅ **{len(crees)}/{len(roles_a_creer)}** rôle(s) créé(s) avec `/newrole`."]
        if erreurs:
            resume.append("⚠️ Problèmes rencontrés :\n- " + "\n- ".join(erreurs[:10]))

        await interaction.followup.send("\n".join(resume), ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(RoleSetupCog(bot))
