from flask import Flask, render_template, request, session, redirect, url_for
import sqlite3
import math

app = Flask(__name__)

# Secret key for admin session
app.secret_key = "lifedrop-secret-key-change-this"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db():
    con = sqlite3.connect("lifedrop.db")
    con.row_factory = sqlite3.Row
    return con


# ==========================================
# CREATE DATABASE TABLES
# ==========================================

def create_table():

    con = get_db()

    # Donor table
    con.execute("""
        CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            age INTEGER,
            phone TEXT,
            blood TEXT,
            city TEXT,
            latitude REAL,
            longitude REAL
        )
    """)

    # Check existing donor table columns
    columns = [
        row["name"]
        for row in con.execute(
            "PRAGMA table_info(donors)"
        ).fetchall()
    ]

    if "latitude" not in columns:
        con.execute(
            "ALTER TABLE donors ADD COLUMN latitude REAL"
        )

    if "longitude" not in columns:
        con.execute(
            "ALTER TABLE donors ADD COLUMN longitude REAL"
        )

    # Blood request table
    con.execute("""
        CREATE TABLE IF NOT EXISTS blood_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            phone TEXT,
            blood TEXT,
            city TEXT,
            hospital TEXT,
            units INTEGER,
            details TEXT
        )
    """)

    con.commit()
    con.close()


# ==========================================
# CALCULATE DISTANCE
# ==========================================

def calculate_distance(lat1, lon1, lat2, lon2):

    radius = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))

    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return radius * c


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# DONOR REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        age = request.form.get("age", "").strip()
        phone = request.form.get("phone", "").strip()
        blood = request.form.get("blood", "").strip()
        city = request.form.get("city", "").strip()

        latitude = request.form.get("latitude") or None
        longitude = request.form.get("longitude") or None

        if not name or not age or not phone or not blood or not city:
            return "Please fill all required fields."

        try:
            age = int(age)

            if latitude is not None:
                latitude = float(latitude)

            if longitude is not None:
                longitude = float(longitude)

        except ValueError:
            return "Please enter valid details."

        if (latitude is None) != (longitude is None):
            return "Please capture your complete location."

        if latitude is not None:
            if not (-90 <= latitude <= 90):
                return "Invalid latitude."

            if not (-180 <= longitude <= 180):
                return "Invalid longitude."
            con = get_db()

        con.execute("""
            INSERT INTO donors
            (name, age, phone, blood, city, latitude, longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            name,
            age,
            phone,
            blood,
            city,
            latitude,
            longitude
        ))

        con.commit()
        con.close()

        return """
            <h2>Registration Successful!</h2>
            <a href="/">Go to Home</a>
        """

    return render_template("register.html")


# ==========================================
# SEARCH BLOOD DONORS
# ==========================================

@app.route("/search", methods=["GET", "POST"])
def search():

    blood = request.values.get("blood", "").strip()
    city = request.values.get("city", "").strip()

    con = get_db()

    query = "SELECT * FROM donors WHERE 1=1"
    values = []

    if blood:
        query += " AND blood = ?"
        values.append(blood)

    if city:
        query += " AND city LIKE ?"
        values.append("%" + city + "%")

    donors = con.execute(
        query,
        values
    ).fetchall()

    con.close()

    return render_template(
        "search.html",
        donors=donors
    )


# ==========================================
# DONOR LOCATION MAP
# ==========================================

@app.route("/map")
def donor_map():
    con = get_db()

    donors_data = con.execute("""
        SELECT * FROM donors
        WHERE latitude IS NOT NULL
        AND longitude IS NOT NULL
    """).fetchall()

    con.close()

    donors = [dict(donor) for donor in donors_data]

    return render_template("map.html", donors=donors)


# ==========================================
# NEAREST DONOR FORM
# ==========================================

@app.route("/nearest-form")
def nearest_form():

    return render_template("nearest_form.html")


# ==========================================
# FIND NEAREST DONORS
# ==========================================

@app.route("/nearest")
def nearest():

    lat = request.args.get("lat")
    lon = request.args.get("lon")
    blood = request.args.get("blood", "").strip()

    if not lat or not lon:
        return "Location is required. Please enable GPS."

    try:
        lat = float(lat)
        lon = float(lon)

    except ValueError:
        return "Invalid location."

    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return "Invalid location coordinates."

    con = get_db()

    query = """
        SELECT name, blood, city, latitude, longitude
        FROM donors
        WHERE latitude IS NOT NULL
        AND longitude IS NOT NULL
    """

    values = []

    if blood:
        query += " AND blood = ?"
        values.append(blood)

    donors_data = con.execute(
        query,
        values
    ).fetchall()

    con.close()

    nearest_donors = []

    for donor in donors_data:

        distance = calculate_distance(
            lat,
            lon,
            donor["latitude"],
            donor["longitude"]
        )

        nearest_donors.append({
             "name": donor["name"],
            "blood": donor["blood"],
            "city": donor["city"],
            "distance": round(distance, 2)
        })

    nearest_donors.sort(
        key=lambda x: x["distance"]
    )

    return render_template(
        "nearest.html",
        donors=nearest_donors
    )


# ==========================================
# EMERGENCY BLOOD REQUEST
# ==========================================

@app.route("/request", methods=["GET", "POST"])
def blood_request():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        blood = request.form.get("blood", "").strip()
        city = request.form.get("city", "").strip()
        hospital = request.form.get("hospital", "").strip()
        units = request.form.get("units", "").strip()
        details = request.form.get("details", "").strip()

        if not name or not phone or not blood or not city:
            return "Please fill all required fields."

        try:
            units = int(units) if units else 1

            if units < 1:
                return "Units must be at least 1."

        except ValueError:
            return "Please enter valid units."

        con = get_db()

        con.execute("""
            INSERT INTO blood_requests
            (name, phone, blood, city, hospital, units, details)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            name,
            phone,
            blood,
            city,
            hospital,
            units,
            details
        ))

        con.commit()
        con.close()

        return """
            <h2>Blood Request Submitted Successfully!</h2>
            <a href="/">Go to Home</a>
        """

    return render_template("request.html")


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == "admin" and password == "admin123":

            session["admin_logged_in"] = True

            return redirect(
                url_for("admin")
            )

        else:
            return "Invalid username or password."

    return render_template("admin_login.html")


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
def admin():

    # Check admin login
    if not session.get("admin_logged_in"):
        return redirect(
            url_for("admin_login")
        )

    con = get_db()

    requests_data = con.execute("""
        SELECT name, blood, city, hospital, units, details
        FROM blood_requests
        ORDER BY id DESC
    """).fetchall()

    con.close()

    requests_list = []

    for item in requests_data:

        requests_list.append({
            "name": item["name"],
"blood": item["blood"],
            "city": item["city"],
            "hospital": item["hospital"],
            "units": item["units"],
            "details": item["details"]
        })

    return render_template(
        "admin.html",
        requests=requests_list
    )


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/admin-logout")
def admin_logout():

    session.pop("admin_logged_in", None)

    return redirect(
        url_for("admin_login")
    )


# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":

    create_table()

    app.run(debug=True)