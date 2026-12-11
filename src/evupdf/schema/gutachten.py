"""English Gutachten schema sent to the Evuedit inference agent.

The instructions keep the four structured-extraction rules and add the
appraisal rules that can be checked. Catalog lookups and products that are
not printed are refused. Each printed equipment name is one product.
``translation`` is not part of this schema. After the reply is merged,
EvuPDF fills the category checklist from ``products`` and applies the Parts
Auction band to a gross Restwert. The other three channels keep the estimate
returned by the model.
"""

from __future__ import annotations

import re
from typing import Any

GUTACHTEN_INSTRUCTIONS: tuple[str, ...] = (
    "Extract values according to the supplied schema.",
    "Use only information present in the document content.",
    "Do not invent missing values.",
    "Return valid JSON matching the schema.",
    "This request is an automotive appraisal. Read the pages, tables, and equipment lists in it.",
    "Keep printed wording as printed. Do not translate values.",
    "Use null for a missing value. Do not substitute 0 or an empty string.",
    "Write prices as JSON numbers with a dot decimal separator.",
    "Put the license plate only in ownerDetails.licensePlate.",
    "Copy the VIN character for character. Use hsn and tsn only when they are printed.",
    "Set isDrivable only when the report states it. Otherwise use null.",
    "spareParts are damaged parts printed in the Ersatzteile calculation, one entry per row.",
    "Keep a printed ETN character for character, including spaces.",
    "Labor, paint, and Nebenkosten rows are not spare parts.",
    "products are the printed names in SERIEN-AUSSTATTUNG and SONDER-ZUBEHÖR.",
    "Split those lists on semicolons. Each printed name is one product.",
    "Set Title to that name. Leave OEM number null when none is printed.",
    "Do not add a product that is not printed. An empty missing or modified "
    "equipment list adds nothing.",
    "Set Product Base Category and Tag Category only when the name matches a schema category.",
    "A damaged Ersatzteile row is a spare part, not a product.",
    "Do not query a parts catalog. When no OEM or ETN is printed, set OEM number to null.",
    "residualPrice is the gross Restwert. Leave it null when Restwert is not printed "
    "and replacement or repair cost is also missing.",
    "When Restwert is missing and both replacementPrice and repaircost are printed, "
    "set residualPrice to replacementPrice minus repaircost.",
    "Return exactly four sales channels, in this order: "
    "finalPrice is ChannelTeileauktion, the parts auction; "
    "handlerPrice is ChannelHändlerankauf, a sale to a dealer or automotive business; "
    "auctionPrice is ChannelFahrzeugauktion, a complete-vehicle auction; "
    "privateHandlerPrice is ChannelPrivatverkauf, a sale to a private buyer.",
    "For ChannelTeileauktion, estimate min and max from the Gutachten. "
    "EvuPDF replaces max with the Restwert band: "
    "1000 to 10000 uses 1.30, above 10000 through 15000 uses 1.25, above 15000 uses 1.20. "
    "10000 uses 1.30 and 15000 uses 1.25. Below 1000, do not apply that band, "
    "and still return an estimated min and max.",
    "For the other three channels, return a numeric min and max. "
    "Do not apply the Restwert band to those channels. "
    "min must not exceed max. Do not return a price range as text.",
    "These channel prices are estimates, not guaranteed offers.",
    "Use a Product Base Category and Tag Category from the schema only.",
    "Return PBCchecklist as an empty array.",
    "Return every schema key. Use null for a value that is not on these pages.",
)

GUTACHTEN_LIST_PATHS: frozenset[str] = frozenset(
    {
        "products",
        "spareParts",
        "PBCchecklist",
        "validationMetadata.contradictions",
    }
)

# Printed category strings from the Sahelo category list. One tag per base.
_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("Front Headlights / Scheinwerfer", "Beleuchtung (Lighting)"),
    ("Rear Lights / Rückleuchten", "Beleuchtung (Lighting)"),
    ("LED / Xenon Modules", "Beleuchtung (Lighting)"),
    ("Fog Lights / Nebelscheinwerfer", "Beleuchtung (Lighting)"),
    ("Indicators / Blinker", "Beleuchtung (Lighting)"),
    ("Light Control Modules / Lichtsteuerung", "Beleuchtung (Lighting)"),
    ("ECU / Steuergeräte", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Infotainment / Navigation", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Instrument Cluster / Kombiinstrument", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Wiring Harness / Kabelbaum", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Sensors / Sensoren", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Alternator / Lichtmaschine", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Starter Motor / Anlasser", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Battery / Batterie", "Elektrik & Elektronik (Electrical & Electronics)"),
    ("Relays & Fuses / Relais & Sicherungen", "Elektrik & Elektronik (Electrical & Electronics)"),
    (
        "Small Electronic Parts / Kleine Elektronikteile",
        "Elektrik & Elektronik (Electrical & Electronics)",
    ),
    ("Windshield / Frontscheibe", "Glas & Fenster (Glass & Windows)"),
    ("Rear Window / Heckscheibe", "Glas & Fenster (Glass & Windows)"),
    ("Side Windows / Seitenscheiben", "Glas & Fenster (Glass & Windows)"),
    ("Window Regulators / Fensterheber", "Glas & Fenster (Glass & Windows)"),
    ("Small Glass Components / Kleine Glasteile", "Glas & Fenster (Glass & Windows)"),
    ("Seats / Sitze", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Steering Wheel / Lenkrad", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Dashboard / Armaturenbrett", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Airbags", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Center Console / Mittelkonsole", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Door Panels / Türverkleidung", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Interior Trim / Innenverkleidung", "Innenraum & Ausstattung (Interior & Equipment)"),
    (
        "Carpets & Headliner / Teppich & Dachhimmel",
        "Innenraum & Ausstattung (Interior & Equipment)",
    ),
    ("Small Interior Parts / Kleine Innenteile", "Innenraum & Ausstattung (Interior & Equipment)"),
    ("Doors / Türen", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Front & Rear Bumpers / Stoßstangen", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Hood / Motorhaube", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Mirrors / Außenspiegel", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Fenders / Kotflügel", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Tailgate / Heckklappe", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Grille / Kühlergrill", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Roof Components / Dachteile", "Karosserie & Außenteile (Body & Exterior Parts)"),
    ("Spoilers / Exterior Trim", "Karosserie & Außenteile (Body & Exterior Parts)"),
    (
        "Small Body Parts / Kleine Karosserieteile",
        "Karosserie & Außenteile (Body & Exterior Parts)",
    ),
    ("Clips & Mountings / Clips & Halterungen", "Kleinteile & Zubehör (Small Parts & Accessories)"),
    (
        "Covers & Trim Pieces / Abdeckungen & Blenden",
        "Kleinteile & Zubehör (Small Parts & Accessories)",
    ),
    ("Rubber Seals / Gummidichtungen", "Kleinteile & Zubehör (Small Parts & Accessories)"),
    ("Fasteners / Schrauben & Muttern", "Kleinteile & Zubehör (Small Parts & Accessories)"),
    ("Brackets / Halter", "Kleinteile & Zubehör (Small Parts & Accessories)"),
    ("Misc Accessories / Sonstiges Zubehör", "Kleinteile & Zubehör (Small Parts & Accessories)"),
    ("Catalytic Converter / Katalysator", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("DPF / Dieselpartikelfilter", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("Fuel Injectors / Einspritzdüsen", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("Fuel Pump / Kraftstoffpumpe", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("Fuel Tank / Kraftstofftank", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("Intake Manifold / Ansaugkrümmer", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    ("Exhaust System / Abgasanlage", "Kraftstoff & Abgasanlage (Fuel & Exhaust System)"),
    (
        "Small Fuel Parts / Kleine Kraftstoffteile",
        "Kraftstoff & Abgasanlage (Fuel & Exhaust System)",
    ),
    ("Radiator / Kühler", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("AC Compressor / Klimakompressor", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Intercooler / Ladeluftkühler", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Cooling Fans / Kühlerlüfter", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Water Pump / Wasserpumpe", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Heater Components / Heizungsteile", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Thermostat", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Small Cooling Parts / Kleine Kühlteile", "Kühlung & Klima (Cooling & Air Conditioning)"),
    ("Engine / Motor", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Gearbox / Getriebe", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Turbocharger / Turbolader", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Differential / AWD System", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Suspension Components / Fahrwerk", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Steering System / Lenksystem", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Brake System / Bremsanlage", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Driveshaft / Antriebswelle", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Wheel Hubs / Radnaben", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Small Mechanical Parts / Kleinteile Mechanik", "Motor & Antrieb (Engine & Drivetrain)"),
    ("Alloy Wheels / Alufelgen", "Räder & Reifen (Wheels & Tires)"),
    ("Tires / Reifen", "Räder & Reifen (Wheels & Tires)"),
    ("Steel Rims / Stahlfelgen", "Räder & Reifen (Wheels & Tires)"),
    ("Wheel Accessories / Radzubehör", "Räder & Reifen (Wheels & Tires)"),
)

_BASES: tuple[str, ...] = tuple(base for base, _tag in _CATEGORIES)
_TAGS: tuple[str, ...] = tuple(dict.fromkeys(tag for _base, tag in _CATEGORIES))
_EMPTY_REASON = "No listed undamaged part in this category."


def _text() -> dict[str, Any]:
    return {"type": ["string", "null"]}


def _num() -> dict[str, Any]:
    return {"type": ["number", "null"]}


def _obj(properties: dict[str, Any], *, optional: tuple[str, ...] = ()) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": [key for key in properties if key not in optional],
    }


_RANGE = _obj({"min": _num(), "max": _num()})
_CHANNEL = _obj({"min": _num(), "max": _num(), "channel": _text(), "status": _text()})
_VEHICLE = _obj(
    {
        "Manufacturer": _text(),
        "Car Model": _text(),
        "Vin Number": _text(),
        "Mileage": _text(),
        "Year": _text(),
        "Fuel": _text(),
        "modelVariant": _text(),
        "generation": _text(),
        "hsn": _text(),
        "tsn": _text(),
        "firstRegistration": _text(),
        "numberOfPreviousOwners": _text(),
        "engine": _text(),
        "enginePower": _text(),
        "transmission": _text(),
        "driveType": _text(),
        "bodyType": _text(),
        "doors": _text(),
        "seats": _text(),
        "color": _text(),
        "trim": _text(),
        "emissionStandard": _text(),
        "unladenWeight": _text(),
        "grossVehicleWeight": _text(),
        "payload": _text(),
        "length": _text(),
        "width": _text(),
        "height": _text(),
        "vehicleIdentificationConfidence": _text(),
    }
)
_OWNER = _obj(
    {
        "firstName": _text(),
        "lastName": _text(),
        "company": _text(),
        "licensePlate": _text(),
        "addressLine1": _text(),
        "addressLine2": _text(),
        "postalCode": _text(),
        "city": _text(),
        "country": _text(),
        "phone": _text(),
        "email": _text(),
        "insuranceCompany": _text(),
        "claimNumber": _text(),
        "referenceNumber": _text(),
    }
)
_INSPECTION = _obj(
    {
        "inspectionLocation": _text(),
        "inspectionDate": _text(),
        "dateOfIncident": _text(),
        "vehicleConditionPriorToIncident": _text(),
        "previousDamage": _text(),
    }
)
_DAMAGE = _obj(
    {
        "isDrivable": {"type": ["boolean", "null"]},
        "inspectionConditions": _INSPECTION,
        "kickOffArea": _text(),
        "areaOfDamage": _text(),
        "majorDamageArea": _text(),
        "natureOfDamage": _text(),
        "structuralDamage": _text(),
        "safetyDamage": _text(),
        "mechanicalDamage": _text(),
        "electricalDamage": _text(),
        "cosmeticDamage": _text(),
        "consequentialDamage": _text(),
        "descriptionOfDamageRepairProcedure": _text(),
        "damagesummary": _text(),
        "damageSeverity": _text(),
    }
)
_PRODUCT = _obj(
    {
        "Title": _text(),
        "Product Base Category": {"type": "array", "items": {"enum": list(_BASES)}},
        "Tag Category": {"anyOf": [{"enum": list(_TAGS)}, {"type": "null"}]},
        "productCondition": _text(),
        "OEM number": _text(),
        "Auctionable": {"type": ["boolean", "null"]},
    }
)
_SPARE = _obj(
    {
        "dvn": _text(),
        "etn": _text(),
        "description": _text(),
        "quantity": _num(),
        "unitPrice": _num(),
        "totalPrice": _num(),
    }
)
_PRICES = _obj(
    {
        "currency": _text(),
        "residualPrice": _num(),
        "replacementPrice": _num(),
        "repaircost": _num(),
        "vatRate": _num(),
        "vatTreatment": _text(),
        "residualPriceExlVAT": _num(),
        "replacementPriceExlVAT": _num(),
        "repaircostExlVAT": _num(),
        "totalPrice": _num(),
        "finalPrice": _num(),
        "handlerPrice": _num(),
        "auctionPrice": _num(),
        "privateHandlerPrice": _num(),
        "adjustedMarketRange": _RANGE,
    }
)
_CHECK = _obj(
    {
        "productBaseCategory": {"enum": list(_BASES)},
        "tagCategory": {"enum": list(_TAGS)},
        "status": {"enum": ["FILLED", "EMPTY"]},
        "productCount": {"type": "integer", "minimum": 0},
        "reason": {"type": "string"},
    }
)
_VALIDATION = _obj(
    {
        "sourceDocument": _text(),
        "overallConfidence": _num(),
        "dataQuality": _text(),
        "hasContradictions": {"type": "boolean"},
        "contradictions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "field": {"type": "string"},
                    "values": {"type": "array"},
                },
                "required": ["field", "values"],
                "additionalProperties": False,
            },
        },
    },
    optional=("overallConfidence",),
)

GUTACHTEN_SCHEMA: dict[str, Any] = _obj(
    {
        "validationMetadata": _VALIDATION,
        "Manufacturer": _text(),
        "Car Model": _text(),
        "Vin Number": _text(),
        "Mileage": _text(),
        "Year": _text(),
        "Fuel": _text(),
        "currency": _text(),
        "totalPrice": _num(),
        "finalPrice": _num(),
        "handlerPrice": _num(),
        "auctionPrice": _num(),
        "privateHandlerPrice": _num(),
        "adjustedMarketRange": _RANGE,
        "vehicleDetails": _VEHICLE,
        "ownerDetails": _OWNER,
        "damageDetails": _DAMAGE,
        "products": {"type": "array", "items": _PRODUCT},
        "spareParts": {"type": "array", "items": _SPARE},
        "prices": _PRICES,
        "salesChannels": _obj(
            {
                "finalPrice": _CHANNEL,
                "handlerPrice": _CHANNEL,
                "auctionPrice": _CHANNEL,
                "privateHandlerPrice": _CHANNEL,
            }
        ),
        "PBCchecklist": {"type": "array", "items": _CHECK},
    }
)


def blank_gutachten() -> dict[str, Any]:
    """Return a schema-shaped document whose missing values are null."""

    blank = _blank(GUTACHTEN_SCHEMA)
    if not isinstance(blank, dict):
        return {}
    return blank


def normalize_gutachten_chunk(value: Any) -> Any:
    """Give one chunk the schema's scalar types before chunks are merged."""

    if not isinstance(value, dict):
        return value
    coerced = _coerce(value, GUTACHTEN_SCHEMA)
    return coerced if isinstance(coerced, dict) else value


def finish_gutachten(data: Any) -> Any:
    """Apply checklist and channel rules that are not left to the model."""

    if not isinstance(data, dict):
        return data
    coerced = _coerce(data, GUTACHTEN_SCHEMA)
    result = coerced if isinstance(coerced, dict) else dict(data)
    prices = dict(result["prices"]) if isinstance(result.get("prices"), dict) else {}
    residual, derived = _gross_residual(prices)
    prices["residualPrice"] = residual
    incoming = result.get("salesChannels")
    incoming = incoming if isinstance(incoming, dict) else {}
    channels, scalars = _sales_channels(result, prices, incoming, residual, derived=derived)
    prices["totalPrice"] = residual
    prices["finalPrice"] = scalars["finalPrice"]
    prices["handlerPrice"] = scalars["handlerPrice"]
    prices["auctionPrice"] = scalars["auctionPrice"]
    prices["privateHandlerPrice"] = scalars["privateHandlerPrice"]
    prices["adjustedMarketRange"] = {"min": None, "max": None}
    result["prices"] = prices
    result["totalPrice"] = residual
    result["finalPrice"] = scalars["finalPrice"]
    result["handlerPrice"] = scalars["handlerPrice"]
    result["auctionPrice"] = scalars["auctionPrice"]
    result["privateHandlerPrice"] = scalars["privateHandlerPrice"]
    result["adjustedMarketRange"] = {"min": None, "max": None}
    result["salesChannels"] = channels
    products = result.get("products")
    if isinstance(products, list):
        result["products"] = [
            _normalize_product(item) if isinstance(item, dict) else item for item in products
        ]
        products = result["products"]
    result["PBCchecklist"] = _checklist(products if isinstance(products, list) else [])
    return result


def _blank(schema: dict[str, Any]) -> Any:
    enum = schema.get("enum")
    kind = schema.get("type")
    if kind == "array":
        return []
    if kind == "object":
        properties = schema.get("properties", {})
        return {key: _blank(value) for key, value in properties.items()}
    if isinstance(kind, list) and "null" in kind:
        return None
    if enum is not None:
        return enum[0]
    if kind == "boolean":
        return False
    if kind == "string":
        return ""
    if kind in {"number", "integer"}:
        return 0
    return None


def _coerce(value: Any, schema: dict[str, Any]) -> Any:
    """Match numbers, numeric text, and a list of parts to the schema's scalar type."""

    kind = schema.get("type")
    types = set(kind) if isinstance(kind, list) else {kind}
    if "object" in types:
        if isinstance(value, str) and schema.get("required") == ["field", "values"]:
            note = value.strip()
            return {"field": "document", "values": [note] if note else []}
        if not isinstance(value, dict):
            return value
        properties = schema.get("properties", {})
        fields = value
        if schema.get("additionalProperties") is False:
            fields = {key: item for key, item in value.items() if key in properties}
        return {
            key: _coerce(item, properties[key]) if isinstance(properties.get(key), dict) else item
            for key, item in fields.items()
        }
    if "array" in types:
        item_schema = schema.get("items")
        if value is None:
            items: list[Any] = []
        elif isinstance(value, list):
            items = value
        else:
            items = [value]
        if isinstance(item_schema, dict):
            return [_coerce(item, item_schema) for item in items]
        return items
    if isinstance(value, list) and "string" in types and "array" not in types:
        text = _text_from_list(value)
        if text is None and "null" in types:
            return None
        if text is not None:
            return text
    if isinstance(value, bool) and "string" in types and "boolean" not in types:
        return "true" if value else "false"
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and "string" in types and "number" not in types:
        return _plain_number(float(value))
    if isinstance(value, str) and "number" in types and "string" not in types:
        parsed = _numeric_string(value)
        if parsed is not None:
            return parsed
        if "null" in types:
            return None
    if isinstance(value, str) and "string" in types:
        text = value.strip()
        if text == "" and "null" in types:
            return None
        return text
    return value


def _text_from_list(value: list[Any]) -> str | None:
    parts: list[str] = []
    for item in value:
        if isinstance(item, bool) or item is None:
            continue
        if isinstance(item, (int, float)):
            parts.append(_plain_number(float(item)))
        elif isinstance(item, str) and item.strip():
            parts.append(item.strip())
    if not parts:
        return None
    return ", ".join(parts)


def _plain_number(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return format(value, "f").rstrip("0").rstrip(".")


def _numeric_string(value: str) -> int | float | None:
    text = value.strip().replace(" ", "").replace("€", "")
    if text.endswith("EUR"):
        text = text[:-3]
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1:
        text = text.replace(".", "")
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text) is None:
        return None
    number = float(text)
    if number.is_integer():
        return int(number)
    return number


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


_PARTS = "ChannelTeileauktion"
_HANDLER = "ChannelHändlerankauf"
_AUCTION = "ChannelFahrzeugauktion"
_PRIVATE = "ChannelPrivatverkauf"
_ESTIMATE = "Estimated achievable range. Not a guaranteed offer."
_POLICY = "Approximate Parts Auction maximum from the Restwert band. Not a guaranteed offer."
_BELOW = "Pricing policy not applicable. Restwert is below EUR 1000."


def parts_auction_max(residual: float | None) -> tuple[float | None, str]:
    """Return the Parts Auction maximum for a gross Restwert.

    €1,000 through €10,000 uses 1.30, above €10,000 through €15,000 uses 1.25,
    and above €15,000 uses 1.20. Below €1,000 the band is not applied.
    """

    if residual is None:
        return None, ""
    if residual < 1000:
        return None, _BELOW
    if residual <= 10000:
        factor = 1.30
    elif residual <= 15000:
        factor = 1.25
    else:
        factor = 1.20
    return round(residual * factor, 2), _POLICY


def _gross_residual(prices: dict[str, Any]) -> tuple[float | None, bool]:
    residual = _number(prices.get("residualPrice"))
    if residual is not None:
        return residual, False
    replacement = _number(prices.get("replacementPrice"))
    repair = _number(prices.get("repaircost"))
    if replacement is None or repair is None or replacement < repair:
        return None, False
    return round(replacement - repair, 2), True


def _pair(block: Any) -> tuple[float | None, float | None]:
    if not isinstance(block, dict):
        return None, None
    low, high = _number(block.get("min")), _number(block.get("max"))
    if low is not None and high is not None and low > high:
        return high, low
    return low, high


def _with_scalar(
    low: float | None,
    high: float | None,
    scalar: float | None,
) -> tuple[float | None, float | None]:
    if low is not None and high is not None:
        return low, high
    if scalar is None:
        return low, high
    if low is None and high is None:
        return scalar, scalar
    if low is None and high is not None:
        return min(scalar, high), max(scalar, high)
    if high is None and low is not None:
        return min(low, scalar), max(low, scalar)
    return low, high


def _sales_channels(
    result: dict[str, Any],
    prices: dict[str, Any],
    incoming: dict[str, Any],
    residual: float | None,
    *,
    derived: bool,
) -> tuple[dict[str, dict[str, float | str | None]], dict[str, float | None]]:
    policy_max, policy_status = parts_auction_max(residual)
    model_min, _model_max = _pair(incoming.get("finalPrice"))
    if policy_max is not None and residual is not None:
        chosen_min = residual
        if model_min is not None and residual <= model_min <= policy_max:
            chosen_min = model_min
        status = policy_status
        if derived:
            status = (
                "Restwert was not printed. residualPrice is replacement minus repair. " + status
            )
        final = _channel(chosen_min, policy_max, _PARTS, status)
        final_amount: float | None = policy_max
    elif residual is not None and residual < 1000:
        low, high = _with_scalar(
            *_pair(incoming.get("finalPrice")),
            _number(result.get("finalPrice")),
        )
        if low is not None and high is not None and low >= residual:
            final = _channel(low, high, _PARTS, policy_status)
            final_amount = high
        else:
            final = _channel(None, None, _PARTS, policy_status)
            final_amount = None
    else:
        final = _channel(None, None, _PARTS, "")
        final_amount = None

    def estimate(
        name: str,
        channel_name: str,
    ) -> tuple[dict[str, float | str | None], float | None]:
        scalar = _first_number(prices.get(name), result.get(name))
        low, high = _with_scalar(*_pair(incoming.get(name)), scalar)
        if low is None or high is None:
            return _channel(None, None, channel_name, ""), None
        return _channel(low, high, channel_name, _ESTIMATE), high

    handler, handler_amount = estimate("handlerPrice", _HANDLER)
    auction, auction_amount = estimate("auctionPrice", _AUCTION)
    private, private_amount = estimate("privateHandlerPrice", _PRIVATE)
    return (
        {
            "finalPrice": final,
            "handlerPrice": handler,
            "auctionPrice": auction,
            "privateHandlerPrice": private,
        },
        {
            "finalPrice": final_amount,
            "handlerPrice": handler_amount,
            "auctionPrice": auction_amount,
            "privateHandlerPrice": private_amount,
        },
    )


def _first_number(*values: Any) -> float | None:
    for value in values:
        number = _number(value)
        if number is not None:
            return number
    return None


def _channel(
    low: float | None,
    high: float | None,
    channel: str,
    status: str,
) -> dict[str, float | str | None]:
    return {"min": low, "max": high, "channel": channel, "status": status}


def _labels(option: str) -> list[str]:
    labels = [option]
    if " (" in option:
        german, english = option.split(" (", 1)
        labels.append(german)
        labels.append(english.removesuffix(")"))
    if " / " in option:
        labels.extend(part.strip() for part in option.split(" / "))
    return labels


def _canonical(value: str, options: tuple[str, ...]) -> str | None:
    folded = " ".join(value.split()).casefold()
    if not folded:
        return None
    matches = [
        option for option in options if any(label.casefold() == folded for label in _labels(option))
    ]
    unique = list(dict.fromkeys(matches))
    if len(unique) == 1:
        return unique[0]
    return None


def _normalize_product(product: dict[str, Any]) -> dict[str, Any]:
    """Keep category strings that name a known category, including a one-item string."""

    result = dict(product)
    raw = result.get("Product Base Category")
    items = raw if isinstance(raw, list) else [] if raw is None else [raw]
    bases: list[str] = []
    carried_tag: str | None = None
    for item in items:
        if not isinstance(item, str):
            continue
        base = _canonical(item, _BASES)
        if base is not None:
            if base not in bases:
                bases.append(base)
            continue
        tag = _canonical(item, _TAGS)
        if tag is not None:
            carried_tag = tag
    result["Product Base Category"] = bases
    current = result.get("Tag Category")
    tag = _canonical(current, _TAGS) if isinstance(current, str) else None
    result["Tag Category"] = tag if tag is not None else carried_tag
    return result


def _checklist(products: list[Any]) -> list[dict[str, Any]]:
    titles: dict[str, list[str]] = {}
    for product in products:
        if not isinstance(product, dict):
            continue
        raw_title = product.get("Title")
        title = raw_title.strip() if isinstance(raw_title, str) else ""
        bases = product.get("Product Base Category")
        if not isinstance(bases, list):
            continue
        for base in bases:
            if not isinstance(base, str):
                continue
            titles.setdefault(base, [])
            if title:
                titles[base].append(title)
    rows: list[dict[str, Any]] = []
    for base, tag in _CATEGORIES:
        names = titles.get(base, [])
        rows.append(
            {
                "productBaseCategory": base,
                "tagCategory": tag,
                "status": "FILLED" if names else "EMPTY",
                "productCount": len(names),
                "reason": ", ".join(names) if names else _EMPTY_REASON,
            }
        )
    return rows
