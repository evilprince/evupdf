import pytest

from evupdf.models import BlockSource, DocumentMetadata, ExtractionResult, Page, TextBlock
from evupdf.models.parts import PartLine, PartsDocument
from evupdf.models.structured import StructuredData


def _cover() -> TextBlock:
    return _block("p1_b0", "Deckblatt", (72.0, 60.0, 140.0, 72.0))


def _block(block_id: str, text: str, bbox: tuple[float, float, float, float]) -> TextBlock:
    return TextBlock(
        block_id=block_id,
        text=text,
        bbox=bbox,
        reading_order=0,
        source=BlockSource(engine="pymupdf", confidence=None),
    )


def test_json_property_matches_meta_shape() -> None:
    page = Page(
        page_number=1,
        width=595.0,
        height=842.0,
        rotation=0,
        ocr_recommended=False,
        blocks=[
            _block("p1_b0", "Restwert (inkl. MwSt)", (90.0, 100.0, 220.0, 112.0)),
            _block("p1_b1", "14.850,00", (420.0, 100.0, 500.0, 112.0)),
        ],
    )
    result = ExtractionResult(
        document_id="abc123",
        file_name="gutachten.pdf",
        file_hash="sha256:" + "ab" * 32,
        page_count=1,
        metadata=DocumentMetadata(),
        pages=[page],
        data=StructuredData(
            fields={
                "Hersteller": "BMW",
                "Modell / Typ": "Z4 1.8",
                "Fz-Ident-Nr.": "VSX000093M4138453",
                "Tachostand": "035.800 Km / abgelesen",
                "Motor / Zylinder / Abgasnorm": "Otto / 4 / Euro 6d-TEMP",
                "10. Reparaturkosten": "EUR 6.961,94",
                "04. Gesamte Reparaturkosten": "6.000",
                "14. Wiederbeschaffungswert (inkl. MwSt)": "EUR 18.260,00",
                "Sitzplätze": "2",
            }
        ),
        parts=PartsDocument(
            lines=[
                PartLine(
                    part_number="2931",
                    oem_number="1E0 827 025D",
                    description="HECKKLAPPE",
                    unit_price=673,
                )
            ]
        ),
    )

    document = result.meta

    assert document["Manufacturer"] == "BMW"
    assert document["Car Model"] == "Z4 1.8"
    assert document["Vin Number"] == "VSX000093M4138453"
    assert document["Mileage"] == "35800 km"
    assert document["Fuel"] == "petrol"
    assert document["prices"]["repaircost"] == 6961.94
    assert document["prices"]["replacementPrice"] == 18260
    assert document["prices"]["residualPrice"] == 14850
    assert document["totalPrice"] == 14850
    assert document["finalPrice"] == 18562.5
    assert document["salesChannels"]["finalPrice"]["channel"] == "ChannelTeileauktion"
    assert document["salesChannels"]["handlerPrice"]["min"] is None
    assert document["spareParts"][0]["dvn"] == "2931"
    assert document["spareParts"][0]["etn"] == "1E0 827 025D"
    assert document["products"] == []
    assert document["translation"]["DE"]["Fuel"] == "Otto"
    assert "repaircost" not in document["translation"]["DE"]["prices"]
    assert document["validationMetadata"]["hasContradictions"] is True
    assert "text" not in document


def _appraisal(
    fields: dict[str, str] | None = None,
    blocks: list[TextBlock] | None = None,
    parts: PartsDocument | None = None,
) -> tuple[ExtractionResult, dict[str, object]]:
    page = Page(
        page_number=1,
        width=595.0,
        height=842.0,
        rotation=0,
        ocr_recommended=False,
        blocks=blocks if blocks is not None else [_cover()],
    )
    result = ExtractionResult(
        document_id="abc123",
        file_name="gutachten.pdf",
        file_hash="sha256:" + "ab" * 32,
        page_count=1,
        metadata=DocumentMetadata(),
        pages=[page],
        data=StructuredData(fields=fields or {}),
        parts=parts or PartsDocument(),
    )
    return result, result.meta


def _money_row(label: str, amount: str) -> list[TextBlock]:
    return [
        _block("p1_label", label, (90.0, 100.0, 240.0, 112.0)),
        _block("p1_amount", amount, (420.0, 100.0, 500.0, 112.0)),
    ]


def test_empty_appraisal_leaves_unstated_values_empty() -> None:
    _result, document = _appraisal()

    assert document["Manufacturer"] == ""
    assert document["Vin Number"] == ""
    assert document["prices"]["repaircost"] is None
    assert document["prices"]["residualPrice"] is None
    assert document["finalPrice"] is None
    assert document["handlerPrice"] is None
    assert document["products"] == []
    assert document["PBCchecklist"] == []
    assert document["spareParts"] == []
    assert document["damageDetails"]["isDrivable"] is None
    assert document["damageDetails"]["damageSeverity"] == ""
    assert document["validationMetadata"]["hasContradictions"] is False
    assert document["validationMetadata"]["dataQuality"] == "partial"


def test_owner_address_dates_weights_and_registration() -> None:
    _result, document = _appraisal(
        fields={
            "Name": "Claudia Sommer",
            "Adresse": "Dachauer Str. 105 / 80105 München",
            "Amtl. Kennzeichen": "M-HI 808",
            "Versicherung": "Aachener und Münchener Vers.",
            "Versicherungsnummer": "VEX/3472384728-CI",
            "Gutachtennummer": "20012001",
            "Unfalltag": "01.02.2020",
            "Besichtigungsdatum": "01.02.2020 / 14:30",
            "Besichtigungsort": "Bei Anspruchsteller",
            "Erstzulassung / Letzte Zulassung": "25.05.2019 / 25.05.2019",
            "Vorbesitzer": "Fahrzeug in Erstbesitz",
            "Leermasse / Zul. Gesamtmasse / Nutzlast": "1035 kg / 1580 kg / 545 kg",
            "Leistung / Hubraum": "84 kW / 1800 ccm",
            "Motor / Zylinder / Abgasnorm": "Otto / 4 / Euro 6d-TEMP",
            "Fz-Ident-Nr.": "VSX000093M4138453",
        }
    )
    owner = document["ownerDetails"]
    vehicle = document["vehicleDetails"]
    inspection = document["damageDetails"]["inspectionConditions"]

    assert owner["firstName"] == "Claudia"
    assert owner["lastName"] == "Sommer"
    assert owner["licensePlate"] == "M-HI 808"
    assert owner["addressLine1"] == "Dachauer Str. 105"
    assert owner["postalCode"] == "80105"
    assert owner["city"] == "München"
    assert owner["country"] == "Germany"
    assert owner["insuranceCompany"] == "Aachener und Münchener Vers."
    assert owner["claimNumber"] == "VEX/3472384728-CI"
    assert owner["referenceNumber"] == "20012001"
    assert inspection["dateOfIncident"] == "2020-02-01"
    assert inspection["inspectionDate"] == "2020-02-01 14:30"
    assert inspection["inspectionLocation"] == "At the claimant's premises"
    assert document["translation"]["DE"]["ownerDetails"]["country"] == "Deutschland"
    german_place = document["translation"]["DE"]["damageDetails"]["inspectionConditions"]
    assert german_place["inspectionLocation"] == "Bei Anspruchsteller"
    assert document["Year"] == "2019"
    assert vehicle["firstRegistration"] == "2019-05-25"
    assert vehicle["numberOfPreviousOwners"] == "0"
    assert vehicle["unladenWeight"] == "1035 kg"
    assert vehicle["grossVehicleWeight"] == "1580 kg"
    assert vehicle["payload"] == "545 kg"
    assert vehicle["enginePower"] == "84kW"
    assert vehicle["emissionStandard"] == "Euro 6d-TEMP"
    assert vehicle["hsn"] == "Not available"
    assert vehicle["tsn"] == "Not available"


def test_unroadworthy_vehicle_is_not_drivable() -> None:
    _result, document = _appraisal(
        blocks=[_block("p1_b0", "fahrfähig, aber nicht verkehrssicher", (72, 60, 400, 72))]
    )

    assert document["damageDetails"]["isDrivable"] is False


def test_roadworthy_statement_is_drivable() -> None:
    _result, document = _appraisal(
        blocks=[_block("p1_b0", "Das Fahrzeug ist fahrfähig.", (72, 60, 400, 72))]
    )

    assert document["damageDetails"]["isDrivable"] is True


def test_conflicting_vin_owner_and_year_are_recorded() -> None:
    _result, document = _appraisal(
        fields={
            "Fz-Ident-Nr.": "VSX000093M4138453",
            "Erstzulassung": "25.05.2019",
            "Baujahr": "1999",
            "Name": "Claudia Sommer",
            "Anspruchsteller": "Sommer Lydia",
        },
        blocks=[_block("p1_b0", "FZ-IDENT-NR JF1BF7BL0EJ027200", (72, 60, 400, 72))],
    )
    conflicts = document["validationMetadata"]["contradictions"]
    recorded = {item["field"]: item["values"] for item in conflicts}

    assert recorded["Vin Number"] == ["JF1BF7BL0EJ027200", "VSX000093M4138453"]
    assert recorded["Year"] == ["2019", "Baujahr 1999"]
    assert recorded["ownerDetails"] == ["Claudia Sommer", "Sommer Lydia"]
    assert document["vehicleDetails"]["vehicleIdentificationConfidence"] == "low"
    german_vehicle = document["translation"]["DE"]["vehicleDetails"]
    assert german_vehicle["vehicleIdentificationConfidence"] == "niedrig"


def test_two_vat_rates_keep_the_repair_rate() -> None:
    _result, document = _appraisal(
        blocks=[_block("p1_b0", "19,00% MwSt\n16,00% MwSt", (72, 60, 200, 90))]
    )

    assert document["prices"]["vatRate"] == 19
    rates = next(
        item["values"]
        for item in document["validationMetadata"]["contradictions"]
        if item["field"] == "prices.vatRate"
    )
    assert rates == [16, 19]
    assert document["prices"]["vatTreatment"] == "19% VAT included in the stated repair total"
    assert document["translation"]["DE"]["prices"]["vatTreatment"] == (
        "19% MwSt im ausgewiesenen Reparaturbetrag enthalten"
    )


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("500,00", None),
        ("5.000,00", 6500),
        ("10.000,00", 13000),
        ("14.850,00", 18562.5),
        ("15.000,00", 18750),
        ("20.000,00", 24000),
    ],
)
def test_residual_band_sets_the_teileauktion_price(printed: str, expected: float | None) -> None:
    _result, document = _appraisal(blocks=_money_row("Restwert (inkl. MwSt)", printed))
    channel = document["salesChannels"]["finalPrice"]

    assert document["prices"]["residualPrice"] == _printed_amount(printed)
    assert document["finalPrice"] == expected
    assert channel["min"] == expected
    assert channel["max"] == expected
    assert channel["channel"] == "ChannelTeileauktion"
    if expected is None:
        assert "below EUR 1000" in channel["status"]


def test_amount_on_another_row_is_not_the_residual() -> None:
    _result, document = _appraisal(
        blocks=[
            _block("p1_label", "Restwert (inkl. MwSt)", (90.0, 100.0, 240.0, 112.0)),
            _block("p1_other", "18.260,00", (420.0, 200.0, 500.0, 212.0)),
        ]
    )

    assert document["prices"]["residualPrice"] is None
    assert document["finalPrice"] is None


def test_spare_part_total_uses_the_printed_line_total() -> None:
    _result, document = _appraisal(
        parts=PartsDocument(
            lines=[
                PartLine(
                    part_number="1723",
                    oem_number="1E0 867 147A",
                    description="SCHUTZFOLIE TUER L",
                    quantity=2,
                    unit_price=13.65,
                    line_total=27.3,
                )
            ]
        )
    )
    spare = document["spareParts"][0]

    assert spare["quantity"] == 2
    assert spare["unitPrice"] == 13.65
    assert spare["totalPrice"] == 27.3
    assert document["translation"]["DE"]["spareParts"] == document["spareParts"]


def test_raw_extraction_json_does_not_include_the_appraisal() -> None:
    result, _document = _appraisal(fields={"Hersteller": "BMW"})

    raw = result.to_dict()

    assert "validationMetadata" not in raw
    assert "meta" not in raw
    assert raw["data"]["fields"]["Hersteller"] == "BMW"


def _printed_amount(printed: str) -> float:
    whole, fraction = printed.split(",")
    return float(f"{whole.replace('.', '')}.{fraction}")
