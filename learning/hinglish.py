"""Hindi typed in Roman letters, glossed into English before the chapter search.

The search index holds English chapter text. A question such as "badal kaise bante hain" lands
too far from it, so its known words are also given in English: "cloud how form". Nothing is
stored or logged, and an English or Devanagari question is passed through untouched.
"""
from __future__ import annotations

import re

from .lookup import Library

# Words that only Roman-script Hindi uses. One of them marks the question as Hinglish.
MARKERS = frozenset("hai hain h kya kyu kyun kyon kyo kyunki kyuki kaise kese kaisa kaisi ka ki ke ko se aur "
                    "nahi nhi hota hoti hote kab kaha kahan kis kisi kitna kitni kitne karta karti karte ya "
                    "mei mein raha rahi rahe jata jati jate hua hui tha thi kaun kaunsa konsa".split())

# english <- Roman Hindi forms. An empty gloss drops a filler word.
_WORDS = """
: hai hain h ho hota hoti hote hua hui hue tha thi ka ki ke ko ne hi bhi to toh ye yeh wo woh vo voh jo raha rahi rahe jata jati jate gaya gayi gaye sakta sakti sakte wala wali wale apne apna apni hum ham hame hume humko unhe use isse usse iska iski iske uska uski uske inka unka koi kar karta karti karte karna karne kare karein karke kiya
what: kya
why: kyu kyun kyon kyo kyunki kyuki
how: kaise kese kaisa kaisi
when: kab jab
where: kaha kahan
which: kis kaun kon kaunsa kaunsi konsa konsi kisi
how much: kitna kitni kitne
and: aur
or: ya
not: nahi nhi nahin na mat
in: mei mein me mai
from: se
on: par pe
for: liye
if: agar
then: tab phir fir
because: wajah karan kaaran
meaning: matlab arth
called: kehte kahte kehlata kehlati bolte kaha
name: naam
thing: cheez chiz cheezein cheeze
more: zyada jyada adhik
less: kam
big: bada badi bade
small: chhota chota chhoti choti chhote
long: lamba lambi lambe
short: chhoti
up above: upar oopar
down below: neeche niche
in front ahead: aage samne saamne
behind: peeche piche
between middle: beech bich
near close: paas pas nazdeek kareeb
far: door dur
inside: andar
outside: bahar baahar
together: saath sath ek-saath
different separate: alag
equal same: barabar baraabar saman ek-jaisa
whole full: poora pura puri poori sampurn
half: aadha adha aadhi
first before: pehle pahle pehla
after later: baad bad
always: hamesha
sometimes: kabhi
only: sirf bas keval
both: dono donon
all: sab sabhi saare sare
one: ek
two: do
three: teen tin
day: din
night: raat rat raaton
every: har roz
time: samay waqt vaqt
slowly: dheere dhire
fast: tez tej
side towards: taraf
opposite reverse: ulta ulti ulte vipreet
straight: seedha sidha seedhi sidhi
right: dayen dayan daayein dahine dahina daye
left: bayen bayan baayein baye
looks seems: lagta lagti lagte lage lagna
change: badalna badalta badalti badalte badla badli badle badalne badlav badlaav parivartan
compare: tulna muqabla mukabla
closed off: band bujhana
~see look visible show: dikh dekh dikha
~make form: ban bana
~move: chal hil khisak sarak
~turn rotate spin: ghum ghuma
~come arrive: aa
~go: ja
~rise: uth chadh
~fall: gir
~grow increase: badh
~shrink decrease: ghat
~measure: nap map
~add join: jod
~subtract: ghata
~mix combine: mil mila
~spread scatter: fail bikhar
~bend: mud mod
~return reflect: laut
~hit strike: takra
~stop freeze: rok jam tham
~cut crop: kat
~open: khul khol
~switch off: bujh bujha
~shine bright: chamak
~descend go down: utar
~keep put: rakh
~leave: chhod chod
~find out know: pata jan samajh
~fly stream: ud lehra
~blow flow: bah
star: tara taara tare taare taron taaron sitara sitare sitaron
sky: aasman asman aakash akash
Earth planet: dharti prithvi prithwi
ground: zameen jameen zamin
Moon: chand chaand chanda chandrama chandra
Sun: suraj sooraj surya
light: roshni roshani prakash ujala
shape: aakar akar roop
eclipse: grahan
shadow: chhaya chaya parchhai parchai saya
ball: gend
lamp: batti diya
thin: patla patli
crescent: hasiya
full moon: poornima purnima
new moon: amavasya amavas
orbit: kaksha parikrama chakkar
tilted: jhuka jhuki tircha tirchi tedha tedhi
month: mahina mahine
photo picture: tasveer tasvir chitra foto
trail line: lakeer lakir rekha rekhayein rekhaon
map: naksha nakshe nakshon manchitra
scale: paimana paimane
distance: doori duri fasla
road path: sadak rasta raasta raste marg
length: lambai lambaai
height: unchai oonchai uchai
mountain hill: pahad pahaad pahadi parvat
climb: chadhai chadhaai
slope: dhalan dhalaan dhaal
steep: khadi khada
gentle: halki halka aasan
difference: antar fark farq
north: uttar
south: dakshin
east: purab poorab purv
west: paschim pashchim
direction: disha
arrow: teer tir
place: jagah sthan
landmark: nishani
paper: kagaz kagaj
mirror: aaina aina aaine aine darpan sheesha shisha
glass: kanch kaanch
ray: kiran kirne kirnen
angle: kona kon
right angle: samkon
normal perpendicular: lamb abhilamb
reflection: paravartan
refraction: apvartan
colour: rang rangon
white: safed
red: lal laal
green: hara hari hare
blue: neela nila neeli
yellow: peela pila peeli
violet: baingani jamuni
rainbow: indradhanush
wave: tarang
wavelength: tarangdairghya
wall: deewar diwar
screen: parda
remaining: bacha bachi bache baki baaki
blurry blur: dhundhla dhundla dhundhli dhundli dhundhlapan
sharp clear: saaf
motion: gati harkat
opening hole: chhed ched suraakh surakh
wide: chauda choda chaudi
narrow: sankra tang
number: sankhya ank
fraction: bhinn
empty: khali
space room: jagah
edge: kinara kinare
face: chehra muh
wind air: hawa hava pawan vayu
flag: jhanda jhande
warm hot: garam garm
cool cold: thanda thandi
pressure: dabav dabaav
water vapour steam: bhaap bhap vashp
water: pani paani jal
droplet: boond bund boonde boondein bunde
moisture moist: nami
condensation: sanghanan
cloud: badal baadal badalon baadalon
invisible: adrishya
rain: barish baarish varsha barsaat
dry: sukha sookha sukhi sookhi
wet: geela gila
bar: dandi dande khamba stambh
zero: shunya
axis: aksh
start: shuru shuruat aarambh
end final: khatam ant akhir aakhir
double twice: dugna duguna doguna
count: ginti
total whole: kul
rate: dar
percent: pratishat feesadi fisad fisadi
group: samooh samuh toli
people: log logon
trend: rujhan
date: tareekh tarikh
dip fall: girawat giravat
rise increase: badhat badhotri
chart: graph
"""

# A noun is also tried without its plural ending. A verb stem is listed once and takes these endings.
_PLURALS = ("iyon", "iyan", "on", "en")
_VERB = ("", "a", "e", "i", "o", "ta", "ti", "te", "na", "ne", "ni", "kar", "ke", "ya", "ye", "yi", "ega", "egi",
         "enge", "ata", "ati", "ate", "ana", "ane", "aya", "ao", "o", "ein", "en")


def _plain(word):
    """One spelling for the usual variants: taare and tare, doori and duri, hawa and hava."""
    word = word.replace("aa", "a").replace("ee", "i").replace("oo", "u").replace("w", "v")
    word = word.replace("ph", "f").replace("z", "j")
    return re.sub(r"(.)\1+", r"\1", word)


def _root(word):
    for ending in _PLURALS:
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            return word[:-len(ending)]
    return word


# English words that a generated verb form happens to spell. They stay as typed.
_ENGLISH = frozenset("a an map mile mode fail ban jam mud banana kate nap".split())
EXACT, ROOTS = {}, {}
# Listed words first, so a generated verb form (aa + kar) never hides a noun (aakar, shape).
for _line in sorted(_WORDS.strip().splitlines(), key=lambda line: line.startswith("~")):
    _english, _, _forms = _line.partition(":")
    _verb, _english = _english.startswith("~"), _english.lstrip("~").strip()
    for _form in _forms.split():
        for _ending in _VERB if _verb else ("",):
            _key = _plain(_form + _ending)
            if _key in _ENGLISH:
                continue
            EXACT.setdefault(_key, _english)
            if not _verb:
                ROOTS.setdefault(_root(_key), _english)
MARKS = frozenset(map(_plain, MARKERS))


def gloss(phrase):
    """The question with its known Hindi words in English, or None when it is not Roman Hindi."""
    if not isinstance(phrase, str) or not phrase.isascii():
        return None
    typed = re.findall(r"[a-z]+|\d+", phrase.lower())
    words = [_plain(w) for w in typed]
    if not MARKS.intersection(words):
        return None
    out = []
    for raw, word in zip(typed, words):
        english = EXACT.get(word)
        if english is None:
            # An unknown word is most often English already (earth, rotate) and stays as typed.
            english = ROOTS.get(_root(word), raw)
        if english and english not in out[-1:]:
            out.append(english)
    return " ".join(out) or None


class Search(Library):
    """The chapter search, with a Roman-Hindi question also read in English."""

    def _matches(self, phrase, allowed, preview):
        english = gloss(phrase)
        if english is None:
            return super()._matches(phrase, allowed, preview)
        return super()._matches(english[:180], allowed, preview)
