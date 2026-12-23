"""The UFO topic. It is not sorted into good and bad. Instead a story has to come from
a trusted outlet, be about the subject, and not be filler. Edit the lists to change that."""
import re, urllib.parse

# Only these publishers may appear through a search. Everyone else is dropped.
TRUSTED = set("""
newsnationnow.com liberationtimes.com theblackvault.com defensescoop.com 8newsnow.com mysterywire.com thesolfoundation.org
war.gov defense.gov aaro.mil nasa.gov dni.gov archives.gov congress.gov house.gov senate.gov whitehouse.gov
apnews.com reuters.com nytimes.com washingtonpost.com wsj.com politico.com thehill.com usnews.com npr.org pbs.org
abcnews.go.com abcnews.com cbsnews.com nbcnews.com cnn.com foxnews.com usatoday.com bbc.com bbc.co.uk theguardian.com
defenseone.com militarytimes.com twz.com stripes.com breakingdefense.com airandspaceforces.com
scientificamerican.com newscientist.com space.com bigthink.com phys.org earthsky.org thecrimson.com harvard.edu stanford.edu
sltrib.com deseret.com ksl.com kutv.com fox13now.com avi-loeb.medium.com
""".split())

ABOUT = re.compile(r"\bUFOs?\b|\bU\.F\.O|\bUAPs?\b|unidentified (aerial|anomalous|flying)|\bAARO\b|skinwalker|flying saucers?|non-?human (intelligence|biolog\w+|origin|craft)"
                   r"|extraterrestrial|\balien (bod\w+|craft|spacecraft|technology|artifacts?|recovery|life|files?|star)", re.I)
NAMES = re.compile(r"\b(Coulthart|George Knapp|Corbell|Jesse Michels|Grusch|Elizondo|Loeb(?! Barrier)|Garry Nolan|Gallaudet|Galileo Project|IM1|Sol Foundation)\b")

FILLER = re.compile(r"\blego\b|\bmovies?\b|\bfilm\b|box office|trailer|\bepisode recap|\bseason \d|concept art|video ?games?|\bgamers?\b|\bgaming\b|\btoys?\b|horoscope|zodiac|\bquiz\b|festival|parade|costume|halloween"
                    r"|disclosure day|joe rogan|\b(weird|strang|creep|wild|craz|spook|bizarr)est\b|\btop \d+\b|things (to|you) (know|need)|what to know|everything we know|explained$"
                    r"|\bgift|\bmerch\b|\bcrypto|\bstocks?\b|\betf\b|best (books|podcasts|documentaries)|you won.t believe|goes viral|mind-?blowing|psychic|tarot|\bbest of\b|\bre-?(run|air|broadcast)\b|\bencore\b|^promo\b|\bbonus clip", re.I)

# Every outlet covers a Pentagon file release. Keep one story per release and list the rest beside it.
RELEASE = re.compile(r"(?=.*\b(pentagon|government|trump|war department|department of war|white house|\bUS\b|U\.S\.))(?=.*\b(releas\w+|unveil\w*|publish\w*|drops?|declassif\w+)\b)(?=.*\b(files?|batch|footage|documents|records|videos?)\b)", re.I)

def host(url):
    return re.sub(r"^www\.", "", urllib.parse.urlsplit(url or "").netloc.lower())

def trusted(domain):
    return any(domain == t or domain.endswith("." + t) for t in TRUSTED)

def allowed(title, summary, domain, how):
    """how: 'all' for an outlet that only covers this, 'about' for a trusted outlet that covers other things too, 'title' for the same but ignoring its show notes, 'search' for a search."""
    if FILLER.search(title):
        return False
    if how == "all":
        return True
    on_topic = bool(ABOUT.search(title) or NAMES.search(title))
    if how in ("about", "title"):
        return on_topic or bool(re.search(r"\baliens?\b", title, re.I) or (how == "about" and ABOUT.search(summary)))
    return on_topic and trusted(domain)
