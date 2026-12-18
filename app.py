import re
from datetime import date
import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request

app = Flask(__name__)

BASE = "https://chiitan-events-archives.com"

REGION_URLS = {
    "九州": BASE + "/kyushu-events",
    "東京": BASE + "/tokyo-events",
    "大阪": BASE + "/osaka-events",
    "名古屋": BASE + "/nagoya-events",
    "広島": BASE + "/hiroshima-events",
    "呉": BASE + "/kure-events",
    "仙台": BASE + "/sendai-events",
    "北海道": BASE + "/hokkaido-events",
    "沖縄": BASE + "/okinawa-events",
}

REGION_PREFS = {
    "九州": ["福岡", "佐賀", "長崎", "熊本", "大分", "宮崎", "鹿児島", "九州"],
    "東京": ["東京", "新宿", "渋谷", "池袋", "秋葉原", "後楽園", "新木場", "品川"],
    "大阪": ["大阪", "難波", "梅田", "心斎橋", "神戸", "兵庫", "京都", "関西"],
    "名古屋": ["名古屋", "愛知", "栄", "大須"],
    "広島": ["広島"],
    "呉": ["呉"],
    "仙台": ["仙台", "宮城"],
    "北海道": ["北海道", "札幌"],
    "沖縄": ["沖縄", "那覇"],
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
MONTHS = {
    "January": "1", "February": "2", "March": "3", "April": "4",
    "May": "5", "June": "6", "July": "7", "August": "8",
    "September": "9", "Septembre": "9", "October": "10", "Octobre": "10",
    "November": "11", "Novembre": "11", "December": "12", "Décembre": "12"
}
WEEKDAYS = {
    "Mon": "月", "Monday": "月", "Tue": "火", "Tuesday": "火",
    "Wed": "水", "Wednesday": "水", "Thu": "木", "Thursday": "木",
    "Fri": "金", "Friday": "金", "Sat": "土", "Saturday": "土",
    "Sun": "日", "Sunday": "日"
}

REGION_CACHE = {}

DICT_JA = [
    ("Reiwa no Tora × Nishiguchi Pro-Wrestling: Nishiguchi DX Pro-Wrestling Korakuen Hall Show", "令和の虎×西口プロレス 西口DXプロレス後楽園ホール大会"),
    ("Let's all play together this Christmas in Fukuoka", "福岡で一緒にクリスマスを楽しもう！"),
    ("Let's All Play Together Gathering", "みんなで一緒に遊ぼ会"),
    ("Let's all play together", "みんなで一緒に遊ぼ会"),
    ("Wolfdogs Nagoya home games", "ウルフドッグス名古屋 ホームゲーム"),
    ("Heepu Driving School Vehicle Festival", "ヒープー自動車学校 車両フェスティバル"),
    ("10th Momoiro Uta Gassen", "第10回 ももいろ歌合戦"),
    ("Nishiguchi DX Pro-Wrestling", "西口DXプロレス"),
    ("Hakata Bird Festival", "博多バードフェスティバル"),
    ("Motooka Hounen Festival", "元岡豊年まつり"),
    ("Kitakyushu Halloween Night", "北九州ハロウィンナイト"),
    ("New Horizon Fest", "ニューホライズンフェス"),
    ("Oshi Fes in IKEBUKURO", "推しフェス in 池袋"),
    ("X’mas Eve Night", "クリスマスイブナイト"),
    ("Krush.195 IN KOBE", "Krush.195 神戸大会"),
    ("Fukuoka School of Music & Dance", "福岡スクールオブミュージック＆ダンス専門学校"),
    ("Sapporo Convention Center", "札幌コンベンションセンター"),
    ("Korakuen Hall", "後楽園ホール"),
    ("Ariake Arena", "有明アリーナ"),
    ("Kobe Art Center", "神戸芸術センター"),
    ("Shinkiba 1stRING", "新木場1stRING"),
    ("Bunkyo-ku, Tokyo", "東京都文京区"),
    ("Koto-ku, Tokyo", "東京都江東区"),
    ("Fukuoka Prefecture", "福岡県"),
    ("Chiitan☆", "ちぃたん☆"),
    ("Chiitan", "ちぃたん☆"),
]

def auto_translate_ja(text):
    rules = [
        ("played with all of his friends for ", "お友達と遊びました（"),
        ("played with all his friends for ", "お友達と遊びました（"),
        ("played with all of his friends during ", "お友達と遊びました（"),
        ("celebrated his Birthday and Christmas", "お誕生日＆クリスマスイベント"),
        ("celebrated 22 Years – Free Treats", "22周年記念イベント"),
        ("Halloween", "ハロウィン"),
        ("Christmas", "クリスマス"),
        ("summer vacation", "夏休み"),
        ("with ちぃたん☆", "（ちぃたん☆出演）"),
        ("in Nagoya", "・名古屋）"), ("in Tokyo", "・東京）"), ("in Osaka", "・大阪）"),
        ("in Fukuoka", "・福岡）"), ("in Hiroshima", "・広島）"), ("in Sendai", "・仙台）"),
        ("in Hokkaido", "・北海道）"), ("in Okinawa", "・沖縄）"),
    ]
    for en, ja in rules:
        text = text.replace(en, ja)
    return text
def parse_date_info(text):
    today = date.today()
    m1 = re.search(r"(?:([A-Za-z]+),\s+)?([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?:\s*\(([A-Za-z]+)\))?", text)
    if m1 and m1.group(2) in MONTHS:
        wd1, mon, day, year, wd2 = m1.groups()
        wd = wd1 or wd2
        w_str = f"({WEEKDAYS[wd]})" if wd in WEEKDAYS else ""
        rest = re.sub(r"(?:on\s+)?(?:[A-Za-z]+,\s+)?[A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}(?:\s*\([A-Za-z]+\))?", "", text, count=1)
        ev_d = date(int(year), int(MONTHS[mon]), int(day))
        return f"{year}年{MONTHS[mon]}月{day}日{w_str}", rest, (ev_d >= today), ev_d

    m2 = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+and\s+(\d{1,2})(?:st|nd|rd|th)?\s+of\s+([A-Za-z]+)\s+(\d{4})", text)
    if m2 and m2.group(3) in MONTHS:
        d1, d2, mon, year = m2.groups()
        rest = re.sub(r"(?:on\s+)?(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\s+and\s+\d{1,2}(?:st|nd|rd|th)?\s+of\s+[A-Za-z]+\s+\d{4}", "", text, count=1)
        ev_d = date(int(year), int(MONTHS[mon]), int(d2))
        return f"{year}年{MONTHS[mon]}月{d1}日・{d2}日", rest, (ev_d >= today), ev_d

    m3 = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+of\s+([A-Za-z]+)\s+(\d{4})", text)
    if m3 and m3.group(2) in MONTHS:
        day, mon, year = m3.groups()
        rest = re.sub(r"(?:on\s+)?(?:thanks\s+)?(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\s+of\s+[A-Za-z]+\s+\d{4}", "", text, count=1)
        ev_d = date(int(year), int(MONTHS[mon]), int(day))
        return f"{year}年{MONTHS[mon]}月{day}日", rest, (ev_d >= today), ev_d

    return "", text, None, None

def to_japanese(text):
    raw = text.strip()
    if re.match(r"^\([^()]*[ぁ-んァ-ン一-龥][^()]*\)$", raw):
        return raw[1:-1], None, None
    if raw.startswith("Date:"):
        val = raw.replace("Date:", "").strip()
        d_str, _, is_up, ev_d = parse_date_info(val)
        return (f"📅 {d_str}" if d_str else f"【曜日】 {WEEKDAYS.get(val, val)}曜日"), is_up, ev_d
    if raw.startswith("Time:"):
        t = raw.replace("Time:", "").strip().replace("Doors open", "開場").replace("Show starts", "開演").replace("scheduled until", "終了予定").replace("PM", "午後").replace("AM", "午前")
        return f"【時間】 {t}", None, None
    if "Doors open" in raw or "Event starts" in raw:
        t = raw.replace("⏰", "").replace("Doors open at", "開場").replace("Doors open:", "開場").replace("Doors open", "開場")
        t = t.replace("Event starts at", "開演").replace("Event starts:", "開演").replace("Event starts", "開演")
        return f"⏰ {t.strip()}", None, None
    if raw.startswith("📍"):
        v = raw.replace("📍", "").strip()
        for en, ja in DICT_JA:
            v = v.replace(en, ja)
        return f"【会場】 {auto_translate_ja(v)}", None, None
    if raw.startswith(("Venue:", "venue:", "venue ;", "Venue ;")):
        v = re.sub(r"^[Vv]enue\s*[:;]\s*", "", raw)
        for en, ja in DICT_JA:
            v = v.replace(en, ja)
        return f"【会場】 {auto_translate_ja(v)}", None, None
    if raw.startswith(("Details:", "Tickets & Official Info:")):
        return "", None, None
    labels = {
        "Showtime": "【開演時間】", "Curtaintime": "【開演時間】",
        "Opening time": "【開場時間】", "Opening hours": "【開場時間】",
        "End time": "【終了時間】", "time": "【時間】", "Time": "【時間】",
    }
    if raw in labels:
        return labels[raw], None, None

    jp_parens = re.search(r"\(([^()]*[ぁ-んァ-ン一-龥][^()]*)\)", raw)
    date_str, rest, is_up, ev_d = parse_date_info(raw)
    if jp_parens and date_str:
        return f"📅 {date_str} ｜ {jp_parens.group(1)}", is_up, ev_d

    rest = re.sub(r"\[Announcement.*?\]", "【お知らせ】", rest)
    for en, ja in DICT_JA:
        rest = rest.replace(en, ja)
    rest = re.sub(r"\b(On|The|will attend the|will be heading to the|will be heading to|attended the|appeared at the|appeared at|visited the|visited|took a stroll over to|we’re hosting a|hosted a|event)\b", "", rest).strip()
    rest = re.sub(r"\s+", " ", rest).strip(" ,.!！?？-—・|｜\"“”")
    rest = auto_translate_ja(rest)

    if date_str and rest:
        return f"📅 {date_str} ｜ {rest}", is_up, ev_d
    return (f"📅 {date_str}" if date_str else rest), is_up, ev_d

def get_livepocket_details(lp_url):
    try:
        res = requests.get(lp_url, headers=HEADERS, timeout=5)
        res.encoding = res.apparent_encoding
        soup = BeautifulSoup(res.text, "html.parser")
        h1 = soup.find("h1")
        jp_title = h1.get_text(strip=True) if h1 else ""
        lines = [l.strip() for l in soup.get_text("\n").split("\n")
                 if any(k in l for k in ["1部", "2部", "１部", "２部"]) and ("開場" in l or "開演" in l) and len(l.strip()) < 50]
        return jp_title, " ／ ".join(dict.fromkeys(lines)), soup.get_text("\n")
    except Exception:
        return "", "", ""

def fetch_livepocket_direct(region_name, existing_urls):
    """LivePocketの検索結果から、アーカイブに未掲載の東京などの主催イベントを直接取得する"""
    lp_events = []
    keywords = REGION_PREFS.get(region_name, [])
    try:
        search_url = "https://livepocket.jp" + "/event/search?word=%E3%81%A1%E3%81%83%E3%81%9F%E3%82%93"
        res = requests.get(search_url, headers=HEADERS, timeout=6)
        res.encoding = res.apparent_encoding
        soup = BeautifulSoup(res.text, "html.parser")
        seen = set(existing_urls)
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/e/" in href:
                full_url = href if href.startswith("http") else ("https://livepocket.jp" + href)
                if full_url in seen:
                    continue
                seen.add(full_url)
                jp_title, lp_time, body = get_livepocket_details(full_url)
                if not jp_title or "ちぃたん" not in (jp_title + body):
                    continue
                if not any(k in (jp_title + body) for k in keywords):
                    continue
                m_d = re.search(r"(202\d)[年/\-.](\d{1,2})[年/\-.](\d{1,2})", body)
                ev_d = date(int(m_d.group(1)), int(m_d.group(2)), int(m_d.group(3))) if m_d else None
                if ev_d and ev_d < date.today():
                    continue
                d_str = f"📅 {ev_d.year}年{ev_d.month}月{ev_d.day}日" if ev_d else "📅 LivePocket掲載イベント"
                lp_events.append({
                    "region": region_name, "status": "🟢 開催予定",
                    "title": f"{d_str} ｜ LivePocket直接取得", "jp_title": jp_title,
                    "details": ["【情報源】 LivePocket（チケット公式）"], "ticket_url": full_url,
                    "lp_time": lp_time, "sort_date": ev_d or date(2099, 12, 31)
                })
                if len(lp_events) >= 3:
                    break
    except Exception:
        pass
    return lp_events

def fetch_events(region_name):
    if region_name in REGION_CACHE:
        return REGION_CACHE[region_name]
    url = REGION_URLS.get(region_name)
    if not url:
        return []
    res = requests.get(url, headers=HEADERS, timeout=8)
    res.encoding = res.apparent_encoding
    soup = BeautifulSoup(res.text, "html.parser")

    ignore = {"仙台市", "沖縄", "広島", "東京", "大阪", "名古屋", "九州", "北海道", "呉", "ちぃたん☆ Okinawa"}
    events, cur = [], None
    for tag in soup.find_all(["h2", "p", "a"]):
        text = tag.get_text(strip=True)
        if not text or "events" in text.lower() or "のイベント" in text or text in ignore:
            continue
        if tag.name == "h2":
            if cur and (cur["details"] or cur["ticket_url"]):
                events.append(cur)
                if len(events) >= 6:
                    cur = None
                    break
            ja_title, is_up, ev_d = to_japanese(text)
            status = "🟢 開催予定" if is_up is True else ("⚪ 終了" if is_up is False else "")
            cur = {"region": region_name, "status": status, "title": ja_title, "jp_title": "", "details": [], "ticket_url": "", "lp_time": "", "sort_date": ev_d or date(2099, 12, 31)}
        elif cur:
            if tag.name == "p":
                ja, is_up, ev_d = to_japanese(text)
                if ev_d and cur["sort_date"] == date(2099, 12, 31):
                    cur["sort_date"] = ev_d
                if is_up is not None and not cur["status"]:
                    cur["status"] = "🟢 開催予定" if is_up else "⚪ 終了"
                if ja and ja not in ignore and ja not in cur["details"] and ja != cur["title"]:
                    if ja.startswith("📅 ") and ja[:11] in cur["title"]:
                        continue
                    if cur["details"] and cur["details"][-1] in ["【開演時間】", "【開場時間】", "【終了時間】", "【時間】"]:
                        cur["details"][-1] = f"{cur['details'][-1]} {ja}"
                    elif re.search(r"[一-龥]", ja) or re.match(r"^\d{1,2}:\d{2}", ja):
                        cur["details"].append(ja)
            elif tag.name == "a" and tag.has_attr("href"):
                href = tag["href"]
                if any(s in href for s in ["livepocket.jp", "tiget.net", "zaiko.io"]):
                    cur["ticket_url"] = href
                    if "livepocket.jp" in href and not cur["jp_title"]:
                        cur["jp_title"], cur["lp_time"], _ = get_livepocket_details(href)
    if cur and len(events) < 6 and (cur["details"] or cur["ticket_url"]):
        events.append(cur)

    # LivePocketからも該当地域の主催イベントを直接補完して合流させる
    existing_urls = [e["ticket_url"] for e in events if e["ticket_url"]]
    events.extend(fetch_livepocket_direct(region_name, existing_urls))

    # 開催日が近い順（昇順）に自動並び替え！
    events.sort(key=lambda x: x["sort_date"])
    REGION_CACHE[region_name] = events
    return events

@app.route("/")
def index():
    selected = request.args.get("region", "九州")
    only_upcoming = request.args.get("upcoming", "1") == "1"
    events = fetch_events(selected)
    if only_upcoming:
        events = [e for e in events if e["status"] != "⚪ 終了"]
    return render_template("index.html", regions=list(REGION_URLS.keys()), selected_region=selected, only_upcoming=only_upcoming, events=events)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
