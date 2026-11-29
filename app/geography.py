import re
import unicodedata

ALIASES = {"bangalore": "bengaluru", "gurgaon": "gurugram", "bombay": "mumbai",
           "new york city": "new york", "united states of america": "united states"}
PLACES = {
    "india": ("india", "bengaluru", "gurugram", "mumbai", "hyderabad", "pune", "chennai", "delhi", "noida"),
    "united states": ("united states", "usa", "u.s.", "us", "new york", "san francisco", "austin", "seattle", "boston", "chicago", "denver", "washington dc", "palo alto", "california"),
    "united kingdom": ("united kingdom", "uk", "london", "england", "scotland", "manchester"),
    "canada": ("canada", "toronto", "vancouver", "montreal"), "germany": ("germany", "berlin", "munich"),
    "france": ("france", "paris"), "australia": ("australia", "sydney", "melbourne"),
    "ireland": ("ireland", "dublin"), "netherlands": ("netherlands", "amsterdam"),
    "singapore": ("singapore",), "brazil": ("brazil", "sao paulo"), "japan": ("japan", "tokyo"),
    "spain": ("spain", "madrid", "barcelona"), "sweden": ("sweden", "stockholm"),
    "israel": ("israel", "tel aviv"), "poland": ("poland", "warsaw"), "portugal": ("portugal", "lisbon"),
    "mexico": ("mexico",), "south korea": ("south korea", "seoul"), "china": ("china", "beijing"),
    "taiwan": ("taiwan", "taipei"), "italy": ("italy", "milan"), "switzerland": ("switzerland", "zurich"),
}

def normalize(value):
    value = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().lower()
    for old, new in ALIASES.items():
        value = re.sub(r"\b" + re.escape(old) + r"\b", new, value)
    return " ".join(value.split())

def contains(text, word):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text) is not None

def country_key(value):
    value = normalize(value)
    return next((key for key, names in PLACES.items() if value in names), value)

def geography(location, title):
    loc = normalize(location)
    countries = [key for key, names in PLACES.items() if any(contains(loc, n) for n in names)]
    remote = bool(re.search(r"\b(remote|distributed|anywhere|worldwide|globally)\b", loc)
                  or re.search(r"(?:^remote\s*[-:|(]|[-|(,]\s*remote\b|\bfully remote\b)", normalize(title)))
    if re.search(r"\b(non[- ]remote|no remote|not remote)\b", loc + " " + normalize(title)):
        remote = False
    region = ""
    for label, pattern in (("global", r"worldwide|anywhere in the world|globally"),
                           ("americas", r"\b(americas|north america|latam)\b"),
                           ("emea", r"\b(emea|europe|european union)\b"),
                           ("apac", r"\b(apac|asia pacific|asia)\b")):
        if re.search(pattern, loc):
            region = label
            break
    return loc, countries, region, remote

def is_internship(title):
    return bool(re.search(r"\b(interns?|internships?|co[- ]?op|working student)\b", title, re.I))
