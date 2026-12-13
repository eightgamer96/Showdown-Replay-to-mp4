# Showdown Replay → MP4

Convierte repeticiones de **Pokémon Showdown** en vídeos MP4 fluidos y de buena calidad (hasta 1080p y 60 fps), en **horizontal para YouTube** o en **vertical para TikTok, Instagram Reels y YouTube Shorts**.

*[English below](#english)*

![Captura de la app](docs/screenshot.png)

## Qué hace

- Acepta un **enlace de repetición** (`https://replay.pokemonshowdown.com/...`) o el **archivo `.html` descargado** con el botón *Download* de Showdown, aunque la repetición no esté publicada.
- **Dos formatos**, o los dos a la vez:
  - **Horizontal** (16:9, 1920×1080) para YouTube.
  - **Vertical** (9:16, 1080×1920) para TikTok, Reels y Shorts: cabecera con el formato y los jugadores, el combate entero a todo el ancho (sin recortar ni estirar) y el registro del combate en letra grande debajo. La cabecera y el combate quedan fuera de las zonas que tapan los botones y textos de esas apps.
- Calidad **720p o 1080p**, a 30 o 60 fotogramas por segundo.
- Velocidades de Showdown: hiperrápida, rápida, normal, lenta y muy lenta.
- Opción para verlo **desde el lado del jugador 2**.
- Opción para añadir el **registro de texto** del combate al lado del campo (en horizontal; en vertical siempre aparece debajo).
- Ventana sencilla, sin consola. En español o inglés según el idioma de tu sistema.

## Descarga (Windows)

1. Ve a [**Releases**](../../releases/latest) y descarga **`ShowdownReplayToMP4.zip`**. También está el `.exe` suelto, pero algunos navegadores bloquean su descarga.
2. Haz clic derecho en el zip → **Extraer todo**.
3. Abre `ShowdownReplayToMP4.exe`. No hace falta instalar nada más. Tarda unos segundos en abrirse la primera vez.

Necesitas **Microsoft Edge** (viene con Windows 10 y 11) o Google Chrome, y conexión a internet: los gráficos del combate se cargan desde Showdown.

> **Aviso de Windows SmartScreen:** como el ejecutable no está firmado digitalmente (cuesta dinero), es posible que Windows muestre «Windows protegió su PC». Pulsa *Más información → Ejecutar de todas formas*. El código fuente completo está en este repositorio, y el `.exe` se compila automáticamente con GitHub Actions a partir de él.

## Uso

1. Pega el enlace de la repetición o pulsa **Archivo…** y elige el `.html` descargado. Si copias un enlace antes de abrir la app, aparece ya pegado.
2. Elige el formato (horizontal, vertical o los dos), la velocidad, la calidad y las opciones.
3. Pulsa **Crear vídeo**. Al terminar puedes abrir el vídeo o su carpeta.

La app genera el vídeo fotograma a fotograma, así que sale fluido aunque el ordenador vaya justo. A cambio, puede tardar algo más que la propia repetición, sobre todo a 1080p y 60 fps.

## Limitaciones

- **Sin sonido**, de momento.
- Repeticiones privadas: usa el enlace completo con la contraseña, o descarga el `.html`.

## Desde el código fuente

Necesitas Python 3.9 o superior.

```bash
pip install -r requirements.txt
python app.py                      # ventana
python app.py <enlace o archivo> -o combate.mp4 --layout both --speed fast --quality 1080p --fps 60 --p2 --log
```

Si no tienes Edge ni Chrome, instala el Chromium de Playwright: `python -m playwright install chromium`.

### Crear el `.exe`

- En Windows: ejecuta `build.bat`. El resultado queda en `dist\ShowdownReplayToMP4.exe`.
- En GitHub: al subir una etiqueta `v*` (por ejemplo `v1.0.0`), GitHub Actions compila el `.exe` y lo publica en *Releases*. También se puede lanzar a mano desde la pestaña *Actions*.

## Cómo funciona

La app abre la repetición en un navegador invisible (Edge o Chrome, controlado con Playwright), fija el campo de batalla en la esquina de una ventana del mismo tamaño y lo renderiza al doble o triple de resolución.

Para que el vídeo no dé tirones, **no graba la pantalla en tiempo real**: controla el reloj de la página, lo avanza exactamente 1/30 o 1/60 de segundo, hace una captura y repite. Showdown anima todo con temporizadores de JavaScript, que siguen ese reloj. Los sprites son GIF animados, que el navegador reproduce por su cuenta, así que la app los descompone en fotogramas y los va cambiando según el mismo reloj. Las capturas se codifican con ffmpeg (H.264).

## Créditos

Este proyecto no está afiliado a Pokémon Showdown, Smogon, Nintendo, Game Freak ni The Pokémon Company. Pokémon y los nombres relacionados son marcas de sus respectivos propietarios. La app no incluye ningún gráfico de Showdown: reproduce las repeticiones con su visor oficial.

Licencia: [MIT](LICENSE).

---

## English

Turn **Pokémon Showdown** replays into smooth, good-quality MP4 videos (up to 1080p 60 fps): **horizontal for YouTube** or **vertical for TikTok, Reels and Shorts**.

- Works with a **replay link** or with the **downloaded `.html` file** (Showdown's *Download* button), even for replays that were never uploaded.
- Horizontal 16:9 or vertical 9:16 (header with format and players, full-width battle with nothing cropped or stretched, large battle log below), or both at once.
- 720p or 1080p, 30 or 60 fps, all of Showdown's playback speeds.
- Optional player 2 viewpoint and battle text log.
- Simple window, no console. Spanish or English depending on your system language.

**Download:** get `ShowdownReplayToMP4.zip` (or the bare `.exe`) from [Releases](../../releases/latest), extract it and run the `.exe`. It needs Microsoft Edge (included with Windows 10/11) or Google Chrome, and an internet connection. The exe is not code-signed, so SmartScreen may warn you: click *More info → Run anyway*. It is built from this source by GitHub Actions.

**From source:** `pip install -r requirements.txt`, then `python app.py` for the window, or `python app.py <link or file> -o battle.mp4 [--layout horizontal|vertical|both] [--speed fast] [--quality 1080p] [--fps 60] [--p2] [--log]`.

**Limitations:** no audio yet. Frames are rendered one at a time (clock-stepped) so videos are perfectly smooth, which can take a bit longer than the replay itself.

Not affiliated with Pokémon Showdown, Smogon, Nintendo, Game Freak or The Pokémon Company. MIT licensed.
