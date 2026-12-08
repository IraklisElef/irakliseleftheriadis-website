# Copies each app's App Store listing into the site: python3 _tools/app_store.py [app id ...]
# Writes _data/store/<id>.json and the listing's iPhone screenshots to <id>/images/store/.
# Rerun it whenever a listing changes; apps not on the store yet are skipped.
import json, os, re, sys, urllib.request

COUNTRY = "gr"
LANGUAGES = {"EN": "English", "EL": "Greek", "FI": "Finnish", "TR": "Turkish", "DE": "German", "FR": "French",
             "ES": "Spanish", "IT": "Italian", "NL": "Dutch", "PT": "Portuguese", "RU": "Russian", "SV": "Swedish"}
root = os.path.join(os.path.dirname(__file__), "..")

def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except OSError:
            if attempt == tries - 1:
                raise

apps = sys.argv[1:] or sorted(f[:-4] for f in os.listdir(f"{root}/_data/apps") if f.endswith(".yml"))
for app in apps:
    data = open(f"{root}/_data/apps/{app}.yml").read()
    store_id = re.search(r'^app_store_id:\s*"?(\d+)', data, re.M).group(1)
    results = json.loads(fetch(f"https://itunes.apple.com/lookup?id={store_id}&country={COUNTRY}"))["results"]
    if not results:
        print(f"{app}: not on the {COUNTRY.upper()} App Store, skipped")
        continue
    listing = results[0]

    shots_dir = f"{root}/{app}/images/store"
    os.makedirs(shots_dir, exist_ok=True)
    for old in os.listdir(shots_dir):
        os.remove(f"{shots_dir}/{old}")
    screenshots = []
    for number, url in enumerate(listing["screenshotUrls"], 1):
        # Screenshot URLs end in their size, e.g. /392x696bb.png; ask for 600px wide instead.
        name = f"{number}.jpg"
        open(f"{shots_dir}/{name}", "wb").write(fetch(url.rsplit("/", 1)[0] + "/600x0w.jpg"))
        screenshots.append(f"images/store/{name}")

    store = {
        "url": listing["trackViewUrl"].split("?")[0],
        "rating": f'{listing.get("averageUserRating", 0):.1f}',
        "rating_count": listing.get("userRatingCount", 0),
        "version": listing["version"],
        "updated": listing["currentVersionReleaseDate"],
        "release_notes": listing.get("releaseNotes", "").strip(),
        "description": listing["description"].strip(),
        "category": listing["primaryGenreName"],
        "age": listing["contentAdvisoryRating"],
        "size": f'{int(listing["fileSizeBytes"]) / 1e6:.1f} MB',
        "requires": f'iOS {listing["minimumOsVersion"]} or later',
        "languages": [LANGUAGES.get(code, code) for code in listing.get("languageCodesISO2A", [])],
        "price": listing["formattedPrice"],
        "seller": listing["sellerName"],
        "screenshots": screenshots,
    }
    os.makedirs(f"{root}/_data/store", exist_ok=True)
    with open(f"{root}/_data/store/{app}.json", "w") as out:
        json.dump(store, out, indent=2, ensure_ascii=False)
        out.write("\n")
    print(f"{app}: {listing['trackName']} {store['version']}, {len(screenshots)} screenshots")
