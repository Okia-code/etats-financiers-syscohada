"""Définition des états financiers SYSCOHADA révisé (Système Normal).

Syntaxe des règles d'affectation (une chaîne par colonne) :
    "+211D+2181D-2391D"   terme = signe, préfixe de compte, champ
Champs : D = solde débiteur, C = solde créditeur (soldes finaux, ou soldes
initiaux lorsque l'on calcule un bilan d'ouverture), MD/MC = mouvements.
Un compte est retenu si son numéro commence par le préfixe.

Les lignes de type "T" sont des totaux : liste de références (préfixe "-" pour
soustraire). Les lignes "S" sont des titres de section sans montant.
"""

# --------------------------------------------------------------------------
# BILAN ACTIF : (ref, libellé, note, type, brut, amort/dépréciations)
# --------------------------------------------------------------------------
ACTIF = [
    ("AD", "IMMOBILISATIONS INCORPORELLES", "3", "T", ["AE", "AF", "AG", "AH"], None),
    ("AE", "Frais de développement et de prospection", "", "L",
     "211D+2181D+2191D", "2811C+2911C+2918C"),
    ("AF", "Brevets, licences, logiciels et droits similaires", "", "L",
     "212D+213D+214D+2193D", "2812C+2813C+2814C+2912C+2913C+2914C"),
    ("AG", "Fonds commercial et droit au bail", "", "L",
     "215D+216D", "2815C+2816C+2915C+2916C"),
    ("AH", "Autres immobilisations incorporelles", "", "L",
     "217D+218D-2181D+2198D", "2817C+2818C+2917C+2919C"),
    ("AI", "IMMOBILISATIONS CORPORELLES", "3", "T", ["AJ", "AK", "AL", "AM", "AN"], None),
    ("AJ", "Terrains", "", "L", "22D", "282C+292C"),
    ("AK", "Bâtiments", "", "L",
     "231D+232D+233D+237D+2391D+2392D+2393D",
     "2831C+2832C+2833C+2837C+2931C+2932C+2933C+2937C+2939C"),
    ("AL", "Aménagements, agencements et installations", "", "L",
     "234D+235D+238D+239D-2391D-2392D-2393D",
     "283C-2831C-2832C-2833C-2837C+2934C+2935C+2938C"),
    ("AM", "Matériel, mobilier et actifs biologiques", "", "L",
     "24D-245D-2495D", "284C-2845C+294C-2945C-2949C"),
    ("AN", "Matériel de transport", "", "L", "245D+2495D", "2845C+2945C+2949C"),
    ("AP", "AVANCES ET ACOMPTES VERSÉS SUR IMMOBILISATIONS", "3", "L", "25D", "295C"),
    ("AQ", "IMMOBILISATIONS FINANCIÈRES", "4", "T", ["AR", "AS"], None),
    ("AR", "Titres de participation", "", "L", "26D", "296C"),
    ("AS", "Autres immobilisations financières", "", "L", "27D", "297C"),
    ("AZ", "TOTAL ACTIF IMMOBILISÉ", "", "T", ["AD", "AI", "AP", "AQ"], None),
    ("BA", "ACTIF CIRCULANT HAO", "5", "L", "485D+486D+488D", "498C"),
    ("BB", "STOCKS ET ENCOURS", "6", "L",
     "31D+32D+33D+34D+35D+36D+37D+38D", "39C"),
    ("BG", "CRÉANCES ET EMPLOIS ASSIMILÉS", "", "T", ["BH", "BI", "BJ"], None),
    ("BH", "Fournisseurs avances versées", "17", "L", "40D", "490C"),
    ("BI", "Clients", "7", "L", "41D-419D", "491C"),
    ("BJ", "Autres créances", "8", "L",
     "42D+43D+44D+45D+46D+47D-478D", "492C+493C+495C+496C+497C"),
    ("BK", "TOTAL ACTIF CIRCULANT", "", "T", ["BA", "BB", "BG"], None),
    ("BQ", "Titres de placement", "9", "L", "50D", "590C"),
    ("BR", "Valeurs à encaisser", "10", "L", "51D", "591C"),
    ("BS", "Banques, chèques postaux, caisse et assimilés", "11", "L",
     "52D+53D+54D+57D+581D+582D", "592C+593C+594C"),
    ("BT", "TOTAL TRÉSORERIE-ACTIF", "", "T", ["BQ", "BR", "BS"], None),
    ("BU", "Écart de conversion-Actif", "12", "L", "478D", ""),
    ("BZ", "TOTAL GÉNÉRAL", "", "T", ["AZ", "BK", "BT", "BU"], None),
]

# --------------------------------------------------------------------------
# BILAN PASSIF : (ref, libellé, note, type, règle)
# --------------------------------------------------------------------------
PASSIF = [
    ("CA", "Capital", "13", "L", "101C+102C+103C+104C"),
    ("CB", "Apporteurs capital non appelé (-)", "13", "L", "109C-109D"),
    ("CD", "Primes liées au capital social", "14", "L", "105C"),
    ("CE", "Écarts de réévaluation", "3e", "L", "106C"),
    ("CF", "Réserves indisponibles", "14", "L", "111C+112C+113C"),
    ("CG", "Réserves libres", "14", "L", "118C"),
    ("CH", "Report à nouveau (+ ou -)", "14", "L", "121C-129D"),
    ("CJ", "Résultat net de l'exercice (bénéfice + ou perte -)", "", "CR", "XI"),
    ("CL", "Subventions d'investissement", "15", "L", "14C"),
    ("CM", "Provisions réglementées", "15", "L", "15C"),
    ("CP", "TOTAL CAPITAUX PROPRES ET RESSOURCES ASSIMILÉES", "", "T",
     ["CA", "CB", "CD", "CE", "CF", "CG", "CH", "CJ", "CL", "CM"]),
    ("DA", "Emprunts et dettes financières diverses", "16", "L",
     "161C+162C+163C+164C+165C+166C+167C+168C+181C+182C+183C+184C"),
    ("DB", "Dettes de location-acquisition", "16", "L", "17C"),
    ("DC", "Provisions pour risques et charges", "16", "L", "19C"),
    ("DD", "TOTAL DETTES FINANCIÈRES ET RESSOURCES ASSIMILÉES", "", "T", ["DA", "DB", "DC"]),
    ("DF", "TOTAL RESSOURCES STABLES", "", "T", ["CP", "DD"]),
    ("DH", "Dettes circulantes HAO", "5", "L", "481C+482C+484C+488C+4998C"),
    ("DI", "Clients, avances reçues", "7", "L", "41C"),
    ("DJ", "Fournisseurs d'exploitation", "17", "L", "40C"),
    ("DK", "Dettes fiscales et sociales", "18", "L", "42C+43C+44C"),
    ("DM", "Autres dettes", "19", "L", "185C+45C+46C+47C-479C"),
    ("DN", "Provisions pour risques à court terme", "19", "L", "499C-4998C+599C"),
    ("DP", "TOTAL PASSIF CIRCULANT", "", "T", ["DH", "DI", "DJ", "DK", "DM", "DN"]),
    ("DQ", "Banques, crédits d'escompte", "20", "L", "564C+565C"),
    ("DR", "Banques, établissements financiers et crédits de trésorerie", "20", "L",
     "52C+53C+561C+566C"),
    ("DT", "TOTAL TRÉSORERIE-PASSIF", "", "T", ["DQ", "DR"]),
    ("DV", "Écart de conversion-Passif", "12", "L", "479C"),
    ("DZ", "TOTAL GÉNÉRAL", "", "T", ["DF", "DP", "DT", "DV"]),
]

# --------------------------------------------------------------------------
# COMPTE DE RÉSULTAT : (ref, libellé, note, type, règle) — produits +, charges -
# --------------------------------------------------------------------------
def _p(*prefixes):  # produit net : crédit - débit
    return "".join(f"+{p}C-{p}D" for p in prefixes)


def _c(*prefixes):  # charge nette (négative) : -(débit - crédit)
    return "".join(f"-{p}D+{p}C" for p in prefixes)


RESULTAT = [
    ("TA", "Ventes de marchandises", "21", "L", _p("701")),
    ("RA", "Achats de marchandises", "22", "L", _c("601")),
    ("RB", "Variation de stocks de marchandises", "6", "L", _c("6031")),
    ("XA", "MARGE COMMERCIALE (Somme TA à RB)", "", "T", ["TA", "RA", "RB"]),
    ("TB", "Ventes de produits fabriqués", "21", "L", _p("702", "703", "704")),
    ("TC", "Travaux, services vendus", "21", "L", _p("705", "706")),
    ("TD", "Produits accessoires", "21", "L", _p("707")),
    ("XB", "CHIFFRE D'AFFAIRES (A + B + C + D)", "", "T", ["TA", "TB", "TC", "TD"]),
    ("TE", "Production stockée (ou déstockage)", "6", "L", _p("73")),
    ("TF", "Production immobilisée", "21", "L", _p("72")),
    ("TG", "Subventions d'exploitation", "21", "L", _p("71")),
    ("TH", "Autres produits", "21", "L", _p("75")),
    ("TI", "Transferts de charges d'exploitation", "12", "L", _p("781")),
    ("RC", "Achats de matières premières et fournitures liées", "22", "L", _c("602")),
    ("RD", "Variation de stocks de matières premières et fournitures liées", "6", "L", _c("6032")),
    ("RE", "Autres achats", "22", "L", _c("604", "605", "608")),
    ("RF", "Variation de stocks d'autres approvisionnements", "6", "L", _c("6033")),
    ("RG", "Transports", "23", "L", _c("61")),
    ("RH", "Services extérieurs", "24", "L", _c("62", "63")),
    ("RI", "Impôts et taxes", "25", "L", _c("64")),
    ("RJ", "Autres charges", "26", "L", _c("65")),
    ("XC", "VALEUR AJOUTÉE (XB + RA + RB) + (Somme TE à RJ)", "", "T",
     ["XB", "RA", "RB", "TE", "TF", "TG", "TH", "TI", "RC", "RD", "RE", "RF", "RG", "RH", "RI", "RJ"]),
    ("RK", "Charges de personnel", "27", "L", _c("66")),
    ("XD", "EXCÉDENT BRUT D'EXPLOITATION (XC + RK)", "", "T", ["XC", "RK"]),
    ("TJ", "Reprises d'amortissements, provisions et dépréciations", "28", "L", _p("791", "798", "799")),
    ("RL", "Dotations aux amortissements, aux provisions et dépréciations", "3C&28", "L", _c("681", "691")),
    ("XE", "RÉSULTAT D'EXPLOITATION (XD + TJ + RL)", "", "T", ["XD", "TJ", "RL"]),
    ("TK", "Revenus financiers et assimilés", "29", "L", _p("77")),
    ("TL", "Reprises de provisions et dépréciations financières", "28", "L", _p("797")),
    ("TM", "Transferts de charges financières", "12", "L", _p("787")),
    ("RM", "Frais financiers et charges assimilées", "29", "L", _c("67")),
    ("RN", "Dotations aux provisions et aux dépréciations financières", "3C&28", "L", _c("697")),
    ("XF", "RÉSULTAT FINANCIER (Somme TK à RN)", "", "T", ["TK", "TL", "TM", "RM", "RN"]),
    ("XG", "RÉSULTAT DES ACTIVITÉS ORDINAIRES (XE + XF)", "", "T", ["XE", "XF"]),
    ("TN", "Produits des cessions d'immobilisations", "3D", "L", _p("82")),
    ("TO", "Autres produits HAO", "30", "L", _p("84", "86", "88")),
    ("RO", "Valeurs comptables des cessions d'immobilisations", "3D", "L", _c("81")),
    ("RP", "Autres charges HAO", "30", "L", _c("83", "85")),
    ("XH", "RÉSULTAT HORS ACTIVITÉS ORDINAIRES (Somme TN à RP)", "", "T", ["TN", "TO", "RO", "RP"]),
    ("RQ", "Participation des travailleurs", "30", "L", _c("87")),
    ("RS", "Impôts sur le résultat", "", "L", _c("89")),
    ("XI", "RÉSULTAT NET (XG + XH + RQ + RS)", "", "T", ["XG", "XH", "RQ", "RS"]),
]

# --------------------------------------------------------------------------
# TABLEAU DES FLUX DE TRÉSORERIE : (ref, libellé, note, type, totaux)
# Les lignes "L" sont calculées dans engine.compute_tft.
# --------------------------------------------------------------------------
TFT = [
    ("ZA", "Trésorerie nette au 1er janvier (Trésorerie actif N-1 - Trésorerie passif N-1)", "A", "L", None),
    ("S1", "Flux de trésorerie provenant des activités opérationnelles", "", "S", None),
    ("FA", "Capacité d'Autofinancement Globale (CAFG)", "", "L", None),
    ("FB", "- Variation d'actif circulant HAO (1)", "", "L", None),
    ("FC", "- Variation des stocks", "", "L", None),
    ("FD", "- Variation des créances", "", "L", None),
    ("FE", "+ Variation du passif circulant (1)", "", "L", None),
    ("BF", "Variation du BF lié aux activités opérationnelles (FB+FC+FD+FE)", "", "T",
     ["FB", "FC", "FD", "FE"]),
    ("ZB", "Flux de trésorerie provenant des activités opérationnelles (Somme FA à FE)", "B", "T",
     ["FA", "FB", "FC", "FD", "FE"]),
    ("S2", "Flux de trésorerie provenant des activités d'investissement", "", "S", None),
    ("FF", "- Décaissements liés aux acquisitions d'immobilisations incorporelles", "", "L", None),
    ("FG", "- Décaissements liés aux acquisitions d'immobilisations corporelles", "", "L", None),
    ("FH", "- Décaissements liés aux acquisitions d'immobilisations financières", "", "L", None),
    ("FI", "+ Encaissements liés aux cessions d'immobilisations incorporelles et corporelles", "", "L", None),
    ("FJ", "+ Encaissements liés aux cessions d'immobilisations financières", "", "L", None),
    ("ZC", "Flux de trésorerie provenant des activités d'investissement (Somme FF à FJ)", "C", "T",
     ["FF", "FG", "FH", "FI", "FJ"]),
    ("S3", "Flux de trésorerie provenant du financement par les capitaux propres", "", "S", None),
    ("FK", "+ Augmentations de capital par apports nouveaux", "", "L", None),
    ("FL", "+ Subventions d'investissement reçues", "", "L", None),
    ("FM", "- Prélèvements sur le capital", "", "L", None),
    ("FN", "- Dividendes versés", "", "L", None),
    ("ZD", "Flux de trésorerie provenant des capitaux propres (Somme FK à FN)", "D", "T",
     ["FK", "FL", "FM", "FN"]),
    ("S4", "Trésorerie provenant du financement par les capitaux étrangers", "", "S", None),
    ("FO", "+ Emprunts (2)", "", "L", None),
    ("FP", "+ Autres dettes financières diverses (3)", "", "L", None),
    ("FQ", "- Remboursements des emprunts et autres dettes financières", "", "L", None),
    ("ZE", "Flux de trésorerie provenant des capitaux étrangers (Somme FO à FQ)", "E", "T",
     ["FO", "FP", "FQ"]),
    ("ZF", "Flux de trésorerie provenant des activités de financement (D + E)", "F", "T", ["ZD", "ZE"]),
    ("ZG", "VARIATION DE LA TRÉSORERIE NETTE DE LA PÉRIODE (B + C + F)", "G", "T", ["ZB", "ZC", "ZF"]),
    ("ZH", "Trésorerie nette au 31 décembre (G + A)", "H", "T", ["ZG", "ZA"]),
]

TFT_FOOTNOTES = [
    "(1) À l'exclusion des variations des créances et dettes liées aux activités "
    "d'investissement et de financement.",
    "(2) Comptes 161, 162, 1661, 1662.",
    "(3) Comptes 16 sauf comptes 161, 162, 1661, 1662 et comptes 18.",
]

STATEMENTS = {
    "ACTIF": "Bilan — Actif",
    "PASSIF": "Bilan — Passif",
    "CR": "Compte de résultat",
    "TFT": "Tableau des flux de trésorerie",
}
