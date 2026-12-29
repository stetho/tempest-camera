# Tempest Camera

A Python service that captures frames from an RTSPS camera (a UniFi one here)
and composites live WeatherFlow Tempest weather station readings onto the image
as an overlay.

Runs continuously in Docker, updating the annotated image every 10 minutes.
The output image is served by [tempest-dashboard](https://github.com/stetho/tempest-dashboard)
and displayed on the Camera tab at [tempest.stetho.online](https://tempest.stetho.online).

## Timelapse

Each frame is also saved with a timestamp to `output/frames/`. A separate script
`timelapse.py` stitches a full day's frames into an MP4 video, run automatically
at 01:00 each night via cron:

```bash
# Manually generate timelapse for a specific date
python timelapse.py 2026-06-15

# Or let the cron job handle it
0 1 * * * cd /data/tempest-camera && docker compose --profile timelapse run --rm tempest-timelapse
```

Videos are saved to `output/timelapse/YYYYMMDD.mp4` and served by the dashboard
on the Camera tab. Frames older than `KEEP_FRAMES_DAYS`
(2 by default) are deleted on each run to save disk space.

Videos are H.264, so they play in every browser. To re-encode older videos made
before that change, run this once:

```bash
docker compose --profile timelapse run --rm tempest-timelapse python timelapse.py --convert-existing
```

## Features

- Connects to the RTSPS camera stream via OpenCV
- Fetches live conditions from the Tempest REST API
- Composites a semi-transparent overlay onto the bottom of the frame showing:
  - Temperature and feels like
  - Wind speed, direction and Beaufort description
  - Sea level pressure and trend
  - UV index and solar radiation
  - Relative humidity, dew point and daily rainfall
  - Zambretti forecast
- Saves the annotated image to a shared Docker volume
- Optionally archives raw frames, without the overlay, with their readings
- Runs on a configurable interval (default 10 minutes)
- Handles errors gracefully and continues running

## Requirements

- Docker and Docker Compose
- A WeatherFlow Tempest weather station
- A camera with an RTSPS stream on your local network
- A Tempest API token (free from [tempestwx.com](https://tempestwx.com))

## Setup

**1. Clone the repository**

```bash
git clone https://github.com/stetho/tempest-camera.git
cd tempest-camera
```

**2. Create your `.env` file**

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```
TEMPEST_API_TOKEN=your_token_here
TEMPEST_STATION_ID=your_station_id
STREAM_URL=rtsps://your_camera_ip:7441/your_stream_key?enableSrtp
OUTPUT_PATH=output/latest.jpg
CAPTURE_INTERVAL_SECONDS=600
```

**3. Start the container**

```bash
docker compose up -d --build
```

**4. Verify it's working**

```bash
docker compose logs -f
```

You should see:

```
Starting camera overlay. Capturing every 600 seconds.

Fetching observation...

Capturing frame...

Drawing overlay...

Saved to output/latest.jpg

Saved frame to output/frames/20260615_120000.jpg
```

To check the camera stream on its own, run `python test_stream.py`. It saves one
frame to `test_frame.jpg`.

## Configuration

| Variable | Description | Default |
|---|---|---|
| `TEMPEST_API_TOKEN` | Your Tempest API bearer token | Required |
| `TEMPEST_STATION_ID` | Your station ID | Required |
| `STREAM_URL` | Full RTSPS URL to your camera stream | Required |
| `OUTPUT_PATH` | Where to save the annotated image | `output/latest.jpg` |
| `RAIN_CORRECTION` | Rain on the overlay is multiplied by this. Match tempest-dashboard's setting. Archived readings stay raw | `1` |
| `RAIN_CORRECTION_UNTIL` | First full day after a recalibration, such as `2027-01-15`. Rain from then on isn't corrected | Unset |
| `CAPTURE_INTERVAL_SECONDS` | How often to capture in seconds | `600` |
| `ARCHIVE_DIR` | Folder for the raw frame archive (see below) | Unset, no archive |
| `TIMELAPSE_FPS` | Timelapse frame rate | `10` |
| `KEEP_FRAMES_DAYS` | Days of overlaid frames to keep for timelapses | `2` |

## Raw frame archive

Set `ARCHIVE_DIR` to also keep every frame without the overlay. Frames go in
`YYYY/MM/DD/` folders, each with an `index.csv` of the readings at capture time
(solar radiation, brightness, UV, rain, humidity, temperature and dew point).

Archived frames are never deleted. At one every 10 minutes, expect about 20 GB a
year. In Docker, mount the folder as a volume too, or the archive is lost when
the container is recreated:

```yaml
environment:
  - ARCHIVE_DIR=/archive
volumes:
  - ./output:/app/output
  - /path/to/archive:/archive
```

## Integration with tempest-dashboard

The dashboard mounts the `output/` directory as a Docker volume and serves
the latest image at `/camera/latest`. In your dashboard `docker-compose.yml`:

```yaml
volumes:
  - /data/tempest-logger/data:/data
  - /data/tempest-camera/output:/camera
```

## Part of a Larger Project

| Phase | Repo | Description | Status |
|---|---|---|---|
| 1 | `tempest-logger` | Data collection service | ✅ Complete |
| 2 | `tempest-analytics` | Derived calculations library | ✅ Complete |
| 3 | `tempest-dashboard` | Web visualisation | ✅ Complete |
| 4 | `tempest-camera` | Camera overlay and timelapse | ✅ Complete |
| 5 | `tempest-alerts` | Threshold alerting service (Go) | 📋 Planned |

## License

MIT
