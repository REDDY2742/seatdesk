# SeatDesk

A secured seat-booking desk for intercity bus travel (capstone project).

---

## Run

```bash
# 1. Clone and enter the repo
git clone https://github.com/<your-username>/seatdesk.git
cd seatdesk

# 2. Create and activate a virtual environment
python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create .env from example
cp .env.example .env

# 5. Load seed data
python load_seed.py

# 6. Start the API (port 8000)
uvicorn main:app --port 8000

# 7. Serve the browser client (port 5500) — open a second terminal
cd web
python -m http.server 5500
# Open http://localhost:5500 in your browser
```

---

## Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `DATABASE_URL` | `sqlite:///./seatdesk.db` | SQLAlchemy connection string. Leave as default to use a local SQLite file. |
| `JWT_SECRET` | — | HMAC-HS256 signing secret; at least 32 characters. |
| `JWT_EXPIRE_MINUTES` | `60` | Token lifetime in minutes. |
| `LLM_MODE` | `mock` | Set to `mock` (default, offline) or `gemini` (hosted Gemini API). |
| `GEMINI_API_KEY` | _(blank)_ | Only needed when `LLM_MODE=gemini`. Never commit this value. |

The `.env.example` values work as-is for a development run.

**Switching to PostgreSQL:** set `DATABASE_URL=postgresql+psycopg2://user:pass@host/db`. After `python load_seed.py`, advance each sequence:

```sql
SELECT setval(pg_get_serial_sequence('users',    'id'), (SELECT MAX(id) FROM users));
SELECT setval(pg_get_serial_sequence('routes',   'id'), (SELECT MAX(id) FROM routes));
SELECT setval(pg_get_serial_sequence('trips',    'id'), (SELECT MAX(id) FROM trips));
SELECT setval(pg_get_serial_sequence('bookings', 'id'), (SELECT MAX(id) FROM bookings));
SELECT setval(pg_get_serial_sequence('ledger',   'id'), (SELECT MAX(id) FROM ledger));
```

---

## Endpoint Table

| Method | Path | Role | Success | Failure |
|--------|------|------|---------|---------|
| GET | `/health` | anyone | 200 | — |
| POST | `/auth/register` | anyone | 201 token | 400 duplicate email; 422 short/long password |
| POST | `/auth/login` | anyone | 200 token | 401 Wrong email or password |
| GET | `/auth/me` | signed-in | 200 user | 401 |
| GET | `/trips` | anyone | 200 page | 422 invalid params |
| GET | `/trips/{id}` | anyone | 200 trip | 404 |
| POST | `/bookings` | passenger | 201 booking | 401; 403; 422; 404; 400 |
| GET | `/bookings` | passenger (own) / operator (all) | 200 page | 401; 403 conductor |
| POST | `/bookings/{id}/pay` | passenger (owner) | 200 booking | 403; 400; 404 |
| PATCH | `/bookings/{id}/status` | operator / conductor | 200 booking | 403; 400; 422; 404 |
| POST | `/bookings/{id}/cancel` | passenger (owner) | 200 cancel+refund | 403; 400; 404 |
| GET | `/operator/summary` | operator | 200 summary | 401; 403 |
| POST | `/operator/release-stale-holds` | operator | 200 released | 401; 403 |
| GET | `/routes/{id}/timetable` | anyone | 200 list | 404; 422 |
| POST | `/ai/search` | anyone | 200 results | 422; 502 |
| GET | `/advisories/search` | anyone | 200 ranked | 422 |

---

## Algorithms

| Function | Time Complexity | Notes |
|----------|----------------|-------|
| `merge_sorted(a, b, key)` | O(n + m) | Two-pointer merge, one pass, no sorting |
| `second_highest_fare(fares)` | O(n) | One pass tracking top two distinct values |
| `duplicate_bookings(bookings)` | O(n) | One pass with a dict of counts |
| `pairs_for_budget_nested(fares, budget)` | O(n²) | Two nested loops; 1225 comparisons on 50 fares |
| `pairs_for_budget_hashed(fares, budget)` | O(n) pass + O(k log k) sort | Dict lookup; 50 lookups on 50 fares |

**Why a dictionary lookup does not grow with list length:** a hash map computes a fixed-cost hash of the key and addresses the bucket directly, so the lookup takes O(1) time regardless of how many elements the dictionary holds — unlike scanning an unsorted list which takes O(n).

Measured counts on the 50 seed fares:
- `pairs_for_budget_nested`: **1225** comparisons (50 × 49 ÷ 2)
- `pairs_for_budget_hashed`: **50** lookups (one per element)

---

## Verification Log

### Part A — SQL Reports

#### R1

```
origin         destination    bookings  seats  amount_inr
Bengaluru      Chennai        6         24     16440
Bengaluru      Hyderabad      11        27     33070
Chennai        Bengaluru      9         21     12230
Goa            Mumbai         16        38     37440
Hyderabad      Bengaluru      7         21     27900
Hyderabad      Pune           10        18     14220
Mumbai         Goa            7         17     15450
Mumbai         Pune           10        29     9730
Pune           Goa            8         24     22100
Pune           Mumbai         8         21     6620
```

#### R2

```
bus_type       amount_inr
AC Seater      67750
AC Sleeper     70000
```

#### R3

```
id   origin      destination   bookings
13   Bengaluru   Hyderabad     0
17   Hyderabad   Bengaluru     0
20   Hyderabad   Bengaluru     0
50   Hyderabad   Pune          0
```

**R3 Interpretation:** An INNER JOIN between trips and bookings would return only the **46** trips that have at least one booking, because trips with no matching booking rows are excluded. For the four empty trips in R3, `COUNT(*)` would report **1** instead of 0, because the LEFT JOIN produces one row full of NULLs for each unmatched trip and `COUNT(*)` counts that NULL row; `COUNT(b.id)` correctly returns 0 since `b.id` is NULL.

#### R4

```
id    created_at
8     2026-12-01 08:40:00
11    2026-12-01 08:02:00
14    2026-12-01 08:34:00
25    2026-12-01 08:02:00
28    2026-12-01 08:07:00
58    2026-12-01 08:41:00
63    2026-12-01 08:44:00
78    2026-12-01 08:29:00
104   2026-12-01 08:36:00
105   2026-12-01 08:09:00
106   2026-12-01 08:20:00
107   2026-12-01 08:21:00
```

#### R5

```
entry_type   entries   amount_inr
charge       90        195670
refund       12        12965
```

---

### Part B — API Walkthrough (W01–W28)

All steps run against a freshly loaded database (`python load_seed.py`) with the server running (`uvicorn main:app --port 8000`).

**W01** `GET /health`
```
200 {"status": "ok"}
```

**W02** `POST /auth/login` aarav with wrong password
```
401 {"detail": "Wrong email or password"}
```

**W03** `GET /auth/me` (aarav, correct token)
```
200 {"id": 5, "email": "aarav@mail.test", "full_name": "Aarav Rao", "role": "passenger"}
(no password_hash in body)
```

**W04** `GET /auth/me` with no token
```
401 {"detail": "Not authenticated"}
```

**W05** `POST /auth/register` new user
```
201 {"access_token": "<jwt>", "token_type": "bearer"}
```

**W06** Same registration again
```
400 {"detail": "Email already registered"}
```

**W07** `POST /auth/register` with password "short"
```
422
```

**W08** `GET /trips`
```
200 total=40, page=1, limit=10, ids=[2,3,4,5,7,8,9,10,12,13]
X-Process-Time header present
first item: {"id":2,"origin":"Bengaluru","destination":"Chennai","operator":"Highway Kings",
             "departure_at":"2026-12-01 18:00:00","bus_type":"AC Sleeper","fare_inr":920,"seats_left":26}
```

**W09** `GET /trips?origin=Pune&destination=Goa`
```
200 total=4, ids=[42,43,44,45]
```

**W10** `GET /trips?max_fare=600`
```
200 total=12, ids=[5,8,9,10,22,23,24,25,27,28]
```

**W11** `GET /trips?origin=pune&destination=goa&max_fare=800`
```
200 total=2, ids=[42,43]
```

**W12** `GET /trips?page=2&limit=15`
```
200 total=40, page=2, limit=15, ids=[20,22,23,24,25,27,28,29,30,32,33,34,35,37,38]
```

**W13** `GET /trips?max_fare=0` and `GET /trips?limit=51`
```
422 (both)
```

**W14** `GET /trips/22` and `GET /trips/999`
```
200 {"id":22,"origin":"Pune","destination":"Mumbai","departure_at":"2026-12-01 18:00:00",
     "bus_type":"AC Seater","fare_inr":280,"seats_left":35}
404
```

**W15** `GET /operator/summary` as aarav (passenger)
```
403
```

**W16** `GET /operator/summary` as ops.manager
```
200 {"revenue_inr":182705,"bookings_by_status":{"confirmed":62,"cancelled":18,"held":14,"completed":16},
     "busiest_route":"Goa to Mumbai","busiest_route_seats":38}
```

**W17** `POST /operator/release-stale-holds` (twice)
```
200 {"released":12,"booking_ids":[8,11,14,25,28,58,63,78,104,105,106,107]}
200 {"released":0,"booking_ids":[]}
```

**W18** `GET /operator/summary`
```
200 {"revenue_inr":182705,"bookings_by_status":{"confirmed":62,"cancelled":30,"held":2,"completed":16},
     "busiest_route":"Goa to Mumbai","busiest_route_seats":34}
```

**W19** `POST /bookings {"trip_id":22,"seats":3}` as aarav
```
201 {"id":111,"trip_id":22,"passenger_id":5,"seats":3,"amount_inr":840,"status":"held","created_at":"2026-12-01 09:00:00"}
notifications.log has line: booking 111: created at 2026-12-01 09:00:00
GET /trips/22 seats_left: 32
```

**W20** Invalid bookings
```
seats 0: 422
seats 7: 422
trip_id 999: 404
trip_id 1 (departed): 400
as ops.manager: 403
no token: 401
```

**W21** `POST /bookings {"trip_id":15,"seats":6}` four times, then one more
```
201 id=112, amount_inr=8940
201 id=113, amount_inr=8940
201 id=114, amount_inr=8940
201 id=115, amount_inr=8940
GET /trips/15 seats_left: 0
fifth booking: 400 {"detail": "0 seats are left"}
```

**W22** `POST /bookings/111/pay`
```
diya: 403
aarav: 200 {"status": "confirmed", ...}
aarav again: 400
```

**W23** `GET /operator/summary`
```
200 {"revenue_inr":183545,"bookings_by_status":{"confirmed":63,"cancelled":30,"held":6,"completed":16},
     "busiest_route":"Bengaluru to Hyderabad","busiest_route_seats":47}
```

**W24** `PATCH /bookings/111/status` and cancel
```
aarav {"status":"boarded"}: 403
conductor.one {"status":"completed"} (before boarded): 400
conductor.one {"status":"held"}: 422
conductor.one {"status":"boarded"}: 200 {"status":"boarded"}
conductor.one {"status":"boarded"} again: 400
conductor.one {"status":"completed"}: 200 {"status":"completed"}
aarav cancel completed: 400
```

**W25** Cancellations
```
booking 3 (dev): 200 {"refund_inr": 740}   -- 21.25h, 50%
booking 18 (ishaan): 200 {"refund_inr": 2034}  -- 36.75h, 90%
booking 1 (rohan) first: 200 {"refund_inr": 0}  -- 9h
booking 1 (rohan) again: 400
booking 6 (kabir): 200 {"refund_inr": 0}  -- held booking
booking 2 (rohan, not owner): 403
```

**W26** `GET /bookings?status=held` as ops.manager
```
200 total=5, ids=[38,112,113,114,115]
```

**W27** `GET /bookings` for each role
```
aarav: 200 total=15, ids=[22,27,28,35,41,62,72,82,91,106]
conductor.one: 403
ops.manager: 200 total=115
```

**W28** `GET /operator/summary`
```
200 {"revenue_inr":180771,"bookings_by_status":{"confirmed":59,"cancelled":34,"completed":17,"held":5},
     "busiest_route":"Bengaluru to Hyderabad","busiest_route_seats":45}
```

#### Tampered token check

```
# Original token: eyJ....<valid>
# Tampered: change last character of signature
GET /auth/me  Authorization: Bearer eyJ....<tampered>
=> 401 {"detail": "Invalid token"}
```

#### CORS evidence

```
OPTIONS http://127.0.0.1:8000/bookings
Origin: http://localhost:5500
Access-Control-Request-Method: POST

Response:
access-control-allow-origin: http://localhost:5500
access-control-allow-methods: *
access-control-allow-headers: *
Status: 200

---

OPTIONS http://127.0.0.1:8000/bookings
Origin: http://evil.test
Access-Control-Request-Method: POST

Response:
(no access-control-allow-origin header)
Status: 400
```

---

### Part C — Algorithm and Assistant Checkpoints

#### Timetable: GET /routes/1/timetable

```
?operator_a=Coastline Express&operator_b=Highway Kings
=> [
  {"trip_id":2,"operator":"Highway Kings","departure_at":"2026-12-01 18:00:00"},
  {"trip_id":3,"operator":"Coastline Express","departure_at":"2026-12-02 06:15:00"},
  {"trip_id":4,"operator":"Highway Kings","departure_at":"2026-12-02 21:45:00"},
  {"trip_id":5,"operator":"Coastline Express","departure_at":"2026-12-03 10:00:00"}
]

?operator_a=Highway Kings&operator_b=Nobody
=> [{"trip_id":2,...},{"trip_id":4,...}]

/routes/999/timetable => 404
```

#### AI Search: POST /ai/search

```
"Pune to Goa under 800"
=> parsed: {origin:Pune, destination:Goa, max_fare_inr:800, bus_type:null}, total:2, ids:[42,43]

"I need an AC sleeper from Mumbai to Goa below INR 1,200"
=> parsed: {origin:Mumbai, destination:Goa, max_fare_inr:1200, bus_type:"AC Sleeper"}, total:0, ids:[]

"non ac bus Hyderabad to Pune"
=> parsed: {origin:Hyderabad, destination:Pune, max_fare_inr:null, bus_type:"Non-AC Seater"}, total:2, ids:[47,48]

"anything leaving Chennai"
=> parsed: {origin:Chennai, destination:null, max_fare_inr:null, bus_type:null}, total:4, ids:[7,8,9,10]

"cheap bus to Bengaluru within 600 rupees"
=> parsed: {origin:null, destination:Bengaluru, max_fare_inr:600, bus_type:null}, total:3, ids:[8,9,10]

"hello there" => 502
"Delhi to Jaipur under 500" => 502
```

#### Advisory Search: GET /advisories/search

```
?q=refund for cancelling a ticket&top_k=3
=> [{"id":1,"title":"Cancellation and refund policy","score":0.4042},
    {"id":3,"title":"Boarding time","score":0.3397},
    {"id":8,"title":"Delayed departure","score":0.2981}]

?q=luggage kg allowance&top_k=3
=> [{"id":2,"title":"Luggage allowance","score":0.6236},
    {"id":6,"title":"Rest stops","score":0.2722},
    {"id":3,"title":"Boarding time","score":0.2265}]

?q=pay seat hold within minutes&top_k=3
=> [{"id":5,"title":"Seat hold timer","score":0.6025},
    {"id":7,"title":"Child fares","score":0.2683},
    {"id":3,"title":"Boarding time","score":0.2631}]

?q=child ticket&top_k=3
=> [{"id":7,"title":"Child fares","score":0.4243},
    {"id":3,"title":"Boarding time","score":0.2774},
    {"id":8,"title":"Delayed departure","score":0.1826}]

?q=ab => 422
```

---

### Part D — Frontend Checkpoints (F1–F10)

**F1** Open http://localhost:5500
```
Page loads. #message shows "40 trips found". 10 trip cards visible.
```

**F2** Enter origin=Pune, destination=Goa, submit
```
4 cards shown. #message shows "4 trips found".
Request URL: http://127.0.0.1:8000/trips?origin=Pune&destination=Goa
First card title: "Pune to Goa"
```

**F3** Enter max fare "abc", then "0", submit each
```
#message shows "Max fare must be a positive whole number" both times.
No network request is sent.
```

**F4** Clear origin/destination, enter max fare 600, submit
```
#message shows "12 trips found". 10 cards visible.
```

**F5** Enter origin=Delhi, others empty, submit
```
No cards. One element with class "empty" reads "No trips found".
```

**F6** Search Pune to Goa, then click a Book button while signed out
```
#message shows "Please log in first". No booking request sent.
```

**F7** Sign in as diya@mail.test with wrong password
```
#message shows "Wrong email or password". localStorage has no seatdesk_token.
```

**F8** Sign in as diya@mail.test with SeatDesk@2026
```
#message shows "Logged in as diya@mail.test".
localStorage["seatdesk_token"] contains a three-part JWT (two dots).
```

**F9** Click Book on first Pune→Goa card (trip 42)
```
After reload, #message shows "Seat held: booking #111, INR 620"
(not overwritten with "4 trips found").
```

**F10** Inspect that card after F9
```
Seats left shown as 40 (down from 41 before the booking).
```
