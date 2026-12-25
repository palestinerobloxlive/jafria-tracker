import streamlit as st, requests, json, os, hashlib
from datetime import datetime, timedelta

st.set_page_config(page_title="Fiqh-e-Jafria Tracker", page_icon="🕌")
UF, SF, CF = "users.json", "session.json", "cache30.json"
DEF_H = {"Salawat": [100, "times", 10], "Tasbih-e-Fatima": [100, "beads", 33], "Quran": [5, "pages", 1], "Ziyarat Ashura": [1, "done", 1]}
CITIES = {
    "🇵🇰 Nationwide": [("Rawalpindi","Pakistan"),("Islamabad","Pakistan"),("Karachi","Pakistan"),("Lahore","Pakistan"),("Peshawar","Pakistan"),("Quetta","Pakistan"),("Multan","Pakistan"),("Skardu","Pakistan")],
    "🌾 Rural Towns": [("Bhakkar","Pakistan"),("Darya Khan","Pakistan"),("Behal","Pakistan"),("Mankera","Pakistan"),("Kalur Kot","Pakistan"),("Layyah","Pakistan"),("Mianwali","Pakistan"),("Chakwal","Pakistan")],
    "🌍 Worldwide": [("Najaf","Iraq"),("Karbala","Iraq"),("Qom","Iran"),("Mashhad","Iran"),("London","United Kingdom"),("Tokyo","Japan"),("New York","United States"),("Dubai","United Arab Emirates")],
}

jload = lambda p, d: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
jsave = lambda p, o: json.dump(o, open(p, "w", encoding="utf-8"), indent=2)
hpass = lambda p: hashlib.sha256(p.encode()).hexdigest()
ufile = lambda e: f"u_{hashlib.md5(e.lower().encode()).hexdigest()[:8]}.json"

def pick_city(k, dc="Rawalpindi", dcnt="Pakistan"):
    cats = list(CITIES) + ["✏️ Other"]
    cat = st.selectbox("Region", cats, key=f"{k}c")
    if cat == "✏️ Other":
        a, b = st.columns(2)
        return a.text_input("City", dc, key=f"{k}1") or "Rawalpindi", b.text_input("Country", dcnt, key=f"{k}2") or "Pakistan"
    ps = CITIES[cat]
    lbls = [f"{c}, {cn}" for c, cn in ps]
    idx = next((i for i, (c, _) in enumerate(ps) if c.lower() == dc.lower()), 0)
    return ps[lbls.index(st.selectbox("City", lbls, index=idx, key=f"{k}s"))]

def get_30d(city, country, force=False):
    cache, key, today = jload(CF, {}), f"{city.lower()}|{country.lower()}", datetime.now().date()
    loc = cache.get(key, {})
                           r = requests.get("https://aladhan.com" + f"/v1/calendarByCity/{y}/{m}", params={"city": city, "country": country, "method": 0}, timeout=10).json()

    if not force and ahead >= 15: return loc, True, ahead
    ok = False
    for y, m in sorted({(today.year, today.month), ((today + timedelta(days=30)).year, (today + timedelta(days=30)).month)}):
        try:
            r = requests.get(f"https://aladhan.com{y}/{m}", params={"city": city, "country": country, "method": 0}, timeout=10).json()
            if r.get("code") == 200:
                for d in r["data"]:
                    iso = datetime.strptime(d["date"]["gregorian"]["date"], "%d-%m-%Y").strftime("%Y-%m-%d")
                    t, h = d["timings"], d["date"]["hijri"]
                    loc[iso] = {"t": {x: t[x].split()[0] for x in ["Imsak","Fajr","Sunrise","Dhuhr","Sunset","Maghrib","Midnight"]}, "h": f"{h['day']} {h['month']['en']} {h['year']} AH"}
                ok = True
        except Exception: pass
    if ok: cache[key] = loc; jsave(CF, cache)
    return loc, ok, sum(1 for i in range(30) if (today + timedelta(days=i)).strftime("%Y-%m-%d") in loc)

def get_streak(logs, fn):
    s, d = 0, datetime.now().date()
    if not fn(d.strftime("%Y-%m-%d")): d -= timedelta(days=1)
    while fn(d.strftime("%Y-%m-%d")): s += 1; d -= timedelta(days=1)
    return s

if "auth" not in st.session_state:
    sv = jload(SF, None)
    st.session_state.update({"auth": bool(sv), "em": sv["em"] if sv else "", "nm": sv["nm"] if sv else "", "gp": False})

def finish_auth(em, nm, c, cnt, keep=True):
    ud = jload(ufile(em), {"logs": {}, "habits": {k: v[:] for k, v in DEF_H.items()}})
    ud["city"], ud["country"] = c, cnt; jsave(ufile(em), ud)
    if keep: jsave(SF, {"em": em, "nm": nm})
    st.session_state.update({"auth": True, "em": em, "nm": nm, "gp": False}); st.rerun()

if not st.session_state.auth:
    st.title("🕌 Fiqh-e-Jafria Namaz & Habit Tracker")
    sc, scnt = pick_city("a")
    users = jload(UF, {})
    if st.button("🔵 Continue with Google", use_container_width=True): st.session_state.gp = not st.session_state.gp
    if st.session_state.gp:
        gn, ge = st.text_input("Full Name"), st.text_input("Gmail")
        if st.button("Sign In with Google", type="primary") and gn.strip() and "@" in ge:
            em = ge.strip().lower()
            if em not in users: users[em] = {"nm": gn.strip(), "pw": None}; jsave(UF, users)
            finish_auth(em, users[em]["nm"], sc, scnt)
    t1, t2 = st.tabs(["🔑 Password Login", "✨ Create Account"])
    with t1, st.form("lf"):
        le, lp, rem = st.text_input("Email"), st.text_input("Password", type="password"), st.checkbox("Stay logged in (Offline)", True)
        if st.form_submit_button("Log In", type="primary"):
            em = le.strip().lower()
            if em in users and users[em]["pw"] == hpass(lp): finish_auth(em, users[em]["nm"], sc, scnt, rem)
            else: st.error("Wrong email or password.")
    with t2, st.form("sf"):
        fn, se, sp = st.text_input("Full Name"), st.text_input("Email"), st.text_input("Password", type="password")
        if st.form_submit_button("Create Account", type="primary"):
            em = se.strip().lower()
            if fn.strip() and "@" in em and len(sp) >= 4 and em not in users:
                users[em] = {"nm": fn.strip(), "pw": hpass(sp)}; jsave(UF, users)
                finish_auth(em, fn.strip(), sc, scnt)
            else: st.error("Fill all fields (4+ char password).")
    st.stop()

em, nm = st.session_state.em, st.session_state.nm
data = jload(ufile(em), {"city": "Rawalpindi", "country": "Pakistan", "logs": {}, "habits": {k: v[:] for k, v in DEF_H.items()}})
ts = datetime.now().strftime("%Y-%m-%d")
data["logs"].setdefault(ts, {"p": {}, "h": {}})

with st.sidebar:
    st.write(f"👤 **{nm}**")
    if st.button("🚪 Log Out"): os.path.exists(SF) and os.remove(SF); st.session_state.auth = False; st.rerun()
    city, country = pick_city("s", data.get("city","Rawalpindi"), data.get("country","Pakistan"))
    if (city, country) != (data.get("city"), data.get("country")): data["city"], data["country"] = city, country; jsave(ufile(em), data)
    sync = st.button("🔄 Refresh 30-Day Timings")
    st.subheader("🎯 Add Custom Habit")
    nh, nt, nst, nu = st.text_input("Habit"), st.number_input("Target", 1, value=10), st.number_input("Step +", 1, value=1), st.text_input("Unit", "times")
    if st.button("Add Habit") and nh.strip(): data["habits"][nh.strip()] = [int(nt), nu or "times", int(nst)]; jsave(ufile(em), data); st.rerun()
    if data["habits"]:
        rem_h = st.selectbox("Remove", ["..."] + list(data["habits"]))
        if st.button("Delete") and rem_h != "...": del data["habits"][rem_h]; jsave(ufile(em), data); st.rerun()

loc, online, cd = get_30d(city, country, sync)
ent = loc.get(ts)
st.sidebar.info(f"📥 {cd} days cached offline")
st.title(f"👋 Hello, {nm.split()[0]}!")
prayers = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]
c1, c2 = st.columns([2, 1])
c1.subheader(f"📅 {ent['h']}" if ent else "🕌 Fiqh-e-Jafria Tracker")
c1.caption(f"{city}, {country} • {'Online' if online else 'Offline Mode'}")
c2.metric("🔥 Namaz Streak", f"{get_streak(data['logs'], lambda d: all(data['logs'].get(d,{}).get('p',{}).get(p) for p in prayers))} Days")

if ent:
    t = ent["t"]
    for row in [[("Imsaak","Imsak"),("Fajr","Fajr"),("Sunrise","Sunrise"),("Dhuhr/Asr","Dhuhr")],[("Sunset","Sunset"),("Maghrib/Isha","Maghrib"),("Midnight","Midnight")]]:
        cols = st.columns(len(row))
        for col, (lbl, k) in zip(cols, row): col.metric(lbl, t[k])
    with st.expander(f"📆 {cd}-Day Offline Schedule"):
        st.table([{"Date": (datetime.now().date()+timedelta(days=i)).strftime("%Y-%m-%d"), **loc[(datetime.now().date()+timedelta(days=i)).strftime("%Y-%m-%d")]["t"]} for i in range(cd) if (datetime.now().date()+timedelta(days=i)).strftime("%Y-%m-%d") in loc])
else: st.warning("Connect to internet once to download 30-day timings.")

st.subheader("🤲 Daily Wajib Namaz")
pcols = st.columns(5)
for i, p in enumerate(prayers): data["logs"][ts]["p"][p] = pcols[i].checkbox(p, data["logs"][ts]["p"].get(p, False), key=f"p{p}")
st.progress(sum(1 for p in prayers if data["logs"][ts]["p"].get(p))/5)

st.subheader("🎯 Habits & Daily Targets")
for h, (tg, un, stp) in data["habits"].items():
    val = int(data["logs"][ts]["h"].get(h, 0))
    hs = get_streak(data["logs"], lambda d, hn=h, g=tg: data["logs"].get(d,{}).get("h",{}).get(hn,0) >= g)
    a, b, c = st.columns([3, 2, 1])
    a.markdown(f"**{'✅' if val>=tg else '⏳'} {h}** `🔥 {hs}d`")
    data["logs"][ts]["h"][h] = int(b.number_input(h, 0, value=val, key=f"v{h}", label_visibility="collapsed"))
    if c.button(f"+{stp}", key=f"b{h}"): data["logs"][ts]["h"][h] = val + stp; jsave(ufile(em), data); st.rerun()
    st.progress(min(data["logs"][ts]["h"][h]/tg, 1.0), text=f"{data['logs'][ts]['h'][h]}/{tg} {un}")
jsave(ufile(em), data)

