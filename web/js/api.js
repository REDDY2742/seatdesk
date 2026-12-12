const API_BASE = "http://127.0.0.1:8000";

function fetchTrips(params) {
  const qs = new URLSearchParams();
  if (params.origin) qs.append("origin", params.origin);
  if (params.destination) qs.append("destination", params.destination);
  if (params.maxFare) qs.append("max_fare", params.maxFare);
  const url = API_BASE + "/trips" + (qs.toString() ? "?" + qs.toString() : "");
  return fetch(url).then(res => res.json());
}

function login(email, password) {
  return fetch(API_BASE + "/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  }).then(res => res.json().then(data => ({ status: res.status, data })));
}

function createBooking(tripId, token) {
  return fetch(API_BASE + "/bookings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + token,
    },
    body: JSON.stringify({ trip_id: tripId, seats: 1 }),
  }).then(res => res.json().then(data => ({ status: res.status, data })));
}
