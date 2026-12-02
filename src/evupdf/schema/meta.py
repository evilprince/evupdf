"""Build the appraisal document defined by meta.json.

Values come from printed labels, parts rows, and amounts on the same row.
Missing values stay null or empty. This module does not translate prose
and does not invent a price.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from evupdf.classify.autoparts import normalize_label
from evupdf.models.block import TextBlock
from evupdf.models.extraction import ExtractionResult
from evupdf.models.page import Page
from evupdf.models.structured import StructuredData

_MONEY = re.compile(r"-?\d{1,3}(?:\.\d{3})*,\d{2}")
_DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
_VIN = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_KM = re.compile(r"\d{1,3}(?:\.\d{3})+|\d+")


def build_meta_document(result: ExtractionResult) -> dict[str, Any]:
    """Return ``result`` in the meta.json shape."""

    fields = _labeled(result.data)
    contradictions: list[dict[str, Any]] = []
    manufacturer = _first(fields, ("hersteller",))
    model = _first(fields, ("modell typ", "modell"))
    vin = _first(fields, ("fz ident nr",))
    _collect_vin_conflicts(vin, result.text, contradictions)
    mileage = _mileage(_first(fields, ("tachostand", "gesamtlaufleistung")))
    registered = _date(_first(fields, ("erstzulassung letzte zulassung", "erstzulassung")))
    year = registered[:4]
    _collect_year_conflict(year, _first(fields, ("baujahr",)), contradictions)
    motor = _first(fields, ("motor zylinder abgasnorm",))
    power = _first(fields, ("leistung hubraum",))
    weights = _split_three(_first(fields, ("leermasse zul gesamtmasse nutzlast",)))
    plate = _first(fields, ("amtl kennzeichen", "amtliches kennzeichen"))
    owner = _first(fields, ("name",))
    claimant = _first(fields, ("anspruchsteller",))
    if owner and claimant and _person_key(owner) != _person_key(claimant):
        contradictions.append(
            {"field": "ownerDetails", "values": [owner, claimant]}
        )
    address = _address(_first(fields, ("adresse",)))
    repair = _money(_first(fields, ("10 reparaturkosten",)))
    _collect_repair_conflicts(repair, fields, contradictions)
    replacement = _money(_labeled_amount(fields, "wiederbeschaffungswert"))
    residual = _amount_on_row(result.pages, "restwert")
    vat_rate = _vat_rate(result.text, contradictions)
    final_price, final_status, final_status_de = _teileauktion(residual)
    spare = [
        _spare(
            line.part_number,
            line.oem_number,
            line.description,
            line.quantity,
            line.unit_price,
            line.line_total,
        )
        for line in result.parts.lines
    ]
    drivable = _drivable(result.text)
    payload = _Payload(
        file_name=result.file_name,
        manufacturer=manufacturer,
        model=model,
        vin=vin,
        mileage=mileage,
        year=year,
        fuel=_fuel(motor),
        currency="EUR" if _has_money(repair, replacement, residual) else "",
        repair=repair,
        repair_net=_amount_on_row(result.pages, "reparaturkosten nach abzug ohne mwst"),
        replacement=replacement,
        residual=residual,
        vat_rate=vat_rate,
        final_price=final_price,
        final_status=final_status,
        final_status_de=final_status_de,
        motor=motor,
        power=_power(power),
        body=_first(fields, ("aufbau",)),
        seats=_first(fields, ("sitzplätze", "sitzpl tze")),
        color=_first(fields, ("farbe",)),
        weights=weights,
        registered=registered,
        owners=_owners(_first(fields, ("vorbesitzer",))),
        plate=plate,
        owner=_split_name(owner),
        address=address,
        insurer=_first(fields, ("versicherung",)),
        claim=_first(fields, ("versicherungsnummer", "vers nummer")),
        reference=_first(fields, ("gutachtennummer", "nummer")),
        incident=_date(_first(fields, ("unfalltag", "ereignis vom"))),
        inspection_date=_inspection_date(_first(fields, ("besichtigungsdatum",))),
        inspection_place=_first(fields, ("besichtigungsort",)),
        drivable=drivable,
        spare=spare,
        contradictions=contradictions,
    )
    return payload.as_dict()


@dataclass
class _Payload:
    file_name: str
    manufacturer: str
    model: str
    vin: str
    mileage: str
    year: str
    fuel: str
    currency: str
    repair: float | None
    repair_net: float | None
    replacement: float | None
    residual: float | None
    vat_rate: float | None
    final_price: float | None
    final_status: str
    final_status_de: str
    motor: str
    power: str
    body: str
    seats: str
    color: str
    weights: tuple[str, str, str]
    registered: str
    owners: str
    plate: str
    owner: tuple[str, str]
    address: tuple[str, str, str]
    insurer: str
    claim: str
    reference: str
    incident: str
    inspection_date: str
    inspection_place: str
    drivable: bool | None
    spare: list[dict[str, Any]]
    contradictions: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        contradictions = self.contradictions
        validation = {
            "sourceDocument": self.file_name,
            "overallConfidence": None,
            "dataQuality": "partial" if contradictions or not self.vin else "complete",
            "hasContradictions": bool(contradictions),
            "contradictions": contradictions,
        }
        vehicle = self._vehicle("en")
        owner = self._owner("en")
        damage = self._damage("en")
        prices = self._prices(include_repair=True, language="en")
        channels = self._channels("en")
        english = self._body(
            validation, vehicle, owner, damage, prices, channels, self.spare, "en"
        )
        german_validation = dict(validation)
        if validation["dataQuality"] == "partial":
            german_validation["dataQuality"] = "teilweise"
        elif validation["dataQuality"] == "complete":
            german_validation["dataQuality"] = "vollständig"
        german = self._body(
            german_validation,
            self._vehicle("de"),
            self._owner("de"),
            self._damage("de"),
            self._prices(include_repair=False, language="de"),
            self._channels("de"),
            self.spare,
            "de",
        )
        english["translation"] = {"DE": german}
        return english

    def _body(
        self,
        validation: dict[str, Any],
        vehicle: dict[str, Any],
        owner: dict[str, Any],
        damage: dict[str, Any],
        prices: dict[str, Any],
        channels: dict[str, Any],
        spare: list[dict[str, Any]],
        language: str,
    ) -> dict[str, Any]:
        return {
            "validationMetadata": validation,
            "Manufacturer": self.manufacturer,
            "Car Model": self.model,
            "Vin Number": self.vin,
            "Mileage": self.mileage,
            "Year": self.year,
            "Fuel": self._fuel_label(language),
            "currency": self.currency,
            "totalPrice": self.residual,
            "finalPrice": self.final_price,
            "handlerPrice": None,
            "auctionPrice": None,
            "privateHandlerPrice": None,
            "adjustedMarketRange": {"min": None, "max": None},
            "vehicleDetails": vehicle,
            "ownerDetails": owner,
            "damageDetails": damage,
            "products": [],
            "spareParts": spare,
            "prices": prices,
            "salesChannels": channels,
            "PBCchecklist": [],
        }

    def _fuel_label(self, language: str) -> str:
        if not self.fuel:
            return ""
        if language == "de":
            return "Otto" if self.fuel == "petrol" else self.fuel
        return self.fuel

    def _vehicle(self, language: str) -> dict[str, str]:
        unladen, gross, payload = self.weights
        return {
            "Manufacturer": self.manufacturer,
            "Car Model": self.model,
            "Vin Number": self.vin,
            "Mileage": self.mileage,
            "Year": self.year,
            "Fuel": self._fuel_label(language),
            "modelVariant": self.body,
            "generation": "",
            "hsn": "Not available",
            "tsn": "Not available",
            "firstRegistration": self.registered,
            "numberOfPreviousOwners": self.owners,
            "engine": self.motor,
            "enginePower": self.power,
            "transmission": "",
            "driveType": "",
            "bodyType": self.body,
            "doors": "",
            "seats": self.seats,
            "color": self.color,
            "trim": "",
            "emissionStandard": _emission(self.motor),
            "unladenWeight": unladen,
            "grossVehicleWeight": gross,
            "payload": payload,
            "length": "",
            "width": "",
            "height": "",
            "vehicleIdentificationConfidence": _vin_confidence(self.contradictions, language),
        }

    def _owner(self, language: str) -> dict[str, str]:
        first, last = self.owner
        street, postal, city = self.address
        country = ""
        if city:
            country = "Deutschland" if language == "de" else "Germany"
        return {
            "firstName": first,
            "lastName": last,
            "company": "",
            "licensePlate": self.plate,
            "addressLine1": street,
            "addressLine2": "",
            "postalCode": postal,
            "city": city,
            "country": country,
            "phone": "",
            "email": "",
            "insuranceCompany": self.insurer,
            "claimNumber": self.claim,
            "referenceNumber": self.reference,
        }

    def _damage(self, language: str) -> dict[str, Any]:
        place = self.inspection_place
        if language == "en" and normalize_label(place) == "bei anspruchsteller":
            place = "At the claimant's premises"
        severity = "UNBEKANNT" if language == "de" else "UNKNOWN"
        return {
            "isDrivable": self.drivable,
            "inspectionConditions": {
                "inspectionLocation": place,
                "inspectionDate": self.inspection_date,
                "dateOfIncident": self.incident,
                "vehicleConditionPriorToIncident": "",
                "previousDamage": "",
            },
            "kickOffArea": "",
            "areaOfDamage": "",
            "majorDamageArea": "",
            "natureOfDamage": "",
            "structuralDamage": "",
            "safetyDamage": "",
            "mechanicalDamage": "",
            "electricalDamage": "",
            "cosmeticDamage": "",
            "consequentialDamage": "",
            "descriptionOfDamageRepairProcedure": "",
            "damagesummary": "",
            "damageSeverity": severity if self.vin or self.repair is not None else "",
        }

    def _prices(self, *, include_repair: bool, language: str) -> dict[str, Any]:
        prices: dict[str, Any] = {
            "currency": self.currency,
            "residualPrice": self.residual,
            "replacementPrice": self.replacement,
            "vatRate": self.vat_rate,
            "vatTreatment": _vat_treatment(self.vat_rate, language),
            "residualPriceExlVAT": None,
            "replacementPriceExlVAT": None,
            "totalPrice": self.residual,
            "finalPrice": self.final_price,
            "handlerPrice": None,
            "auctionPrice": None,
            "privateHandlerPrice": None,
            "adjustedMarketRange": {"min": None, "max": None},
        }
        if include_repair:
            prices["repaircost"] = self.repair
            prices["repaircostExlVAT"] = self.repair_net
        return prices

    def _channels(self, language: str) -> dict[str, Any]:
        status = self.final_status_de if language == "de" else self.final_status
        if self.final_price is None and not status:
            final = _channel(None, None, "", "")
        else:
            final = _channel(self.final_price, self.final_price, "ChannelTeileauktion", status)
        return {
            "finalPrice": final,
            "handlerPrice": _channel(None, None, "", ""),
            "auctionPrice": _channel(None, None, "", ""),
            "privateHandlerPrice": _channel(None, None, "", ""),
        }


def _spare(
    dvn: str | None,
    etn: str | None,
    description: str | None,
    quantity: float | None,
    unit_price: float | None,
    line_total: float | None,
) -> dict[str, Any]:
    total = line_total if line_total is not None else unit_price
    return {
        "dvn": dvn or "",
        "etn": etn or "",
        "description": description or "",
        "quantity": quantity,
        "unitPrice": unit_price,
        "totalPrice": total,
    }


def _labeled(data: StructuredData) -> dict[str, str]:
    labeled: dict[str, str] = {}
    for key, value in data.fields.items():
        if not value:
            continue
        labeled.setdefault(normalize_label(key), value)
    return labeled


def _first(fields: dict[str, str], names: tuple[str, ...]) -> str:
    for name in names:
        value = fields.get(name)
        if value:
            return value
    return ""


def _labeled_amount(fields: dict[str, str], token: str) -> str:
    for key, value in fields.items():
        if token in key and _money(value) is not None:
            return value
    return ""


def _has_money(*amounts: float | None) -> bool:
    return any(amount is not None for amount in amounts)


def _money(value: str) -> float | None:
    if not value:
        return None
    compact = value.replace(" ", "")
    match = _MONEY.search(compact)
    if match is not None:
        whole, fraction = match.group(0).split(",")
        return float(f"{whole.replace('.', '')}.{fraction}")
    thousands = re.search(r"-?\d{1,3}(?:\.\d{3})+", compact)
    if thousands is not None:
        return float(thousands.group(0).replace(".", ""))
    plain = re.search(r"-?\d+(?:\.\d+)?", compact)
    if plain is None:
        return None
    return float(plain.group(0))


def _date(value: str) -> str:
    match = _DATE.search(value)
    if match is None:
        return ""
    day, month, year = match.groups()
    return f"{year}-{month}-{day}"


def _mileage(value: str) -> str:
    match = _KM.search(value.replace(" ", ""))
    if match is None:
        return ""
    token = match.group(0)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", token):
        number = int(token.replace(".", ""))
    else:
        number = int(float(token))
    return f"{number} km"


def _fuel(motor: str) -> str:
    if normalize_label(motor).startswith("otto"):
        return "petrol"
    return ""


def _power(value: str) -> str:
    match = re.search(r"\d+(?:[.,]\d+)?\s*kW", value, re.IGNORECASE)
    return match.group(0).replace(" ", "") if match else ""


def _emission(motor: str) -> str:
    match = re.search(r"Euro\s*[0-9][0-9a-zA-Z-]*", motor, re.IGNORECASE)
    return match.group(0) if match else ""


def _split_three(value: str) -> tuple[str, str, str]:
    parts = [part.strip() for part in value.split("/") if part.strip()]
    while len(parts) < 3:
        parts.append("")
    return parts[0], parts[1], parts[2]


def _owners(value: str) -> str:
    if "erstbesitz" in normalize_label(value):
        return "0"
    return ""


def _split_name(value: str) -> tuple[str, str]:
    parts = value.split()
    if len(parts) < 2:
        return value, ""
    return parts[0], " ".join(parts[1:])


def _person_key(value: str) -> str:
    return " ".join(sorted(normalize_label(value).split()))


def _address(value: str) -> tuple[str, str, str]:
    match = re.search(r"^(?P<street>.+?)\s*/\s*(?P<postal>\d{5})\s+(?P<city>.+)$", value)
    if match is None:
        return value, "", ""
    return match.group("street").strip(), match.group("postal"), match.group("city").strip()


def _inspection_date(value: str) -> str:
    date = _date(value)
    match = re.search(r"(\d{2}:\d{2})", value)
    if date and match:
        return f"{date} {match.group(1)}"
    return date


def _vat_rate(page_text: str, contradictions: list[dict[str, Any]]) -> float | None:
    found = {
        float(match.group(1))
        for match in re.finditer(r"(\d{1,2})[.,]00\s*%\s*MwSt", page_text, re.IGNORECASE)
    }
    if not found:
        return None
    if len(found) > 1:
        contradictions.append({"field": "prices.vatRate", "values": sorted(found)})
    if 19.0 in found:
        return 19.0
    return sorted(found)[0]


def _vat_treatment(rate: float | None, language: str) -> str:
    if rate is None:
        return ""
    if language == "de":
        return f"{int(rate)}% MwSt im ausgewiesenen Reparaturbetrag enthalten"
    return f"{int(rate)}% VAT included in the stated repair total"


def _vin_confidence(contradictions: list[dict[str, Any]], language: str) -> str:
    if any(item["field"] == "Vin Number" for item in contradictions):
        return "niedrig" if language == "de" else "low"
    return ""


def _drivable(page_text: str) -> bool | None:
    folded = normalize_label(
        page_text.lower().replace("ä", "a").replace("ö", "o").replace("ü", "u").replace("ß", "ss")
    )
    if "nicht verkehrssicher" in folded:
        return False
    if "fahrfahig" in folded or "fahrtauglich" in folded:
        return True
    return None


def _teileauktion(residual: float | None) -> tuple[float | None, str, str]:
    if residual is None:
        return None, "", ""
    if residual < 1000:
        return (
            None,
            "Pricing policy not applicable. Restwert is below EUR 1000.",
            "Preisregel gilt nicht. Restwert liegt unter 1000 EUR.",
        )
    factor = 1.30 if residual <= 10000 else 1.25 if residual <= 15000 else 1.20
    amount = round(residual * factor, 2)
    return (
        amount,
        "Non-guaranteed estimate from the residual-price band.",
        "Unverbindliche Schaetzung anhand der Restwert-Staffel.",
    )


def _collect_vin_conflicts(vin: str, page_text: str, contradictions: list[dict[str, Any]]) -> None:
    found = {match.group(0) for match in _VIN.finditer(page_text)}
    if vin:
        found.add(vin)
    if len(found) > 1:
        contradictions.append({"field": "Vin Number", "values": sorted(found)})


def _collect_year_conflict(year: str, baujahr: str, contradictions: list[dict[str, Any]]) -> None:
    match = re.search(r"\d{4}", baujahr)
    if year and match and match.group(0) != year:
        contradictions.append(
            {"field": "Year", "values": [year, f"Baujahr {match.group(0)}"]}
        )


def _collect_repair_conflicts(
    repair: float | None,
    fields: dict[str, str],
    contradictions: list[dict[str, Any]],
) -> None:
    amounts = []
    for key, value in fields.items():
        if "reparaturkosten" not in key:
            continue
        amount = _money(value)
        if amount is not None:
            amounts.append(amount)
    unique = sorted(set(amounts))
    if repair is not None and len(unique) > 1:
        contradictions.append({"field": "prices.repaircost", "values": unique})


def _amount_on_row(pages: list[Page], label: str) -> float | None:
    labels: list[tuple[float, float]] = []
    amounts: list[tuple[float, float, float]] = []
    for page in pages:
        for block in page.blocks:
            for item in _block_lines(block):
                x_pos, y_pos, text = item
                if label in normalize_label(text):
                    labels.append((x_pos, y_pos))
                amount = _money_line(text)
                if amount is not None:
                    amounts.append((x_pos, y_pos, amount))
    for label_x, label_y in labels:
        candidates = [
            (abs(y_pos - label_y), amount)
            for x_pos, y_pos, amount in amounts
            if x_pos > label_x and abs(y_pos - label_y) <= 6
        ]
        if candidates:
            candidates.sort()
            return candidates[0][1]
    return None


def _block_lines(block: TextBlock) -> list[tuple[float, float, str]]:
    if block.bbox is None:
        return []
    lines = [line.strip() for line in block.text.splitlines() if line.strip()]
    if not lines:
        return []
    y0, y1 = block.bbox[1], block.bbox[3]
    height = (y1 - y0) / len(lines)
    return [(block.bbox[0], y0 + (index + 0.5) * height, line) for index, line in enumerate(lines)]


def _money_line(text: str) -> float | None:
    token = text.replace(" ", "")
    if _MONEY.fullmatch(token) is None:
        return None
    return _money(token)


def _channel(low: float | None, high: float | None, name: str, status: str) -> dict[str, Any]:
    return {"min": low, "max": high, "channel": name, "status": status}
