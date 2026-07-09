import discord
from discord.ext import commands

import discord
from discord.ext import commands

class Sistema(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help", aliases=["ayuda", "comandos"])
    async def help_general(self, ctx, nombre_modulo: str = None):
        
        mapa_ayudas = {
            'musiccommands': 'help_music',
            'sucommands': 'help_su'
        }

        if nombre_modulo is None:
            embed = discord.Embed(
                title="🌌 Centro de Comandos Central",
                description="Bienvenido al núcleo del sistema. Aquí tienes los módulos activos en el servidor.",
                color=discord.Color.blurple()
            )
            
            if self.bot.user.avatar:
                embed.set_thumbnail(url=self.bot.user.avatar.url)

            embed.add_field(
                name="🎧 Música", 
                value="Ecosistema de reproducción, colas y Spotify.\n\nEscribe:\n`!help MusicCommands`", 
                inline=True
            )

            embed.add_field(
                name="🛠️ Sistema (SU)", 
                value="Herramientas de moderación y configuración.\n\nEscribe:\n`!help SUcommands`", 
                inline=True
            )

            avatar_usuario = ctx.author.avatar.url if ctx.author.avatar else None
            embed.set_footer(text=f"Menú solicitado por {ctx.author.display_name}", icon_url=avatar_usuario)

            await ctx.send(embed=embed)

        else:
            modulo_buscado = nombre_modulo.lower()
            
            if modulo_buscado in mapa_ayudas:
                nombre_comando_destino = mapa_ayudas[modulo_buscado]
                comando_ayuda = self.bot.get_command(nombre_comando_destino)
                
                if comando_ayuda:
                    await ctx.invoke(comando_ayuda)
                else:
                    await ctx.send(f"❌ El módulo está registrado, pero su comando de ayuda (`{nombre_comando_destino}`) parece estar desactivado.")
            else:
                await ctx.send(f"❌ No encontré ningún módulo llamado **'{nombre_modulo}'** o no tiene un menú personalizado.")


# Conector obligatorio
async def setup(bot):
    await bot.add_cog(Sistema(bot))