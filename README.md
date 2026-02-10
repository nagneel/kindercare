
# KinderCare Media Sync

Download photos and videos with metadata from the KinderCare website (Himama platform) for archiving.

Based on https://github.com/tkuppens/kindercare

## Features

- Browser-based UI with real-time progress tracking
- Downloads photos (JPEG) and videos (MP4) with embedded metadata
- Optional image captioning (adds title/description to photos)
- Configurable download limits (50 / 100 / 250 / 500 / all)
- Packages everything into a ZIP file for easy download
- Runs locally — your data stays on your computer

## Requirements

- Python 3.8+
- `ffmpeg` (optional, for video conversion)

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```bash
python run.py
```

This starts the web server at [http://localhost:5001](http://localhost:5001) and opens your browser automatically.

### Steps in the UI

1. **Session Cookie** — Log in to [classroom.kindercare.com](https://classroom.kindercare.com), open DevTools (F12), go to Application > Cookies, and copy the `_himama_session` value.
2. **Child ID** — From your KinderCare account URL: `classroom.kindercare.com/accounts/XXXXXX` — the number after `/accounts/` is the Child ID.
3. **Options** — Choose a download limit and whether to add captions to images.
4. **Validate & Download** — Click Validate, then Start Download. A ZIP file will be ready when complete.

## Configuration

Environment variables:

| Variable     | Default | Description               |
|--------------|---------|---------------------------|
| `PORT`       | 5001    | Server port               |
| `DEBUG`      | false   | Enable Flask debug mode   |
| `SECRET_KEY` | random  | Flask session secret key  |

## Dependencies

**Python packages** (`requirements.txt`):
- `Flask` — Web framework
- `requests` — HTTP client
- `Pillow` — Image processing
- `piexif` — EXIF metadata

**System** (optional):
- `ffmpeg` — Video format conversion (MOV → MP4)
