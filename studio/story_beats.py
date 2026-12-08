import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StoryBeat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["payday", "empty_wallet", "introduce", "bills", "spending", "save_first",
                  "budget_split", "savings_growth", "train", "station", "crossing",
                  "tree_forest", "tree_stretch", "tree_roots", "tree_mentor", "tree_rest", "tree_growth", "tree_reflection"]
    currency: Literal["", "₹", "$", "£", "€"] = ""
    amounts: list[Annotated[int, Field(gt=0, le=1_000_000_000)]] = Field(default_factory=list, max_length=3)
    items: list[Annotated[str, Field(max_length=32)]] = Field(default_factory=list, max_length=4)
    name: str = Field(default="", max_length=24)
    months: int = Field(default=0, ge=0, le=60)

    @model_validator(mode="after")
    def check_budget(self):
        if self.kind == "budget_split" and len(self.amounts) != 3:
            raise ValueError("A budget split needs three amounts.")
        return self


SMALL = dict(zip(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
    range(1, 20),
))
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
SCALES = {"hundred": 100, "thousand": 1_000, "lakh": 100_000, "million": 1_000_000}
WORD_NUMBER = rf"(?:{'|'.join(TENS)})(?:[ -](?:{'|'.join(list(SMALL)[:9])}))?|(?:{'|'.join(SMALL)})"
AMOUNT = re.compile(
    rf"(?<!\w)(?:([₹$£€]?\s*\d[\d,]*)(?:\s+({'|'.join(SCALES)}))?|"
    rf"({WORD_NUMBER})\s+({'|'.join(SCALES)}))\b(?![.,]\d|[%/])",
    re.I,
)
BILLS = {
    "Rent": r"\brent\b",
    "Electricity": r"\b(?:electricity|utilities|power bill)\b",
    "Groceries": r"\b(?:groceries|grocery)\b",
    "Transport": r"\b(?:transport|commut\w*|bus fare)\b",
}
EXTRAS = {
    "Food delivery": r"\b(?:food delivery|takeout|takeaway)\b",
    "Online shopping": r"\b(?:online shopping|shopping)\b",
    "Subscriptions": r"\bsubscriptions?\b",
}


def word_number(text: str) -> int:
    return sum(SMALL.get(word, TENS.get(word, 0)) for word in re.split(r"[ -]+", text.lower()))


def money_amounts(text: str) -> list[int]:
    amounts = []
    for match in AMOUNT.finditer(text):
        digits, digit_scale, words, word_scale = match.groups()
        if digits:
            clean = digits.strip()
            whole = clean.lstrip("₹$£€ ").replace(",", "")
            if len(whole) > 10:
                continue
            amount = int(whole) * SCALES.get((digit_scale or "").lower(), 1)
            if amount < 100 and clean[0] not in "₹$£€" and not re.match(r"\s+(?:rupees?|dollars?|pounds?|euros?)\b", text[match.end():], re.I):
                continue
        else:
            amount = word_number(words) * SCALES[word_scale.lower()]
        if 0 < amount <= 1_000_000_000:
            amounts.append(amount)
    return amounts[:3]


def labels_for(line: str, choices: dict[str, str]) -> list[str]:
    positions = []
    for label, pattern in choices.items():
        if match := re.search(pattern, line, re.I):
            positions.append((match.start(), label))
    return [label for _, label in sorted(positions)]


def story_beats(script: str, lines: list[str], hints: tuple[str, ...] | None) -> list[StoryBeat | None]:
    description = f"{script} {' '.join(hints or ())}"
    finance = re.search(r"\b(?:payday|salary|budget|rupees?|expenses|pay yourself first)\b|₹", description, re.I)
    railway = re.search(r"\b(?:train|railway|railroad|locomotive|carriage)\b", description, re.I)
    trees = re.search(r"\b(?:tree|trees|sapling)\b", description, re.I) and re.search(r"\b(?:forest|roots?|grow\w*)\b", description, re.I)
    currency = next((symbol for pattern, symbol in (
        (r"₹|\b(?:rupees?|INR)\b", "₹"), (r"\$|\bdollars?\b", "$"),
        (r"£|\bpounds?\b", "£"), (r"€|\beuros?\b", "€"),
    ) if re.search(pattern, description, re.I)), "")
    beats = []
    for index, line in enumerate(lines):
        hint = hints[index] if hints else ""
        previous = lines[index - 1] if index else ""
        beat = finance_beat(hint, previous, currency) if hint and finance else None
        if beat is None and hint and railway:
            beat = railway_beat(hint)
        if beat is None and finance:
            beat = finance_beat(line, previous, currency)
        if beat is None and railway:
            beat = railway_beat(line)
        if beat is None and trees:
            beat = tree_beat(hint) if hint else None
            beat = beat or tree_beat(line)
        if beat and hint and not beat.amounts:
            beat = beat.model_copy(update={"amounts": money_amounts(line)})
        beats.append(beat)
    return beats


def finance_beat(line: str, previous: str, currency: str) -> StoryBeat | None:
    text = line.lower()
    amounts = money_amounts(line)
    bills = labels_for(line, BILLS)
    extras = labels_for(line, EXTRAS)
    months = 0
    name = ""
    if len(amounts) == 3 and re.search(r"\bsave\b.*\bspend\b.*\b(?:enjoy|keep|remaining)\b", text):
        kind = "budget_split"
    elif re.search(r"\b(?:months?|year)\b", text) and re.search(r"\b(?:saved|savings|save)\b", text):
        kind = "savings_growth"
        if term := re.search(rf"\b({WORD_NUMBER}|\d{{1,2}})\s+months?\b", text):
            months = min(60, int(term[1]) if term[1].isdigit() else word_number(term[1]))
        elif re.search(r"\b(?:one|a|1) year\b", text):
            months = 12
    elif re.search(r"\b(?:pay yourself first|saving whatever|save first|control your money)\b", text):
        kind = "save_first"
    elif bills or re.search(r"\b(?:necessities|bills)\b", text):
        kind = "bills"
    elif amounts and (re.search(r"\b(?:disappears?|deducted|spent)\b", text) or (labels_for(previous, BILLS) and "left" not in text)):
        kind = "bills"
        bills = labels_for(previous, BILLS)
    elif extras or re.search(r"\b(?:small expenses|impulse buys?)\b", text) or ("small expenses" in previous.lower() and text.startswith("until")):
        kind = "spending"
        extras = extras or labels_for(previous, EXTRAS)
    elif re.search(r"\b(?:broke|nothing left|empty wallet|month.end)\b", text):
        kind = "empty_wallet"
    elif re.search(r"\b(?:payday|salary|millionaire|earns?)\b", text):
        kind = "payday"
    elif person := re.search(r"\bMeet ([A-Z][A-Za-z'-]{0,23})\b", line):
        kind = "introduce"
        name = person[1]
    else:
        return None
    return StoryBeat(kind=kind, currency=currency, amounts=amounts, items=bills or extras, name=name, months=months)


def railway_beat(line: str) -> StoryBeat | None:
    if re.search(r"\b(?:bridge|crossing|river)\b", line, re.I):
        return StoryBeat(kind="crossing")
    if re.search(r"\b(?:train|locomotive|carriages?)\b", line, re.I):
        return StoryBeat(kind="train")
    if re.search(r"\b(?:station|platform|ticket window|rails|tracks)\b", line, re.I):
        return StoryBeat(kind="station")
    return None


def tree_beat(line: str) -> StoryBeat | None:
    cues = (
        ("tree_mentor", r"\b(?:old tree|whisper\w*|grow inward)\b"),
        ("tree_rest", r"\b(?:rain|sunlight|rested|water\w*)\b"),
        ("tree_reflection", r"\b(?:heal|your roots|own pace)\b"),
        ("tree_roots", r"\b(?:roots?|beneath the soil|underground)\b"),
        ("tree_stretch", r"\b(?:stretch\w*|compar\w*|measur\w*|falling behind)\b"),
        ("tree_growth", r"\b(?:began to grow|gave itself|new leaves|grew)\b"),
        ("tree_forest", r"\b(?:forest|tree|trees|sapling)\b"),
    )
    for kind, pattern in cues:
        if re.search(pattern, line, re.I):
            return StoryBeat(kind=kind)
    return None
