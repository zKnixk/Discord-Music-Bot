import discord
from discord.ext import commands
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

token = os.getenv('TokenDiscord')

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

@bot.event
async def on_ready():
    print(f'Bot conectado como {bot.user.name}')

bot.remove_command('help')

async def cogs_load():
    for filename in os.listdir('./cogs'):
        if filename.endswith('.py'):
            await bot.load_extension(f'cogs.{filename[:-3]}')
            print(f'Cog cargado: {filename}')

async def main():
    await cogs_load()
    await bot.start(token)

if __name__ == '__main__':
    asyncio.run(main())