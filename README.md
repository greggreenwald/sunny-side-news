# And Now, Good News

Live at https://andnowgoodnews.com/

A phone page that gathers headlines from many sources, holds back the gloomy ones, and shows what is left by topic, newsmaker and source. It needs no paid service, key or hosting.

Each headline is judged twice: by word rules, and by a small open AI model that runs on GitHub's machine. In a check on 130 hand-labelled headlines kept out of its tuning, 24 of the 28 it showed were good news, 4 were neutral, and none were gloomy. It also passed over almost half of the good ones, mostly mild ones, so it is choosy. That is a small test, so expect the odd miss.

## What it needs to run by itself

1. Put this folder in a **public** GitHub repository, on the `main` branch.
2. In the repository, open Settings, then Pages, and set Source to **GitHub Actions**.
3. Open Actions, choose "Update the news", and press Run workflow once.

It then refreshes every hour. The page address appears on the finished run. On a phone, open it and use "Add to Home Screen".

## What it produces

| File | Use |
|---|---|
| `index.html` | The page |
| `feed.xml`, `feed-ai.xml`, `feed-science.xml` and one per topic | Filtered feeds for any RSS reader |
| `feeds.opml` | The unfiltered source list, to import into an RSS reader |
| `digest.txt` | The top 15 stories as plain text |
| `news.json`, `held.json` | What was kept, and what was held back and why |

## What you can change

- `sources.json`: the news sources. Every one is the publisher's own feed. If one breaks, the page keeps its last stories for a while.
- `people.json`: the newsmakers.
- `goodnews.py`: the word lists.
- `weights.json`: raise `cut` for fewer, sunnier stories; lower it for more.

Publishers whose rules say no to AI (`"no_ai": true` in `sources.json`) are judged by the word rules alone. If the AI model cannot load, the page still updates using the word rules alone.

Topics, sources, muted words, follows and saved stories are changed on the page and stay on that phone. The page also learns there (`site/learn.js`): in best-first order, stories like the ones you liked, saved or opened move up, and stories like the ones you marked "Not good news" move down.

Stories that several readers like or open also move up a little for everyone: at least three likes or eight devices, and never by more than about a day of freshness (`lift` in the counter's `stats.js`, `lifted` in `build.py`).

## Most liked (optional)

The "Most liked" button needs a shared count of everyone's thumbs up. `votes/` holds a small counter for a free Cloudflare account:

[![Deploy to Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/greggreenwald/sunny-side-news/tree/main/votes)

Then put the address it gives you into `LIKES` near the top of the script in `site/index.html`. If `LIKES` is empty, the button is hidden and likes stay on the device. The counter stores the story, a random id made on the reader's device, and a scrambled form of their network address that limits repeat likes. It stores no names.

### Hourly updates

GitHub's own timer can skip runs. The counter can start the update each hour instead. On GitHub, make a fine-grained personal access token limited to this repository, with only the Actions permission set to "Read and write". In Cloudflare, open the counter's settings and add it as a secret named `GITHUB_TOKEN`. Never put the token in a file here.

## Busy days
Resend's free plan emails 100 people a day. The counter sends about 80 confirmations, keeps the rest in line, sends them as room opens, and emails the owner once. Moving Resend's transactional plan to Pro clears the line by itself. The Sunday issue needs a paid marketing plan past 1,000 readers. Cloudflare's free plan allows the counter 100,000 requests a day. The page itself has no visitor limit there.

## Where the page lives
Each hour the workflow sends `site/` to Cloudflare (`wrangler.jsonc`, secret `CLOUDFLARE_API_TOKEN`), which serves it to readers. GitHub Pages gets the same files as a backup. The domain's four `185.199` records and `www` are set to "Proxied" in Cloudflare; setting them to "DNS only" goes back to GitHub Pages. The counter in `votes/` sends `www` to the main address.

## What is shown from each publisher
A headline, the publisher's name, a link to their story, and at most one sentence of 160 characters (`shown` in `build.py`). Never their pictures or full text. Publishers whose rules say their text may not be changed get `"headline_only": true` in `sources.json`. Publishers whose permission covers websites only get `"web_only": true`, which keeps them out of the newsletter and our own RSS feeds. To remove a publisher, delete its line there. Left out on purpose until they give permission, because their rules do not allow this kind of use: The Better India, SciTechDaily and Grist. VA News, the Library of Congress, the National Cancer Institute, NIST, NOIRLab, Horizon Magazine, Cornell Chronicle and Global Voices publish rules that allow reuse of their text, and GCJ.news allows credited links (checked December 24, 2026). Sites with no named reporters, or that draft stories with AI, are left out. To remove one story, put part of its web address in `blocked.json`. Our own RSS feeds carry only headlines and credit.

## Local news stations
`coxtv` in `sources.json` reads TV stations directly. (`sinclairtv` and `sinclairsports` are paused in `paused.json`: Sinclair also bars "other tools", so permission was requested on December 24, 2026.) The `coxtv` stations and WHIO belong to Cox Media Group and the `sinclairtv` stations to Sinclair. Both companies' terms say "We welcome links to our Service" (checked December 24, 2026), and each update checks that the sentence is still there (`terms` in `sources.json`); if it goes, those stations stop at once. St. Cloud State, El Paso Matters, KneeDeep Times and the newer Library of Congress blogs have the same check. CBS, Scripps, Hearst, Nexstar and Sinclair stations, the NFL team sites, and seven other publishers whose terms bar automated reading, wait in `paused.json` until they give permission. Stories a station credits to a news agency or a network are left out. Everyday local news is mostly crime and weather, so a story needs two passes: its headline must match `KIND` in `goodnews.py`, and it must be judged clearly good (`good_only`). Only the headline is shown. `each` caps how many one station can have, and `keep` holds on to a story after it scrolls off the station's own feed.

## Known limits

- It judges headlines, not whole articles, so it makes mistakes. "Show held-back headlines" lets you check.
- Apple News has no feed to read from. The publishers it carries can be added as sources.
- Publishers set their own rules for their feeds, and many allow only non-commercial use. Check them before charging money or running ads. The page shows a headline, a short extract and a link, and never the whole article.

Test with `python3 tests/test_goodnews.py`; build with `python3 build.py site`.

## The UFO topic

These stories are not sorted into good and bad, so they appear only under their own button. A story gets in when it comes from an outlet marked `"ufo": "all"` in `sources.json`, or from a publisher on the `TRUSTED` list in `ufo.py` with a headline on the subject. Listicles, games, films and repeats of the same Pentagon file release are left out or folded together. Being listed does not mean a claim is proven.

## Credits

Header photo from [Unsplash](https://unsplash.com), used under the [Unsplash License](https://unsplash.com/license).

## Sunday newsletter (optional)

The same counter can send a weekly email through [Resend](https://resend.com) (`votes/letter.js`). Each Saturday at about 9 am Ohio time it picks the week's stories and emails you a link to check them, add a line and approve. Approved issues go out Sunday at about 8 am. It needs three more secrets in Cloudflare: `RESEND_KEY` (a Resend key with full access), `ADDRESS` (the postal address printed in every issue) and `OWNER` (your email address, never shown to readers). Add a fourth, `AUTO` set to `yes`, to send without waiting for approval.

Open the counter's own address to see whether the newsletter is on or what it still needs. Then set `LETTER` to `true` in `site/index.html` to show the sign-up box. Subscribers are kept in Resend. The counter holds an address only until it is confirmed, for about two days at most.

`site/sundays.html` lists the issues that have gone out, from `/issues` in the likes repository. If a publisher says no, add its name to `LEFT_OUT` in `letter.js` there.

## Adding by hand

`picks.json` holds stories chosen by hand, such as one a feed missed. `site/jokes.json` holds the joke of the day. Copy a line in either to add your own.

## The Good News Paper

`site/paper.html` lays out today's best stories on one large-print sheet (letter or A4): news on the front, the day's joke, a word search and a small kindness on the back. It reads `news.json`, and leaves out any source marked `"web_only": true` and the publishers in its `LINK_ONLY` list. The puzzle words and kindnesses are the `WORDS` and `DEEDS` lists.

`site/seniors.html` offers the paper to senior centers. Its pictures are `paper-front.png` and `paper-back.png`.

## Good News Radio

`site/radio.html` is an old wooden radio. After each build, `radio.py` picks the stories for every station, writes `radio.json`, and has a newsman record them with a small open voice model (Kokoro, Apache 2.0) that runs on the build machine: no key, no bill. `VOICE` and `SOUND` set how he sounds, `LINES` what he says between stories. Clips are kept between runs, so only new stories are recorded. If recording fails, the page still goes out and the radio falls back to the listener's own device voice. Sources marked `"no_ai": true` are never read.

## The top of the page
The three "bright spots" are the warmest good stories, from different publishers. `glow()` in `goodnews.py` scores each headline by word rules: up for rescues, homecomings, kindness and animals, down for laws, studies, lists and hard subjects. Shared links go to `/s/<id>`, small pages made at each build that carry the headline for link previews and then open the home page with that story on top.

## The Village
`site/village.html` is a drawn town that visitors walk around in together. Each building opens a feature: `PLACES` holds the buildings, `SAY` the lines people can speak (add new ones at the end, because only the numbers are sent). The visitor's own clock sets day and night, the season and the holiday lights. To look ahead, open `village?month=12&day=31&hour=22`. The live part is `village.js` in the likes repository, and it stores nothing. If it is down, the town still works for one.

The guestbook and the Good Deed Bell are `book.js` in the likes repository. Pages in the guestbook wait on the owner's approval desk.

## The Front Porch
`site/porch.html` has one tap-to-answer question a day, a treat left by the last visitor, one good story, and crickets or rain made in the browser. `QUESTIONS` holds the questions, in order from `START`, and comes round again at the end of the list; `TREATS` holds the treats, twelve at most. Add to either only at the end, because only their numbers are sent. The counts are `porch.js` in the likes repository. To look ahead at the seasons, open `porch?month=7&hour=21`. Until it opens it is unlisted, and its house shows only at `village?porch=1`.

## The Coffee Shop
`site/coffee.html` is a five-minute mix: three stories, a joke, three mixed-up words and one good turn. Everything but the words comes from `radio.json`, so the newsman can read it aloud and publishers who want no AI are never in it. `site/deeds.json` holds the good turns, shared with the paper. The rain and the fire are made in the browser.

## Sources page
`site/sources.html` lists every publisher we read. `build.py` fills in the list from `sources.json` at each publish, so there is nothing to keep up by hand. A source whose front page is not simply the address of its feed has a `"home"` setting.

## BBS Games

`site/bbs.html` is one self-contained page: the modem, the sounds (made in the browser from the real tones), the text art, and Nobody Saw Nib. The game's days are the `DAYS` list; copy an entry to add one. Progress stays on the reader's device. The testers' tools at the bottom of the menu show only when the page is opened somewhere other than andnowgoodnews.com.

### Space Ship of Death

`site/ship.html` is a shared game: up to 20 callers aboard one ship, with a crew that fills in when it is quiet. The page only draws; the server checks every move and never tells a phone where the others are hiding. The file is built from the counter's private repository, so change it there. The rules follow a 1991 Atari ST game by David Barker, which descends from Murder Motel by Sean Wagle. The map, words and pictures are our own.

### Blackjack

`site/blackjack.html` is a table with one house bank that every caller shares: wins come out of it, losses go in, and whoever takes the last of it goes on the wall. Callers get 100 play credits and 30 hands a day, and the top 10 lists the most credits each has held. The server deals the cards. Handles are the same as in the ship game. The file is built from the counter's repository (`jack/`), so change it there.

### The Tomb of King Tut

`site/tomb.html` is a shared tomb for up to 12 callers, drawn in text. Callers explore, carry treasure out and look for the king, whose door shows only to somebody holding the Eye of Horus. They can team up and split what they find, or use curses that cost moves; each curse has a charm that stops it, and nobody can be cursed more than twice a day. Callers stay where they are after hanging up. When somebody finds the king, the tomb is rebuilt at random for everyone. The server checks every move and never sends what a caller could not see. The file is built from the counter's repository (`tomb/`), so change it there.

### Two Jumps from Saturn

`site/saturn.html` is a space trading game for up to 40 callers in one galaxy of 144 sectors. Callers buy and sell between ports whose prices move with the shelves, chart space, settle a planet, leave ready-made beacons and dodge pirates. Everybody gets 40 turns a day, and missed turns keep, up to 80. Raids take at most a quarter of the cargo of a ship asleep in open space, once a day, never in a caller's first three days. Three pieces of a torn chart lead to a hidden port. A galaxy lasts 60 days, then everyone starts even in a new one. The server checks every move and never sends what a caller could not know. The file is built from the counter's repository (`saturn/`), so change it there. The name, words and pictures are our own.

### Chess by Phone Call

`site/chess.html` is chess between callers, a move at a time, with three days for each move and up to five games at once. A caller gets whoever has waited longest, or sends a friend a code. The server checks every move; if both callers are on the line, moves show within seconds. They can say only a few ready-made lines. The top 10 counts games against other callers, at most three a week with the same one. The three house players are always marked as the house, think on the caller's own phone and don't count. The file is built from the counter's repository (`chess/`), so change it there.

### The Callers' Map

Drawn in letters, traced from real outlines; a state lights up once somebody calls from it. `site/map.html` shows a pin for each city somebody has called the BBS from, and the day of the last call. Towns under 25,000 people show only as their state or country, and a pin never says who called. City locations are from [GeoNames](https://www.geonames.org) (CC BY 4.0); outlines are from the us-atlas and world-atlas packages.

### Postcards from callers

The photo booth can mail its letters as a postcard, with a place and one line of good news. The photo never leaves the caller's device. The server accepts only the booth's own marks, so nobody can write words in a picture, and nothing shows until the owner says yes. Shown cards are in the rack on the BBS and marked `*` on the Callers' Map. The sender can erase a card from the same device.

## Topic buttons

The four topic buttons on the front page are the ones readers tapped and read most over the two weeks ending yesterday. The counter gives only the order, and each build puts it in `news.json` as `main`. A topic needs at least five good stories; the usual four fill any gap.

## Counting visits

`site/count.js` tells the counter that a page was opened, and whether this browser is new or back. It sends no id, and the counter stores only daily totals. Opening the page with `?dontcount` leaves that browser out for good (`?docount` undoes it). Add `?from=name` to a link you share to see how many visits it brings. The stats page has a box that makes these links.

Every Monday after 7 am Ohio time, the server emails the owner a short report: last week’s numbers, anything broken, and one suggestion. It is `report.js` in the likes repo, and the stats page can show it any day.
