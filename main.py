import time
import os
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, status, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from dotenv import load_dotenv

load_dotenv()

from db import get_db
from models import User, Route, Trip, Booking, Ledger
from schemas import (
    RegisterRequest, LoginRequest, TokenResponse, UserOut,
    TripItem, TripPage, BookingRequest, BookingOut, BookingPage,
    StatusUpdate, CancelResponse, OperatorSummary, ReleaseHoldsResponse,
    TimetableItem, AISearchRequest, AISearchResponse, TripQuery, AdvisoryResult,
)
from security import hash_password, verify_password, create_token, get_current_user, require_role
from seed_data import DESK_NOW

FMT = "%Y-%m-%d %H:%M:%S"


def hours_until(departure_at, now):
    return (datetime.strptime(departure_at, FMT) - datetime.strptime(now, FMT)).total_seconds() / 3600


def seats_left_for_trip(db: Session, trip: Trip) -> int:
    taken = db.query(func.sum(Booking.seats)).filter(
        Booking.trip_id == trip.id,
        Booking.status.in_(["held", "confirmed", "boarded", "completed"])
    ).scalar() or 0
    return trip.total_seats - taken


def trip_to_item(db: Session, trip: Trip) -> TripItem:
    return TripItem(
        id=trip.id,
        origin=trip.route.origin,
        destination=trip.route.destination,
        operator=trip.operator,
        departure_at=trip.departure_at,
        bus_type=trip.bus_type,
        fare_inr=trip.fare_inr,
        seats_left=seats_left_for_trip(db, trip),
    )


app = FastAPI(title="SeatDesk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def process_time_middleware(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.6f}"
    print(f"{request.method} {request.url.path} {response.status_code} {elapsed:.6f}s")
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/register", status_code=201, response_model=TokenResponse)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == body.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    pw_hash = hash_password(body.password)
    user = User(email=body.email, password_hash=pw_hash, full_name=body.full_name, role="passenger")
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_token(user.id, user.role)
    return TokenResponse(access_token=token)


@app.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    token = create_token(user.id, user.role)
    return TokenResponse(access_token=token)


@app.get("/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@app.get("/trips", response_model=TripPage)
def list_trips(
    origin: str = None,
    destination: str = None,
    bus_type: str = None,
    max_fare: int = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    q = db.query(Trip).join(Route).filter(Trip.departure_at >= DESK_NOW)
    if origin:
        q = q.filter(func.lower(Route.origin) == origin.lower())
    if destination:
        q = q.filter(func.lower(Route.destination) == destination.lower())
    if bus_type:
        q = q.filter(func.lower(Trip.bus_type) == bus_type.lower())
    if max_fare is not None:
        q = q.filter(Trip.fare_inr <= max_fare)
    q = q.order_by(Trip.id)
    total = q.count()
    trips = q.offset((page - 1) * limit).limit(limit).all()
    items = [trip_to_item(db, t) for t in trips]
    return TripPage(items=items, total=total, page=page, limit=limit)


@app.get("/trips/{trip_id}", response_model=TripItem)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = db.query(Trip).join(Route).filter(Trip.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip_to_item(db, trip)


def write_notification(booking_id: int):
    with open("notifications.log", "a") as f:
        f.write(f"booking {booking_id}: created at {DESK_NOW}\n")


@app.post("/bookings", status_code=201, response_model=BookingOut)
def create_booking(
    body: BookingRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_role("passenger")),
    db: Session = Depends(get_db),
):
    trip = db.query(Trip).join(Route).filter(Trip.id == body.trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.departure_at < DESK_NOW:
        raise HTTPException(status_code=400, detail="Trip has already departed")
    left = seats_left_for_trip(db, trip)
    if body.seats > left:
        raise HTTPException(status_code=400, detail=f"{left} seats are left")
    booking = Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=body.seats,
        amount_inr=body.seats * trip.fare_inr,
        status="held",
        created_at=DESK_NOW,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    background_tasks.add_task(write_notification, booking.id)
    return booking


@app.get("/bookings", response_model=BookingPage)
def list_bookings(
    status: str = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == "conductor":
        raise HTTPException(status_code=403, detail="Conductors cannot list bookings")
    q = db.query(Booking)
    if current_user.role == "passenger":
        q = q.filter(Booking.passenger_id == current_user.id)
    if status:
        q = q.filter(Booking.status == status)
    q = q.order_by(Booking.id)
    total = q.count()
    bookings = q.offset((page - 1) * limit).limit(limit).all()
    return BookingPage(items=bookings, total=total, page=page, limit=limit)


@app.post("/bookings/{booking_id}/pay", response_model=BookingOut)
def pay_booking(
    booking_id: int,
    current_user: User = Depends(require_role("passenger")),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.passenger_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your booking")
    if booking.status != "held":
        raise HTTPException(status_code=400, detail="Booking is not in held status")
    booking.status = "confirmed"
    db.add(Ledger(booking_id=booking.id, entry_type="charge", amount_inr=booking.amount_inr))
    db.commit()
    db.refresh(booking)
    return booking


@app.patch("/bookings/{booking_id}/status", response_model=BookingOut)
def update_booking_status(
    booking_id: int,
    body: StatusUpdate,
    current_user: User = Depends(require_role("operator", "conductor")),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    valid_moves = {("confirmed", "boarded"), ("boarded", "completed")}
    if (booking.status, body.status) not in valid_moves:
        raise HTTPException(status_code=400, detail=f"Invalid status transition: {booking.status} -> {body.status}")
    booking.status = body.status
    db.commit()
    db.refresh(booking)
    return booking


@app.post("/bookings/{booking_id}/cancel", response_model=CancelResponse)
def cancel_booking(
    booking_id: int,
    current_user: User = Depends(require_role("passenger")),
    db: Session = Depends(get_db),
):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.passenger_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your booking")
    if booking.status not in ("held", "confirmed"):
        raise HTTPException(status_code=400, detail="Booking cannot be cancelled")
    refund_inr = 0
    if booking.status == "confirmed":
        trip = db.query(Trip).filter(Trip.id == booking.trip_id).first()
        h = hours_until(trip.departure_at, DESK_NOW)
        if h >= 24:
            pct = 90
        elif h >= 12:
            pct = 50
        else:
            pct = 0
        refund_inr = booking.amount_inr * pct // 100
        if refund_inr > 0:
            db.add(Ledger(booking_id=booking.id, entry_type="refund", amount_inr=refund_inr))
    booking.status = "cancelled"
    db.commit()
    return CancelResponse(id=booking.id, status="cancelled", refund_inr=refund_inr)


@app.get("/operator/summary", response_model=OperatorSummary)
def operator_summary(
    current_user: User = Depends(require_role("operator")),
    db: Session = Depends(get_db),
):
    charges = db.query(func.sum(Ledger.amount_inr)).filter(Ledger.entry_type == "charge").scalar() or 0
    refunds = db.query(func.sum(Ledger.amount_inr)).filter(Ledger.entry_type == "refund").scalar() or 0
    revenue = charges - refunds

    status_counts = db.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all()
    bookings_by_status = {s: c for s, c in status_counts if c > 0}

    route_seats = (
        db.query(Route.id, Route.origin, Route.destination, func.sum(Booking.seats).label("total_seats"))
        .join(Trip, Trip.route_id == Route.id)
        .join(Booking, Booking.trip_id == Trip.id)
        .filter(Booking.status.notin_(["cancelled"]))
        .group_by(Route.id, Route.origin, Route.destination)
        .order_by(Route.id)
        .all()
    )
    if route_seats:
        busiest = max(route_seats, key=lambda r: r.total_seats)
        busiest_route = f"{busiest.origin} to {busiest.destination}"
        busiest_seats = busiest.total_seats
    else:
        busiest_route = ""
        busiest_seats = 0

    return OperatorSummary(
        revenue_inr=revenue,
        bookings_by_status=bookings_by_status,
        busiest_route=busiest_route,
        busiest_route_seats=busiest_seats,
    )


@app.post("/operator/release-stale-holds", response_model=ReleaseHoldsResponse)
def release_stale_holds(
    current_user: User = Depends(require_role("operator")),
    db: Session = Depends(get_db),
):
    cutoff = "2026-12-01 08:45:00"
    stale = db.query(Booking).filter(
        Booking.status == "held",
        Booking.created_at < cutoff,
    ).all()
    ids = []
    for b in stale:
        b.status = "cancelled"
        ids.append(b.id)
    db.commit()
    return ReleaseHoldsResponse(released=len(ids), booking_ids=sorted(ids))


@app.get("/routes/{route_id}/timetable", response_model=list[TimetableItem])
def timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db),
):
    route = db.query(Route).filter(Route.id == route_id).first()
    if not route:
        raise HTTPException(status_code=404, detail="Route not found")

    trips = db.query(Trip).filter(
        Trip.route_id == route_id,
        Trip.departure_at >= DESK_NOW,
    ).order_by(Trip.departure_at).all()

    list_a = [t for t in trips if t.operator == operator_a]
    list_b = [t for t in trips if t.operator == operator_b]

    from algo import merge_sorted
    merged = merge_sorted(list_a, list_b, key=lambda t: t.departure_at)
    return [TimetableItem(trip_id=t.id, operator=t.operator, departure_at=t.departure_at) for t in merged]


@app.post("/ai/search", response_model=AISearchResponse)
def ai_search(body: AISearchRequest, db: Session = Depends(get_db)):
    from llm_client import extract_trip_query, LLMError
    try:
        parsed = extract_trip_query(body.query)
    except LLMError as e:
        raise HTTPException(status_code=502, detail=str(e))

    q = db.query(Trip).join(Route).filter(Trip.departure_at >= DESK_NOW)
    if parsed.origin:
        q = q.filter(func.lower(Route.origin) == parsed.origin.lower())
    if parsed.destination:
        q = q.filter(func.lower(Route.destination) == parsed.destination.lower())
    if parsed.bus_type:
        q = q.filter(func.lower(Trip.bus_type) == parsed.bus_type.lower())
    if parsed.max_fare_inr is not None:
        q = q.filter(Trip.fare_inr <= parsed.max_fare_inr)
    q = q.order_by(Trip.id)
    total = q.count()
    trips = q.limit(5).all()
    items = [trip_to_item(db, t) for t in trips]
    return AISearchResponse(parsed=parsed, total=total, trips=items)


@app.get("/advisories/search", response_model=list[AdvisoryResult])
def advisories_search(
    q: str = Query(..., min_length=3),
    top_k: int = Query(default=3, ge=1, le=8),
):
    from advisories import ADVISORIES
    from mock_llm import mock_embed
    from algo import cosine_similarity

    query_vec = mock_embed(q)
    scored = []
    for adv in ADVISORIES:
        text = adv["title"] + " " + adv["text"]
        adv_vec = mock_embed(text)
        score = cosine_similarity(query_vec, adv_vec)
        scored.append((adv["id"], adv["title"], score))

    scored.sort(key=lambda x: (-x[2], x[0]))
    return [
        AdvisoryResult(id=a[0], title=a[1], score=round(a[2], 4))
        for a in scored[:top_k]
    ]
