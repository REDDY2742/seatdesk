import bcrypt
from db import engine, SessionLocal, Base
from models import User, Route, Trip, Booking, Ledger
import seed_data


def load():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    data = seed_data.build()
    demo_pw = data["demo_password"].encode()
    pw_hash = bcrypt.hashpw(demo_pw, bcrypt.gensalt()).decode()

    db = SessionLocal()
    try:
        for u in data["users"]:
            db.add(User(
                id=u["id"],
                email=u["email"],
                password_hash=pw_hash,
                full_name=u["full_name"],
                role=u["role"],
            ))
        db.flush()

        for r in data["routes"]:
            db.add(Route(
                id=r["id"],
                origin=r["origin"],
                destination=r["destination"],
                distance_km=r["distance_km"],
            ))
        db.flush()

        for t in data["trips"]:
            db.add(Trip(
                id=t["id"],
                route_id=t["route_id"],
                operator=t["operator"],
                departure_at=t["departure_at"],
                bus_type=t["bus_type"],
                fare_inr=t["fare_inr"],
                total_seats=t["total_seats"],
            ))
        db.flush()

        for b in data["bookings"]:
            db.add(Booking(
                id=b["id"],
                trip_id=b["trip_id"],
                passenger_id=b["passenger_id"],
                seats=b["seats"],
                amount_inr=b["amount_inr"],
                status=b["status"],
                created_at=b["created_at"],
            ))
        db.flush()

        for l in data["ledger"]:
            db.add(Ledger(
                booking_id=l["booking_id"],
                entry_type=l["entry_type"],
                amount_inr=l["amount_inr"],
            ))
        db.commit()

        users_count = db.query(User).count()
        routes_count = db.query(Route).count()
        trips_count = db.query(Trip).count()
        bookings_count = db.query(Booking).count()
        ledger_count = db.query(Ledger).count()
        print(f"loaded: users={users_count} routes={routes_count} trips={trips_count} bookings={bookings_count} ledger={ledger_count}")
    finally:
        db.close()


if __name__ == "__main__":
    load()
