# 🎵 Discord Music & Moderation Bot

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![Discord.py](https://img.shields.io/badge/Discord.py-2.7.1-blue.svg)](https://discordpy.readthedocs.io/)

*[Lee la versión en español abajo / Read the Spanish version below](#-bot-de-música-y-moderación-para-discord)*

A versatile Discord bot designed to provide high-quality music playback and essential server moderation tools. Built with Python using `discord.py`, `spotipy`, and `yt-dlp`.

## 🚀 Features
*   **Music Playback:** Stream audio from various sources seamlessly.
*   **Spotify & YouTube Integration:** Fetch metadata and audio tracks efficiently.
*   **Server Moderation:** Basic administrative commands to keep your server safe and organized.

## 🛠️ Prerequisites
Before running the bot, ensure you have the following installed:
*   [Python 3.8+](https://www.python.org/downloads/)
*   [FFmpeg](https://ffmpeg.org/download.html) (Required for audio processing. Must be added to your system's PATH or placed in the bot's root directory).

## ⚙️ Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YourUsername/YourRepoName.git
   cd YourRepoName
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables:**
   Rename `.env.example` to `.env` and fill in your API credentials:
   ```env
   DISCORD_TOKEN=your_discord_bot_token_here
   SPOTIPY_CLIENT_ID=your_spotify_client_id
   SPOTIPY_CLIENT_SECRET=your_spotify_secret
   ```

4. **Run the bot:**
   ```bash
   python Bot.py
   ```

## ⚠️ Known Issues / Status
**Note for portfolio viewers:** This project is a work in progress. While the core functionality is operational, there are some known bugs and edge cases currently being debugged and optimized. 

---
---

# 🎵 Bot de Música y Moderación para Discord

Un bot de Discord versátil diseñado para ofrecer reproducción de música de alta calidad y herramientas esenciales de moderación de servidores. Construido en Python utilizando `discord.py`, `spotipy` y `yt-dlp`.

## 🚀 Características
*   **Reproducción de Música:** Transmite audio desde varias fuentes sin interrupciones.
*   **Integración con Spotify y YouTube:** Obtiene metadatos y pistas de audio de manera eficiente.
*   **Moderación de Servidor:** Comandos administrativos básicos para mantener tu servidor seguro y organizado.

## 🛠️ Requisitos Previos
Antes de ejecutar el bot, asegúrate de tener instalado lo siguiente:
*   [Python 3.8+](https://www.python.org/downloads/)
*   [FFmpeg](https://ffmpeg.org/download.html) (Requerido para el procesamiento de audio. Debe estar agregado al PATH de tu sistema o en la carpeta raíz del bot).

## ⚙️ Instalación y Configuración

1. **Clona el repositorio:**
   ```bash
   git clone https://github.com/TuUsuario/TuRepositorio.git
   cd TuRepositorio
   ```

2. **Instala las dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configura las Variables de Entorno:**
   Renombra el archivo `.env.example` a `.env` y coloca tus credenciales:
   ```env
   DISCORD_TOKEN=tu_token_de_discord_aqui
   SPOTIPY_CLIENT_ID=tu_cliente_id_de_spotify
   SPOTIPY_CLIENT_SECRET=tu_secreto_de_spotify
   ```

4. **Inicia el bot:**
   ```bash
   python Bot.py
   ```

## ⚠️ Problemas Conocidos / Estado
**Nota para el portafolio:** Este proyecto está en desarrollo activo. Aunque la funcionalidad principal está operativa, existen algunos bugs conocidos y casos específicos que actualmente están en proceso de depuración y optimización.