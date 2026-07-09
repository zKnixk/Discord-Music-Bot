import discord
from discord.ext import commands

class SUcommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def ping(self, ctx):
        await ctx.send('Pong!')

    @commands.command()
    @commands.has_permissions(administrator=True)
    async def clear(self, ctx, amount: int):
        await ctx.channel.purge(limit=amount)
        await ctx.send(f'{amount} mensajes eliminados.', delete_after=5)
    
    @commands.Cog.listener()
    @commands.has_permissions(administrator=True)
    async def on_message(self, message):
        if message.author == self.bot.user:
            return

        if message.content.startswith('Hey bot'):
            await message.channel.send(f'Hola, estoy aqui! {message.author.mention}!')

    @commands.command(name="help_su", aliases=['helpsu', 'ayudasu'])
    async def help_su(self, ctx):
        
        embed = discord.Embed(
            title="⚙️ Panel de Sistema (SU)",
            description="Comandos de SuperUsuario, moderación y estado general del bot.",
            color=discord.Color.red() 
        )
        
        if self.bot.user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.add_field(
            name="🛡️ Moderación", 
            value="`!clear <cantidad>`\nElimina el número de mensajes especificado del canal.", 
            inline=True
        )
        
        embed.add_field(
            name="📡 Utilidades", 
            value="`!ping`\nComprueba la latencia y verifica que el bot esté en línea.", 
            inline=True
        )
        
        embed.add_field(
            name="🤖 Interacciones Automáticas", 
            value="El bot te saludará automáticamente si inicias cualquier mensaje diciendo **`Hey bot`** en el chat.", 
            inline=False
        )

        avatar_usuario = ctx.author.avatar.url if ctx.author.avatar else None
        embed.set_footer(text=f"Menú solicitado por {ctx.author.display_name}", icon_url=avatar_usuario)

        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(SUcommands(bot))