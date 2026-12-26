import math
from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

POSTGRES_INT_MAX = 2_147_483_647

ALLOWED_ALLERGENS = frozenset({"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"})
ALLOWED_DIETS = frozenset({"veg", "jain", "eggetarian", "nonveg"})
ALLOWED_CITIES = frozenset({"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"})
CITY_COORDINATE_BOUNDS: dict[str, tuple[float, float, float, float]] = {
    "Bengaluru": (12.80, 13.15, 77.45, 77.78),
    "Mumbai": (18.85, 19.30, 72.75, 73.05),
    "Delhi": (28.40, 28.90, 76.90, 77.38),
    "Hyderabad": (17.25, 17.60, 78.30, 78.65),
    "Pune": (18.40, 18.68, 73.70, 74.02),
    "Chennai": (12.90, 13.25, 80.10, 80.40),
}


def validate_city_coordinates(city: str, lat: float, lng: float) -> None:
    """Ensure (lat, lng) lies within the metro bounding box of the selected city."""
    bounds = CITY_COORDINATE_BOUNDS.get(city)
    if bounds is None:
        raise ValueError(f"Unsupported city: {city}")
    min_lat, max_lat, min_lng, max_lng = bounds
    if not (min_lat <= lat <= max_lat and min_lng <= lng <= max_lng):
        raise ValueError(
            f"Coordinates ({lat}, {lng}) are outside the {city} delivery area"
        )
ALLOWED_CUISINES = frozenset(
    {"Biryani", "Chinese", "Desserts", "Healthy", "North Indian", "Seafood", "South Indian", "Street Food"}
)


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class RestaurantSourceSchema(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1, max_length=200)
    city: str
    cuisine: str
    description: str = Field(min_length=1)
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    rating: float = Field(ge=0.0, le=5.0)
    open_hours: str = Field(pattern=r"^\d{2}:\d{2}-\d{2}:\d{2}$")
    is_open: bool
    price_band: int = Field(ge=1, le=4)

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value

    @field_validator("cuisine")
    @classmethod
    def validate_cuisine(cls, value: str) -> str:
        if value not in ALLOWED_CUISINES:
            raise ValueError(f"Unsupported cuisine: {value}")
        return value


class DishSourceSchema(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1, max_length=200)
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float = Field(ge=0.0, le=5.0)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Duplicate allergens in dish record")
        unknown = set(values) - ALLOWED_ALLERGENS
        if unknown:
            raise ValueError(f"Unknown allergen(s): {sorted(unknown)}")
        return values


class RestaurantDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    untrusted_description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class DishDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    allergens_source: Literal["catalog_declared_unverified"] = "catalog_declared_unverified"
    allergens_verified: Literal[False] = False
    caveats: list[str] = Field(default_factory=list)
    price: int
    prep_minutes: int
    rating: float


_ALLERGEN_ALIASES: dict[str, str] = {
    "peanuts": "peanut",
    "eggs": "egg",
    "tree_nuts": "tree_nut",
    "tree nuts": "tree_nut",
}


def _validate_allergen_list(values: list[str]) -> list[str]:
    normalized = [_ALLERGEN_ALIASES.get(v.strip().lower(), v.strip().lower()) for v in values]
    if len(normalized) != len(set(normalized)):
        raise ValueError("Duplicate allergens are not allowed")
    unknown = set(normalized) - ALLOWED_ALLERGENS
    if unknown:
        raise ValueError(f"Unknown allergen(s): {sorted(unknown)}")
    return normalized


class EvalTokenRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str]
    city: str
    budget: int = Field(gt=0, le=POSTGRES_INT_MAX)

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str]) -> list[str]:
        return _validate_allergen_list(values)

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value


class EvalTokenResponse(BaseModel):
    token: str


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str]
    city: str
    budget: int | None


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] | None = None
    city: str | None = None
    budget: int | None = Field(default=None, gt=0, le=POSTGRES_INT_MAX)

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return _validate_allergen_list(values)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "ProfileUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class AddressCreateRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    label: str = Field(min_length=1, max_length=100)
    address_line: str = Field(min_length=1, max_length=500)
    city: str
    lat: float = Field(ge=-90.0, le=90.0)
    lng: float = Field(ge=-180.0, le=180.0)
    is_default: bool = False

    @field_validator("label", "address_line")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("lat", "lng")
    @classmethod
    def validate_finite_coord(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be finite")
        return value

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value

    @model_validator(mode="after")
    def validate_coords_within_city(self) -> "AddressCreateRequest":
        validate_city_coordinates(self.city, self.lat, self.lng)
        return self


class AddressUpdateRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=100)
    address_line: str | None = Field(default=None, min_length=1, max_length=500)
    city: str | None = None
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    is_default: bool | None = None

    @field_validator("label", "address_line")
    @classmethod
    def validate_non_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("lat", "lng")
    @classmethod
    def validate_finite_coord(cls, value: float | None) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value):
            raise ValueError("Coordinate must be finite")
        return value

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in ALLOWED_CITIES:
            raise ValueError(f"Unsupported city: {value}")
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "AddressUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class AddressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    label: str
    address_line: str
    city: str
    lat: float
    lng: float
    is_default: bool
