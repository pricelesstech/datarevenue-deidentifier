"""People in documents and emails: find them, give each one a stable label ("Person 7"),
and replace their names and email addresses everywhere.

Names are learned from:
  1. email headers (From, To, Cc display names and addresses),
  2. spreadsheet name columns (passed in as tokens),
  3. text: a common first name followed by a capitalized surname ("Priya Raman"), titles
     ("Mr. Hale"), greetings ("Hi Marisol,") and sign-offs ("Thanks,\nDarnell Okafor"),
  4. labels: whatever name follows "POC:", "Contact Person:", "Attn:" and the like, on any
     list or not ("POC: TaVeika // TJ Farnsworthy"), and the name block under "BILL TO".

Labels keep conversations readable for AI buyers (who wrote to whom) without saying who
anyone is. The label key (label -> real name and emails) goes ONLY to the private folder.
Company names are not people and are kept.
"""
from __future__ import annotations

import csv
import os
import re

# Common US first names (both sexes). Used only to spot "Firstname Lastname" in text; a
# name not on this list is still caught when it appears in an email header, a greeting,
# a signature or a spreadsheet name column.
FIRST_NAMES = set("""
aaron abby abigail adam adrian aiden alan albert alex alexa alexander alexis alice alicia
allison alyssa amanda amber amy ana andre andrea andrew angela angelica angie anita ann anna
anne annie anthony antonio april arthur ashley audrey austin barbara becky ben benjamin beth
betty beverly bill billy blake bob bobby bonnie brad bradley brandon brenda brent brett brian
brittany brooke bruce bryan caleb cameron carl carla carlos carmen carol caroline carolyn
carrie casey catherine cathy chad charles charlie charlotte chelsea cheryl chris christian
christina christine christopher cindy claire clara clarence claudia clifford cody colin
connie connor courtney craig crystal curtis cynthia dale dan dana daniel danielle danny darnell
darlene darren dave david dawn debbie deborah debra denise dennis derek devin diana diane
dolores don donald donna doris dorothy doug douglas dustin dylan earl ed eddie edgar edith
edward eileen elaine eleanor elena eli elijah elizabeth ella ellen emily emma eric erica erik
erin ernest esther ethan eugene eva evan evelyn felicia fernando frances francisco frank fred
frederick gabriel gail gary george gerald gina glenn gloria gordon grace greg gregory hailey
hannah harold harry hazel heather hector helen henry holly howard ian irene isaac isabel
isabella jack jackie jacob jacqueline jake james jamie jan jane janet janice jared jasmine
jason javier jay jean jeff jeffrey jenna jennifer jenny jeremy jerry jesse jessica jesus jill
jim jimmy jo joan joanne joe joel john johnny jon jonathan jordan jorge jose joseph josh joshua
joy joyce juan judith judy julia julian julie justin karen kate katherine kathleen kathryn
kathy katie kayla keith kelly ken kenneth kevin kim kimberly kristen kristin kyle larry laura
lauren lawrence leah lee leon leonard leslie linda lindsay lisa logan lois lori lorraine louis
lucas luis luke lynn madison maggie mandy manuel marcus margaret maria marie marilyn mario
marisol marjorie marlene martha martin marvin mary matt matthew megan melanie melissa melvin
meredith michael michele michelle miguel mike mildred miranda molly monica morgan nancy natalie
nathan nathaniel neil nicholas nick nicole noah norma olivia oscar pamela pat patricia patrick
paul paula pedro peggy penny peter phil philip phillip phyllis priya rachel ralph ramon randy
raul ray raymond rebecca regina renee rhonda ricardo richard rick ricky rita rob robert roberto
robin rodney roger ron ronald rosa ruby russell ruth ryan sabrina sally samantha samuel sandra
sara sarah scott sean sergio seth shane shannon sharon shawn sheila shelly sherry shirley
sophia stacy stanley stephanie stephen steve steven sue susan suzanne sydney tammy tanya tara
taylor teresa terri terry theresa thomas tiffany tim timothy tina tobias todd tom tommy tony
tracy travis trevor troy tyler valerie vanessa veronica vicki victor victoria vincent virginia
walter wanda wayne wendy william willie yolanda yvonne zachary
adriana ahmed aisha alejandra alejandro alexandra alfonso alfred ali alison alma alonzo
alvin amelia andres andy angelina antoinette antonia araceli ariana armando arnold arturo
ashlee aubrey beatriz belinda benny bernadette bernard bernice bertha bethany bianca
brandi brandy brenna brianna bridget bryant byron camille candace candice carlton carmela
carolina cassandra cassie cecilia cedric celeste cesar chandra charlene chloe christa
christi christie christy clayton clint clinton colleen corey cornelius cory cristian
cristina cristobal damian damon danette daphne darius darrell darryl daryl deandre
deanna deanne deborah deepak deja delia delores demetrius denis desiree desmond
dewayne dianna diego dominic dominique donna donovan dwayne dwight ebony eduardo efrain
elias elisa elise eloise elsa elvira emilio enrique ernesto esmeralda esperanza estela
esteban estella eunice fatima faye felipe felix fiona flora floyd francesca
francis gabriela gabriella gabrielle garrett genevieve geoffrey geraldine gerardo gilbert
gilberto giovanni gladys glenda greta gretchen guadalupe guillermo gustavo gwen gwendolyn
harriet harvey heidi herbert herman hilda hugo humberto ida ignacio imani ingrid irma
isaiah ismael ivan jada jaime jamal janelle janette janie janine jaime jeanette
jeanne jeannie jenifer jermaine jerome jess joanna jocelyn jodi jody joey johanna jolene
josefina josephine josie juana juanita julio julius kara kari karina karla kasey katelyn
katherine kathryn katrina kelley kelli kellie kelsey kendall kendra kenny kerri kerry
krista kristi kristie kristina kristine kristy krystal kurt lakisha lamar lana lance latasha
latonya latoya leandro leila lena leo leona leroy lesley leticia lila lillian lily lindsey
lloyd lorena lorenzo loretta louise lourdes lucia lucille lucy luisa luz lydia mabel mack
malcolm manuela marc marcella marcia marco margie marianne maribel marina marisa
marissa marlon marsha marta maureen maurice mauricio maxine micah micheal mindy
minnie miriam mohamed mohammed monique muhammad myra myrna nadia nadine naomi natasha
nelson nestor nichole nikki nina nora norman octavio omar pablo patti patty pauline
perry preston rafael ramona randall raquel rebekah reginald rene reyna rochelle roderick
rodolfo rogelio roland rolando ronnie rosalie rosalind rosalinda rosario roxanne ruben
rudy salvador sammy samuel santiago saul shana shanna shannon shari shauna shawna shelby
shelia sheri sherri sheryl silvia simone sonia sonja sonya stacey stacie stefanie stella
stewart stuart sylvia tabitha tamara tamika tanisha tasha ted terrance terrence thelma
theodore tia tonya traci tracey tracie trina trisha tyrone velma vera vernon vicky vivian
wade wallace warren wesley whitney wilfredo xavier yesenia yvette zoe
""".split())
# first names that are also everyday words: only counted with a surname or in a greeting
_AMBIGUOUS = {"will", "bill", "mark", "grace", "joy", "hope", "rose", "dawn", "pat", "rob",
              "sue", "ray", "jay", "dale", "glenn", "jean", "may", "april", "ruby", "lee",
              "don", "art", "chase", "dean", "faith", "frank", "gail", "jack", "jan", "rich",
              "rick", "sally", "sharon", "taylor", "victor", "jo", "ed", "dan", "tim", "lynn",
              "morgan", "jordan", "logan", "madison", "austin", "carmen", "angel", "eli"}
_NOT_SURNAME = {"the", "and", "for", "from", "with", "this", "that", "please", "thanks",
                "thank", "regards", "street", "st", "ave", "road", "llc", "inc", "co",
                "company", "construction", "corp", "group", "department", "dept", "team",
                "office", "project", "job", "change", "order", "monday", "tuesday",
                "wednesday", "thursday", "friday", "saturday", "sunday", "january",
                "february", "march", "june", "july", "august", "september", "october",
                "november", "december", "sent", "subject", "from", "to", "cc", "bcc",
                "date", "attachments", "attachment", "importance", "re", "fw", "fwd",
                "mailto", "cell", "mobile", "phone", "fax", "email", "tel", "direct",
                "main", "www", "http", "https", "caution", "external", "warning"}

_UP, _LO = "A-Z\u00c0-\u00d6\u00d8-\u00de", "a-z\u00df-\u00f6\u00f8-\u00ff"
# one capitalized name word; a capital inside it counts when a small letter follows
# ("TaVeika", "McDonald", "O'Brien", "Smith-Jones"), and so do accents ("Jos\u00e9")
_CAP = rf"[{_UP}](?:[{_LO}'\u2019\-]|[{_UP}](?=[{_LO}]))+"
_WORD = rf"[{_UP}{_LO}][{_UP}{_LO}'\u2019\-]+"  # any word of two or more letters
_SP = r"[ \t]+"  # names never run across a line break ("Mark\nSent:" is not a person)
# lookahead so overlapping pairs are all seen: "Inspector Priya Raman" -> "Priya Raman"
RE_FULL = re.compile(rf"(?=\b({_CAP})(?:{_SP}[A-Z]\.)?{_SP}({_CAP})\b)")
RE_GREET = re.compile(rf"(?im)^[ \t]*(?:hi|hello|hey|dear|good morning|good afternoon){_SP}"
                      rf"({_CAP})(?:{_SP}({_CAP}))?[ \t]*[,:!]")
RE_SIGNOFF = re.compile(r"(?im)^[ \t]*(?:thanks|thank you|regards|best regards|best|sincerely|"
                        r"respectfully|cheers|kind regards|warm regards)[,.!]?[ \t]*$\n+[ \t]*"
                        rf"({_CAP})(?:{_SP}[A-Z]\.)?(?:{_SP}({_CAP}))?[ \t]*$")
RE_TITLED = re.compile(rf"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr|Prof)\.?{_SP}({_CAP})(?:{_SP}({_CAP}))?")
# "Melissa W" / "Melissa W.": a known first name and a surname initial
RE_FIRST_INITIAL = re.compile(rf"\b({_CAP}){_SP}([A-Z])\b(?![.]?[A-Za-z0-9'&\-/])")
# performers; the only place a name may wrap to the next line (not onto a "Venue:" line)
_WRAP = r"(?:[ \t]+|[ \t]*\n[ \t]*(?![^\n:]{1,30}:))"
RE_FEAT = re.compile(rf"\b(?:[Ff]eat|FEAT|[Ff]t)\.{_SP}({_CAP}(?:{_WRAP}{_CAP}){{0,2}}"
                     rf"(?:(?:,{_WRAP}|{_WRAP}(?:and|&){_WRAP}){_CAP}(?:{_WRAP}{_CAP}){{0,2}})*)")
# labels that are always followed by a person, whatever the name looks like
RE_PERSON_LABEL = re.compile(
    r"(?im)(?<![\w])(?:poc|p\.o\.c\.?|point[ \t]+of[ \t]+contact|"
    r"(?:primary|main|site|on-?site|event|client|customer|billing|emergency|day[ \t]+of)"
    r"[ \t]+contact|contact(?:[ \t]+(?:name|person))?|attn|attention|"
    r"(?:client|customer|guest|patient|employee|bride|groom)(?:'s)?[ \t]+name|bride|groom|"
    r"ordered[ \t]+by|requested[ \t]+by|prepared[ \t]+by|approved[ \t]+by|signed[ \t]+by|"
    r"received[ \t]+by|sales[ \t]?(?:person|rep))"
    r"[ \t]*(?:\([^)\n]{0,25}\))?[ \t]*[:\u2013][ \t]*(?:\n[ \t]*)?([^\n]{2,120})"
    # a surname pushed to its own line: "POC: Zorbina\nQuill"
    r"(?:\n[ \t]*([^\W\d_][\w'\u2019\-]+)[ \t]*(?=\n|\Z))?")
RE_BILL_TO = re.compile(r"(?im)^[ \t]*(?:bill(?:ed)?[ \t]+to|ship[ \t]+to|sold[ \t]+to)[ \t]*:?"
                        r"[ \t]*(?:\n[ \t]*)?([^\n]{2,80})$")
# words that show a name is an organization, a mailbox or a place, not a person
_ORG_WORDS = set("""
llc inc ltd corp corporation co company companies group department dept division unit office
team desk reception front info admin support billing accounts payable receivable sales orders
staff manager management association assn society foundation charity ministry ministries church
chapel cathedral diocese parish temple synagogue mosque school schools academy college
university isd district city county state federal government army navy brigade battalion
squadron regiment avn hospital clinic medical health healthcare dental care center centre
hospice pharmacy bank credit union insurance financial finance capital mortgage title realty
properties property estate estates homes homebuilders builders building construction
contractor contractors contracting electric electrical plumbing roofing energy power oil gas
water solar cooperative cooperatives coop industries industrial manufacturing logistics
transport transportation trucking freight supply supplies wholesale distribution
distributors distributing lumber steel glass foods food catering restaurant cafe bakery
kitchen grill bar brewery winery vineyard hotel inn resort ranch farm farms venue hall events
event productions production entertainment concerts concert music theatre theater studio
studios media marketing advertising design designs engineering technologies technology tech
software systems solutions services service consulting consultants partners partnership
associates enterprises enterprise holdings investments ventures trust club league sports
fitness gym parks recreation museum library festival chamber commerce council committee
agency bureau authority institute network international national american america global
texas auto automotive motors tire repair store shop stores market mart outlet boutique salon
spa nonprofit fund alliance coalition community
""".split())
# after "POC:" these are more likely a surname ("POC: Amara Hall") than an organization
_LABEL_ORG_WORDS = _ORG_WORDS - {"hall", "parks", "church", "temple", "chapel", "glass", "steel",
                                 "homes", "bank", "power", "waters", "farm", "farms", "inn",
                                 "market", "chambers", "center", "city", "field", "american",
                                 "america", "texas", "grill", "music"}


def _not_a_person(words: list[str]) -> bool:
    """Lowercase words after a person label that name a team or say nothing."""
    from .rules import COMMON_WORDS

    return bool(set(words) & _LABEL_ORG_WORDS) or all(
        w in COMMON_WORDS | _NOT_SURNAME | {"same", "tbd", "none"} for w in words)
RE_ADDR = re.compile(r"([^<>,;\"]*?)\s*<?([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})>?")
# a name written next to an email address anywhere in a text, e.g. forwarded headers:
# "From: Pat Doe <pat@x.com>", "Pat Doe [mailto:pat@x.com]", "Lee, Pat (pat@x.com)"
RE_INLINE_ADDR = re.compile(
    r"([A-Z][A-Za-z'\-\.]+(?:[ \t,]+[A-Z][A-Za-z'\-\.]+){0,3})[ \t]*[<\[(][ \t]*(?:mailto:)?"
    r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})[ \t]*[>\])]")
RE_HEADER_LINE = re.compile(rf"(?im)^[ \t]*(?:from|to|cc|bcc|attn|attention|contact)[ \t]*:"
                            rf"[ \t]*({_CAP}(?:{_SP}{_CAP}){{1,2}})[ \t]*$")


# display names next to an address that are really mailboxes, not people
COMMON_NAMES_BLOCK = {"info", "admin", "support", "billing", "accounts", "sales", "office",
                      "noreply", "no reply", "do not reply", "customer service", "help desk",
                      "accounts payable", "accounts receivable", "reception", "orders"}


def _looks_like_person(name: str, email: str | None) -> bool:
    parts = [p for p in re.findall(r"[A-Za-z][A-Za-z'\-]+", name)]
    if not 1 <= len(parts) <= 4:
        return False
    if parts[0].lower() in FIRST_NAMES:
        return True
    local = (email or "").split("@")[0].lower()
    return bool(local) and any(len(p) > 2 and p.lower() in local for p in parts)


class PeopleBook:
    def __init__(self):
        self.labels: dict[str, str] = {}      # person key -> "Person N"
        self.names: dict[str, set] = {}       # person key -> full names seen
        self.emails: dict[str, set] = {}      # person key -> emails
        self.by_email: dict[str, str] = {}
        self.by_name: dict[str, str] = {}     # lowercase full name -> key
        self.tokens: dict[str, str] = {}      # lowercase name token -> key ("" if shared)
        self.extra_tokens: set[str] = set()   # tokens from spreadsheet name columns

    # ── learning ──
    def _key_for(self, name: str | None, email: str | None, tokens: bool = True) -> str:
        email = (email or "").lower().strip()
        nm = " ".join((name or "").split()).strip(" '\"")
        if email and email in self.by_email:
            key = self.by_email[email]
        elif nm and nm.lower() in self.by_name:
            key = self.by_name[nm.lower()]
        elif nm and " " not in nm and self.tokens.get(nm.lower()):
            key = self.tokens[nm.lower()]  # "Marisol" = the Marisol Vega we already know
        else:
            key = f"p{len(self.labels) + 1}"
            self.labels[key] = f"Person {len(self.labels) + 1}"
            self.names[key], self.emails[key] = set(), set()
        if email:
            self.by_email[email] = key
            self.emails[key].add(email)
        if nm and len(nm) > 1 and "@" not in nm:
            self.by_name[nm.lower()] = key
            self.names[key].add(nm)
            from .rules import COMMON_WORDS

            if not tokens:
                return key
            for t in re.findall(_WORD, nm):
                t = t.lower()
                # common words are not erased on their own ("Mr. Long" is still caught
                # as a full name; the word "long" elsewhere is left alone)
                # 3+ letters: two-letter parts ("La", "De") would erase state codes
                if len(t) < 3 or t in _NOT_SURNAME or t in COMMON_WORDS:
                    continue
                if t in self.tokens and self.tokens[t] != key:
                    self.tokens[t] = ""  # shared by two people: still removed, unlabeled
                else:
                    self.tokens[t] = key
        return key

    def add(self, name: str | None = None, email: str | None = None,
            trusted: bool = False) -> str:
        """trusted: the name came from a place that only holds people (a sign-off, a
        greeting, a title), so skip the is-it-a-company check."""
        if name:
            name = re.sub(r"\(.*?\)|\[.*?\]", "", name)
            if "," in name and "@" not in name:  # "Okafor, Darnell"
                last, _, first = name.partition(",")
                name = f"{first.strip()} {last.strip()}"
            # a display name that is really an address or a company
            if "@" in name or re.search(r"(?i)\b(llc|inc|corp|company|co\.|group|dept|"
                                        r"department|office|team|info|admin|billing|"
                                        r"support|accounts)\b", name):
                name = None
        if name and not trusted and not _looks_like_person(name, email):
            name = None  # "Crescent Lumber <orders@...>": a company, keep its name
        if not name and email:
            local = email.split("@")[0]
            parts = [p for p in re.split(r"[._\-]+", local) if p.isalpha() and len(p) > 1]
            if len(parts) >= 2 and parts[0].lower() in FIRST_NAMES:
                name = " ".join(p.capitalize() for p in parts[:2])
        return self._key_for(name, email)

    def add_header(self, value: str | None) -> list[str]:
        """'Darnell Okafor <d@x.com>; Marisol Vega <m@y.com>' -> labels."""
        out = []
        for part in re.split(r"[;\n]|,(?=[^>]*(?:<|$))", value or ""):
            part = part.strip()
            if not part:
                continue
            m = RE_ADDR.search(part)
            if m:
                out.append(self.add(m.group(1).strip(" '\"") or None, m.group(2)))
            elif re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", part):
                out.append(self.add(part, None))
        return [self.labels[k] for k in out]

    def _add_labelled(self, value: str) -> None:
        """'Zorbina Quill// TaVeika (254) 555-0100' -> two people. The label says a person
        follows, so the name needs no list; only organizations and filler are skipped."""
        from .rules import COMMON_WORDS

        # the name ends at a phone number, an email, a bracket, a web address or a label
        value = re.split(r"[(\[<\d@]|\S+@|\b(?i:phone|cell|email|tel|mobile|fax)\b|[ \t]{3,}|\t",
                         value)[0]
        if ":" in value:  # the label was empty and this is the next label's line
            return
        m = re.fullmatch(rf"\s*({_WORD}(?: {_WORD})?),\s*({_WORD})(?:\s+[A-Za-z]\.?)?\s*", value)
        if m and " " not in m.group(1):
            pieces = [f"{m.group(2)} {m.group(1)}"]  # "Okafor, Darnell"
            if m.group(1).lower() in FIRST_NAMES and m.group(2).lower() in FIRST_NAMES:
                pieces = [m.group(1), m.group(2)]    # "Maria, John"
        else:
            pieces = re.split(r"//?|&|;|,|\+|\||\s(?i:and|or|y)\s|\s[\-\u2013]+\s", value)
        for piece in pieces:
            words = [w for w in re.findall(rf"[{_UP}{_LO}][{_UP}{_LO}'\u2019\-]*\.?", piece)]
            if words and words[0].lower().rstrip(".") in {"mr", "mrs", "ms", "miss", "mx", "dr",
                                                          "prof", "sgt", "cpt", "capt", "lt",
                                                          "maj", "col", "sfc", "ssg", "msg"}:
                words = words[1:]
            keep = []
            for w in words:  # stop at the first everyday word: "Yolandria at the front"
                if w.islower() and w in COMMON_WORDS | {"will", "call", "please"}:
                    break
                keep.append(w)
            low = [w.lower().strip(".") for w in keep]
            if not keep or len(keep) > 4 or max(map(len, low)) < 2 or _not_a_person(low):
                continue
            name = " ".join(w.rstrip(".") for w in keep)
            if len(keep) > 1 and low[0] not in FIRST_NAMES and any(w.islower() for w in keep):
                continue  # "see attached list", not a name
            self.add(name, trusted=True)

    def _add_bill_to(self, value: str) -> None:
        """The first line under BILL TO is a customer: a company (kept) or a person. With no
        organization word in it, a two or three word name is treated as a person."""
        value = value.strip(" .,")
        if re.search(r"[\d@:\[]", value):
            return
        words = re.findall(rf"[{_UP}{_LO}][{_UP}{_LO}'\u2019\-]*", value)
        low = [w.lower() for w in words]
        if not 2 <= len(words) <= 5 or set(low) & (_ORG_WORDS | {"of", "the", "for"}):
            return
        if low[0] in FIRST_NAMES or "," in value or "&" in value or " and " in value.lower():
            if low[0] in FIRST_NAMES or (len(low) > 1 and low[1] in FIRST_NAMES):
                self._add_labelled(value)
            return
        if len(words) <= 3 and all(w[0].isupper() for w in words):
            # not sure: hide the full name, but do not erase its words everywhere
            self._key_for(" ".join(words), None, tokens=False)

    def learn_text(self, text: str) -> None:
        from . import rules

        # a street name is not a person ("12 Oak Dr. Temple, TX" is not Dr. Temple)
        text = rules.scrub_patterns(text, rules.address_patterns(), {})
        for m in RE_PERSON_LABEL.finditer(text):
            value, wrapped = m.group(1).strip(), m.group(2)
            if wrapped and re.fullmatch(_CAP, value) and re.fullmatch(_CAP, wrapped):
                value = f"{value} {wrapped}"
            self._add_labelled(value)
        for m in RE_BILL_TO.finditer(text):
            self._add_bill_to(m.group(1))
        for m in RE_FEAT.finditer(text):
            for nm in re.split(r",\s+|\s+(?:and|&)\s+", m.group(1)):
                self.add(nm, trusted=True)
        for m in RE_FIRST_INITIAL.finditer(text):
            if m.group(1).lower() in FIRST_NAMES - _AMBIGUOUS:
                self.add(f"{m.group(1)} {m.group(2)}", trusted=True)
        for m in RE_INLINE_ADDR.finditer(text):
            name = re.sub(r"(?i)^(?:from|to|cc|bcc|sent by|reply to)[ \t]*:?[ \t]*", "",
                          m.group(1)).strip(" ,.")
            words = [w for w in re.split(r"[ \t,]+", name) if w]
            if words and words[0].lower() in _NOT_SURNAME:
                words = words[1:]
            name = " ".join(words)
            if name and name.lower() not in COMMON_NAMES_BLOCK:
                self.add(name, m.group(2), trusted=len(words) <= 3)
        for m in RE_HEADER_LINE.finditer(text):
            if _not_a_person(m.group(1).lower().split()):
                continue
            self.add(m.group(1), trusted=True)
        for m in RE_SIGNOFF.finditer(text):
            self.add(" ".join(g for g in m.groups() if g), trusted=True)
        for m in RE_GREET.finditer(text):
            first, last = m.group(1), m.group(2)
            if first.lower() in FIRST_NAMES or first.lower() in self.tokens:
                self.add(f"{first} {last}" if last else first, trusted=True)
        for m in RE_TITLED.finditer(text):
            if rules.RE_NOT_DOCTOR.match(m.group(0)):
                continue
            self.add(" ".join(g for g in m.groups() if g), trusted=True)
        for m in RE_FULL.finditer(text):
            first, last = m.group(1), m.group(2)
            if first.lower() in FIRST_NAMES and last.lower() not in _NOT_SURNAME \
                    and last.lower() not in FIRST_NAMES | {"llc", "inc"}:
                self.add(f"{first} {last}")

    # ── replacing ──
    def label_for_email(self, email: str) -> str:
        key = self.by_email.get(email.lower())
        return f"[{self.labels[key]} email]" if key else "[EMAIL]"

    def scrub(self, text: str, hits: dict | None = None) -> str:
        hits = hits if hits is not None else {}
        n = 0

        def _email(m):
            nonlocal n
            n += 1
            return self.label_for_email(m.group(0))

        from .rules import RE_EMAIL

        text = RE_EMAIL.sub(_email, text)
        # full names first (longest first), then single tokens
        for full in sorted(self.by_name, key=len, reverse=True):
            if " " not in full:
                continue
            rx = re.compile(r"\b" + r"\s+(?:[A-Z]\.\s+)?".join(map(re.escape, full.split()))
                            + r"\b", re.I)
            text, k = rx.subn(f"[{self.labels[self.by_name[full]]}]", text)
            n += k

        def _tok(m):
            nonlocal n
            w = m.group(0)
            if w[0] == "[":
                return w
            lw = w.lower()
            tail = ""
            if lw not in self.tokens and lw not in self.extra_tokens \
                    and lw.endswith(("'s", "\u2019s")):  # "Marisol's"
                lw, tail = lw[:-2], w[-2:]
            key = self.tokens.get(lw)
            if key is None and lw not in self.extra_tokens:
                return w
            # single name words only when capitalized: "Mr. White" yes, "white paint" no
            if not w[0].isupper():
                return w
            n += 1
            return (f"[{self.labels[key]}]" if key else "[NAME]") + tail

        # what is already a label ("[Person 3]", "[ADDRESS]") is stepped over whole
        text = re.sub(rf"\[(?:Person \d+(?: email)?|[A-Z][A-Z ]+)\]|(?<!\w){_WORD}(?!\w)",
                      _tok, text)
        if n:
            hits["person"] = hits.get("person", 0) + n
        return text

    def __len__(self):
        return len(self.labels)

    def save(self, private_dir: str) -> str:
        path = os.path.join(private_dir, "people_key.csv")
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["label", "names_seen", "emails_seen"])
            for key, label in self.labels.items():
                w.writerow([label, "; ".join(sorted(self.names[key])),
                            "; ".join(sorted(self.emails[key]))])
        return path
