import discord
from discord import app_commands
from discord.ext import commands

import database as db
from perme import is_staff_member

PAGE_SIZE = 25


class RoleDeleteView(discord.ui.View):
    def __init__(self, guild: discord.Guild, author_id: int, page: int = 0):
        super().__init__(timeout=180)
        self.guild = guild
        self.author_id = author_id
        self.page = page
        self.selected_role_ids: list[int] = []
        self._build_components()

    def _get_roles(self) -> list[discord.Role]:
        # Tous les rôles hors @everyone, du plus haut au plus bas
        return [r for r in reversed(self.guild.roles) if not r.is_default()]

    def _get_page_roles(self) -> list[discord.Role]:
        roles = self._get_roles()
        start = self.page * PAGE_SIZE
        return roles[start : start + PAGE_SIZE]

    def _total_pages(self) -> int:
        total = len(self._get_roles())
        return max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

    def _build_components(self) -> None:
        self.clear_items()
        page_roles = self._get_page_roles()
        bot_member = self.guild.me

        if page_roles:
            options = []
            for role in page_roles:
                can_delete = (
                    not role.managed
                    and bot_member is not None
                    and role < bot_member.top_role
                )
                desc = "Supprimable" if can_delete else "Protégé (hiérarchie / bot)"
                options.append(
                    discord.SelectOption(
                        label=role.name[:100],
                        value=str(role.id),
                        description=f"{len(role.members)} membre(s) • {desc}"[:100],
                    )
                )

            select = discord.ui.Select(
                placeholder="Sélectionne un ou plusieurs rôles à supprimer...",
                min_values=1,
                max_values=len(options),
                options=options,
            )
            select.callback = self._on_select
            self.add_item(select)

        if self._total_pages() > 1:
            prev_btn = discord.ui.Button(
                label="◀ Précédent",
                style=discord.ButtonStyle.secondary,
                disabled=self.page <= 0,
            )
            prev_btn.callback = self._on_prev
            self.add_item(prev_btn)

            next_btn = discord.ui.Button(
                label="Suivant ▶",
                style=discord.ButtonStyle.secondary,
                disabled=self.page >= self._total_pages() - 1,
            )
            next_btn.callback = self._on_next
            self.add_item(next_btn)

        delete_btn = discord.ui.Button(
            label="Supprimer la sélection",
            style=discord.ButtonStyle.danger,
            emoji="🗑️",
        )
        delete_btn.callback = self._on_delete
        self.add_item(delete_btn)

    def build_embed(self) -> discord.Embed:
        page_roles = self._get_page_roles()
        bot_member = self.guild.me
        lines = []
        for r in page_roles:
            tag = ""
            if r.managed:
                tag = " *(intégration)*"
            elif bot_member and r >= bot_member.top_role:
                tag = " *(au-dessus du bot)*"
            lines.append(f"• {r.mention} (`{r.id}`) — {len(r.members)} membre(s){tag}")

        embed = discord.Embed(
            title=f"Rôles du serveur ({len(self._get_roles())})",
            description="\n".join(lines) if lines else "Aucun rôle trouvé.",
            color=discord.Color.blurple(),
        )
        embed.set_footer(
            text=f"Page {self.page + 1}/{self._total_pages()} • Sélectionne les rôles puis clique sur Supprimer"
        )
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not isinstance(interaction.user, discord.Member) or not is_staff_member(interaction.user):
            await interaction.response.send_message("Permission refusée.", ephemeral=True)
            return False
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Seule la personne qui a lancé la commande peut utiliser ce panneau.",
                ephemeral=True,
            )
            return False
        return True
    
async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
