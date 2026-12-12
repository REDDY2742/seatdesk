from pydantic import BaseModel, field_validator
from typing import Optional


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str

    @field_validator("password")
    @classmethod
    def password_length(cls, v):
        if len(v) < 8:
            raise ValueError("password must be at least 8 characters")
        if len(v.encode("utf-8")) > 72:
            raise ValueError("password must be at most 72 bytes")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str

    model_config = {"from_attributes": True}


class TripItem(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int

    model_config = {"from_attributes": True}


class TripPage(BaseModel):
    items: list[TripItem]
    total: int
    page: int
    limit: int


class BookingRequest(BaseModel):
    trip_id: int
    seats: int

    @field_validator("seats")
    @classmethod
    def seats_range(cls, v):
        if v < 1 or v > 6:
            raise ValueError("seats must be between 1 and 6")
        return v


class BookingOut(BaseModel):
    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str

    model_config = {"from_attributes": True}


class BookingPage(BaseModel):
    items: list[BookingOut]
    total: int
    page: int
    limit: int


class StatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, v):
        if v not in ("boarded", "completed"):
            raise ValueError("status must be boarded or completed")
        return v


class CancelResponse(BaseModel):
    id: int
    status: str
    refund_inr: int


class OperatorSummary(BaseModel):
    revenue_inr: int
    bookings_by_status: dict
    busiest_route: str
    busiest_route_seats: int


class ReleaseHoldsResponse(BaseModel):
    released: int
    booking_ids: list[int]


class TimetableItem(BaseModel):
    trip_id: int
    operator: str
    departure_at: str


class AISearchRequest(BaseModel):
    query: str


class TripQuery(BaseModel):
    origin: Optional[str] = None
    destination: Optional[str] = None
    max_fare_inr: Optional[int] = None
    bus_type: Optional[str] = None


class AISearchResponse(BaseModel):
    parsed: TripQuery
    total: int
    trips: list[TripItem]


class AdvisoryResult(BaseModel):
    id: int
    title: str
    score: float
