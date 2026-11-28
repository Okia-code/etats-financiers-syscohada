"""Modèle de données : entité, balance, projet (sauvegarde JSON)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional

APP_NAME = "États Financiers SYSCOHADA"
APP_VERSION = "1.0.0"
FILE_EXT = ".efs"

NUM_FIELDS = ("sid", "sic", "md", "mc", "sfd", "sfc")


@dataclass
class Entity:
    denomination: str = ""
    sigle: str = ""
    ncc: str = ""             # Numéro de compte contribuable
    ntd: str = ""             # Numéro de télédéclarant
    rccm: str = ""
    cnps: str = ""
    adresse: str = ""
    ville: str = ""
    pays: str = "CÔTE D'IVOIRE"
    activite: str = ""
    telephone: str = ""
    email: str = ""
    signataire: str = ""
    date_creation: str = ""
    debut_exercice: str = ""  # ISO yyyy-mm-dd
    fin_exercice: str = ""
    duree_mois: int = 12
    devise: str = "FCFA"
    systeme: str = "Système Normal"


@dataclass
class Account:
    num: str
    label: str = ""
    sid: float = 0.0
    sic: float = 0.0
    md: float = 0.0
    mc: float = 0.0
    sfd: float = 0.0
    sfc: float = 0.0

    def recompute_final(self) -> None:
        """Solde final = solde initial + mouvements, présenté du côté du solde."""
        net = (self.sid - self.sic) + (self.md - self.mc)
        self.sfd = net if net > 0 else 0.0
        self.sfc = -net if net < 0 else 0.0

    @property
    def classe(self) -> str:
        return self.num[:1]


@dataclass
class Balance:
    accounts: List[Account] = field(default_factory=list)

    def totals(self) -> Dict[str, float]:
        return {f: sum(getattr(a, f) for a in self.accounts) for f in NUM_FIELDS}

    def sorted(self) -> None:
        self.accounts.sort(key=lambda a: a.num)

    def find(self, num: str) -> Optional[Account]:
        for a in self.accounts:
            if a.num == num:
                return a
        return None

    def is_empty(self) -> bool:
        return not self.accounts


@dataclass
class Project:
    entity: Entity = field(default_factory=Entity)
    balance_n: Balance = field(default_factory=Balance)
    balance_n1: Balance = field(default_factory=Balance)
    # Saisies manuelles : clé "ETAT|REF|COLONNE" -> montant
    overrides: Dict[str, float] = field(default_factory=dict)
    notes: Dict[str, str] = field(default_factory=dict)
    path: Optional[str] = None

    # ---------- persistance ----------
    def to_dict(self) -> dict:
        return {
            "app": APP_NAME,
            "version": APP_VERSION,
            "entity": asdict(self.entity),
            "balance_n": [asdict(a) for a in self.balance_n.accounts],
            "balance_n1": [asdict(a) for a in self.balance_n1.accounts],
            "overrides": self.overrides,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        ent_fields = Entity.__dataclass_fields__.keys()
        ent = Entity(**{k: v for k, v in d.get("entity", {}).items() if k in ent_fields})

        def bal(rows):
            return Balance([Account(**{k: r.get(k, 0.0) for k in ("num", "label") + NUM_FIELDS})
                            for r in rows])

        return cls(entity=ent,
                   balance_n=bal(d.get("balance_n", [])),
                   balance_n1=bal(d.get("balance_n1", [])),
                   overrides={k: float(v) for k, v in d.get("overrides", {}).items()},
                   notes=dict(d.get("notes", {})))

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)
        self.path = path

    @classmethod
    def load(cls, path: str) -> "Project":
        with open(path, "r", encoding="utf-8") as f:
            p = cls.from_dict(json.load(f))
        p.path = path
        return p

    @property
    def year(self) -> str:
        return (self.entity.fin_exercice or "")[:4] or "N"
