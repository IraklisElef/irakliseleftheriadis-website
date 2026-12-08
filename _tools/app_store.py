# Copies every app on the developer's App Store account into the site: python3 _tools/app_store.py
# Writes _data/store/<id>.json, plus the icon and iPhone screenshots to <id>/images/store/,
# and the first three phones cut out of their screenshots for the home cards.
# An app new to the store also gets _data/apps/<id>.yml, for anything set by hand, and <id>/index.md.
# Gemini writes each app's summary and features from its description, only when the description changes,
# with the free Gemini API key in GEMINI_API_KEY.
# Run daily by .github/workflows/app-store.yml; Pillow picks each icon's accent colour.
import hashlib, io, json, os, re, urllib.request
from collections import Counter
from PIL import Image, ImageFilter

DEVELOPER = "1686719703"
COUNTRY = "gr"
LANGUAGES = {"EN": "English", "EL": "Greek", "FI": "Finnish", "TR": "Turkish", "DE": "German", "FR": "French",
             "ES": "Spanish", "IT": "Italian", "NL": "Dutch", "PT": "Portuguese", "RU": "Russian", "SV": "Swedish"}
MODEL = "gemini-3.1-flash-lite"
# Font Awesome icons a feature may take.
ICONS = ["map", "map-location-dot", "location-dot", "route", "compass", "globe", "earth-europe", "filter", "magnifying-glass",
         "user-group", "users", "comments", "calendar-days", "clock", "hourglass-half", "chart-pie", "chart-line", "lock",
         "shield-halved", "gamepad", "trophy", "medal", "note-sticky", "phone", "share-nodes", "wallet", "book", "book-open",
         "music", "star", "heart", "face-smile", "moon", "bolt", "plug", "charging-station", "car", "camera", "pen", "list",
         "sitemap", "toolbox", "bell", "flag", "circle-check"]
PROMPT = """This is the App Store description of an iPhone app. Write the copy for the app's page on its developer's website.

summary: one plain sentence, between 95 and 125 characters, saying what the app is and who it is for; the page shows it on exactly two lines. No hype, no exclamation marks.
features: exactly six cards, or exactly nine when the app has that many clearly distinct things, so they fill rows of three. Each title is two to four words; each text is one short line, under 70 characters, with no full stop at the end. Group related small features into one card rather than listing them all. Pick the icon that fits best.
Write in the description's language, keep its spelling, and say nothing the description doesn't.

<description>
{}
</description>"""
SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "features": {"type": "array", "items": {
            "type": "object",
            "properties": {"title": {"type": "string"}, "text": {"type": "string"}, "fa": {"type": "string", "enum": ICONS}},
            "required": ["title", "text", "fa"],
            "additionalProperties": False,
        }},
    },
    "required": ["summary", "features"],
    "additionalProperties": False,
}
root = os.path.join(os.path.dirname(__file__), "..")

def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except OSError:
            if attempt == tries - 1:
                raise

def write(description, before):
    """The summary and features for a description, from Gemini; the last ones written while the description is the same.
    Should Gemini be out of reach (no key, or the free quota used up), the last ones stay, and the next run tries again."""
    # A new prompt counts as a change too, so the copy follows it.
    source = hashlib.sha256((PROMPT + description).encode()).hexdigest()
    kept = {key: before[key] for key in ("source", "summary", "features") if key in before}
    if before.get("source") == source:
        return kept
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps({
            "contents": [{"parts": [{"text": PROMPT.format(description)}]}],
            "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": SCHEMA},
        }).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")},
    )
    try:
        response = json.loads(fetch(request))
        written = json.loads(response["candidates"][0]["content"]["parts"][0]["text"])
    except (OSError, KeyError, IndexError, ValueError) as error:
        print(f"  Gemini is out of reach, so the summary stays as it was: {error}")
        return kept
    # The cards fill rows of three: six, or nine.
    if len(written["features"]) < 6:
        print(f"  Gemini wrote {len(written['features'])} features, too few for two rows, so the summary stays as it was")
        return kept
    written["features"] = written["features"][:9 if len(written["features"]) >= 9 else 6]
    return {"source": source, **written}

def accent(icon):
    """The icon's most common vivid colour, or a neutral blue for an icon without one."""
    pixels = Image.open(io.BytesIO(icon)).convert("RGB").resize((64, 64)).quantize(16).convert("RGB").get_flattened_data()
    vivid = Counter(p for p in pixels if max(p) - min(p) > 60 and 50 < max(p))
    r, g, b = vivid.most_common(1)[0][0] if vivid else (26, 143, 227)
    return f"#{r:02x}{g:02x}{b:02x}"

def phone(shot):
    """The phone alone, cut out of a store screenshot, or None when it can't be told from the background.
    The background is whatever joins the edges in small steps, so a gradient or a soft shadow goes too;
    the phone is then the largest piece left, which leaves out the caption."""
    image = Image.open(io.BytesIO(shot)).convert("RGB")
    w, h = image.size
    px = image.load()
    near = lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) <= 6
    # The bottom edge isn't a seed: a phone may run off it.
    stack = [(x, 0) for x in range(w)] + [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    seen = bytearray(w * h)
    for x, y in stack:
        seen[y * w + x] = 1
    while stack:
        x, y = stack.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx] and near(px[x, y], px[nx, ny]):
                seen[ny * w + nx] = 1
                stack.append((nx, ny))
    largest = []
    for start in range(w * h):
        if seen[start]:
            continue
        seen[start] = 1
        piece, stack = [start], [start]
        while stack:
            i = stack.pop()
            x, y = i % w, i // w
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx]:
                    seen[ny * w + nx] = 1
                    piece.append(ny * w + nx)
                    stack.append(ny * w + nx)
        if len(piece) > len(largest):
            largest = piece
    alpha = Image.new("L", (w, h))
    a = alpha.load()
    for i in largest:
        a[i % w, i // w] = 255
    # One pixel in from the edge, so no light fringe is left around the phone.
    alpha = alpha.filter(ImageFilter.MinFilter(3))
    left, top, right, bottom = alpha.getbbox() or (0, 0, w, h)
    if right - left > w * .95 or bottom - top < h * .5:
        return None
    image.putalpha(alpha)
    out = io.BytesIO()
    image.crop((left, top, right, bottom)).save(out, "WEBP", quality=85)
    return out.getvalue()

# Apps already on the site keep their folder; a new one takes its folder from its name.
known = {}
for file in os.listdir(f"{root}/_data/apps"):
    match = re.search(r'^app_store_id:\s*"?(\d+)', open(f"{root}/_data/apps/{file}").read(), re.M)
    if match:
        known[match.group(1)] = file.rsplit(".", 1)[0]

lookup = json.loads(fetch(f"https://itunes.apple.com/lookup?id={DEVELOPER}&entity=software&country={COUNTRY}"))
for listing in (result for result in lookup["results"] if result["wrapperType"] == "software"):
    store_id = str(listing["trackId"])
    app = known.get(store_id) or re.sub(r"[^a-z0-9]+", "-", listing["trackName"].lower()).strip("-")
    if store_id not in known:
        # An app set up by hand before release (for its legal pages) keeps its yml and page, and gains its store id.
        yml = f"{root}/_data/apps/{app}.yml"
        if os.path.exists(yml):
            open(yml, "a").write(f'app_store_id: "{store_id}"\n')
        else:
            open(yml, "w").write(f'# Anything set here wins over the App Store listing.\napp_store_id: "{store_id}"\n')
        os.makedirs(f"{root}/{app}", exist_ok=True)
        if not os.path.exists(f"{root}/{app}/index.md"):
            open(f"{root}/{app}/index.md", "w").write(f"---\nlayout: app\napp: {app}\n---\n")
        print(f"{app}: new on the site")

    images = f"{root}/{app}/images/store"
    os.makedirs(images, exist_ok=True)
    for old in os.listdir(images):
        os.remove(f"{images}/{old}")
    icon = fetch(listing["artworkUrl512"])
    open(f"{images}/icon.png", "wb").write(icon)
    screenshots, phones = [], []
    for number, url in enumerate(listing["screenshotUrls"], 1):
        # Screenshot URLs end in their size, e.g. /392x696bb.png; ask for 600px wide instead.
        shot = fetch(url.rsplit("/", 1)[0] + "/600x0w.jpg")
        open(f"{images}/{number}.jpg", "wb").write(shot)
        screenshots.append(f"images/store/{number}.jpg")
        # The home card shows the first three phones without their backgrounds.
        cut = phone(shot) if number <= 3 else None
        if cut:
            open(f"{images}/phone-{number}.webp", "wb").write(cut)
            phones.append(f"images/store/phone-{number}.webp")

    path = f"{root}/_data/store/{app}.json"
    before = json.load(open(path)) if os.path.exists(path) else {}
    store = {
        "name": listing["trackName"],
        "url": listing["trackViewUrl"].split("?")[0],
        "icon": "images/store/icon.png",
        "accent": accent(icon),
        **write(listing["description"].strip(), before),
        "category": listing["primaryGenreName"],
        "age": listing["contentAdvisoryRating"],
        "size": f'{int(listing["fileSizeBytes"]) / 1e6:.1f} MB',
        "requires": f'iOS {listing["minimumOsVersion"]} or later',
        "languages": [LANGUAGES.get(code, code) for code in listing.get("languageCodesISO2A", [])],
        "price": listing["formattedPrice"],
        "screenshots": screenshots,
    }
    # Only all three, or the card would mix phones with whole screenshots.
    if len(phones) == 3:
        store["phones"] = phones
    os.makedirs(f"{root}/_data/store", exist_ok=True)
    with open(path, "w") as out:
        json.dump(store, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(f"{app}: {store['name']}, {len(store['features'])} features, {len(screenshots)} screenshots")
