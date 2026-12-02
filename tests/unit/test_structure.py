from evupdf.structure.fields import add_field, parse_key_values
from evupdf.structure.tables import table_from_grid


def test_parse_key_values_keeps_blank_values_null() -> None:
    pairs = parse_key_values(
        "Invoice Number: INV-001\nCurrency:\n10:30 is a time\nhttp://example.com"
    )

    assert pairs == [("Invoice Number", "INV-001"), ("Currency", None)]


def test_duplicate_labels_keep_both_values() -> None:
    fields: dict[str, str | None] = {}
    add_field(fields, "Total", "10")
    add_field(fields, "Total", "10")
    add_field(fields, "Total", "12")

    assert fields == {"Total": "10", "Total (2)": "12"}


def test_table_rows_are_objects_and_skip_the_header() -> None:
    table = table_from_grid(
        table_id="p1_t0",
        page_number=1,
        bbox=(1.0, 2.0, 3.0, 4.0),
        columns=["Item", "Qty", ""],
        grid=[
            ["Item", "Qty", ""],
            ["Laptop", "2", None],
        ],
        header_in_grid=True,
    )

    assert table is not None
    assert table.columns == ["Item", "Qty", "column_3"]
    assert table.rows == [{"Item": "Laptop", "Qty": "2", "column_3": None}]
