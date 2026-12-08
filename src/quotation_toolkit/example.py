"""Offline presentation fixtures. Article sentences are illustrative."""

from .affiliations import ITEM_URL


SINEMA_REFERENCE = ("https://www.azcentral.com/story/opinion/op-ed/2022/12/09/"
                     "sen-kyrsten-sinema-of-arizona-why-im-registering-as-an-independent/69712395007/")
SAMPLES = [
    ("参议院表决安排", "2022-11-15", [
        ("Kyrsten Sinema", "Senator Kyrsten Sinema", "said", "a vote was expected that week", "indirect"),
        ("UNKNOWN", "an unnamed staff member", "said", "the timing could still change", "indirect"),
    ]),
    ("参议员登记声明", "2022-12-09", [
        ("Kyrsten Sinema", "Kyrsten Sinema", "wrote", "I registered as an Arizona independent.", "direct"),
        ("Centers for Disease Control and Prevention", "the Centers for Disease Control and Prevention",
         "reported", "a separate update would be published the following week", "indirect"),
    ]),
    ("后续讨论安排", "2022-12-12", [
        ("Donald Trump", "Donald Trump", "said", "he would discuss the issue later", "indirect"),
    ]),
]


def example_articles():
    outlets = ("演示媒体 A", "演示媒体 B", "演示媒体 A")
    return [{"title": title, "date": day, "outlet": outlet, "text": "\n\n".join(
        f'{mention.capitalize() if mention == "an unnamed staff member" else mention} {cue} '
        + (f'“{content}”' if kind == "direct" else f"that {content}.")
        for _, mention, cue, content, kind in rows
    )} for (title, day, rows), outlet in zip(SAMPLES, outlets)]


def example_draft(article):
    rows = SAMPLES[int(article["article_id"][1:]) - 1][2]
    entities, quotes = [], []
    for num, (name, mention, cue, content, kind) in enumerate(rows, 1):
        pid, eid = f"P{num}", f"E{num}"
        if mention == "an unnamed staff member":
            mention = mention.capitalize()
        entities.append({"id": eid, "name": name, "anchor": [pid, mention]})
        quotes.append({"id": f"Q{num}", "source": eid, "mention": [pid, mention], "signals": [[pid, cue]],
                       "content": [[pid, content]], "context": [pid], "type": kind})
    return {"article_id": article["article_id"], "entities": entities, "quotes": quotes, "review": []}


def value(data):
    return {"snaktype": "value", "datavalue": {"value": data}}


def day(year, month, number, precision):
    return value({"time": f"+{year:04}-{month:02}-{number:02}T00:00:00Z", "precision": precision,
                  "calendarmodel": "http://www.wikidata.org/entity/Q1985727"})


def membership(party, start, end=None, reference=None):
    dates = {"P580": [start]}
    if end:
        dates["P582"] = [end]
    return {"rank": "normal", "mainsnak": value({"id": party}), "qualifiers": dates,
            "references": [{"snaks": {"P854": [value(reference)]}}] if reference else []}


def entity(name, kind=None, memberships=()):
    claims = {"P31": [{"mainsnak": value({"id": kind})}], "P102": list(memberships)} if kind else {}
    return {"labels": {"en": {"value": name}}, "claims": claims}


EXAMPLES = {
    "Q1556541": entity("Kyrsten Sinema", "Q5", [
        membership("Q29552", day(2004, 0, 0, 9), day(2022, 12, 9, 11), SINEMA_REFERENCE),
        membership("Q327591", day(2022, 12, 9, 11), reference=SINEMA_REFERENCE),
    ]),
    "Q22686": entity("Donald Trump", "Q5", [
        membership("Q29468", day(2012, 4, 0, 10), reference=ITEM_URL + "Q22686#P102"),
    ]),
    "Q583725": entity("Centers for Disease Control and Prevention", "Q327333"),
    "Q29552": entity("Democratic Party"),
    "Q29468": entity("Republican Party"),
    "Q327591": entity("independent politician"),
}


def example_wikidata(params):
    if params["action"] == "wbsearchentities":
        return {"search": [{"id": qid, "label": record["labels"]["en"]["value"]} for qid, record in EXAMPLES.items()
                           if record["labels"]["en"]["value"] == params["search"]]}
    return {"entities": {qid: EXAMPLES[qid] for qid in params["ids"].split("|") if qid in EXAMPLES}}
