# AVSync in Docker (web-GUI voor Synology)

Docker-versie van [stinkybread/avsync](https://github.com/stinkybread/avsync) (MIT).
AVSync zet een anderstalig audiospoor (en ondertitels) op de exacte timing van een referentievideo.
De originele Tkinter-GUI draait ongewijzigd in de container en is bereikbaar **in je browser** (noVNC) op poort 5800.

Basis: [`jlesage/baseimage-gui`](https://github.com/jlesage/docker-baseimage-gui), met FFmpeg, MKVToolNix en Python (OpenCV, SciPy, ...) erin.
De originele README van het project staat in [`UPSTREAM_README.md`](UPSTREAM_README.md) (alle opties en tips).

## Installeren op de NAS

GitHub Actions bouwt bij elke push naar `main` automatisch de image `ghcr.io/bigbuud/avsync:latest`.

1. **Package zichtbaar maken** (eenmalig): GitHub, profiel, *Packages*, `avsync`, *Package settings*, *Change visibility*, **Public**.
   Of laat het private en doe op de NAS eerst `docker login ghcr.io` met een token met `read:packages`.
2. **Mappen aanmaken** op de NAS: `/volume1/docker/avsync/config` en `/volume1/docker/avsync/tmp`.
3. **Stack aanmaken** in Dockhand/Portainer/Container Manager met [`docker-compose.yml`](docker-compose.yml) en de paden aanpassen.
4. Open `http://<nas-ip>:5800`.

### Volumes

| Container | Doel |
| --- | --- |
| `/storage` | Je video's. Kies hier referentie, buitenlandse video en uitvoer in de GUI. Moet schrijfbaar zijn. |
| `/config` | GUI-instellingen (`avsync_gui_settings.json`), blijven bewaard bij updates. |
| `/work` | Tijdelijke bestanden. AVSync maakt grote WAV-tussenbestanden, hou ze van de systeemschijf af. |

### Rechten

`USER_ID` en `GROUP_ID` moeten overeenkomen met de eigenaar van je mediamap, anders kan AVSync niet schrijven.
Op de NAS zie je ze via SSH met `id <gebruiker>`. In de compose staan 1026 en 100.
Ook `/volume1/docker/avsync/config` en `.../tmp` moeten voor die gebruiker schrijfbaar zijn.

## Uiterlijk

De GUI start met een modern thema ([sv-ttk](https://github.com/rdbende/Sun-Valley-ttk-theme)) en het lettertype Inter.
Rechtsboven staat een **Dark mode**-schakelaar. Standaard donker kiezen kan met `AVSYNC_THEME: light` of `dark` in de compose (de schakelaar zelf wordt niet onthouden).
De originele `AVSync_GUI.py` blijft ongewijzigd; `docker/launch_gui.py` zet het thema eromheen. Lukt dat niet, dan start de gewone GUI.

### Voortgang

Onder de knoppen staan twee balken en een regel met wat er gebeurt:

- **Bovenste balk (totaal)**: een schatting op basis van de fase (Image pairing, Uniform sampling, Audio sync, Subtitles, Muxing). Daarom staat er een `~` bij het percentage; fases duren niet altijd even lang. In batchmodus telt de aflevering (`Episode 2/6`) mee.
- **Onderste balk (huidige stap)**: de echte voortgang van AVSync, met `450/1000`, verstreken tijd en **resterende tijd**.
- **Log**: voortgangsregels worden ter plekke bijgewerkt in plaats van honderden regels te vullen.

Vóór de eerste fase (beelden uitlezen) beweegt de balk heen en weer, want daar geeft AVSync zelf geen voortgang. Na afloop staat er `Done` (100%) of `Stopped or failed (exit code N)`.
De logica staat in `docker/progress_ui.py` en leest alleen de uitvoer van de engine, de upstream-code blijft ongewijzigd.

Past de GUI niet in je browservenster of is hij te klein? Pas `DISPLAY_WIDTH` en `DISPLAY_HEIGHT` aan (nu 1280x760) en herstart de container.

## Gebruik

- Tabblad **Quick Start**: referentievideo, buitenlandse video en uitvoerbestand kiezen (bladeren start in `/storage`), taalcode invullen (bv. `hin`, `jpn`), **Run Sync**.
- Tabblad **Batch**: hele mappen, koppeling op `S01E05`-code.
- De GUI toont bovenin of `ffmpeg`, `ffprobe` en `mkvmerge` gevonden zijn (in de image zitten ze allemaal).
- Staat de NAS onder druk (grote bronbestanden, weinig vrij RAM)? Zet op het tabblad **Muxing & Cache** de low-memory-modus aan of beperk het aantal threads.
- Sluit je de GUI zelf af, dan stopt de container en start hij door `restart: unless-stopped` meteen weer op.

## Lokaal bouwen

```bash
docker build -t avsync .
docker run --rm -p 5800:5800 -e USER_ID=1026 -e GROUP_ID=100 \
  -v /volume1/docker/avsync/config:/config -v /pad/naar/video:/storage avsync
```

Of in de compose `build: .` aanzetten. Een andere basisimage kan met `--build-arg BASE_IMAGE=jlesage/baseimage-gui:<tag>`.

## Upstream bijwerken

De drie scripts (`AVSync.py`, `AVSync_GUI.py`, `AVSync_batch.py`) en `requirements.txt` zijn een kopie van upstream (versie 18.1, commit `4ff4369`).
Nieuwe versie: bestanden vervangen, committen, pushen, dan bouwt Actions een nieuwe image.
De Docker-bestanden (`Dockerfile`, `docker/`, `.github/`, `docker-compose.yml`) zijn los daarvan toegevoegd.

Dank aan Vaibhav Bhat en de andere bijdragers van AVSync. Licentie: MIT, zie [`LICENSE`](LICENSE).
