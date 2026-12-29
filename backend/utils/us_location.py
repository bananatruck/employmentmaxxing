"""Whether a job can be done from the United States, going by its location text."""

import re

STATES = (
    "alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho illinois "
    "indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri montana "
    "nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia washington wisconsin wyoming"
).split() + [
    "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "rhode island",
    "south carolina", "south dakota", "west virginia", "district of columbia",
]
CODES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
    "RI SC SD TN TX UT VT VA WA WV WI WY DC"
).split()
CITIES = [
    "new york city", "nyc", "san francisco", "sf", "bay area", "los angeles", "seattle", "austin", "boston", "chicago",
    "denver", "atlanta", "miami", "san diego", "palo alto", "mountain view", "menlo park", "san jose", "sunnyvale",
    "santa clara", "redwood city", "san mateo", "brooklyn", "philadelphia", "houston", "dallas", "phoenix", "pittsburgh",
    "washington dc", "washington, d.c.", "silicon valley", "salt lake city", "minneapolis", "detroit", "nashville",
]
ELSEWHERE = [
    "canada", "ontario", "toronto", "vancouver", "montreal", "ottawa", "calgary", "waterloo", "mexico", "mexico city",
    "brazil", "sao paulo", "são paulo", "argentina", "buenos aires", "colombia", "bogota", "chile", "peru", "costa rica",
    "uk", "united kingdom", "england", "scotland", "london", "manchester", "edinburgh", "cambridge, uk", "ireland", "dublin",
    "france", "paris", "germany", "berlin", "munich", "hamburg", "spain", "madrid", "barcelona", "portugal", "lisbon",
    "italy", "milan", "netherlands", "amsterdam", "belgium", "brussels", "switzerland", "zurich", "zürich", "geneva", "basel", "lausanne",
    "austria", "vienna", "sweden", "stockholm", "denmark", "copenhagen", "norway", "oslo", "finland", "helsinki", "poland",
    "warsaw", "krakow", "czech", "prague", "hungary", "budapest", "romania", "bucharest", "serbia", "belgrade", "greece",
    "athens", "ukraine", "estonia", "lithuania", "latvia", "bulgaria", "sofia", "croatia", "luxembourg", "turkey",
    "istanbul", "israel", "tel aviv", "uae", "dubai", "abu dhabi", "united arab emirates", "saudi arabia", "riyadh",
    "qatar", "doha", "kuwait", "bahrain", "jordan", "morocco", "ghana", "kazakhstan", "armenia", "georgia, ge",
    "tbilisi", "cyprus", "malta", "iceland", "slovakia", "slovenia", "lyon", "toulouse", "grenoble", "leeds", "bristol",
    "oxford, uk", "frankfurt", "cologne", "stuttgart", "rotterdam", "eindhoven", "antwerp", "gothenburg", "haifa",
    "herzliya", "quebec", "québec", "guadalajara", "monterrey, mx", "medellin", "santiago", "lima", "ho chi minh",
    "egypt", "cairo", "nigeria", "lagos", "kenya", "nairobi", "south africa", "cape town", "india", "bengaluru",
    "bangalore", "hyderabad", "mumbai", "delhi", "gurgaon", "gurugram", "noida", "pune", "chennai", "pakistan",
    "bangladesh", "sri lanka", "china", "beijing", "shanghai", "shenzhen", "hong kong", "taiwan", "taipei", "japan",
    "tokyo", "osaka", "korea", "seoul", "singapore", "malaysia", "kuala lumpur", "indonesia", "jakarta", "thailand",
    "bangkok", "vietnam", "hanoi", "philippines", "manila", "australia", "sydney", "melbourne", "brisbane",
    "new zealand", "auckland", "emea", "apac", "latam", "europe", "european union", "asia",
]


def _any(words: list[str]) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, words)) + r")(?!\w)", re.IGNORECASE)


_US = _any(["united states", "usa", "u.s.", "u.s.a.", *[s for s in STATES if s != "georgia"], *CITIES])
_CODE = re.compile(r"(?:^|[,(/|\s-])\s*(?:US|" + "|".join(CODES) + r")\b(?![a-z])")  # case matters: "IN", not "in"
_ELSEWHERE = _any(ELSEWHERE)
# Country codes that are also state codes: "Bengaluru, IN" is not Indiana.
_COUNTRY_CODE = re.compile(
    r"(?:bengaluru|bangalore|hyderabad|mumbai|delhi|gurgaon|gurugram|noida|pune|chennai|india)\b.*\bIN\b"
    r"|(?:berlin|munich|hamburg|frankfurt|cologne|germany)\b.*\bDE\b"
    r"|(?:toronto|vancouver|montreal|ottawa|calgary|waterloo|ontario|canada)\b.*\bCA\b"
    r"|(?:bogota|medellin|colombia)\b.*\bCO\b|(?:tel aviv|haifa|israel)\b.*\bIL\b",
    re.IGNORECASE,
)


def names_us_place(text: str) -> bool:
    places = re.split(r"[;|]|\s+or\s+", text)
    return any((_US.search(p) or _CODE.search(p)) and not _COUNTRY_CODE.search(p) for p in places)


def is_us_location(location: str = "", title: str = "") -> bool:
    """
    Kept when any listed place is in the US, or when the text names no place.
    "Dublin, OH" is Ohio, "Dublin" is Ireland, "New York; London" is kept.
    """
    for text in (location or "", title or ""):
        if names_us_place(text):
            return True
        if _ELSEWHERE.search(text):
            return False
    return True
