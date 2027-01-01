"""Lexique de départ : vocabulaire courant des tags, choisi pour le porno gay. (français, catégorie) ; None = garder l'anglais.

Point de départ seulement : l'utilisateur valide chaque ligne sur la page, et ce qu'il valide reste dans ses données."""

P, C, A, L, T, S, N, X = ("Pratiques", "Physique", "Âge et type", "Lieu", "Tenue", "Scénario", "Nombre", "Technique")
CATEGORIES = [P, C, A, L, T, S, N, X]

BASE: dict[str, tuple[str | None, str]] = {
    # jargon gardé en anglais
    "twink": (None, A), "twinks": (None, A), "bear": (None, A), "bears": (None, A), "otter": (None, A), "wolf": (None, A),
    "daddy": (None, A), "jock": (None, A), "jocks": (None, A), "hunk": (None, A), "muscle bear": (None, A),
    "bareback": (None, P), "fisting": (None, P), "rimming": (None, P), "edging": (None, P), "flip flop": (None, P),
    "flip fuck": (None, P), "bukkake": (None, P), "bondage": (None, P), "bdsm": (None, P), "cruising": (None, S),
    "glory hole": (None, P), "gloryhole": (None, P), "sling": (None, T), "jockstrap": (None, T), "harness": ("Harnais", T),
    "pov": (None, X), "casting": (None, S), "gay": (None, A), "trio": (None, N), "solo": (None, N),
    # traduits
    "anal": (None, P), "anal sex": ("Sodomie", P), "oral": ("Oral", P), "blowjob": ("Pipe", P),
    "blow job": ("Pipe", P), "oral sex": ("Sexe oral", P), "deepthroat": ("Gorge profonde", P),
    "deep throat": ("Gorge profonde", P), "facial": ("Éjaculation faciale", P), "cumshot": ("Éjaculation", P),
    "cum swallowing": ("Sperme avalé", P), "cum in mouth": ("Éjaculation en bouche", P), "creampie": ("Éjaculation interne", P),
    "masturbation": ("Masturbation", P), "handjob": ("Branlette", P), "kissing": ("Baisers", P),
    "fingering": ("Doigtage", P), "spanking": ("Fessée", P), "massage": ("Massage", S), "toys": ("Jouets", P),
    "sex toys": ("Jouets", P), "dildo": ("Gode", P), "double penetration": ("Double pénétration", P),
    "foot fetish": ("Fétichisme des pieds", P), "feet": ("Pieds", C), "69": ("69", P), "missionary": ("Missionnaire", P),
    "doggy style": ("Levrette", P), "riding": ("Chevauchée", P), "condom": ("Préservatif", X), "safe sex": ("Avec préservatif", X),
    "muscle": ("Musclé", C), "muscular": ("Musclé", C), "muscles": ("Musclé", C), "athletic": ("Athlétique", C),
    "slim": ("Mince", C), "hairy": ("Poilu", C), "hairy chest": ("Torse poilu", C), "smooth": ("Imberbe", C),
    "beard": ("Barbe", C), "facial hair": ("Barbe ou moustache", C), "mustache": ("Moustache", C), "tattoo": ("Tatouages", C),
    "tattoos": ("Tatouages", C), "tattooed": ("Tatouages", C), "piercing": ("Piercing", C), "big dick": ("Grosse bite", C),
    "big cock": ("Grosse bite", C), "large penis": ("Grosse bite", C), "uncut": ("Non circoncis", C),
    "uncircumcised": ("Non circoncis", C), "cut": ("Circoncis", C), "circumcised": ("Circoncis", C),
    "blond": ("Blond", C), "blond hair": ("Blond", C), "brunette": ("Brun", C), "brown hair": ("Châtain", C),
    "black hair": ("Cheveux noirs", C), "red hair": ("Roux", C), "redhead": ("Roux", C), "ass": ("Cul", C),
    "abs": ("Abdos", C), "tall": ("Grand", C),
    "mature": ("Mature", A), "older": ("Plus âgé", A), "older / younger": ("Différence d'âge", A), "age gap": ("Différence d'âge", A),
    "straight": ("Hétéro", A), "amateur": ("Amateur", A), "military": ("Militaire", S), "interracial": ("Interracial", A),
    "latino": ("Latino", A), "asian": ("Asiatique", A), "black": ("Noir", A), "arab": ("Arabe", A), "european": ("Européen", A),
    "outdoor": ("Extérieur", L), "outdoors": ("Extérieur", L), "public": ("Lieu public", L), "gym": ("Salle de sport", L),
    "locker room": ("Vestiaire", L), "shower": ("Douche", L), "pool": ("Piscine", L), "beach": ("Plage", L),
    "office": ("Bureau", L), "bedroom": ("Chambre", L), "bathroom": ("Salle de bain", L), "kitchen": ("Cuisine", L),
    "couch": ("Canapé", L), "sofa": ("Canapé", L), "car": ("Voiture", L), "hotel": ("Hôtel", L), "forest": ("Forêt", L),
    "uniform": ("Uniforme", T), "leather": ("Cuir", T), "underwear": ("Sous-vêtements", T), "socks": ("Chaussettes", T),
    "sportswear": ("Tenue de sport", T), "suit": ("Costume-cravate", T), "costume": ("Déguisement", T), "costumes": ("Déguisement", T), "boots": ("Bottes", T), "latex": ("Latex", T),
    "boss": ("Patron", S), "coach": ("Entraîneur", S), "police": ("Police", S), "doctor": ("Médecin", S),
    "parody": ("Parodie", S), "romantic": ("Romantique", S), "domination": ("Domination", P), "submission": ("Soumission", P),
    "threesome": ("Trio", N), "foursome": ("Quatuor", N), "group sex": ("Groupe", N), "group": ("Groupe", N),
    "orgy": ("Orgie", N), "gangbang": ("Gangbang", N), "couple": ("Couple", N), "duo": ("Duo", N),
    "feature": ("Long métrage", X), "compilation": ("Compilation", X), "behind the scenes": ("Coulisses", X),
    "interview": ("Interview", X), "vintage": ("Vintage", X), "slow motion": ("Ralenti", X), "virtual reality": ("Réalité virtuelle", X),
}

# Jargon des résumés : il passe avant les noms de tags, parce qu'une phrase ne se traduit pas comme une étiquette.
JARGON: dict[str, str | None] = {
    "bottom": "passif", "bottoms": "passifs", "power bottom": "passif insatiable", "top": "actif (seulement pour le rôle)",
    "tops": "actifs (seulement pour le rôle)", "hunk": "beau mec musclé", "hunks": "beaux mecs musclés", "stud": "étalon",
    "studs": "étalons", "pup": "pup (jeu de rôle, pas un animal)", "muscle daddy": "daddy musclé", "good boy": "bon mec",
    "dick": "bite", "cock": "bite", "dicks": "bites", "cocks": "bites", "big dick": "grosse bite", "big cock": "grosse bite",
    "ass": "cul", "hole": "trou", "balls": "couilles", "blowjob": "pipe", "blowjobs": "pipes", "handjob": "branlette",
    "cum": "sperme", "cums": "jouit", "jizz": "sperme", "load": "giclée de sperme", "loads": "giclées de sperme",
    "precum": "liquide séminal", "breeds": "remplit de sperme", "raw": "sans capote", "rims": "lèche le cul de",
    "rim": "lécher le cul de", "rimming": "léchage de cul", "fucks": "baise", "fucking": "baise", "pounds": "défonce",
    "drills": "défonce", "slams": "défonce", "jacks": "branle", "strokes": "caresse", "gags": "s'étouffe", "horny": "excité",
    "surrenders his": "offre son", "gives up his": "offre son", "offers up his": "offre son", "dick print": "forme de sa bite",
    "stranger": "inconnu", "girlfriend": "petite amie", "fantasy": "fantasme", "house husband": "homme au foyer",
    "house husbands": "hommes au foyer", "flip fuck": None, "flip flop": None,
}
# Justes pour un tag, faux dans une phrase (« straight up his ass », « cut abs ») : jamais donnés pour un résumé.
AMBIGUS = {"straight", "cut", "smooth", "feature", "facial", "black", "wolf", "riding", "public", "oral", "car", "suit"}
