# Auto parts

EvuPDF classifies parts documents from the labels it already extracted. The vocabulary is fixed. A language model is not used, and a missing part number is left `null`.

```python
from evupdf import PDFExtractor

parts = PDFExtractor().extract("parts-invoice.pdf").parts
print(parts.document_type)
print(parts.header)
print(parts.lines[0])
```

## Document type

| `document_type` | When it is used |
| --- | --- |
| `parts_invoice` | At least one parts row has `unit_price` or `line_total`. |
| `parts_list` | Parts rows were found and none of them has a price. |
| `unknown` | No column matched a part number, OEM number, description, or HSN code. |

A printed `LEIT-NR` / `BEZEICHNUNG` / `TEILE-NR` / `PREIS` list is read as parts rows. Quantity stays `null` when that row does not print one.

A DAT `ERSATZTEILE` calculation is read the same way: one printed line becomes one part. `DVN` is `part_number`, the ETN is `oem_number`, and `73,15` is `73.15`. A line with no ETN keeps `oem_number` null. Labor, paint, and Nebenkosten lines are not parts. Aligned calculation rows stay one part per row instead of using the first part as a table header.

Raw `data.fields` and `data.tables` are unchanged.

## Line fields

| Printed header | Field |
| --- | --- |
| Part No, Part Number, P/N, Article, Item Code, SKU, LEIT-NR, DVN | `part_number` |
| OEM No, OE Number, TEILE-NR, ETN | `oem_number` |
| Description, Part Name, Particulars, Bezeichnung | `description` |
| Brand, Make, Manufacturer | `brand` |
| Qty, Quantity, Nos | `quantity` |
| MRP, Rate, Unit Price, Preis | `unit_price` |
| Amount, Line Total | `line_total` |
| Discount, Disc | `discount` |
| Tax, GST, VAT | `tax` |
| HSN, HSN/SAC | `hsn` |
| Fitment, Vehicle, Model, Application | `fitment` |

`CGST`, `SGST`, and `IGST` are not folded into one tax field. They stay in `extra` with the printed header.

A second column that would use the same field also stays in `extra`, so a model and a year are not merged into one string.

## Header fields

Invoice number, invoice date, PO number, GSTIN, customer, supplier, and grand total are copied to `parts.header` when the label matches. Other labels, such as a counter name, stay in `parts.unmapped`.

## Values

Quantities accept `4` and `4 Nos`. Prices accept `850`, `1,250.50`, and `₹ 850`. A cell that does not match the pattern does not fill the canonical field. The printed text is kept in `extra`.
