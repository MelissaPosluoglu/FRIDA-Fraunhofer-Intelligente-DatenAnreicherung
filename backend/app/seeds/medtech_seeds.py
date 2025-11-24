# app/seeds/medtech_seeds.py
from __future__ import annotations

from typing import List, Optional, TypedDict
from sqlmodel import Session, select

from app.models.medtech_site_model import MedtechSite


class MedtechSeed(TypedDict, total=False):
    name: str
    topic: str
    url: str
    label: Optional[str]            # unified label replacing v1/v2 fields
    last_scrape: Optional[str]      # ISO YYYY-MM-DD if you want to preset it


STATIC_SITES: List[MedtechSeed] = [
    # ---- Fixed extra ----
    {
        "name": "FDA Warning Letters",
        "topic": "FDA",
        "url": "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters",
        "label": "fda-warning-letters",
    },

    # ---- Device labeling ----
    {
        "name": "Introduction 2019",
        "topic": "Device labeling",
        "url": "https://web.archive.org/web/20191017093425oe_/https://www.fda.gov/medical-devices/overview-device-regulation/device-labeling",
        "label": "device-labeling-overview",
    },
    {
        "name": "Introduction",
        "topic": "Device labeling",
        "url": "https://www.fda.gov/medical-devices/overview-device-regulation/device-labeling",
        "label": "device-labeling-overview",
    },
    {
        "name": "General Device Labeling Requirements",
        "topic": "Device labeling",
        "url": "https://www.fda.gov/medical-devices/device-labeling/general-device-labeling-requirements",
        "label": "general-labeling-requirements",
    },
    {
        "name": "In Vitro Diagnostic Device Labeling Requirements",
        "topic": "Device labeling",
        "url": "https://www.fda.gov/medical-devices/device-labeling/in-vitro-diagnostic-device-labeling-requirements",
        "label": "ivd-labeling-requirements",
    },
    {
        "name": "Labeling Requirements for Radiation Emitting Devices and Products",
        "topic": "Device labeling",
        "url": "https://www.fda.gov/medical-devices/device-labeling/labeling-requirements-radiation-emitting-devices-and-products",
        "label": "radiation-emitting-labeling",
    },
    {
        "name": "Quality System Regulation Labeling Requirements",
        "topic": "Device labeling",
        "url": "https://www.fda.gov/medical-devices/device-labeling/quality-system-regulation-labeling-requirements",
        "label": "qsr-labeling-requirements",
    },

    # ---- Labelling requirements ----
    {
        "name": "MDR (EU)",
        "topic": "Labelling requirements",
        "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02017R0745-20250110",
        "label": "eu-mdr",
    },
    {
        "name": "Austria",
        "topic": "Labelling requirements",
        "url": "https://www.ris.bka.gv.at/GeltendeFassung.wxe?Abfrage=Bundesnormen&Gesetzesnummer=20011580",
        "label": "austria-labeling-law",
    },
    {
        "name": "Switzerland",
        "topic": "Labelling requirements",
        "url": "https://www.swissmedic.ch/swissmedic/de/home/medizinprodukte/uebersicht-medizinprodukte/aktualisierung-mb-pflichten-wirtschaftsakteure.html",
        "label": "swissmedic-labeling",
    },
    {
        "name": "United Kingdom",
        "topic": "Labelling requirements",
        "url": "https://www.legislation.gov.uk/uksi/2002/618/2024-03-21",
        "label": "uk-mdr-2002",
    },
    {
        "name": "Canada",
        "topic": "Labelling requirements",
        "url": "https://laws-lois.justice.gc.ca/eng/regulations/SOR-98-282/",
        "label": "cmdr-sor-98-282",
    },
    {
        "name": "Japan",
        "topic": "Labelling requirements",
        "url": "https://www.japaneselawtranslation.go.jp/en/laws/view/3215/en",
        "label": "pmd-act",
    },
    {
        "name": "Australia",
        "topic": "Labelling requirements",
        "url": "https://www.tga.gov.au/resources/guidance/labelling-medical-devices-meet-regulatory-requirements",
        "label": "tga-labeling",
    },
    {
        "name": "Singapore",
        "topic": "Labelling requirements",
        "url": "https://www.hsa.gov.sg/medical-devices/guidance-documents",
        "label": "hsa-guidance",
    },
    {
        "name": "IMDRF",
        "topic": "Labelling requirements",
        "url": "https://www.imdrf.org/documents/library?f%5B0%5D=type%3Atechnical_document",
        "label": "imdrf-documents",
    },
    {
        "name": "ASTM F04",
        "topic": "Labelling requirements",
        "url": "https://www.astm.org/membership-participation/technical-committees/committee-f04/subcommittee-f04",
        "label": "astm-documents",
    },
    {
        "name": "EU Health",
        "topic": "Labelling requirements",
        "url": "https://health.ec.europa.eu/medical-devices-sector_en",
        "label": "eu-documents",
    },
    {
        "name": "NMPA (China)",
        "topic": "Labelling requirements",
        "url": "https://english.nmpa.gov.cn/news.html",
        "label": "nmpa-documents",
    },
    {
        "name": "MHLW (Japan)",
        "topic": "Labelling requirements ",
        "url": "https://www.mhlw.go.jp/english/index.html",
        "label": "mhlw-documents",
    },
    {
        "name": "MFDS (South Korea)",
        "topic": "Labelling requirements",
        "url": "https://www.mfds.go.kr/eng/index.do",
        "label": "mfds-documents",
    },
]



def seed_medtech_sites(session: Session) -> None:
    """
    Insert STATIC_SITES into MedtechSite if missing (idempotent).
    No Jobs are created in this seeder.
    """
    inserted = 0
    for row in STATIC_SITES:
        exists = session.exec(
            select(MedtechSite).where(MedtechSite.url == row["url"])
        ).first()
        if exists:
            continue

        site = MedtechSite(
            name=row["name"],
            topic=row["topic"],
            url=row["url"],
            label=row.get("label"),
            last_scrape=row.get("last_scrape"),
        )
        session.add(site)
        session.commit()
        inserted += 1

    print(f"[seed] medtech_sites inserted={inserted}")
