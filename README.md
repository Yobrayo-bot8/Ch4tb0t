# YOBRIX AI — Screenshot Annotation Studio

YOBRIX AI is a private, single-user visual annotation studio. Upload one screenshot, describe the exact marks you need, and receive a finished annotated image that can be downloaded and placed into an ebook, tutorial, presentation or guide.

## What it does

- Accepts PNG, JPG, JPEG and WEBP screenshots, one at a time.
- Uses a configured multimodal AI model to inspect the actual screenshot and translate the user's prompt into precise annotation coordinates.
- Supports arrows, hand-drawn-style circles, circled or plain numbers, curly braces, rectangles, translucent highlights, underlines and freehand marks.
- Follows the requested order and numbering. The model is instructed not to invent UI elements or add marks that were not requested.
- Renders marks as a high-resolution transparent overlay. Untouched source pixels are not resampled.
- Produces a lossless PNG at the original pixel dimensions.
- Saves a private server-side history of original and annotated files with download links.

## AI providers and model routing

The existing private provider configuration is reused at:
~/.config/ebook_studio/providers.json (or the path set by AI_CONFIG_PATH).

Supported providers: OpenRouter, Gemini, OpenAI and AIMLAPI. The visual-analysis model pool is configurable in the sidebar. OpenRouter model IDs are tried in the order listed. Use vision-capable models; text-only models cannot inspect screenshots. Gemini, OpenAI and AIMLAPI can be used as configured fallbacks when available.

Model availability, image-input support, free quotas and provider pricing can change. Check provider billing before running large images or repeated requests.

## Run

1. Use Python 3.11 or newer.
2. Install dependencies: pip install -r requirements.txt.
3. Set a long, unique APP_PASSWORD.
4. Configure provider keys in the sidebar or the private provider settings file.
5. Run streamlit run app.py.

## Data and privacy

Original uploads, annotated PNGs and history are stored under data/yobrix_annotation/ by default. Set YOBRIX_DATA_DIR to choose another durable private directory. Keep this directory out of public web roots and backups that are not access-controlled. Provider API keys are stored outside the repository with owner-only file permissions; they are not encrypted at rest.

## Accuracy boundaries

The model proposes annotation positions from the visible screenshot; local rendering draws the marks. Very small controls, blurry screenshots, overlapping content or vague instructions can lead to inaccurate positions. Inspect the output before using it in a published guide. If a mark is misplaced, refine the prompt and run again. YOBRIX does not interact with the website shown in a screenshot and does not submit forms or perform actions on the user's behalf.
