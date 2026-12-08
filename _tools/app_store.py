# Copies every app on the developer's App Store account into the site: python3 _tools/app_store.py
# Writes _data/store/<id>.json, plus the icon and iPhone screenshots to <id>/images/store/.
# An app new to the store also gets _data/apps/<id>.yml, for anything set by hand, and <id>/index.md.
# Run daily by .github/workflows/app-store.yml; Pillow picks each icon's accent colour.
import io, json, os, re, urllib.request
from collections import Counter
from PIL import Image

DEVELOPER = "1686719703"
COUNTRY = "gr"
LANGUAGES = {"EN": "English", "EL": "Greek", "FI": "Finnish", "TR": "Turkish", "DE": "German", "FR": "French",
             "ES": "Spanish", "IT": "Italian", "NL": "Dutch", "PT": "Portuguese", "RU": "Russian", "SV": "Swedish"}
# A feature's icon comes from the first of these words in its title; any other feature gets a tick.
ICONS = {"map": "map", "filter": "filter", "search": "magnifying-glass", "friend": "user-group", "community": "users",
         "calendar": "calendar", "statistic": "chart-pie", "insight": "chart-line", "privacy": "lock", "private": "lock",
         "game": "gamepad", "achievement": "trophy", "leaderboard": "trophy", "note": "note-sticky", "compass": "compass",
         "phone": "phone", "shar": "share-nodes", "financ": "wallet", "slang": "comment", "vocabulary": "book",
         "manual": "book-open", "verse": "music", "countdown": "clock", "counter": "clock", "favourite": "star",
         "dark": "moon", "light": "sun", "location": "location-dot", "direction": "route", "global": "globe",
         "point": "star", "post": "pen", "hierarch": "sitemap", "equipment": "toolbox", "service": "list"}
root = os.path.join(os.path.dirname(__file__), "..")

def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except OSError:
            if attempt == tries - 1:
                raise

def split(description):
    """The description's opening, and its feature list, written either as "- Title: text" lines or as a short title line over its text.
    The page shows the opening as About and the list as Features, so nothing on it is said twice."""
    found = [(match.start(), *match.groups()) for match in re.finditer(r"(?m)^[ \t]*[-•*–][ \t]*([^:\n]{2,40}):[ \t]*(.+)", description)]
    if not found:
        found = [(match.start(), match.group(1).strip(), match.group(2).strip())
                 for match in re.finditer(r"(?m)(?:^|\n\n)([^\n]+)\n([^\n]+)", description)
                 if len(match.group(1).split()) <= 6 and not match.group(1).rstrip().endswith((".", ":", "!"))]
    # The opening stops at the first feature, without a "Key Features:" heading over the list.
    opening = description[:found[0][0]] if found else description
    opening = re.sub(r"\n[^\n]*features?:?\s*$", "", opening.strip(), flags=re.I).strip()
    return opening, [{"title": title, "text": re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0],
                      "fa": next((icon for word, icon in ICONS.items() if word in title.lower()), "circle-check")}
                     for _, title, text in found]

def accent(icon):
    """The icon's most common vivid colour, or a neutral blue for an icon without one."""
    pixels = Image.open(io.BytesIO(icon)).convert("RGB").resize((64, 64)).quantize(16).convert("RGB").get_flattened_data()
    vivid = Counter(p for p in pixels if max(p) - min(p) > 60 and 50 < max(p))
    r, g, b = vivid.most_common(1)[0][0] if vivid else (26, 143, 227)
    return f"#{r:02x}{g:02x}{b:02x}"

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
        open(f"{root}/_data/apps/{app}.yml", "w").write(f'# Anything set here wins over the App Store listing.\napp_store_id: "{store_id}"\n')
        os.makedirs(f"{root}/{app}", exist_ok=True)
        open(f"{root}/{app}/index.md", "w").write(f"---\nlayout: app\napp: {app}\n---\n")
        print(f"{app}: new on the site")

    images = f"{root}/{app}/images/store"
    os.makedirs(images, exist_ok=True)
    for old in os.listdir(images):
        os.remove(f"{images}/{old}")
    icon = fetch(listing["artworkUrl512"])
    open(f"{images}/icon.png", "wb").write(icon)
    screenshots = []
    for number, url in enumerate(listing["screenshotUrls"], 1):
        # Screenshot URLs end in their size, e.g. /392x696bb.png; ask for 600px wide instead.
        open(f"{images}/{number}.jpg", "wb").write(fetch(url.rsplit("/", 1)[0] + "/600x0w.jpg"))
        screenshots.append(f"images/store/{number}.jpg")

    opening, feature_list = split(listing["description"].strip())
    store = {
        "name": listing["trackName"],
        "url": listing["trackViewUrl"].split("?")[0],
        "icon": "images/store/icon.png",
        "accent": accent(icon),
        "about": opening,
        "features": feature_list,
        "category": listing["primaryGenreName"],
        "age": listing["contentAdvisoryRating"],
        "size": f'{int(listing["fileSizeBytes"]) / 1e6:.1f} MB',
        "requires": f'iOS {listing["minimumOsVersion"]} or later',
        "languages": [LANGUAGES.get(code, code) for code in listing.get("languageCodesISO2A", [])],
        "price": listing["formattedPrice"],
        "screenshots": screenshots,
    }
    os.makedirs(f"{root}/_data/store", exist_ok=True)
    with open(f"{root}/_data/store/{app}.json", "w") as out:
        json.dump(store, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(f"{app}: {store['name']}, {len(store['features'])} features, {len(screenshots)} screenshots")
