"""All identifiers, content, excerpts and decisions here are fictional fixtures."""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from medsci_forge.cli import main
from medsci_forge.l1_ledger import Claim, EvidenceStatus, Receipt, Source, digest
from medsci_forge.l1_ledger.storagev1 import Ledger
from medsci_forge.l2_mechanism import MechanismEdge
from medsci_forge.l3_hypothesis import Candidate, HumanDecision, TopicRecommendation

TIME = "2026-01-01T00:00:00Z"
BODY = b"fictional fixture"
SOURCE = dict(id="SRC-fixture", kind="file", identifier="fixture.txt",
              acquired_at=TIME, acquisition_method="fictional fixture", content_hash=digest(BODY))
CLAIM = dict(id="CLM-fixture", text="fixture observation", level="association", sources=["SRC-fixture"])
CONTEXT = dict(species="fixture", tissue="fixture", cell_type="fixture", disease_or_model="fixture")
CLAIM.update(evidence_type="observational_correlation", intervened_or_observed="fixture A",
             readout="fixture B", direction="increase", context=CONTEXT,
             passages=[dict(source="SRC-fixture", locator="fixture para 1", excerpt="fixture observation", access="fulltext")])
SOURCE["passages"] = CLAIM["passages"]
EDGE = dict(id="EDGE-fixture", subject="fixture A", object="fixture B", relation="association",
            polarity="unknown", context=CONTEXT, claims=["CLM-fixture"], curated_by="fixture")


def candidate(i):
    card = dict(id=f"HYP-{i}", mode="vertical", hypothesis="fixture question", mechanism_chain=["EDGE-fixture"],
                target="fixture A", positive_regulation="fixture up", negative_regulation="fixture down",
                rescue="fixture recovery")
    score = dict(value=1, rationale="fixture rationale", evidence=["CLM-fixture"], confidence="low")
    return Candidate(card=card, scores={name: score for name in
                     ("novelty", "evidence_strength", "transferability", "wetlab_tractability", "reviewer_appeal")},
                     failure_reason="fixture alternative", closest_work="fixture work", closest_evidence=["CLM-fixture"])
