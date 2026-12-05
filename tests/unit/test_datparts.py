"""DAT Ersatzteile rows stay one part per line."""

from evupdf.classify.autoparts import classify_parts
from evupdf.models.structured import StructuredData
from evupdf.structure.datparts import iter_dat_parts, parse_dat_part
from evupdf.structure.layout import Word, analyze_layout

_PAGE = """
ERSATZTEILE:                                  Preisliste gültig ab: 01.03.2018
DVN  RC ETN            ARBEITSGANG-BENENNUNG              ANZ  EUR/ST      EUR
43220 E(8J0807110G GRU SPOILER V.U.                         1  105,27   105,27
47130 E                AUFGRUND MODELLPFLEGE ENTFALL        1
47120 E 8J0098623      BEF.-TEILE STOSSFAENGER V.           1   73,15    73,15
NEBENKOSTEN:
99051 E                HOHLRAUMSCHUTZ (1)                              * 15,00
ARBEITSLOHN:
47151 A 63 29 19 00    STOSSF.-ABDECKUNG V. A+E             K    0,90    87,30
"""


def test_ersatzteile_line_keeps_the_printed_etn_and_german_price() -> None:
    parsed = parse_dat_part("47120 E 8J0098623 BEF.-TEILE STOSSFAENGER V. 1 73,15 73,15")

    assert parsed is not None
    assert parsed["dvn"] == "47120"
    assert parsed["etn"] == "8J0098623"
    assert parsed["description"] == "BEF.-TEILE STOSSFAENGER V."
    assert parsed["quantity"] == "1"
    assert parsed["unit_price"] == "73.15"
    assert parsed["line_total"] == "73.15"


def test_missing_etn_stays_empty_and_labor_is_not_a_part() -> None:
    missing = parse_dat_part("47130 E AUFGRUND MODELLPFLEGE ENTFALL 1")
    labor = parse_dat_part("47151 A 63 29 19 00 STOSSF.-ABDECKUNG V. A+E K 0,90 87,30")

    assert missing is not None
    assert missing["etn"] is None
    assert missing["quantity"] == "1"
    assert missing["unit_price"] is None
    assert labor is None


def test_section_parser_stops_before_nebenkosten() -> None:
    parts = iter_dat_parts(_PAGE)

    assert [item["etn"] for item in parts] == ["8J0807110G", None, "8J0098623"]
    assert parts[0]["description"] == "GRU SPOILER V.U."
    assert parts[0]["unit_price"] == "105.27"
    assert parts[1]["description"] == "AUFGRUND MODELLPFLEGE ENTFALL"


def test_classify_parts_reads_ersatzteile_as_an_invoice() -> None:
    parts = classify_parts(StructuredData(), page_text=_PAGE)

    assert parts.document_type == "parts_invoice"
    assert [(line.part_number, line.oem_number, line.unit_price) for line in parts.lines] == [
        ("43220", "8J0807110G", 105.27),
        ("47130", None, None),
        ("47120", "8J0098623", 73.15),
    ]


def test_aligned_part_rows_are_not_collapsed_into_one_header() -> None:
    words = [
        *_part_words("47120 E 8J0098623", "BEF.-TEILE STOSSFAENGER V.", "73,15", 40),
        *_part_words("47171 E 8J0955101A", "HUBZYLINDER MIT DUESE V.L.", "60,50", 64),
    ]

    _pairs, tables = analyze_layout(
        words,
        page_number=7,
        excluded_bboxes=[],
        preserve_coordinates=False,
        table_index_start=0,
    )

    assert len(tables) == 1
    assert tables[0].columns == [
        "dvn",
        "etn",
        "description",
        "quantity",
        "unit_price",
        "line_total",
    ]
    assert [row["etn"] for row in tables[0].rows] == ["8J0098623", "8J0955101A"]
    assert tables[0].rows[0]["unit_price"] == "73.15"
    assert tables[0].rows[1]["description"] == "HUBZYLINDER MIT DUESE V.L."


def _part_words(code: str, description: str, price: str, y: float) -> list[Word]:
    return [
        Word(72, y, 222, y + 10, code),
        Word(250, y, 390, y + 10, description),
        Word(420, y, 440, y + 10, "1"),
        Word(480, y, 520, y + 10, price),
        Word(540, y, 580, y + 10, price),
    ]
