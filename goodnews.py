"""Decides whether a headline is good news. Plain word rules, no AI, so every
decision can be explained and changed by editing the lists below."""
import re

# Phrases where a grim word is actually good news. Checked first, then removed
# from the text so the grim word inside them is not counted against the story.
GOOD_PHRASES = r"""
(kill|destroy|attack|fight|shrink|eliminat|target)\w* (\w+ ){0,3}(cancer|tumou?rs?|bacteria|virus\w*|superbugs?|malaria|parasites?|cells)
(cancer|disease|death|deaths|mortality|poverty|crime|murder|homicide|homicides|violence|overdose|overdoses|suicide|unemployment|inflation|emissions|pollution|hunger|deforestation|extinction|infection|infections|malaria|hiv|smoking|shootings) (\w+ ){0,3}(fall|falls|fell|falling|drop|drops|dropped|decline|declines|declined|declining|plunge|plunges|plummet|plummets|plummeted|halved|eliminated|eradicated|down|lowest|cured?|treatment|vaccine|survivors?|breakthrough|free)
(fall|drop|decline|reduction|reduc\w+|cut\w*|lower\w*|prevent\w*|slash\w*|halv\w+|end\w*|fewer|less|beat\w*|cur\w+|treat\w*|surviv\w+|revers\w+|eradicat\w+|eliminat\w+|detect\w*|against|slow\w*|stop\w*) (\w+ ){0,3}(cancer|disease|deaths?|mortality|poverty|crime|homicides?|violence|overdoses?|suicides?|emissions|pollution|hunger|deforestation|extinction|infections?|malaria|hiv|alzheimer\w*|parkinson\w*|dementia|diabetes|seizures|pain|stroke|depression)
(back|return\w*|sav\w+|rescu\w+|recover\w*|pulled) (\w+ ){0,3}(from )?(\w+ ){0,2}(extinction|brink|death|fire|flood\w*|drowning)
no longer (endangered|extinct)
(lower|reduc|cut|revers|prevent|slow|treat|slash)\w* ([\w’',-]+ ){0,6}(risk|loss|failure|stress|decline|addiction|injur\w+)
(ceasefire|peace deal|peace agreement)
""".strip().splitlines()

# Phrases where a grim word means nothing grim. Removed without adding a point.
NEUTRAL_PHRASES = r"""
offensive (tackle|line|line(man|men)|guard|coordinator|player|rookie|captain)|shoot(s|ing)? (guard|percentage)|sudden death|hits? (milestone|record)s?|cold war|star wars|dying wish|weight[- ]loss( drugs?)?|losing weight|low[- ]risk|exploding stars?|supernova\w*|black holes?|secret weapon|launch vehicles?|pull requests?|(space|titan|lunar|mars) probes?
(health|mental health|public health|healthcare)
""".strip().splitlines()

# Not really news.
JUNK = re.compile(r"horoscope|\bannual report\b|memo series|^release: |^a quote from |\bepisode \d+|more headlines$|\((nasdaq|nyse)?:? ?[A-Z]{3,5}\)|nasdaq:|nyse:|market cap\b.*[:/]|undervalued|opens in new tab|^clarification|volunteers? (are )?(sought|needed|wanted)|\b(seek|seeks|seeking|needs?)\b.*volunteers|^the latest news$|better buy|stocks? to buy|\bstock(s)?\b.*\bbuy\b", re.I)

# Any one of these in a headline holds the story back.
HARD = r"""
dead|die|dies|died|deceased|dying|deaths?|deadly|killed|killing|kills|killer|fatal\w*|murder\w*|homicide\w*|manslaughter|slain|corpse|obituary|mourn\w*|grief|posthumous\w*|pass(es|ed) away|remembering|in memoriam|legacy of|the late|late (singer|actor|actress|star|musician|founder|president|father|mother)|griev\w+|passed away|funeral
wars?|warfare|airstrikes?|air strikes?|missiles?|bomb\w*|troops|invasion|invade\w*|hostages?|militants?|terror\w*|genocide|drone strikes?|casualt\w+|nuclear weapons?|military strikes?
shooting|shootings|gunman|gunmen|shot (at|by|in|during)|stabb\w+|assault\w*|rape\w*|raping|abus\w+|kidnap\w*|abduct\w*|traffick\w+|molest\w*|robber\w*|arrest\w*|convicted|sentenced|prison|jailed|indict\w*|felony|manhunt|suspects?|police say|violen\w+|torture\w*
suicid\w*|self-harm|overdos\w+
earthquake|tsunami|hurricane|tornado\w*|wildfires?|floods|flooding|landslide|derail\w*|plane crash|crash(es|ed)?|explosion|explod\w+|collaps\w+|evacuat\w+|famine|disaster\w*|catastroph\w+
layoffs?|laid off|lays off|laying off|job cuts|cuts? \S+ jobs|slash\w* jobs|bankrupt\w*|recession|foreclos\w+|shutdown|shuts down|shutting down
lawsuit\w*|sues|sued|suing|fraud\w*|scam\w*|scandal\w*|corrupt\w*|bribe\w*|impeach\w*|deport\w*|racis\w+|extort\w*|ransomware|data breach\w*|hacked|hackers|cyberattack\w*|deepfake\w*|blackmail\w*
(cancer|tumou?r)s?( to)? (growth|grow|grows|spread|spreads)|outbreaks?|ebola|measles|mpox|bird flu|\d+ (new |more |confirmed )*(\w+ )?cases|pandemic|epidemic|contaminat\w+|recalls?|toxic
doom\w*|apocalyp\w+|horrif\w+|horror|tragic\w*|tragedy|devastat\w+|heartbreak\w*|nightmare
""".strip().splitlines()

# Softer signs. Each takes a point off.
SOFT = r"""
warn\w*|threat\w*|fears?|afraid|worr\w+|concern\w*|anxi\w+|alarm\w*|danger\w*|risks?|risky|crisis|crises|panic|scar(y|es|ed)|unsafe|harm\w*|hurt|hurts|hurting|injur\w+|suffer\w*|victims?|chaos|turmoil|dire
fail\w*|loss|losses|lose|loses|losing|lost|worst|worse\w*|bad|terrible|awful|struggl\w+|declin\w+|plung\w+|plummet\w*|slump\w*|tumbl\w+|sinks?|crackdown|bubble|backlash|outrage\w*|anger\w*|angry|furious|slam\w*|blast(s|ed)?|condemn\w*|critici\w+|critics|accus\w+|alleg\w+|den(y|ies|ied)|blam\w+|feud|clash\w*|protest\w*|dispute\w*|controvers\w+|sanctions?|tariffs?|ban|bans|banned|probes? into|probed|investigated|investigation into|under investigation|fined|penalt\w+|violat\w+|mislead\w*|misinformation|hallucinat\w*|cheat\w*|steal\w*|stole\w*|theft|jobless|replac(e|es|ing) (workers|jobs|humans)|slop|ruin\w*|destroy\w*|kill|poison\w*|addicted|addictive|hacking|offensive|malware|curbs|ultimatum|escalat\w+|nuclear forces|strikes? (on|in|by)|on strike|hospitali[sz]ed|clusters?|infections|virus(es)?|surges?|severe|storms?|roadblock|uneasy|slides?|slid|falls?|fell|unemployed|defeat\w*|topple\w*|hits?|overturn\w*|illegal\w*|suspend\w*|secret meetings?|dysfunction|sociopath\w*|regime|annexed|occupied|disorder|problems?|cancell?ed|will not take place|deficit|debt|outage\w*|vulnerab\w+|exploit\w*|attack\w*|weapons?|military|disturbing|grim|bleak|gloom\w*|sad|cruel\w*|hate|toll|meltdown|shortage\w*|delay\w*|reject\w*|quit|quits|resign\w*|fired|ousted
""".strip().splitlines()

# Signs of good news. Each adds a point.
GOOD = r"""
breakthrough\w*|cure[sd]?|heals?|healed|healing|recover(s|ed|y|ing)|surviv(es|ed|or|ors)|saves?|saved|saving|rescu\w+|reunit\w+|protect\w*|restor\w+|reviv\w+|thriv\w+|flourish\w*|rebound\w*|comeback
holiday cheer|(get|gets|early Christmas|gifted|treated to|surpris\w+ with) .*shopping spree|toy shopping|(bikes?|toys?|coats?|shoes?|meals?|turkeys?) giveaway|(gifts|bikes|coats|shoes) (to|for) (\w+ ){0,3}(kids|children|famil\w+|students|veterans|patients)|honorary (\w+ ){0,3}(player|teammate|captain|firefighter|deputy|officer)|special trip|kind|kindness|generous\w*|generosity|donat\w+|volunteer\w*|charit\w+|helps?|helped|helping|heartwarming|uplifting|inspir\w+|hero|heroes|heroic|grateful|gratitude|joy\w*|happy|happier|happiness|delight\w*|smil\w+|love[sd]?|celebrat\w+|surpris(es|ed) \w+ with|friend\w*|hope|hopeful|optimis\w+|good samaritan
wins?|winner\w*|won|award\w*|prize|milestone|record-breaking|first-ever|first ever|for the first time|success\w*|achiev\w+|triumph\w*|graduat\w+|champion\w*|medal
discover\w*|unlock\w*|solv(e|es|ed|ing)|improv\w+|boost\w*|better|best|faster|easier|smarter|cheaper|affordable|free (tool|tools|access|course|courses|meals?|rides?|tuition|school|clinic|books?|for)|safer|cleaner|healthier|promising|advanc(e|es|ed|ement|ements|ing)|innovat\w+|efficient|efficiency|progress|approv(es|ed|al)|effective|accura(te|cy)|accelerat\w+|early detection|transform\w*|empower\w*|expand\w*|partner\w*|collaborat\w+|open[- ]source\w*|opens
launch\w*|introduc\w+|unveil\w*|releas(es|ed|ing)|debuts?|announc(es|ed|ing)|new (tool|model|feature|way|treatment|drug|therapy|species|study|school|park)\w*|now available|beautiful|stunning|amazing|remarkable|incredible|spectacular|renewable|solar|clean energy|conservation|endangered species|rewild\w*
""".strip().splitlines()

def _rx(lines):
    return re.compile(r"\b(?:" + "|".join(lines) + r")\b", re.I)

RX_PHRASE, RX_PLAIN, RX_HARD, RX_SOFT, RX_GOOD = map(_rx, (GOOD_PHRASES, NEUTRAL_PHRASES, HARD, SOFT, GOOD))

TOPICS = [
    ("ai", r"\bA\.?I\.?\b|artificial intelligence|machine learning|\bLLMs?\b|chatbot|ChatGPT|OpenAI|Anthropic|\bClaude\b|Gemini|DeepMind|neural network|generative|\bGPT\b|\bGPT-\w+|Copilot|Hugging Face|Nvidia"),
    ("space", r"\bNASA\b|astronaut|telescope|galax|\bMars\b|\bmoon\b|lunar|asteroid|spacecraft|SpaceX|orbit|cosmic|\bWebb\b|Hubble|Artemis"),
    ("health", r"cancer|vaccin|patient|hospital|therap|medical|medicine|\bFDA\b|disease|doctor|surgery|surgeon|health|alzheimer|diabetes|\bdrug\b|treatment"),
    ("planet", r"climate|solar|renewable|wildlife|forest|ocean|species|endangered|conservation|whale|\bdogs?\b|\bcats?\b|puppy|animal|\bbirds?\b|coral|wind power|clean energy|recycl|\bzoo\b|turtle|elephant|\bbees?\b|river|nature"),
    ("science", r"scientist|researcher|physic|chemis|fossil|archaeolog|quantum|laborator|universit|dinosaur|ancient|genetic|\bDNA\b"),
    ("culture", r"\bfilm\b|movie|music|album|concert|museum|\bart\b|artist|\bbook\b"),
    ("people", r"neighbou?r|volunteer|kindness|teacher|student|family|community|strangers?|firefighter|veteran|grandm|grandf|donat|charity|\bkids?\b|children"),
]
TOPICS = [(k, re.compile(p, re.I if k != "ai" else 0)) for k, p in TOPICS]

SPORT = re.compile(r"\b(Bengals|Browns|Steelers|Ravens|Raiders|Seahawks|Titans|Commanders|Panthers|Falcons|Patriots|Buccaneers|Reds|Cavaliers|Cavs|Blue Jackets|Capitals|Golden Knights|Mariners|Orioles)(['’]s?)? (\w+ )?(star|players?|rookie|qb|receiver|kicker|coach|teammates?)\b|football|basketball|baseball|softball|soccer|hockey|\bgolf|tennis|olympi|\b(W?NBA|NFL|MLB|NHL|MLS|NCAA|WNBA|NASCAR)\b|quarterback|lineman|linebacker|touchdown|home run|\bathletes?\b|marathon|swimmer|gymnast|wrestler|\bUFC\b|super bowl|world cup|\bvarsity\b|\bskateboard|\bsurfer|rugby|cricket(er| team)", re.I)
MUSIC = re.compile(r"\bmusic(al|ians?)?\b|\bsongs?\b|\bsing(s|ing|ers?)\b|\bpian(o|ist)s?\b|\bchoirs?\b|orchestra|symphon|violin|\bguitar|\bmelod|\bcello|\blullab|\bconcerts?\b|\bcomposers?\b", re.I)
# Athletes and teams doing something for other people.
GIVING = re.compile(r"\b(gives?|gave|gifts?|gifted|giving|fundrais\w*|raises? money)\b.*\b(guitars?|pianos?|violins?|ukuleles?|instruments|music librar\w+|music program\w*|music lessons?)\b|donat|charit|foundation\b|\bg(ives?|ave|iving) (back|away|\$)|volunteer|\btoys?\b|surpris\w+ (\w+[ -]){0,4}(kids?|child|famil|fans?|students?|teachers?|veterans?|mom|dad)|rent(s|ed|ing)? (out|\w+ (theaters?|movie|screens))|holiday stockings|movie night|\bpa(ys|id|ying) (for\b|off\b.*(debt|loans?|bills|layaway|balances))|\b(buys|bought|treats|treated|gifts|gifted|hosts|hosted|feeds)\b.*\b(for|kids|children|famil\w+|students|veterans|neighbou?rs|seniors|hospital|meals?|community)\b|free (tickets|movies?|meals|shoes|cleats|camps?|groceries)|children.s hospital|scholarship|fundrais|rais(es|ed|ing) (more than |over |nearly |almost )?[$£€]|kindness|man of the year|community (day|event|work|hero|award)|in the community|holiday meals|thanksgiving meals|shop with|special olympics|helps?\b.*\b(kids|children|famil|communit|homeless|veterans)|wish come true|make-a-wish", re.I)
PROMO = re.compile(r"bobblehead|(?<!bike )(?<!toy )(?<!coat )(?<!shoe )(?<!meal )(?<!turkey )(?<!surprise )giveaway|\bmerch|first [\d,]+ fans|sweepstakes|ticket (deal|offer|pack)|\bsale\b|promotions?\b|\b(ganador|premio|equipo|jugador|temporada)\b", re.I)
# Everyday local news is mostly crime, weather and politics. Only headlines about people being good to each other get in,
# and build.py then keeps only those that are also judged clearly good.
CHEER = re.compile(r"\b(holiday cheer|(gets?|early Christmas|gifted|treated to|surpris\w+ with) .*shopping spree|toy shopping|(bikes?|toys?|coats?|shoes?|meals?|turkeys?) giveaway|(gifts|bikes|coats|shoes) (to|for) (\w+ ){0,3}(kids|children|famil\w+|students|veterans|patients)|honorary (\w+ ){0,3}(player|teammate|captain|firefighter|deputy|officer)|special trip)\b", re.I)
class Both:
    """A pattern that must be there and one that must not, used like a compiled pattern."""
    def __init__(self, yes, no): self.yes, self.no = yes, no
    def search(self, s): return None if self.no.search(CHEER.sub("", s)) else GIVING.search(s) or CHEER.search(s) or self.yes.search(s)
KIND = Both(re.compile(r"\bk-?9s?\b|\bzoo\b|\b(puppy|puppies|kittens?|shelter (dogs?|cats?|pets?))\b|strangers?\b|neighbou?rs? (help|step|rall|come|save)|(help|helps|helping|helped) (\w+[ '’-]+){0,4}(neighbou?rs?|famil\w+|kids?|children|seniors?|veterans?|students?|patients?|women|people|others)|good samaritan|rescue[ds]?\b|reunite[ds]?|reunion|surpris(e|es|ed)\b|dream|joy\b|cheer\b|miracle|wish(es)? (come|came|granted)|inspir(es|ing|ation\w*)\b|honou?r(s|ed|ing)\b|heroe?s?\b|heroic|saves? (\w+ ){0,3}(life|lives|dog|cat|man|woman|boy|girl|child|baby)|birthday|(100|10\d|9\d)[- ]year[- ]old|therapy dogs?|adopt(s|ed|ion)?\b|gives? back|nonprofit|toys? for tots|warms? hearts?|heartwarming|act of|pay it forward|first in (his|her|their) family|beats? (the odds|cancer)|cancer[- ]free|comeback|next generation|community (\w+ ){0,2}(ralli|step|creat|come|unit)", re.I),
            re.compile(r"\bremains\b|missing|human remains|\bafter .*\b(death|dies|killed|murder|shooting)|lawsuit|\bbill\b|\btax\b|trump|biden|governor|\bgov\b|senat|congress|\brep\.|mayor|council|elect(ion|ed)|democrat|republican|inaugurat|police (search|investigat)|suspect|accused|scam|adult content|\bcharged\b|in (his|her|their) memory|memorial|tickets? announced|\bwin(s|ner|ning)? .*\b(game|trophy|period)|\b(third|second|first) period|penalty|playoffs?|\bdeals?\b|shopp(ing|ers)|forecast|recipe|how to\b|\btips\b|\bexperts?\b|money habits|\bopens in\b|\bpolls?\b|asylum|immigration|\bICE\b", re.I))
# Animal stories. A warm one counts as good news even when no usual good-news word is in the headline.
ANIMAL = re.compile(r"\b(animals?|wildlife|dogs?|pups?|pupp(y|ies)|k-?9s?|cats?|kittens?|horses?|foals?|pon(y|ies)|donkeys?|cows?|calf|calves|pigs?|goats?|sheep|lambs?|elephants?|lions?|tigers?|bears?|cubs?|wol(f|ves)|dingo(es)?|fox(es)?|otters?|seals?|whales?|dolphins?|manatees?|(sea )?turtles?|tortoises?|penguins?|birds?|owls?|eagles?|condors?|parrots?|hippos?|rhinos?|giraffes?|gorillas?|chimps?|monkeys?|orangutans?|pandas?|koalas?|kangaroos?|deer|bison|bees|butterfl(y|ies)|frogs?|zoos?|aquariums?|mustangs?|burros?|coyotes?|crocodiles?|alligators?|bats|squirrels?|rabbits?|bunn(y|ies)|geckos?|lizards?|snakes?|sharks?|octopus(es)?|seahorses?|sturgeon|salmon|flycatchers?|hawks?|falcons?|hummingbirds?|beetles?|wasps?|moose|elk|beavers?|badgers?|hedgehogs?|sloths?|lemurs?|leopards?|cheetahs?|jaguars?|camels?|llamas?|alpacas?|herds?|pets?)\b", re.I)
# Teams, cars and figures of speech that only sound like animals.
NOT_ANIMAL = re.compile(r"\blike an animal\b|\b(tricera|dino|tyranno)\w+|\bmicrobes?\b|\bTiger Woods\b|\bseals? (the |a )?(deal|win|victory|bid)|\bbears? (witness|fruit|the)\b|\bFord Mustang|\bJaguar (car|EV|unveil)|\bpet (project|peeve)|\b(clean|golden) sheep\b|\bbull market|\bbaseball bats\b|\bgeckos? (robot|driver)|\b(Philadelphia|Super Bowl|Chicago|Detroit|Atlanta|Miami|Carolina|Cincinnati) (Eagles|Bears|Lions|Tigers|Falcons|Hawks|Dolphins|Panthers|Bengals)\b", re.I)
# A friendship, a helper or a homecoming, with no scare in the headline: these go nearer the top.
BOND = re.compile(r"\bbefriend\w*|\bfriend(s|ship)?\b|\bbond\w*|\b(guide|service|therapy|facility|comfort) (dogs?|horses?|animals?)\b|\bcompanions?\b|\bloyal\w*|\breunit\w+|\breturned .{0,30}\bto her family\b|\badopt\w*|\bforever home\b|\bback (to|in|into) the (wild|ocean|sea)\b|\btrust\b|\bjourney\b|\bserenad\w+|\bwild to willing\b|\bbab(y|ies)\b", re.I)
SCARE = re.compile(r"\bfires?\b|\bstuck\b|\bsurrounded\b|\btrapped\b|\bcrash\w*|\bscream\w*|\bburn\w*|\bpoach\w*|\battack\w*|\bfatal\b|\bdie[sd]?\b", re.I)
def is_animal(title):
    return bool(ANIMAL.search(title) and not TEAMS.search(title) and not NOT_ANIMAL.search(title))
def gentle_bond(title):
    return bool(BOND.search(title) and not SCARE.search(title))
WARM = re.compile(r"\brescu\w+|\breunit\w+|\bbefriend\w*|\bbest friends?\b|\badopt(s|ed|ion)?\b|\bsav(e|es|ed|ing)\b|\bback (to|in|into) the wild\b|\breturn(s|ed)? (to|home)\b|\breleased\b|\b(is |are |was |were )?born\b|\bhatch\w*|\bnewborn\b|\bbab(y|ies)\b|\bwelcom\w+|\bnurs(es|ed|ing)\b|\bcomeback\b|\bleads?\b.*\bto\b|\bcomfort\w*|\bbond\w*|\bforever home\b|\bserenad\w+|\bget life\b", re.I)
TEAMS = re.compile(r"\b(sports|wrestling|basketball|football|baseball|softball|volleyball|soccer|hockey|varsity|NFL|NBA|MLB|NHL|game|season|coach|quarterback|playoffs?|vs\.?|players?|roster)\b", re.I)
def warm_animal(title):
    return is_animal(title) and bool(WARM.search(title))

# How warm a good story feels, for the three at the top of the page: somebody was kind, somebody got home, somebody was saved.
GLOW = [(2, re.compile(r"\b(strangers?|kindness|good samaritan|pay it forward|above and beyond|heroe?s?|heroic|surpris(e|es|ed) (\w+ ){0,3}(kids?|child\w*|famil\w+|mom|dad|girl|boy|student|teacher|veteran|nurse)|donat(es|ed) (a |his |her )?(\w+ )?(kidney|liver|organ)|secret santa|snuggles?|adorable|miracle|forever home|neighbou?rs?)\b", re.I)),
        (1.2, re.compile(r"\b(rescu(e|es|ed)|sav(e|es|ed) (\w+ ){0,4}(life|lives|dog|cat|man|woman|boy|girl|child|baby|bab(y|ies)|famil\w+)|reunit\w+|found (safe|alive)|(brought|back|returned?|returns|came|come|way) (\w+ ){0,5}(home|famil\w+)|finds? (a )?(new )?home)\b|\bhome$", re.I)),
        (1, re.compile(r"\b(volunteers?|helps?|helping|gives? back|santa|toys?|gifts?|birthday|dream|joy|cheer|welcom(e|es|ed)|befriend\w*|best friends?|adopt(s|ed)|scholarships?|merry)\b", re.I)),
        (.8, re.compile(r"\b(he|she|her|his|him|man|woman|boy|girl|mom|dad|grandm\w+|grandf\w+|couple|kids?|children|teens?|officer|firefighters?|pilot|teacher|nurse|kayaker|\d+-year-old)\b", re.I)),
        (1, re.compile(r"\b(dogs?|pupp(y|ies)|cats?|kittens?|elephants?|horses?|otters?|pandas?|gorillas?|penguins?|seabirds|cubs?|calf|foal)\b", re.I)),
        (-2.5, re.compile(r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten) ([\w’'-]+ ){0,3}(things|best|ways|stories|tips|discoveries|advances|events|reasons|favorites?|feats|species)\b|\b(the|our|year) year\b|\byear in\b|\btop \d+|\b20[23]\d\b|reflecti\w+", re.I)),
        (-1.8, re.compile(r"\b(act|bill|signing|signed|laws?|mandate\w*|campaign|grant|budget|policy|programs?|faculty|sovereignty|industry|[mb]illion|tool|AI|statue|celebrates?|tribute|resolution)\b|\$", re.I)),
        (-1.5, re.compile(r"\b(study|studies|research\w*|scientists?|could|may|might|scien\w+|risk|expert|cells?|protein|blood|treatments?|symptoms?|exercise)\b|\?|^(how|why|what|meet)\b", re.I)),
        (-1, re.compile(r"\b(hurt|injur\w+|cancer|paralyzed|dementia|crash\w*|drown\w*|coyotes|disabilit\w+|fire|abandoned|sinking|war|trapped|screams|surrounded|lost his|lost her)\b", re.I))]
def glow(title):
    return round(sum(n for n, rx in GLOW if rx.search(title)), 1)

ONLY = {"giving": GIVING, "kind": KIND, "all": re.compile(""), "animals": ANIMAL, "horses": re.compile(r"\b(horses?|burros?|mustangs?|colts?|foals?)\b", re.I), "music": MUSIC, "musk": re.compile(r"neuralink|spacex|starship|starlink", re.I)}

# Pleasant, but nothing got better for anyone: product launches, previews, guides. These stay out of "All good news".
MILD = re.compile(r"friendly fire|\bastrocytes?\b|\btapeworms?\b|\bmetastas[ei]s\b|bracketology|power rankings|mock draft|\bpreview\b|\bpredictions?\b|\bpicks\b|top contenders|on this day|stargazing|night sky|visible planets|\bAPOD\b|year in review|gift (guide|ideas)|things to (do|watch)|podcast transcript|what we['’]re reading|\bwill love\b|\bgadget|tiny house|camper\b|host gifts?|gifts to (bring|give|buy)|learn to draw|secret tricks|simple things|\btrend\b|insurance subsid|surviving (holiday|the holidays)|travel guide|good news in history", re.I)
PRODUCT = re.compile(r"\b(introduc\w+|releas\w+|launch\w*|unveil\w*|announc\w+|debut\w*|open[- ]sourc\w+|now available|smarter|faster|fewer steps|gets?|advantage|agents?|agentic|tokens?|customers?|enterprise|frontier|models?)\b|\bGPT\b|^how [A-Z]\w+ (\w+ )?(is|uses|turns|built|builds)", re.I)
PEOPLE_GAIN = re.compile(r"scien\w+|physic\w+|research (find|show)\w*|patients?|doctors?|hospitals?|disease|cancer|health|medic\w+|teachers?|students?|schools?|children|kids|blind|deaf|disab\w+|farmers?|wildlife|species|climate|families|communit\w+|volunteers?|rescu\w+|free for|accessib\w+|nonprofit\w*", re.I)
# Written for specialists: these stay under AI or Science.
TECH = re.compile(r"distillation|\bembedding|\bresolution\b|\bbenchmark|\binference\b|quantiz|\bfrontier\b|\bcomputational\b|\bburnup\b|\bdetectors?\b|\bhydrogels?\b|\bLLMs?\b|\btransformers?\b|open[- ]weights?|\bframework\b|\bparameters?\b|reinforcement learning|\balgorithms?\b|\bsemiconductors?\b|\boxide\b", re.I)
HELPS = re.compile(r"patients?|cancer|disease|children|kids|blind|deaf|disab\w+|farmers?|wildlife|flood|sav(e|es|ing) lives|treat\w*|communit\w+|earthquake|clean water", re.I)
def mild(title, summary="", topic=""):
    if topic == "sports" and not GIVING.search(title + " " + summary):
        return True             # scores and signings: under Sports only
    return bool(MILD.search(title) or topic in ("ai", "science") and TECH.search(title) and not HELPS.search(title) or topic == "ai" and PRODUCT.search(title) and not PEOPLE_GAIN.search(title))

GREEN = re.compile(r"\b(trees?|plants?|flowers?|forests?|oceans?|rivers?|whales?|birds?|bees|animals?|wildlife|baobabs?)\b", re.I)

def topic_of(title, summary="", default=None):
    if TOPICS[0][1].search(title):
        return "ai"
    if default == "ai":
        return "space" if TOPICS[1][1].search(title) else "ai"
    if SPORT.search(title) and default not in ("space", "planet"):
        return "sports"
    if MUSIC.search(title) and default in ("people", "culture", "science", "health"):
        return "culture"
    if default == "space" and not TOPICS[1][1].search(title) and GREEN.search(title):
        return "planet"         # EarthSky writes about trees and tides too
    if default and default != "people":
        return default
    for text in (title,) if default else (title, summary):      # a word in the summary is too weak a sign to move a story
        for key, rx in TOPICS:
            if rx.search(text):
                return key
    return default or "other"

def grim(sentence):
    """Would this sentence bring a reader down by itself? Used on the text that is shown under a headline."""
    good = len(RX_PHRASE.findall(sentence))
    t = RX_PLAIN.sub(" ", RX_PHRASE.sub(" ", sentence))
    return bool(RX_HARD.search(t)) or len(RX_SOFT.findall(t)) > good + len(RX_GOOD.findall(t))

# A search that is still going on is not good news. A happy ending is.
LOST = re.compile(r"\b(help|public's help|tips?) (in )?(finding|locating|to find|to locate|find|locate)\b.*\b(missing|last seen|man|woman|boy|girl|teen\w*|child|person)\b|\bmissing (\w+[ -]){0,3}(man|woman|boy|girl|teen\w*|child|children|kids?|persons?|people|mother|mom|father|dad|son|daughter|hikers?|swimmers?|boaters?|seniors?|veteran|student)\b|\bstill missing\b|\bmissing (for|since)\b", re.I)
FOUND = re.compile(r"\bfound (\w+ )?(safe|alive|unharmed|well)\b|\bsafe(ly)?\b|\balive\b|\breunit\w+|\brescued?\b|\breturn(s|ed) home\b|\bfinds? missing\b|\bfound missing\b", re.I)
WISH = re.compile(r"make-a-wish|(gets?|has|have|had) (\w+ ){0,3}wish(es)? granted|wish(es)? (is |are |was |were )?(granted|come true|came true)|grant(s|ed|ing) (\w+['’]?s? ){0,4}wish(es)?", re.I)
ILL = re.compile(r"cancer|tumou?r|leuk|illness|disease|disorder|syndrome|\bill\b|sick|battl|fight|terminal|critical|chemo|transplant|diagnos", re.I)

def judge(title, summary="", trust=0):
    """Return (verdict, score, why). verdict: good, neutral or bad."""
    phrases = [m.group(0) for m in RX_PHRASE.finditer(title)]
    t = RX_PLAIN.sub(" ", RX_PHRASE.sub(" ", title))
    s = RX_PLAIN.sub(" ", RX_PHRASE.sub(" ", summary[:300]))
    hard = RX_HARD.search(t)
    if hard:
        return "bad", -5, hard.group(0).lower()
    # Good-news publishers use words like "risk" and "loss" kindly, so only hard words count there.
    soft = set() if trust == 2 else {m.group(0).lower() for m in RX_SOFT.finditer(t)}
    if LOST.search(title) and not FOUND.search(title):
        return "bad", -5, "someone is missing"
    good = {m.group(0).lower() for m in RX_GOOD.finditer(t)} | {p.lower() for p in phrases}
    if WISH.search(t) and not re.search(r"\bneeds?\b|\bseeks?\b|\bgala\b|\bappoints?\b|\bnames\b", t, re.I):
        left = {w for w in soft if not ILL.search(w)}      # the illness is why there is a wish
        if not left:
            soft = left; good.add("a wish granted")
    score = trust + 2 * len(good) - 2 * len(soft)
    # The summary counts for less, but a grim one still sinks an ordinary story.
    sum_bad = {m.group(0).lower() for m in RX_HARD.finditer(s)}
    sum_soft = {m.group(0).lower() for m in RX_SOFT.finditer(s)}
    sum_good = {m.group(0).lower() for m in RX_GOOD.finditer(s)}
    if trust < 2:
        score += min(2, len(sum_good)) - 2 * len(sum_bad) - min(2, len(sum_soft))
    if score >= 2:
        return "good", score, ", ".join(sorted(good)[:3]) or ("from a good-news publisher" if trust == 2 else "good signs in the summary")
    if score >= 0 and not soft:
        return "neutral", score, "nothing upsetting, nothing clearly good"
    return "bad", score, ", ".join(sorted(soft | sum_bad | sum_soft)[:3])
