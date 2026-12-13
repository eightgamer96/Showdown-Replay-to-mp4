# Showdown Replay → MP4

Turn **Pokémon Showdown** replays into smooth, good-quality MP4 videos **with sound** (up to 1080p 60 fps): **horizontal for YouTube** or **vertical for TikTok, Instagram Reels and YouTube Shorts**.

*[Versión en español más abajo](#español)*

![App screenshot](docs/screenshot.png)

## Features

- Works with a **replay link** (`https://replay.pokemonshowdown.com/...`) or with the **downloaded `.html` file** from Showdown's *Download* button, even if the replay was never uploaded.
- **Two formats**, or both at once:
  - **Horizontal** (16:9, 1920×1080) for YouTube.
  - **Vertical** (9:16, 1080×1920) for TikTok, Reels and Shorts: a header with the format and both players, the whole battle at full width (nothing cropped or stretched) and the battle log in large text below. The header and battle stay clear of the areas those apps cover with buttons and captions.
- **Sound**: Showdown's battle music and sound effects (Pokémon cries, moves…), perfectly in sync. You can also choose effects only (handy if you'll add your own music on TikTok) or no sound.
- **720p or 1080p**, at 30 or 60 frames per second.
- **Smooth, stutter-free video**, even on slower computers (see [How it works](#how-it-works)).
- All of Showdown's playback speeds: hyperfast, fast, normal, slow and really slow.
- Optional **player 2 viewpoint**.
- Optional **battle text log** next to the field (horizontal; in vertical videos it's always shown below the battle).
- Simple window, no console. The interface is in English or Spanish depending on your system language.

## Download (Windows)

1. Go to [**Releases**](../../releases/latest) and download **`ShowdownReplayToMP4.zip`**. The bare `.exe` is there too, but some browsers block downloading it.
2. Right-click the zip → **Extract All**.
3. Run `ShowdownReplayToMP4.exe`. Nothing else to install. It takes a few seconds to open the first time.

You need **Microsoft Edge** (included with Windows 10 and 11) or Google Chrome, and an internet connection: the battle graphics are loaded from Showdown.

> **Windows SmartScreen warning:** the executable isn't code-signed (that costs money), so Windows may show "Windows protected your PC". Click *More info → Run anyway*. The full source code is in this repository, and the `.exe` is built from it automatically by GitHub Actions.

## Usage

1. Paste the replay link, or click **File…** and pick the downloaded `.html`. If you copy a replay link before opening the app, it's pasted in for you.
2. Choose the format (horizontal, vertical or both), sound, speed, quality and options.
3. Click **Create video**. When it's done you can open the video or its folder.

The app renders the video frame by frame, so it comes out smooth even if your computer is busy. In exchange, it can take a bit longer than the replay itself, especially at 1080p and 60 fps.

## Limitations

- Private replays: use the full link including the password, or download the `.html`.

## From source

Requires Python 3.9 or newer.

```bash
pip install -r requirements.txt
python app.py                      # window
python app.py <link or file> -o battle.mp4 --layout both --audio all --speed fast --quality 1080p --fps 60 --p2 --log
```

| Option | Values | Default |
|---|---|---|
| `--layout` | `horizontal`, `vertical`, `both` | `horizontal` |
| `--audio` | `all` (music and effects), `effects`, `none` | `all` |
| `--speed` | `hyperfast`, `fast`, `normal`, `slow`, `reallyslow` | `fast` |
| `--quality` | `720p`, `1080p` | `1080p` |
| `--fps` | `30`, `60` | `30` |
| `--p2` | watch from player 2's side | off |
| `--log` | include the battle log (horizontal) | off |

If you have neither Edge nor Chrome, install Playwright's Chromium: `python -m playwright install chromium`.

### Building the `.exe`

- On Windows: run `build.bat`. The result is `dist\ShowdownReplayToMP4.exe`.
- On GitHub: publishing a release with a `v*` tag (e.g. `v1.0.0`) makes GitHub Actions build the `.exe` and the `.zip` and attach them to the release. It can also be run manually from the *Actions* tab.

## How it works

The app opens the replay in an invisible browser (Edge or Chrome, driven by Playwright), pins the battle to the corner of a window of exactly the right size and renders it at 2× or 3× resolution.

To avoid stutter, **it doesn't record the screen in real time**. Instead it controls the page's clock: it advances it exactly 1/30 or 1/60 of a second, takes a screenshot, and repeats. Showdown animates everything with JavaScript timers, which follow that clock. Pokémon sprites are animated GIFs, which the browser plays on its own, so the app splits them into frames and swaps them according to the same clock. The screenshots are encoded with ffmpeg (H.264).

Sound works the same way. Recording the speakers wouldn't stay in sync with a video rendered frame by frame, so the app writes down every sound Showdown asks to play (effects, and battle music with its loop points, pauses and stops) along with its exact time on that controlled clock. Afterwards it downloads those sounds from Showdown and mixes the soundtrack at the right positions, so audio and video match to the millisecond.

## Credits

This project is not affiliated with Pokémon Showdown, Smogon, Nintendo, Game Freak or The Pokémon Company. Pokémon and related names are trademarks of their respective owners. The app includes no Showdown graphics: it plays replays through Showdown's official viewer.

License: [MIT](LICENSE).

---

## Español

Convierte repeticiones de **Pokémon Showdown** en vídeos MP4 fluidos, de buena calidad y **con sonido** (hasta 1080p y 60 fps), en **horizontal para YouTube** o en **vertical para TikTok, Instagram Reels y YouTube Shorts**.

### Qué hace

- Acepta un **enlace de repetición** o el **archivo `.html` descargado** con el botón *Download* de Showdown, aunque la repetición no esté publicada.
- **Dos formatos**, o los dos a la vez:
  - **Horizontal** (16:9, 1920×1080) para YouTube.
  - **Vertical** (9:16, 1080×1920) para TikTok, Reels y Shorts: cabecera con el formato y los jugadores, el combate entero a todo el ancho (sin recortar ni estirar) y el registro del combate en letra grande debajo.
- **Sonido**: la música y los efectos de Showdown (gritos de los Pokémon, ataques…), perfectamente sincronizados. También puedes elegir solo efectos o sin sonido.
- Calidad **720p o 1080p**, a 30 o 60 fotogramas por segundo, sin tirones.
- Todas las velocidades de Showdown, vista desde el lado del jugador 2 y registro de texto opcional.
- La app se muestra en español si tu sistema está en español.

### Descarga (Windows)

1. Ve a [**Releases**](../../releases/latest) y descarga **`ShowdownReplayToMP4.zip`**.
2. Clic derecho en el zip → **Extraer todo**.
3. Abre `ShowdownReplayToMP4.exe`. No hace falta instalar nada más.

Necesitas **Microsoft Edge** (viene con Windows 10 y 11) o Google Chrome, y conexión a internet.

> **Aviso de SmartScreen:** si Windows muestra «Windows protegió su PC», pulsa *Más información → Ejecutar de todas formas*. El ejecutable no está firmado digitalmente, pero se compila automáticamente a partir del código de este repositorio.

### Uso

1. Pega el enlace de la repetición o pulsa **Archivo…** y elige el `.html` descargado.
2. Elige el formato, el sonido, la velocidad, la calidad y las opciones.
3. Pulsa **Crear vídeo**.

El vídeo se genera fotograma a fotograma para que salga fluido, así que puede tardar algo más que la propia repetición.
