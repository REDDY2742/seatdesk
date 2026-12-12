from sqlalchemy import Integer, String, ForeignKey
from sqlalchemy.orm import mapped_column, relationship
from db import Base


class User(Base):
    __tablename__ = "users"

    id = mapped_column(Integer, primary_key=True)
    email = mapped_column(String(255), unique=True, nullable=False)
    password_hash = mapped_column(String(255), nullable=False)
    full_name = mapped_column(String(100), nullable=False)
    role = mapped_column(String(20), nullable=False, default="passenger")

    bookings = relationship("Booking", back_populates="passenger")


class Route(Base):
    __tablename__ = "routes"

    id = mapped_column(Integer, primary_key=True)
    origin = mapped_column(String(50), nullable=False)
    destination = mapped_column(String(50), nullable=False)
    distance_km = mapped_column(Integer, nullable=False)

    trips = relationship("Trip", back_populates="route")


class Trip(Base):
    __tablename__ = "trips"

    id = mapped_column(Integer, primary_key=True)
    route_id = mapped_column(Integer, ForeignKey("routes.id"), nullable=False)
    operator = mapped_column(String(50), nullable=False)
    departure_at = mapped_column(String(19), nullable=False)
    bus_type = mapped_column(String(20), nullable=False)
    fare_inr = mapped_column(Integer, nullable=False)
    total_seats = mapped_column(Integer, nullable=False)

    route = relationship("Route", back_populates="trips")
    bookings = relationship("Booking", back_populates="trip")


class Booking(Base):
    __tablename__ = "bookings"

    id = mapped_column(Integer, primary_key=True)
    trip_id = mapped_column(Integer, ForeignKey("trips.id"), nullable=False)
    passenger_id = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    seats = mapped_column(Integer, nullable=False)
    amount_inr = mapped_column(Integer, nullable=False)
    status = mapped_column(String(20), nullable=False, default="held")
    created_at = mapped_column(String(19), nullable=False)

    trip = relationship("Trip", back_populates="bookings")
    passenger = relationship("User", back_populates="bookings")
    ledger_entries = relationship("Ledger", back_populates="booking")


class Ledger(Base):
    __tablename__ = "ledger"

    id = mapped_column(Integer, primary_key=True)
    booking_id = mapped_column(Integer, ForeignKey("bookings.id"), nullable=False)
    entry_type = mapped_column(String(10), nullable=False)
    amount_inr = mapped_column(Integer, nullable=False)

    booking = relationship("Booking", back_populates="ledger_entries")
