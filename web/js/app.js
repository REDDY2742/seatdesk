const messageEl = document.getElementById("message");
const tripListEl = document.getElementById("trip-list");
const searchForm = document.getElementById("search-form");
const loginForm = document.getElementById("login-form");

let lastSearchParams = {};
let skipMessageUpdate = false;

function setMessage(text) {
  messageEl.textContent = text;
}

function renderTrips(data, fromBooking) {
  tripListEl.innerHTML = "";
  if (!data.items || data.items.length === 0) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = "No trips found";
    tripListEl.appendChild(p);
  } else {
    data.items.forEach(trip => {
      const article = document.createElement("article");
      article.className = "trip-card";

      const h3 = document.createElement("h3");
      h3.textContent = trip.origin + " to " + trip.destination;
      article.appendChild(h3);

      const p1 = document.createElement("p");
      p1.textContent = trip.operator + " - " + trip.bus_type;
      article.appendChild(p1);

      const p2 = document.createElement("p");
      p2.textContent = trip.departure_at;
      article.appendChild(p2);

      const p3 = document.createElement("p");
      p3.textContent = "INR " + trip.fare_inr;
      article.appendChild(p3);

      const p4 = document.createElement("p");
      p4.textContent = trip.seats_left + " seats left";
      article.appendChild(p4);

      const btn = document.createElement("button");
      btn.className = "book-btn";
      btn.setAttribute("data-trip-id", trip.id);
      btn.textContent = "Book";
      article.appendChild(btn);

      tripListEl.appendChild(article);
    });
  }

  if (!fromBooking) {
    setMessage(data.total + " trips found");
  }
}

function loadTrips(params, fromBooking) {
  fetchTrips(params)
    .then(data => renderTrips(data, fromBooking))
    .catch(() => setMessage("Could not reach SeatDesk"));
}

searchForm.addEventListener("submit", function(event) {
  event.preventDefault();
  const origin = document.getElementById("origin").value.trim();
  const destination = document.getElementById("destination").value.trim();
  const maxFareRaw = document.getElementById("max-fare").value.trim();

  if (maxFareRaw !== "") {
    if (!/^\d+$/.test(maxFareRaw) || parseInt(maxFareRaw, 10) <= 0) {
      setMessage("Max fare must be a positive whole number");
      return;
    }
  }

  const params = {};
  if (origin) params.origin = origin;
  if (destination) params.destination = destination;
  if (maxFareRaw) params.maxFare = maxFareRaw;

  lastSearchParams = params;
  loadTrips(params, false);
});

loginForm.addEventListener("submit", function(event) {
  event.preventDefault();
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  login(email, password).then(({ status, data }) => {
    if (status === 200) {
      localStorage.setItem("seatdesk_token", data.access_token);
      setMessage("Logged in as " + email);
    } else {
      localStorage.removeItem("seatdesk_token");
      setMessage(typeof data.detail === "string" ? data.detail : "Login failed");
    }
  }).catch(() => setMessage("Could not reach SeatDesk"));
});

tripListEl.addEventListener("click", function(event) {
  const btn = event.target;
  if (!btn.classList.contains("book-btn")) return;

  const tripId = parseInt(btn.getAttribute("data-trip-id"), 10);
  const token = localStorage.getItem("seatdesk_token");

  if (!token) {
    setMessage("Please log in first");
    return;
  }

  createBooking(tripId, token).then(({ status, data }) => {
    if (status === 201) {
      const msg = "Seat held: booking #" + data.id + ", INR " + data.amount_inr;
      loadTrips(lastSearchParams, true);
      setTimeout(() => setMessage(msg), 0);
    } else {
      setMessage(typeof data.detail === "string" ? data.detail : "Booking failed");
    }
  }).catch(() => setMessage("Could not reach SeatDesk"));
});

loadTrips({}, false);
