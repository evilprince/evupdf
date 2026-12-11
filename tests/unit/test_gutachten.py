"""Gutachten inference instructions, checklist, and channel rules."""

import json
from pathlib import Path

from tests.pdf_factory import write_pdf
from tests.unit.test_agent import ScriptedAgent, _document

from evupdf import GUTACHTEN_SCHEMA, PDFExtractor
from evupdf.agent.merge import merge_values
from evupdf.agent.query import build_payloads
from evupdf.agent.structured import run_structured_extraction
from evupdf.schema.gutachten import (
    GUTACHTEN_INSTRUCTIONS,
    GUTACHTEN_LIST_PATHS,
    blank_gutachten,
    finish_gutachten,
    normalize_gutachten_chunk,
)
from evupdf.validation.schema import validate_instance


def test_gutachten_instructions_refuse_catalog_and_invented_prices() -> None:
    payload = build_payloads(
        _document("Fabrikat Audi"),
        GUTACHTEN_SCHEMA,
        max_query_chars=200_000,
        instructions=GUTACHTEN_INSTRUCTIONS,
    )[0]
    instructions = payload["task"]["instructions"]

    assert instructions[:4] == [
        "Extract values according to the supplied schema.",
        "Use only information present in the document content.",
        "Do not invent missing values.",
        "Return valid JSON matching the schema.",
    ]
    catalog = "Do not query a parts catalog. When no OEM or ETN is printed, set OEM number to null."
    assert catalog in instructions
    joined = " ".join(instructions)
    assert "Each printed name is one product." in joined
    assert "Do not add a product that is not printed." in joined
    assert "ChannelTeileauktion" in joined
    assert "ChannelHändlerankauf" in joined
    assert "ChannelFahrzeugauktion" in joined
    assert "ChannelPrivatverkauf" in joined
    assert "translation" not in GUTACHTEN_SCHEMA["properties"]
    assert "bildelsbasen" not in " ".join(instructions)


def test_finish_applies_the_parts_auction_band_and_keeps_other_ranges() -> None:
    document = blank_gutachten()
    document["products"] = [
        {
            "Title": "Front spoiler",
            "Product Base Category": ["Spoilers / Exterior Trim"],
            "Tag Category": "Karosserie & Außenteile (Body & Exterior Parts)",
            "productCondition": None,
            "OEM number": None,
            "Auctionable": None,
        }
    ]
    document["prices"]["residualPrice"] = 14850
    document["salesChannels"]["finalPrice"]["min"] = 15000
    document["salesChannels"]["handlerPrice"] = {
        "min": 800,
        "max": 1100,
        "channel": "",
        "status": "",
    }
    document["salesChannels"]["auctionPrice"] = {
        "min": 900,
        "max": 1400,
        "channel": "",
        "status": "",
    }
    document["privateHandlerPrice"] = 750

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)
    filled = [row for row in finished["PBCchecklist"] if row["status"] == "FILLED"]

    assert finished["totalPrice"] == 14850
    assert finished["finalPrice"] == 18562.5
    assert finished["prices"]["finalPrice"] == 18562.5
    assert finished["handlerPrice"] == 1100
    assert finished["auctionPrice"] == 1400
    assert finished["privateHandlerPrice"] == 750
    final = finished["salesChannels"]["finalPrice"]
    assert final["channel"] == "ChannelTeileauktion"
    assert final["min"] == 15000
    assert final["max"] == 18562.5
    assert finished["salesChannels"]["handlerPrice"]["channel"] == "ChannelHändlerankauf"
    assert finished["salesChannels"]["auctionPrice"]["channel"] == "ChannelFahrzeugauktion"
    assert finished["salesChannels"]["privateHandlerPrice"]["channel"] == "ChannelPrivatverkauf"
    assert finished["salesChannels"]["privateHandlerPrice"]["min"] == 750
    assert len(filled) == 1
    assert filled[0]["productCount"] == 1
    assert filled[0]["reason"] == "Front spoiler"
    assert len(finished["PBCchecklist"]) > 70


def test_damage_list_is_stored_as_text() -> None:
    document = blank_gutachten()
    parts = [
        "Heckklappe",
        "Abschlussblech",
        "Kofferraumboden",
        "Seitenwand re. unten und oben",
        "Auspuff",
        "Stoßfänger",
        "Rückleuchten",
        "div. Abdeckungen",
        "Motorhaube",
        "Frontbleche",
        "beide Längsträger",
        "Scheinwerfer re.",
        "Kühler",
        "div. Zier-/Anbauteile",
    ]
    document["damageDetails"]["structuralDamage"] = parts

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)

    assert finished["damageDetails"]["structuralDamage"] == ", ".join(parts)


def test_boolean_damage_flag_is_stored_as_text() -> None:
    document = blank_gutachten()
    document["damageDetails"]["consequentialDamage"] = True

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)

    assert finished["damageDetails"]["consequentialDamage"] == "true"


def test_numeric_mileage_is_stored_as_text() -> None:
    document = blank_gutachten()
    document["Mileage"] = 45826
    document["Year"] = 2011
    document["vehicleDetails"]["Mileage"] = 45826
    document["prices"]["repaircost"] = "1998.80"

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)

    assert finished["Mileage"] == "45826"
    assert finished["vehicleDetails"]["Mileage"] == "45826"
    assert finished["Year"] == "2011"
    assert finished["prices"]["repaircost"] == 1998.8


def test_short_category_name_is_stored_as_the_tag() -> None:
    document = blank_gutachten()
    document["products"] = [
        {
            "Title": "Front bumper",
            "Product Base Category": "Karosserie & Außenteile",
            "Tag Category": "Karosserie & Außenteile",
            "productCondition": None,
            "OEM number": None,
            "Auctionable": None,
        },
        {
            "Title": "Front spoiler",
            "Product Base Category": "Spoilers / Exterior Trim",
            "Tag Category": None,
            "productCondition": None,
            "OEM number": None,
            "Auctionable": None,
        },
    ]

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)
    bumper, spoiler = finished["products"]
    filled = [row for row in finished["PBCchecklist"] if row["status"] == "FILLED"]

    assert bumper["Product Base Category"] == []
    assert bumper["Tag Category"] == "Karosserie & Außenteile (Body & Exterior Parts)"
    assert spoiler["Product Base Category"] == ["Spoilers / Exterior Trim"]
    assert len(filled) == 1
    assert filled[0]["reason"] == "Front spoiler"


def test_missing_overall_confidence_is_accepted() -> None:
    document = blank_gutachten()
    del document["validationMetadata"]["overallConfidence"]

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)

    assert "overallConfidence" not in finished["validationMetadata"]
    required = GUTACHTEN_SCHEMA["properties"]["validationMetadata"]["required"]
    assert "overallConfidence" not in required


def test_confidence_text_and_prose_contradiction_match_the_schema() -> None:
    document = blank_gutachten()
    document["validationMetadata"]["overallConfidence"] = " Moderate"
    document["validationMetadata"]["contradictions"] = [
        "contradictory net repair costs: 16575.50 EUR (page 3) and 15633.89 EUR (page 17)"
    ]
    document["prices"]["repaircost"] = "16.575,50"

    finished = finish_gutachten(document)
    validate_instance(finished, GUTACHTEN_SCHEMA)
    row = finished["validationMetadata"]["contradictions"][0]

    assert finished["validationMetadata"]["overallConfidence"] is None
    assert row["field"] == "document"
    assert "16575.50" in row["values"][0]
    assert finished["prices"]["repaircost"] == 16575.5


def test_missing_restwert_uses_replacement_minus_repair() -> None:
    document = blank_gutachten()
    document["prices"]["replacementPrice"] = 20000
    document["prices"]["repaircost"] = 1998.8

    finished = finish_gutachten(document)

    assert finished["prices"]["residualPrice"] == 18001.2
    assert finished["totalPrice"] == 18001.2
    assert finished["finalPrice"] == 21601.44
    assert finished["salesChannels"]["finalPrice"]["min"] == 18001.2
    assert finished["salesChannels"]["finalPrice"]["max"] == 21601.44
    assert "replacement minus repair" in finished["salesChannels"]["finalPrice"]["status"]


def test_extract_gutachten_sends_the_schema_to_inference(tmp_path: Path) -> None:
    source = write_pdf(tmp_path / "gutachten.pdf", [["Fabrikat Audi"]])
    reply = blank_gutachten()
    reply["Manufacturer"] = "Audi"
    reply["spareParts"] = [
        {
            "dvn": "47120",
            "etn": "8J0098623",
            "description": "BEF.-TEILE STOSSFAENGER V.",
            "quantity": 1,
            "unitPrice": 73.15,
            "totalPrice": 73.15,
        }
    ]
    agent = ScriptedAgent([json.dumps(reply)])

    result = PDFExtractor().extract_gutachten(source, agent=agent, session="gutachten-1")
    sent = json.loads(agent.calls[0][1])

    assert agent.agent == "inference"
    assert sent["task"]["instructions"][0] == GUTACHTEN_INSTRUCTIONS[0]
    catalog = "Do not query a parts catalog. When no OEM or ETN is printed, set OEM number to null."
    assert catalog in sent["task"]["instructions"]
    assert sent["schema"]["properties"]["Vin Number"]["type"] == ["string", "null"]
    assert "translation" not in sent["schema"]["properties"]
    assert result.data["Manufacturer"] == "Audi"
    assert result.data["spareParts"][0]["etn"] == "8J0098623"
    assert result.data["PBCchecklist"]
    assert result.validation.valid is True


def test_year_number_and_text_merge_as_one_value() -> None:
    number = blank_gutachten()
    text = blank_gutachten()
    blank = blank_gutachten()
    number["Year"] = 2011
    number["vehicleDetails"]["Year"] = 2011
    text["Year"] = " 2011 "
    text["vehicleDetails"]["Year"] = "2011"
    blank["Year"] = ""

    merged, conflicts = merge_values(
        [
            normalize_gutachten_chunk(number),
            normalize_gutachten_chunk(text),
            normalize_gutachten_chunk(blank),
        ],
        list_paths=GUTACHTEN_LIST_PATHS,
    )

    assert conflicts == []
    assert merged["Year"] == "2011"
    assert merged["vehicleDetails"]["Year"] == "2011"


def test_disagreeing_year_is_kept_and_recorded() -> None:
    document = _document("Y" * 5000, "Z" * 5000)
    first = blank_gutachten()
    second = blank_gutachten()
    first["Year"] = "2011"
    second["Year"] = "2018"
    agent = ScriptedAgent([json.dumps(first), json.dumps(second)])

    result = run_structured_extraction(
        document,
        GUTACHTEN_SCHEMA,
        client=agent,
        max_query_chars=30_000,
        instructions=GUTACHTEN_INSTRUCTIONS,
        list_paths=GUTACHTEN_LIST_PATHS,
        postprocess=finish_gutachten,
        prepare=normalize_gutachten_chunk,
        accept_conflicts=True,
    )

    rows = result.data["validationMetadata"]["contradictions"]
    year = next(row for row in rows if row["field"] == "Year")

    assert result.data["Year"] == "2011"
    assert year["values"] == ["2011", "2018"]
    assert result.data["validationMetadata"]["hasContradictions"] is True
    assert result.validation.conflicts[0]["path"] == "Year"
    validate_instance(result.data, GUTACHTEN_SCHEMA)


def test_gutachten_chunks_keep_both_part_lists() -> None:
    left = blank_gutachten()
    right = blank_gutachten()
    left["spareParts"] = [
        {
            "dvn": "1",
            "etn": "A",
            "description": "One",
            "quantity": 1,
            "unitPrice": None,
            "totalPrice": None,
        }
    ]
    right["spareParts"] = [
        {
            "dvn": "2",
            "etn": "B",
            "description": "Two",
            "quantity": 1,
            "unitPrice": None,
            "totalPrice": None,
        }
    ]
    right["Manufacturer"] = "Audi"

    merged, conflicts = merge_values([left, right], list_paths=GUTACHTEN_LIST_PATHS)

    assert conflicts == []
    assert [row["etn"] for row in merged["spareParts"]] == ["A", "B"]
    assert merged["Manufacturer"] == "Audi"
