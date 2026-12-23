"""Names of towns and villages for prioritising canonical Blika forecast points.

The catalogue does not reliably distinguish farms, streets and settlements.
Match the *entire* station name, never a substring of its long search label.
This list is only a presentation preference: every other catalogue row remains
selectable, and the provider's original IDs and model selection are untouched.
"""
# Common Icelandic urban settlements, villages and local naming variants.
# One canonical record per alias group. Full variants precede ambiguous short
# names: e.g. prefer "Vík í Mýrdal" over an unrelated farm named "Vík".
TOWN_NAMES = (
    ("Akranes",), ("Akureyri",), ("Álftanes",), ("Arnarstapi",),
    ("Árnes",), ("Árskógssandur", "Litli-Árskógssandur"), ("Ásbrú",),
    ("Bakkafjörður",), ("Borgarfjörður eystri", "Bakkagerði"),
    ("Bifröst",), ("Bíldudalur",), ("Blönduós",), ("Bolungarvík",),
    ("Borðeyri",), ("Borgarnes",), ("Breiðdalsvík",), ("Brekkuþorp", "Mjóifjörður"),
    ("Búðardalur",), ("Dalvík",), ("Djúpivogur",), ("Drangsnes",),
    ("Egilsstaðir",), ("Eskifjörður",), ("Eyrarbakki",), ("Fáskrúðsfjörður",),
    ("Fellabær",), ("Flateyri",), ("Flúðir",), ("Garðabær",), ("Garður",),
    ("Grenivík",), ("Grindavík",), ("Grundarfjörður",), ("Grundarhverfi", "Kjalarnes"),
    ("Hafnarfjörður",), ("Hauganes",), ("Hella",), ("Hellissandur",),
    ("Hellnar",), ("Hjalteyri",), ("Hnífsdalur",), ("Höfn í Hornafirði", "Höfn"),
    ("Hofsós",), ("Hólmavík",), ("Hrafnagil",), ("Hrísey",), ("Húsavík",),
    ("Hvammstangi",), ("Hvanneyri",), ("Hveragerði",), ("Hvolsvöllur",),
    ("Ísafjörður",), ("Keflavík",), ("Kirkjubæjarklaustur",), ("Kópasker",),
    ("Kópavogur",), ("Laugarvatn",), ("Laugar", "Laugar í Reykjadal"),
    ("Melahverfi",), ("Mosfellsbær",), ("Neskaupstaður",), ("Njarðvík",),
    ("Ólafsfjörður",), ("Ólafsvík",), ("Patreksfjörður",), ("Raufarhöfn",),
    ("Reyðarfjörður",), ("Reykhólar",), ("Reykholt",), ("Reykjahlíð",),
    ("Reykjanesbær",), ("Reykjavík",), ("Rif",), ("Sandgerði",),
    ("Sauðárkrókur",), ("Selfoss",), ("Seltjarnarnes",), ("Seyðisfjörður",),
    ("Siglufjörður",), ("Skagaströnd",), ("Skútustaðir",), ("Sólheimar",),
    ("Stöðvarfjörður",), ("Stokkseyri",), ("Stykkishólmur",), ("Súðavík",),
    ("Suðureyri",), ("Svalbarðseyri",), ("Tálknafjörður",), ("Þingeyri",),
    ("Þorlákshöfn",), ("Þórshöfn",), ("Varmahlíð",), ("Vestmannaeyjar",),
    ("Vík í Mýrdal", "Vík"), ("Vogar",), ("Vopnafjörður",),
)
