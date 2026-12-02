from evupdf.classify.autoparts import classify_parts, normalize_label
from evupdf.models.structured import StructuredData


def test_label_normalization_matches_common_part_headers() -> None:
    assert normalize_label("Part No.") == "part no"
    assert normalize_label("P/N") == "p n"
    assert normalize_label("Part#") == "part no"


def test_parts_table_maps_known_columns_and_keeps_the_rest() -> None:
    data = StructuredData(
        fields={"Invoice Number": "INV-9", "Counter": "Front desk"},
        tables=[
            [
                {
                    "Part No": "90915-YZZE1",
                    "Description": "Oil Filter",
                    "Qty": "4 Nos",
                    "MRP": "₹ 850.00",
                    "Bin": "A1",
                    "Remark": None,
                }
            ]
        ],
    )

    parts = classify_parts(data)
    line = parts.lines[0]

    assert parts.document_type == "parts_invoice"
    assert parts.header == {"invoice_number": "INV-9"}
    assert parts.unmapped == {"Counter": "Front desk"}
    assert line.part_number == "90915-YZZE1"
    assert line.description == "Oil Filter"
    assert line.quantity == 4
    assert line.unit_price == 850
    assert line.brand is None
    assert line.extra == {"Bin": "A1"}


def test_catalog_without_prices_is_a_parts_list() -> None:
    data = StructuredData(
        tables=[[{"Article": "ABC-1", "Part Name": "Brake Pad"}]],
    )

    parts = classify_parts(data)

    assert parts.document_type == "parts_list"
    assert parts.lines[0].part_number == "ABC-1"
    assert parts.lines[0].description == "Brake Pad"
    assert parts.lines[0].unit_price is None


def test_unrecognized_table_does_not_invent_a_part() -> None:
    data = StructuredData(tables=[[{"Note": "See attached", "Page": "2"}]])

    parts = classify_parts(data)

    assert parts.document_type == "unknown"
    assert parts.lines == []


def _parts_row(part: str, description: str, oem: str, price: str) -> str:
    chars = [" "] * 80

    def put(start: int, value: str) -> None:
        for offset, character in enumerate(value):
            chars[start + offset] = character

    put(0, part)
    put(13, description)
    put(34, oem)
    put(70, price)
    return "".join(chars).rstrip()


def test_leit_nr_list_becomes_parts_lines() -> None:
    header = "LEIT-NR      BEZEICHNUNG          TEILE-NR                            PREIS"
    text = "\n".join(
        [
            header,
            _parts_row("0731", "GLUEHLAMPEN", "", "15.00*"),
            _parts_row("1723", "SCHUTZFOLIE TUER L", "1E0 867 147A", "13.65"),
            _parts_row("2583", "ABDECKUNG STOSSF H", "+1H6 807 417J GRU", "356.00"),
            _parts_row("3559", "SEITENW H L TW 9-11", "1E0 809 601", "583.00"),
            "SYSTEM AUDATEX",
            "51 01 03 01  KAROSSERIE VERMESSEN                                 218.50",
        ]
    )

    parts = classify_parts(StructuredData(), text)

    assert parts.document_type == "parts_invoice"
    assert len(parts.lines) == 4
    assert parts.lines[0].part_number == "0731"
    assert parts.lines[0].description == "GLUEHLAMPEN"
    assert parts.lines[0].oem_number is None
    assert parts.lines[0].unit_price == 15
    assert parts.lines[0].quantity is None
    assert parts.lines[0].extra == {"PREIS": "15.00*"}
    assert parts.lines[1].oem_number == "1E0 867 147A"
    assert parts.lines[1].description == "SCHUTZFOLIE TUER L"
    assert parts.lines[1].unit_price == 13.65
    assert parts.lines[2].description == "ABDECKUNG STOSSF H"
    assert parts.lines[2].oem_number == "+1H6 807 417J GRU"
    assert parts.lines[3].description == "SEITENW H L TW 9-11"
    assert parts.lines[3].oem_number == "1E0 809 601"
    assert parts.lines[3].unit_price == 583


def test_german_parts_headers_map_to_canonical_fields() -> None:
    data = StructuredData(
        tables=[
            [
                {
                    "LEIT-NR": "0731",
                    "BEZEICHNUNG": "GLUEHLAMPEN",
                    "TEILE-NR": "1E0 867 147A",
                    "PREIS": "15.00",
                }
            ]
        ]
    )

    line = classify_parts(data).lines[0]

    assert line.part_number == "0731"
    assert line.description == "GLUEHLAMPEN"
    assert line.oem_number == "1E0 867 147A"
    assert line.unit_price == 15
    assert line.quantity is None


def test_printed_parts_list_does_not_duplicate_a_table_row() -> None:
    header = "LEIT-NR      BEZEICHNUNG          TEILE-NR                            PREIS"
    text = "\n".join([header, _parts_row("0731", "GLUEHLAMPEN", "", "15.00")])
    data = StructuredData(
        tables=[[{"LEIT-NR": "0731", "BEZEICHNUNG": "GLUEHLAMPEN", "PREIS": "15.00"}]]
    )

    parts = classify_parts(data, text)

    assert len(parts.lines) == 1
    assert parts.lines[0].part_number == "0731"


def test_unparseable_quantity_stays_with_the_printed_header() -> None:
    data = StructuredData(tables=[[{"Part No": "ABC-1", "Qty": "as required"}]])

    line = classify_parts(data).lines[0]

    assert line.quantity is None
    assert line.extra == {"Qty": "as required"}
