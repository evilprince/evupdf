"""English Gutachten schema sent to the Evuedit inference agent.

The instructions keep the four structured-extraction rules and add the
appraisal rules that can be checked. Catalog lookups, a full vehicle
inventory, and estimated dealer prices are refused. ``translation`` is not
part of this schema. After the reply is merged, EvuPDF fills the category
checklist from ``products``. Bid prices are kept only when the reply copied
them from the document.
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
    "products are undamaged physical parts the report lists by name.",
    "Do not expand equipment codes into a full vehicle inventory.",
    "A damaged part is not a product.",
    "Do not query a parts catalog. When no OEM or ETN is printed, set OEM number to null.",
    "Do not calculate a missing Restwert from replacement and repair.",
    "Leave residualPrice null when Restwert is not printed.",
    "finalPrice is the sum of the maximum bid on each part when the vehicle is sold as parts. "
    "Copy it only when that total or those bids are printed.",
    "handlerPrice is the bid for the whole vehicle by a business or company buyer. "
    "Copy it only when that bid is printed.",
    "privateHandlerPrice is the bid for the whole vehicle by an individual buyer. "
    "Copy it only when that bid is printed.",
    "Leave auctionPrice null.",
    "Do not derive finalPrice, handlerPrice, or privateHandlerPrice from Restwert, "
    "repair cost, replacement value, or spare-part prices.",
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


def _obj(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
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
    }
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
    residual = _number(prices.get("residualPrice"))
    final = _first_number(prices.get("finalPrice"), result.get("finalPrice"))
    handler = _first_number(prices.get("handlerPrice"), result.get("handlerPrice"))
    private = _first_number(prices.get("privateHandlerPrice"), result.get("privateHandlerPrice"))
    prices["totalPrice"] = residual
    prices["finalPrice"] = final
    prices["handlerPrice"] = handler
    prices["auctionPrice"] = None
    prices["privateHandlerPrice"] = private
    prices["adjustedMarketRange"] = {"min": None, "max": None}
    result["prices"] = prices
    result["totalPrice"] = residual
    result["finalPrice"] = final
    result["handlerPrice"] = handler
    result["auctionPrice"] = None
    result["privateHandlerPrice"] = private
    result["adjustedMarketRange"] = {"min": None, "max": None}
    result["salesChannels"] = {
        "finalPrice": _bid_channel(
            final,
            "ChannelTeileauktion",
            "Sum of the maximum bid on each part.",
        ),
        "handlerPrice": _bid_channel(
            handler,
            "ChannelHandler",
            "Bid for the whole vehicle by a business buyer.",
        ),
        "auctionPrice": _channel(None, None, "", ""),
        "privateHandlerPrice": _bid_channel(
            private,
            "ChannelPrivateHandler",
            "Bid for the whole vehicle by an individual buyer.",
        ),
    }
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
    if isinstance(value, dict) and "object" in types:
        properties = schema.get("properties", {})
        return {
            key: _coerce(item, properties[key]) if isinstance(properties.get(key), dict) else item
            for key, item in value.items()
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
    text = value.strip()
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


def _first_number(*values: Any) -> float | None:
    for value in values:
        number = _number(value)
        if number is not None:
            return number
    return None


def _bid_channel(
    amount: float | None,
    channel: str,
    status: str,
) -> dict[str, float | str | None]:
    if amount is None:
        return _channel(None, None, "", "")
    return _channel(amount, amount, channel, status)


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
