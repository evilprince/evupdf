from evupdf.structure.layout import Word, analyze_layout


def _word(text: str, x: float, y: float, width: float = 48) -> Word:
    return Word(x, y, x + width, y + 10, text)


def test_wide_gap_is_a_key_value_pair_without_a_colon() -> None:
    words = [
        _word("Invoice", 72, 40, 46),
        _word("Number", 122, 40, 52),
        _word("INV-001", 300, 40, 52),
        _word("This", 72, 70, 28),
        _word("is", 104, 70, 14),
        _word("a", 122, 70, 10),
        _word("sentence", 136, 70, 56),
    ]

    pairs, tables = analyze_layout(
        words,
        page_number=1,
        excluded_bboxes=[],
        preserve_coordinates=True,
        table_index_start=0,
    )

    assert pairs == [("Invoice Number", "INV-001")]
    assert tables == []


def test_three_aligned_columns_become_a_table() -> None:
    words = [
        _word("Item", 72, 40, 30),
        _word("Qty", 200, 40, 24),
        _word("Amount", 320, 40, 48),
        _word("Laptop", 72, 64, 42),
        _word("2", 200, 64, 10),
        _word("80000", 320, 64, 40),
    ]

    _pairs, tables = analyze_layout(
        words,
        page_number=1,
        excluded_bboxes=[],
        preserve_coordinates=True,
        table_index_start=0,
    )

    assert tables[0].rows == [{"Item": "Laptop", "Qty": "2", "Amount": "80000"}]


def test_short_labels_stay_key_value_pairs() -> None:
    words = [
        _word("Name", 72, 40, 36),
        _word("Ada", 300, 40, 24),
        _word("City", 72, 64, 28),
        _word("Pune", 300, 64, 32),
        _word("Role", 72, 88, 30),
        _word("Engineer", 300, 88, 56),
    ]

    pairs, tables = analyze_layout(
        words,
        page_number=1,
        excluded_bboxes=[],
        preserve_coordinates=True,
        table_index_start=0,
    )

    assert pairs == [("Name", "Ada"), ("City", "Pune"), ("Role", "Engineer")]
    assert tables == []


def test_heading_over_numbers_is_a_two_column_table() -> None:
    words = [
        _word("Description", 72, 40, 70),
        _word("Amount", 300, 40, 48),
        _word("Laptop", 72, 64, 42),
        _word("80000", 300, 64, 40),
        _word("Mouse", 72, 88, 40),
        _word("500", 300, 88, 24),
    ]

    _pairs, tables = analyze_layout(
        words,
        page_number=1,
        excluded_bboxes=[],
        preserve_coordinates=True,
        table_index_start=0,
    )

    assert tables[0].rows == [
        {"Description": "Laptop", "Amount": "80000"},
        {"Description": "Mouse", "Amount": "500"},
    ]


def test_words_inside_a_ruled_table_are_left_there() -> None:
    words = [
        _word("Item", 80, 40, 30),
        _word("Qty", 200, 40, 24),
        _word("Laptop", 80, 64, 42),
        _word("2", 200, 64, 10),
    ]

    pairs, tables = analyze_layout(
        words,
        page_number=1,
        excluded_bboxes=[(70, 30, 360, 90)],
        preserve_coordinates=True,
        table_index_start=1,
    )

    assert pairs == []
    assert tables == []
