import streamlit as st
import requests
import json
import os
import hashlib
from datetime import datetime, timedelta

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="Fiqh-e-Jafria Namaz & Habit Tracker",
    page_icon="🕌",
    layout="centered",
)

USERS_FILE = "jafria_users.json"
SESSION_FILE = "jafria_active_session.json"
TIMINGS_CACHE_FILE = "jafria_timings_30d.json"

DEFAULT_HABITS = {
    "Salawat": {"target": 100, "unit": "times", "step": 10},
    "Tasbih-e-Fatima (s.a.)": {"target": 100, "unit": "beads", "step": 33},
    "Quran Reading": {"target": 5, "unit": "pages", "step": 1},
    "Ziyarat Ashura": {"target": 1, "unit": "recitation", "step": 1},
}

# --- CATEGORIZED CITY DIRECTORY ---
CITY_CATEGORIES = {
    "🇵🇰 Famous Nationwide (Pakistan)": [
        ("Rawalpindi", "Pakistan"),
        ("Islamabad", "Pakistan"),
        ("Karachi", "Pakistan"),
        ("Lahore", "Pakistan"),
        ("Peshawar", "Pakistan"),
        ("Quetta", "Pakistan"),
        ("Multan", "Pakistan"),
        ("Faisalabad", "Pakistan"),
        ("Sialkot", "Pakistan"),
        ("Gujranwala", "Pakistan"),
        ("Skardu", "Pakistan"),
        ("Gilgit", "Pakistan"),
        ("Parachinar", "Pakistan"),
    ],
    "🌾 Rural Cities & Towns (Pakistan)": [
        ("Bhakkar", "Pakistan"),
        ("Darya Khan", "Pakistan"),
        ("Behal", "Pakistan"),
        ("Mankera", "Pakistan"),
        ("Kalur Kot", "Pakistan"),
        ("Layyah", "Pakistan"),
        ("Chakwal", "Pakistan"),
        ("Jhelum", "Pakistan"),
        ("Khushab", "Pakistan"),
        ("Mianwali", "Pakistan"),
        ("Toba Tek Singh", "Pakistan"),
        ("Chiniot", "Pakistan"),
        ("Jhang", "Pakistan"),
    ],
    "🌍 Famous Worldwide Cities": [
        ("Najaf", "Iraq"),
        ("Karbala", "Iraq"),
        ("Qom", "Iran"),
        ("Mashhad", "Iran"),
        ("London", "United Kingdom"),
        ("Tokyo", "Japan"),
        ("New York", "United States"),
        ("Toronto", "Canada"),
        ("Dubai", "United Arab Emirates"),
        ("Sydney", "Australia"),
        ("Paris", "France"),
        ("Istanbul", "Turkey"),
        ("Kuala Lumpur", "Malaysia"),
    ],
}

# --- USER AUTH & PERSISTENT SESSION HELPERS ---
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4)

def load_saved_session():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None

def save_active_session(email: str, name: str):
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        json.dump({"email": email, "name": name}, f, indent=4)

def clear_active_session():
    if os.path.exists(SESSION_FILE):
        os.remove(SESSION_FILE)

def get_user_data_file(email: str) -> str:
    safe_id = hashlib.md5(email.lower().strip().encode("utf-8")).hexdigest()[:12]
    return f"jafria_data_{safe_id}.json"

def load_user_data(email: str):
    data_file = get_user_data_file(email)
    if os.path.exists(data_file):
        with open(data_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        for meta in data.get("custom_habits", {}).values():
            meta.setdefault("step", 1)
        data.setdefault("city", "Rawalpindi")
        data.setdefault("country", "Pakistan")
        return data
    return {
        "city": "Rawalpindi",
        "country": "Pakistan",
        "logs": {},
        "custom_habits": {k: v.copy() for k, v in DEFAULT_HABITS.items()},
    }

def save_user_data(email: str, data):
    data_file = get_user_data_file(email)
    with open(data_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

# --- 30-DAY OFFLINE NAMAZ TIMINGS CACHE ---
def load_offline_cache():
    if os.path.exists(TIMINGS_CACHE_FILE):
        try:
            with open(TIMINGS_CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_offline_cache(cache_data):
    with open(TIMINGS_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, indent=4)

def clean_time_str(raw_time: str) -> str:
    return raw_time.split(" ")[0].strip() if raw_time else ""

def sync_30_days_timings(city: str, country: str, force: bool = False):
    cache = load_offline_cache()
    loc_key = f"{city.strip().lower()}|{country.strip().lower()}"
    loc_cache = cache.get(loc_key, {})

    today = datetime.now().date()
    cached_days_ahead = 0
    for i in range(30):
        d_str = (today + timedelta(days=i)).strftime("%Y-%m-%d")
        if d_str in loc_cache:
            cached_days_ahead += 1
        else:
            break

    if not force and cached_days_ahead >= 15:
        return loc_cache, True, cached_days_ahead

    months_to_fetch = {(today.year, today.month)}
    end_date = today + timedelta(days=30)
    months_to_fetch.add((end_date.year, end_date.month))

    fetched_any = False
    for year, month in sorted(months_to_fetch):
        url = f"https://aladhan.com{year}/{month}"
        params = {"city": city, "country": country, "method": 0}
        try:
            resp = requests.get(url, params=params, timeout=10).json()
            if resp.get("code") == 200:
                for day_entry in resp["data"]:
                    g_date = day_entry["date"]["gregorian"]["date"]
                    iso_date = datetime.strptime(g_date, "%d-%m-%Y").strftime("%Y-%m-%d")
                    t = day_entry["timings"]
                    h = day_entry["date"]["hijri"]
                    loc_cache[iso_date] = {
                        "timings": {
                            "Imsak": clean_time_str(t.get("Imsak", "")),
                            "Fajr": clean_time_str(t.get("Fajr", "")),
                            "Sunrise": clean_time_str(t.get("Sunrise", "")),
                            "Dhuhr": clean_time_str(t.get("Dhuhr", "")),
                            "Sunset": clean_time_str(t.get("Sunset", "")),
                            "Maghrib": clean_time_str(t.get("Maghrib", "")),
                            "Midnight": clean_time_str(t.get("Midnight", "")),
                        },
                        "hijri": {
                            "day": h["day"],
                            "month": h["month"]["en"],
                            "year": h["year"],
                        },
                    }
                fetched_any = True
        except Exception:
            pass

    if fetched_any:
        cutoff = (today - timedelta(days=7)).strftime("%Y-%m-%d")
        loc_cache = {k: v for k, v in loc_cache.items() if k >= cutoff}
        cache[loc_key] = loc_cache
        save_offline_cache(cache)

    days_available = sum(
        1
        for i in range(30)
        if (today + timedelta(days=i)).strftime("%Y-%m-%d") in loc_cache
    )
    return loc_cache, fetched_any, days_available

# --- CITY SELECTOR WIDGET ---
def render_city_selector(key_prefix: str, default_city: str = "Rawalpindi", default_country: str = "Pakistan"):
    category_names = list(CITY_CATEGORIES.keys()) + ["✏️ Other / Custom City"]

    initial_cat_idx = 0
    for idx, cat in enumerate(CITY_CATEGORIES.keys()):
        if any(c.lower() == default_city.lower() for c, _ in CITY_CATEGORIES[cat]):
            initial_cat_idx = idx
            break

    selected_category = st.selectbox(
        "Region / Category",
        category_names,
        index=initial_cat_idx,
        key=f"{key_prefix}_cat",
    )

    if selected_category == "✏️ Other / Custom City":
        c1, c2 = st.columns(2)
        with c1:
            chosen_city = st.text_input("City Name", value=default_city, key=f"{key_prefix}_custom_city")
        with c2:
            chosen_country = st.text_input("Country", value=default_country, key=f"{key_prefix}_custom_country")
        return chosen_city.strip() or "Rawalpindi", chosen_country.strip() or "Pakistan"

    city_pairs = CITY_CATEGORIES[selected_category]
    display_labels = [f"{c}, {cntry}" for c, cntry in city_pairs]

    initial_city_idx = 0
    for idx, (c, _) in enumerate(city_pairs):
        if c.lower() == default_city.lower():
            initial_city_idx = idx
            break

    chosen_label = st.selectbox(
        "Select City",
        display_labels,
        index=initial_city_idx,
        key=f"{key_prefix}_city",
    )
    chosen_idx = display_labels.index(chosen_label)
    return city_pairs[chosen_idx]

# --- SESSION STATE INIT ---
if "authenticated" not in st.session_state:
    saved = load_saved_session()
    if saved and saved.get("email"):
        st.session_state.authenticated = True
        st.session_state.user_email = saved["email"]
        st.session_state.user_name = saved.get("name", "Friend")
    else:
        st.session_state.authenticated = False
        st.session_state.user_email = ""
        st.session_state.user_name = ""

if "google_prompt" not in st.session_state:
    st.session_state.google_prompt = False

def complete_login(email_clean: str, user_name: str, selected_city: str, selected_country: str, remember: bool = True):
    user_data = load_user_data(email_clean)
    user_data["city"] = selected_city
    user_data["country"] = selected_country
    save_user_data(email_clean, user_data)

    st.session_state.authenticated = True
    st.session_state.user_email = email_clean
    st.session_state.user_name = user_name
    st.session_state.google_prompt = False

    if remember:
        save_active_session(email_clean, user_name)
    st.rerun()

# --- LOGIN / SIGN-UP PAGE ---
def show_auth_page():
