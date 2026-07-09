import discord
from discord.ext import commands
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import yt_dlp
import asyncio
import json
import os
import difflib
import logging
import traceback
from dotenv import load_dotenv

load_dotenv()

token_s_client = os.getenv('SPOTIFY_CLIENT_ID')
token_s_secret = os.getenv('SPOTIFY_CLIENT_SECRET')

logger = logging.getLogger('MusicBot')
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('=== %(asctime)s === [%(levelname)s] %(message)s', '%H:%M:%S'))
logger.addHandler(handler)


class MusicPlayerView(discord.ui.View):
    """Estructura interactiva de botones multimedia (Panel de control flotante)"""
    def __init__(self, cog, ctx):
        super().__init__(timeout=None)
        self.cog = cog
        self.ctx = ctx

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if not interaction.user.voice or (interaction.guild.voice_client and interaction.user.voice.channel != interaction.guild.voice_client.channel):
            await interaction.response.send_message("❌ Debes estar en el mismo canal de voz para interactuar con los controles.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Anterior", style=discord.ButtonStyle.secondary, emoji="⏮️")
    async def boton_anterior(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await self.cog.anterior_internal(self.ctx)

    @discord.ui.button(label="Pausar / Reanudar", style=discord.ButtonStyle.primary, emoji="⏯️")
    async def boton_toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = interaction.guild.voice_client
        if vc:
            if vc.is_playing():
                vc.pause()
                await interaction.response.send_message("⏸️ Reproducción pausada.", delete_after=3)
            elif vc.is_paused():
                vc.resume()
                await interaction.response.send_message("▶️ Reproducción reanudada.", delete_after=3)
            else:
                await interaction.response.send_message("❌ No hay audio reproduciéndose.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ El bot no está conectado a un canal de voz.", ephemeral=True)

    @discord.ui.button(label="Siguiente", style=discord.ButtonStyle.secondary, emoji="⏭️")
    async def boton_siguiente(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await self.cog.siguiente_internal(self.ctx)

    @discord.ui.button(label="Ver Cola", style=discord.ButtonStyle.success, emoji="📜")
    async def boton_cola(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await self.cog.cola_internal(self.ctx)


class MusicCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.spotify = spotipy.Spotify(auth_manager=SpotifyOAuth(
            client_id=token_s_client,
            client_secret=token_s_secret,
            redirect_uri='http://127.0.0.1:8888/callback',
            scope='playlist-read-private user-library-read'
        ))
        
        logger.info("MusicCommands cog cargado exitosamente.")
        try:
            self.spotify.current_user()
        except Exception as e:
            logger.error(f"Fallo de autenticación con la API de Spotify: {e}")

        ytdlp_options = {
            'format': 'bestaudio/best', 
            'noplaylist': True, 
            'quiet': True, 
            'js_runtimes': {'node': {'path': None}}, 
            'remote_components': ['ejs:github'],
            'default_search': 'ytsearch'
        }
        self.ytdlp = yt_dlp.YoutubeDL(ytdlp_options)

        self.ffmpeg_options = {
            'options': '-vn',
            'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5'
        }
        
        self.ARCHIVO_MEMORIA = 'memoria_bot.json'
        self.colas_musica = {}
        self.modo_bucle = {} 
        self.historial_musica = {} 
        self.playlists_guardadas = {}

        self.cargar_memoria()

    def cargar_memoria(self):
        if os.path.exists(self.ARCHIVO_MEMORIA):
            try:
                with open(self.ARCHIVO_MEMORIA, 'r', encoding='utf-8') as f:
                    datos = json.load(f)
                    self.colas_musica = {str(k): v for k, v in datos.get('colas_musica', {}).items()}
                    self.modo_bucle = {str(k): v for k, v in datos.get('modo_bucle', {}).items()}
                    self.historial_musica = {str(k): v for k, v in datos.get('historial_musica', {}).items()}
                    self.playlists_guardadas = {str(k): v for k, v in datos.get('playlists_guardadas', {}).items()}
                logger.info("Persistencia de datos JSON sincronizada.")
            except Exception as e:
                logger.error(f"Error crítico al leer memoria_bot.json: {e}")

    def guardar_memoria(self):
        try:
            datos = {
                'colas_musica': self.colas_musica,
                'modo_bucle': self.modo_bucle,
                'historial_musica': self.historial_musica,
                'playlists_guardadas': self.playlists_guardadas
            }
            with open(self.ARCHIVO_MEMORIA, 'w', encoding='utf-8') as f:
                json.dump(datos, f, indent=4, ensure_ascii=False)
        except Exception as e:
            logger.error(f"No se pudo guardar la persistencia en disco: {e}")

    def _ejecutar_siguiente_seguro(self, error, ctx):
        """Callback síncrono mapeado al cierre de reproducción de FFmpeg"""
        if error:
            logger.error(f"FFmpeg reportó una anomalía: {error}")
        asyncio.run_coroutine_threadsafe(self.revisar_cola(ctx), self.bot.loop)

    async def revisar_cola(self, ctx):
        """Gestiona la cola transaccional en el Event Loop principal"""
        try:
            id_servidor = str(ctx.guild.id)
            if id_servidor in self.colas_musica and len(self.colas_musica[id_servidor]) > 0:
                siguiente_cancion = self.colas_musica[id_servidor].pop(0)

                self.historial_musica.setdefault(id_servidor, [])
                self.historial_musica[id_servidor].append(siguiente_cancion)
                if len(self.historial_musica[id_servidor]) > 20:
                    self.historial_musica[id_servidor].pop(0)

                if self.modo_bucle.get(id_servidor, False):
                    self.colas_musica[id_servidor].append(siguiente_cancion.copy())

                self.guardar_memoria()
                await self.reproducir_siguiente_async(siguiente_cancion, ctx)
            else:
                logger.info(f"[{id_servidor}] Fin de la cola de reproducción.")
        except Exception as e:
            logger.error(f"Error en revisar_cola: {e}\n{traceback.format_exc()}")

    async def reproducir_siguiente_async(self, cancion, ctx):
        id_servidor = str(ctx.guild.id)
        try:
            url_reproduccion = cancion.get('url_audio')

            if not url_reproduccion:
                busqueda = cancion.get('busqueda_pendiente') or cancion.get('titulo')
                logger.info(f"[{id_servidor}] Resolviendo enlace de streaming para: {busqueda}")
                
                loop = asyncio.get_event_loop()
                datos = await loop.run_in_executor(None, lambda: self.ytdlp.extract_info(f"ytsearch:{busqueda}", download=False))
                
                if not datos or 'entries' not in datos or len(datos['entries']) == 0:
                    raise IndexError("No se encontraron resultados válidos en YouTube.")
                    
                url_reproduccion = datos['entries'][0]['url']
                cancion['url_audio'] = url_reproduccion

            fuente_audio = discord.FFmpegPCMAudio(url_reproduccion, **self.ffmpeg_options)
            ctx.voice_client.play(fuente_audio, after=lambda e: self._ejecutar_siguiente_seguro(e, ctx))
            
            embed = discord.Embed(
                title="📻 Sistema de Audio Activo",
                description=f"Reproduciendo ahora:\n**[{cancion.get('titulo', 'Desconocido')}]**",
                color=discord.Color.from_rgb(29, 185, 84)
            )
            embed.add_field(name="⛓️ Estado del Motor", value="🟢 Flujo de datos continuo", inline=True)
            embed.add_field(name="⏳ En cola", value=f"{len(self.colas_musica.get(id_servidor, []))} pistas restantes", inline=True)
            if ctx.bot.user.avatar:
                embed.set_thumbnail(url=ctx.bot.user.avatar.url)
            
            view = MusicPlayerView(self, ctx)
            await ctx.send(embed=embed, view=view)
            
        except Exception as e:
            logger.error(f"Excepción en el motor de reproducción: {e}")
            await ctx.send(f"❌ No se pudo procesar la pista **{cancion.get('titulo', 'Desconocida')}**. Saltando...")
            await self.revisar_cola(ctx)

    async def siguiente_internal(self, ctx):
        voice_client = ctx.voice_client
        id_servidor = str(ctx.guild.id)
        if voice_client and (voice_client.is_playing() or voice_client.is_paused()):
            voice_client.stop()
            await ctx.send("⏭️ **Saltando a la siguiente pista de la cola...**")
        elif id_servidor in self.colas_musica and len(self.colas_musica[id_servidor]) > 0:
            await self.revisar_cola(ctx)
        else:
            await ctx.send("📭 La cola está vacía.")

    async def anterior_internal(self, ctx):
        id_servidor = str(ctx.guild.id)
        voice_client = ctx.voice_client

        if id_servidor in self.historial_musica and len(self.historial_musica[id_servidor]) > 1:
            actualmente_sonando = self.historial_musica[id_servidor].pop()
            cancion_anterior = self.historial_musica[id_servidor].pop()

            self.colas_musica.setdefault(id_servidor, [])
            self.colas_musica[id_servidor].insert(0, actualmente_sonando)
            self.colas_musica[id_servidor].insert(0, cancion_anterior)
            self.guardar_memoria()

            if voice_client and (voice_client.is_playing() or voice_client.is_paused()):
                voice_client.stop()
            else:
                await self.revisar_cola(ctx)
            await ctx.send(f"⏮️ Rebobinando a: **{cancion_anterior.get('titulo')}**")
        else:
            await ctx.send("❌ No hay suficiente historial de reproducción en este servidor.")

    async def cola_internal(self, ctx):
        id_servidor = str(ctx.guild.id)
        if id_servidor not in self.colas_musica or len(self.colas_musica[id_servidor]) == 0:
            await ctx.send("📭 La cola de reproducción está vacía en este momento.")
            return

        cola_actual = self.colas_musica[id_servidor]
        limite_mostrar = 10 
        canciones_a_mostrar = cola_actual[:limite_mostrar]

        embed = discord.Embed(
            title="📜 Próximas Pistas en Fila",
            description=f"Mostrando las primeras {len(canciones_a_mostrar)} canciones de {len(cola_actual)} en total.",
            color=discord.Color.from_rgb(29, 185, 84)
        )

        lista_formateada = ""
        for i, cancion in enumerate(canciones_a_mostrar, 1):
            lista_formateada += f"`{i:02d}.` 🎵 {cancion['titulo'][:45]}...\n"
        
        embed.add_field(name="📋 Lista de Espera", value=lista_formateada, inline=False)
        
        if len(cola_actual) > limite_mostrar:
            embed.set_footer(text=f"• ... y {len(cola_actual) - limite_mostrar} canciones más esperando su turno.")
        
        await ctx.send(embed=embed)

    @commands.command(name="play", aliases=["reproducir", "p"])
    async def reproducir(self, ctx, *, busqueda: str):
        if not ctx.author.voice:
            return await ctx.send("❌ Debes estar en un canal de voz para reproducir música.")
        
        mensaje_espera = await ctx.send(f"🔍 Buscando en los servidores: **{busqueda}**...")

        loop = asyncio.get_event_loop()
        try:
            datos = await loop.run_in_executor(None, lambda: self.ytdlp.extract_info(f"ytsearch:{busqueda}", download=False))
            if not datos or 'entries' not in datos or len(datos['entries']) == 0:
                return await mensaje_espera.edit(content="❌ No se encontraron resultados para la búsqueda.")
            
            url_audio_real = datos['entries'][0]['url']
            titulo_video = datos['entries'][0]['title']
        except Exception as e:
            logger.error(f"Error de yt_dlp: {e}")
            return await mensaje_espera.edit(content="❌ No se pudo procesar el flujo multimedia de la canción.")
        
        canal_voz = ctx.author.voice.channel 
        voice_client = ctx.voice_client

        if not voice_client:
            voice_client = await canal_voz.connect()
        elif voice_client.channel != canal_voz:
            await voice_client.move_to(canal_voz)

        id_servidor = str(ctx.guild.id)
        self.colas_musica.setdefault(id_servidor, [])

        cancion_info = {'titulo': titulo_video, 'url_audio': url_audio_real, 'busqueda_pendiente': titulo_video}
        self.colas_musica[id_servidor].append(cancion_info)
        self.guardar_memoria()
        
        await mensaje_espera.edit(content=f"📝 Agregada a la cola (Posición #{len(self.colas_musica[id_servidor])}): **{titulo_video}**")
        
        if not voice_client.is_playing() and not voice_client.is_paused():
            await self.revisar_cola(ctx)

    @commands.command(name="saltar_a", aliases=["saltaranumero", "skiptonum"])
    async def saltar_a(self, ctx, numero: int):
        """Permite reproducir directamente la canción número # de la cola"""
        id_servidor = str(ctx.guild.id)
        if id_servidor not in self.colas_musica or len(self.colas_musica[id_servidor]) == 0:
            return await ctx.send("❌ La cola de reproducción está vacía.")
        
        if numero < 1 or numero > len(self.colas_musica[id_servidor]):
            return await ctx.send(f"❌ Índice fuera de rango. Selecciona un número entre 1 y {len(self.colas_musica[id_servidor])}.")

        cancion_elegida = self.colas_musica[id_servidor].pop(numero - 1)
        self.colas_musica[id_servidor].insert(0, cancion_elegida)
        self.guardar_memoria()

        voice_client = ctx.voice_client
        if voice_client and (voice_client.is_playing() or voice_client.is_paused()):
            voice_client.stop()
            await ctx.send(f"🚀 Saltando directamente a la pista #{numero}: **{cancion_elegida['titulo']}**")
        else:
            await self.revisar_cola(ctx)

    @commands.command()
    async def iniciar(self, ctx):
        id_servidor = str(ctx.guild.id)
        if not ctx.author.voice:
            return await ctx.send("❌ Debes ingresar a un canal de voz.")
            
        canal_voz = ctx.author.voice.channel
        voice_client = ctx.voice_client

        if not voice_client:
            voice_client = await canal_voz.connect()
        elif voice_client.channel != canal_voz:
            await voice_client.move_to(canal_voz)

        if voice_client.is_playing() or voice_client.is_paused():
            return await ctx.send("Ya hay transmisiones activas.")
            
        if id_servidor in self.colas_musica and len(self.colas_musica[id_servidor]) > 0:
            await self.revisar_cola(ctx)
        else:
            await ctx.send("No hay canciones pendientes en cola.")

    @commands.command()
    async def pausar(self, ctx):
        if ctx.voice_client and ctx.voice_client.is_playing():
            ctx.voice_client.pause()
            await ctx.send("⏸️ Audio en pausa.")
        else:
            await ctx.send("No hay pistas activas para pausar.")

    @commands.command()
    async def reanudar(self, ctx):
        if ctx.voice_client and ctx.voice_client.is_paused():
            ctx.voice_client.resume()
            await ctx.send("▶️ Streaming reanudado.")
        else:
            await ctx.send("No hay audio en pausa.")

    @commands.command(aliases=['next', 'saltar', 'skip'])
    async def siguiente(self, ctx):
        await self.siguiente_internal(ctx)

    @commands.command()
    async def anterior(self, ctx):
        await self.anterior_internal(ctx)

    @commands.command()
    async def cola(self, ctx):
        await self.cola_internal(ctx)

    @commands.command()
    async def limpiar_cola(self, ctx):
        id_servidor = str(ctx.guild.id)
        if id_servidor in self.colas_musica:
            self.colas_musica[id_servidor] = []
            self.guardar_memoria()
            await ctx.send("🗑️ La cola ha sido vaciada por completo.")
        else:
            await ctx.send("No hay elementos para limpiar.")

    @commands.command()
    async def bucle(self, ctx):
        id_servidor = str(ctx.guild.id)
        estado_actual = self.modo_bucle.get(id_servidor, False)
        self.modo_bucle[id_servidor] = not estado_actual
        self.guardar_memoria()

        if self.modo_bucle[id_servidor]:
            await ctx.send("🔁 Modo bucle encendido. La pista actual se repetirá de forma infinita.")
        else:
            await ctx.send("⏹️ Modo bucle apagado.")

    @commands.command()
    async def guardar_playlist(self, ctx, *, nombre_playlist: str):
        id_servidor = str(ctx.guild.id)
        if id_servidor not in self.colas_musica or len(self.colas_musica[id_servidor]) == 0:
            return await ctx.send("❌ No hay canciones en la cola actual.")

        playlist_limpia = []
        for c in self.colas_musica[id_servidor]:
            playlist_limpia.append({
                'titulo': c['titulo'],
                'url_audio': None,
                'busqueda_pendiente': c.get('busqueda_pendiente', c['titulo'])
            })

        self.playlists_guardadas.setdefault(id_servidor, {})
        self.playlists_guardadas[id_servidor][nombre_playlist] = playlist_limpia
        self.guardar_memoria()
        await ctx.send(f"✅ Playlist '**{nombre_playlist}**' compilada con éxito ({len(playlist_limpia)} canciones).")
    
    @commands.command()
    async def cargar_playlist(self, ctx, *, nombre_playlist: str):
        id_servidor = str(ctx.guild.id)
        if id_servidor not in self.playlists_guardadas or nombre_playlist not in self.playlists_guardadas[id_servidor]:
            return await ctx.send(f"❌ Playlist '**{nombre_playlist}**' inexistente.")

        if not ctx.author.voice:
            return await ctx.send("❌ Necesitas estar en un canal de voz.")

        canal_voz = ctx.author.voice.channel
        voice_client = ctx.voice_client

        if not voice_client:
            voice_client = await canal_voz.connect()
        elif voice_client.channel != canal_voz:
            await voice_client.move_to(canal_voz)

        playlist_origen = self.playlists_guardadas[id_servidor][nombre_playlist]
        playlist_limpia = [
            {
                'titulo': track['titulo'],
                'url_audio': None,
                'busqueda_pendiente': track.get('busqueda_pendiente', track['titulo'])
            }
            for track in playlist_origen
        ]

        self.colas_musica.setdefault(id_servidor, []).extend(playlist_limpia)
        self.guardar_memoria()

        await ctx.send(f"✅ Se inyectaron **{len(playlist_limpia)}** canciones de la playlist '**{nombre_playlist}**' a la cola.")

        if not voice_client.is_playing() and not voice_client.is_paused():
            await self.revisar_cola(ctx)
        
    @commands.command()
    async def lista_playlists(self, ctx):
        id_servidor = str(ctx.guild.id)
        if id_servidor in self.playlists_guardadas and self.playlists_guardadas[id_servidor]:
            playlists = self.playlists_guardadas[id_servidor]
            
            embed = discord.Embed(
                title="📜 Base de Datos de Playlists",
                description="Listas guardadas en la persistencia local de este servidor.",
                color=discord.Color.from_rgb(29, 185, 84)
            )
            for nombre, canciones in playlists.items():
                embed.add_field(name=f"📁 {nombre}", value=f"`{len(canciones)}` canciones registradas", inline=True)
            await ctx.send(embed=embed)
        else:
            await ctx.send("No hay playlists registradas en este servidor.")

    @commands.command()
    async def eliminar_playlist(self, ctx, *, nombre_playlist: str):
        id_servidor = str(ctx.guild.id)
        if id_servidor in self.playlists_guardadas and nombre_playlist in self.playlists_guardadas[id_servidor]:
            del self.playlists_guardadas[id_servidor][nombre_playlist]
            self.guardar_memoria()
            await ctx.send(f"🗑️ Lista '**{nombre_playlist}**' borrada del JSON.")
        else:
            await ctx.send(f"❌ Playlist no encontrada.")
        
    @commands.command()
    async def buscar_playlist(self, ctx, *, nombre_playlist: str):
        id_servidor = str(ctx.guild.id)
        if id_servidor not in self.playlists_guardadas or not self.playlists_guardadas[id_servidor]:
            return await ctx.send("📭 No hay colecciones de playlists guardadas.")

        if not ctx.author.voice:
            return await ctx.send("❌ Entra a un canal de voz.")
    
        if not ctx.voice_client:
            await ctx.author.voice.channel.connect()

        termino_buscar = nombre_playlist.lower()
        mejor_coincidencia = None
        mejor_puntuacion = 0.0
        lista_origen = ""

        for nombre_lista, canciones in self.playlists_guardadas[id_servidor].items():
            for cancion in canciones:
                titulo_real = cancion['titulo'].lower()
                if termino_buscar in titulo_real:
                    puntuacion = 1.0 + (len(termino_buscar) / max(len(titulo_real), 1))
                else:
                    puntuacion = difflib.SequenceMatcher(None, termino_buscar, titulo_real).ratio()
                
                if puntuacion > mejor_puntuacion:
                    mejor_puntuacion = puntuacion
                    mejor_coincidencia = cancion
                    lista_origen = nombre_lista

        if mejor_coincidencia and mejor_puntuacion > 0.35:
            self.colas_musica.setdefault(id_servidor, [])
            
            pista_inyectar = {
                'titulo': mejor_coincidencia['titulo'],
                'url_audio': None,
                'busqueda_pendiente': mejor_coincidencia.get('busqueda_pendiente', mejor_coincidencia['titulo'])
            }
            
            self.colas_musica[id_servidor].append(pista_inyectar)
            self.guardar_memoria()
    
            await ctx.send(f"🎯 **Coincidencia encontrada** en la playlist *'{lista_origen}'*.\nAgregada: **{pista_inyectar['titulo']}**")
    
            if not ctx.voice_client.is_playing() and not ctx.voice_client.is_paused():
                await self.revisar_cola(ctx)
        else:
            await ctx.send(f"❌ Sin resultados aproximados para '{nombre_playlist}' en las playlists.")

    @commands.command()
    async def salir(self, ctx):
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
            await ctx.send("👋 Sesión terminada. Canal de voz liberado.")
        else:
            await ctx.send("No estoy transmitiendo en ningún canal.")

    @commands.command()
    async def entrar(self, ctx):
        if not ctx.author.voice:
            return await ctx.send("❌ Conéctate a un canal de voz.")
        canal_voz = ctx.author.voice.channel
        if not ctx.voice_client:
            await canal_voz.connect()
            await ctx.send(f"✅ Sincronizado al canal: {canal_voz.name}")
        else:
            await ctx.voice_client.move_to(canal_voz)

    @commands.command()
    async def importar_lista(self, ctx, url: str, *, nombre_lista: str): 
        if "playlist/" not in url:
            return await ctx.send("❌ Enlace de Spotify inválido.")

        mensaje_espera = await ctx.send(f"⏳ Extrayendo metadatos desde los servidores de Spotify...")

        try:
            playlist_id = url.split("playlist/")[1].split("?")[0]
            resultados = await asyncio.to_thread(self.spotify.playlist_items, playlist_id)
    
            if not resultados or 'items' not in resultados or len(resultados['items']) == 0:
                return await ctx.send("⚠️ La lista solicitada está vacía o es privada.")

            canciones_importadas = []
    
            while True:
                for item in resultados['items']:
                    track_data = item.get('track') or item.get('item')
                    if track_data is None:
                        continue
                
                    artista = track_data['artists'][0]['name'] if track_data.get('artists') else "Artista Desconocido"
                    nombre = track_data.get('name', 'Canción Desconocida')
    
                    canciones_importadas.append({
                        'titulo': f"{nombre} - {artista}",
                        'url_audio': None,
                        'busqueda_pendiente': f"{nombre} {artista} audio"
                    })
        
                if resultados.get('next'):
                    resultados = await asyncio.to_thread(self.spotify.next, resultados)
                else:
                    break
    
            id_servidor = str(ctx.guild.id)
            self.playlists_guardadas.setdefault(id_servidor, {})
            self.playlists_guardadas[id_servidor][nombre_lista] = canciones_importadas
            self.guardar_memoria()
    
            await mensaje_espera.edit(content=f"✅ **Importación exitosa:** Se han guardado `{len(canciones_importadas)}` canciones en la playlist interna **'{nombre_lista}'**.")

        except Exception as e:
            logger.error(f"Error fatal durante el scraping de Spotify: {e}\n{traceback.format_exc()}")
            await ctx.send("❌ Ocurrió un error de red al procesar la lista externa de Spotify.")

    @commands.command(aliases=['helpmusic', 'ayudamusica'])
    async def help_music(self, ctx):
        embed = discord.Embed(
            title="🎧 Consola del Sistema Multimedia",
            description="Controlador avanzado de audio digital y persistencia local de playlists.",
            color=discord.Color.from_rgb(29, 185, 84) 
        )
        if self.bot.user.avatar:
            embed.set_thumbnail(url=self.bot.user.avatar.url)

        embed.add_field(
            name="▶️ Streaming Base", 
            value="`!play <búsqueda>` - Escucha una canción.\n`!saltar_a <#>` - Salta al número de cola.\n`!iniciar` - Arranca el motor de cola.\n`!buscar_playlist <pista>` - Busca en tus listas.", 
            inline=True
        )
        embed.add_field(
            name="🎛️ Controles de Audio", 
            value="`!pausar` | `!reanudar`\n`!siguiente` | `!anterior`\n`!bucle` (Loop canción)\n`!entrar` | `!salir`", 
            inline=True
        )
        embed.add_field(
            name="📜 Manejo de Memoria", 
            value="`!cola` - Inspecciona la fila.\n`!limpiar_cola` - Borra la cola de reproducción.", 
            inline=True
        )
        embed.add_field(
            name="🟢 Almacenamiento Local e Importación (Spotify)", 
            value="`!importar_lista <URL_Spotify> <Nombre>` - Sincroniza álbumes públicos.\n"
                  "`!guardar_playlist <Nombre>` - Guarda las pistas activas en el JSON.\n"
                  "`!cargar_playlist <Nombre>` - Carga una lista guardada a la cola.\n"
                  "`!lista_playlists` - Despliega todas las colecciones.\n"
                  "`!eliminar_playlist <Nombre>` - Remueve de la persistencia del disco.", 
            inline=False
        )
        avatar_usuario = ctx.author.avatar.url if ctx.author.avatar else None
        embed.set_footer(text=f"Módulo invocado por {ctx.author.display_name}", icon_url=avatar_usuario)
        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(MusicCommands(bot))