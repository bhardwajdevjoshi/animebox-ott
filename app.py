import sqlite3
import urllib.request
import urllib.parse
import json
import math
import re
import html
import hashlib
import webbrowser
import threading
import time
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http import cookies
from datetime import date, datetime
from collections import Counter

DB_NAME = os.environ.get("ANIMEBOX_DB", "animebox_pro.db")
IMG_CACHE_DIR = os.environ.get("ANIMEBOX_IMG_CACHE", "cache_imgs")
HOST = os.environ.get("ANIMEBOX_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", os.environ.get("ANIMEBOX_PORT", "8080")))
SITE_BASE_URL = os.environ.get("SITE_BASE_URL", f"http://{HOST}:{PORT}").rstrip("/")

# Google Search Console verification settings:
# 1) Meta tag: set GOOGLE_SITE_VERIFICATION to override, otherwise uses your token below
# 2) HTML file: set GOOGLE_VERIFICATION_FILE to exact filename (e.g., "google6bca18c0f967e47f.html")
GOOGLE_SITE_VERIFICATION = (
    os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()
    or "dfJM1SzxZmGjrgPf_HhWQbc2i_Ftk77c9csRRk5crAI"
)
GOOGLE_VERIFICATION_FILE = (
    os.environ.get("GOOGLE_VERIFICATION_FILE", "").strip()
    or "google6bca18c0f967e47f.html"
)

ADMIN_PASSWORD = os.environ.get("ANIMEBOX_ADMIN_PASSWORD", "admin123")
ADMIN_TOKEN = hashlib.sha256(f"animebox_salt_{ADMIN_PASSWORD}".encode()).hexdigest()
AUTO_SYNC_INTERVAL_SEC = int(os.environ.get("ANIMEBOX_SYNC_INTERVAL_SEC", "300"))
SCHEDULER_POLL_SEC = int(os.environ.get("ANIMEBOX_SCHEDULER_POLL_SEC", "30"))
MAX_SYNC_PAGES = 5

DEFAULT_BG_URL = "https://images.unsplash.com/photo-1578632767115-351597cf2477?auto=format&fit=crop&w=1920&q=80"

WALLPAPER_PRESETS = {
    "Shinigami Crimson Sky": "https://images.unsplash.com/photo-1578632767115-351597cf2477?auto=format&fit=crop&w=1920&q=80",
    "Tokyo Cyberpunk Neon": "https://images.unsplash.com/photo-1542051841857-5f90071e7989?auto=format&fit=crop&w=1920&q=80",
    "Starry Astral Night": "https://images.unsplash.com/photo-1534447677768-be436bb09401?auto=format&fit=crop&w=1920&q=80",
    "Katana Red Eclipse": "https://images.unsplash.com/photo-1518709268805-4e9042af9f23?auto=format&fit=crop&w=1920&q=80",
    "Solid Obsidian (No Image)": "NONE"
}

FALLBACK_POSTER = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='400' height='600'>"
    "<rect width='400' height='600' fill='%23111827'/>"
    "<text x='50%' y='50%' fill='white' font-family='sans-serif' font-size='26' font-weight='bold' text-anchor='middle'>ANIMEBOX OTT</text>"
    "</svg>"
)

# (imdb_id, title, year, writers, voice_artists, genres, plot, start_hook, ending_tone, rating, poster_url)
CURATED_ANIME = [
    ("tt13293588", "Mushoku Tensei: Jobless Reincarnation", 2021, "Rifujin na Magonote",
     "Yumi Uchiyama, Konomi Kohara, Ai Kayano, Ai Kakuma",
     "Action, Adventure, Drama, Fantasy",
     "A 34-year-old shut-in dies while saving a teenager and is reincarnated in a world of sword and sorcery as Rudeus Greyrat, vowing to live seriously as he navigates magic, family bonds, and conflicts involving gods.",
     "A reclusive former shut-in is reborn as Rudeus Greyrat with high mana affinity and starts training in magic early.",
     "Redemption-driven epic journey with high-stakes turning points and lasting family legacy", 8.3,
     "https://cdn.myanimelist.net/images/anime/1530/117767l.jpg"),
    ("tt0434665", "Bleach", 2004, "Tite Kubo", "Masakazu Morita, Fumiko Orikasa, Johnny Yong Bosch",
     "Action, Adventure, Supernatural",
     "High school student Ichigo Kurosaki gains the powers of a Soul Reaper from Rukia Kuchiki to defend humans from evil Hollows and guide departed souls to the afterlife.",
     "Teenager who sees ghosts accidentally absorbs a Soul Reaper's spiritual powers.",
     "Complete epic battles, redeemed allies, triumphant final war victory", 8.2,
     "https://cdn.myanimelist.net/images/anime/1541/147774l.jpg"),
    ("tt14986406", "Bleach: Thousand-Year Blood War", 2022, "Tite Kubo", "Masakazu Morita, Noriaki Sugiyama, Fumiko Orikasa",
     "Action, Adventure, Fantasy, Supernatural",
     "The peace of Soul Society is shattered when Yhwach and his Quincy army launch a ruthless invasion to annihilate the Soul Reapers and reshape the world.",
     "Masked Quincy assassins infiltrate Soul Society and steal Captains' Bankai.",
     "Dark intense war, emotional sacrifices, overwhelming power awakening", 9.0,
     "https://cdn.myanimelist.net/images/anime/1908/135431l.jpg"),
    ("tt0877057", "Death Note", 2006, "Tsugumi Ohba", "Mamoru Miyano, Kappei Yamaguchi, Brad Swaile",
     "Crime, Drama, Fantasy, Mystery, Psychological",
     "An intelligent high school student discovers a supernatural notebook that kills anyone whose name is written in it, sparking a deadly cat-and-mouse duel with detective L.",
     "Genius student finds a shinigami notebook that kills anyone whose name is written inside.",
     "Dark tragic downfall, psychological plot-twist, dramatic conclusion", 8.9,
     "https://cdn.myanimelist.net/images/anime/1079/138100l.jpg"),
    ("tt2560140", "Attack on Titan", 2013, "Hajime Isayama", "Yuki Kaji, Yui Ishikawa, Marina Inoue",
     "Action, Adventure, Drama, Fantasy",
     "After his hometown is destroyed and his mother is killed by giant man-eating Titans, young Eren Yeager vows to cleanse the earth of Titans alongside the Survey Corps.",
     "Humanity lives inside massive concentric walls until a Colossal Titan breaches the gate.",
     "Dark bittersweet tragedy, shocking world plot-twist, emotional sacrifice", 9.1,
     "https://cdn.myanimelist.net/images/anime/10/47347l.jpg"),
    ("tt1910272", "Steins;Gate", 2011, "Chiyomaru Shikura, Naotaka Hayashi", "Mamoru Miyano, Asami Imai, Kana Hanazawa",
     "Drama, Mystery, Sci-Fi, Thriller",
     "A self-proclaimed mad scientist accidentally invents a microwave device capable of sending text messages into the past, altering timelines and triggering a global conspiracy.",
     "Eccentric inventor discovers his modified microwave sends text messages back in time.",
     "Happy triumphant rescue, mind-bending time-travel plot-twist, complete", 8.8,
     "https://cdn.myanimelist.net/images/anime/1935/127974l.jpg"),
    ("tt12343534", "Jujutsu Kaisen", 2020, "Gege Akutami", "Junya Enoki, Yuichi Nakamura, Asami Seto",
     "Action, Adventure, Fantasy, Supernatural",
     "A boy swallows a cursed talisman—the finger of a demon—and becomes cursed himself. He enters a shaman school to locate the demon's other body parts and exorcise himself.",
     "Athletic student swallows a cursed finger to save friends and becomes host to Ryomen Sukuna.",
     "Ongoing intense dark battles, cliffhanger arcs", 8.6,
     "https://cdn.myanimelist.net/images/anime/1171/109222l.jpg"),
    ("tt9335498", "Demon Slayer: Kimetsu no Yaiba", 2019, "Koyoharu Gotouge", "Natsuki Hanae, Akari Kito, Hiro Shimono",
     "Action, Adventure, Fantasy",
     "A kindhearted boy becomes a demon slayer after his family is slaughtered and his younger sister Nezuko is turned into a demon, searching for a cure to make her human again.",
     "Charcoal seller returns home to find his family massacred and his sister turned into a demon.",
     "Bittersweet emotional victory, complete family redemption", 8.6,
     "https://cdn.myanimelist.net/images/anime/1286/99889l.jpg"),
    ("tt0388629", "One Piece", 1999, "Eiichiro Oda", "Mayumi Tanaka, Kazuya Nakai, Akemi Okamura",
     "Action, Adventure, Comedy, Fantasy",
     "Monkey D. Luffy sets sail with his diverse crew of Straw Hat Pirates across the Grand Line in search of the legendary treasure One Piece to become the next King of the Pirates.",
     "Rubber-powered boy sets out from a small village in a barrel to assemble a pirate crew.",
     "Ongoing grand adventure, uplifting friendship and freedom", 9.0,
     "https://cdn.myanimelist.net/images/anime/1244/138851l.jpg"),
    ("tt1355642", "Fullmetal Alchemist: Brotherhood", 2009, "Hiromu Arakawa", "Romi Park, Rie Kugimiya, Shin-ichiro Miki",
     "Action, Adventure, Drama, Fantasy",
     "Two brothers search for a Philosopher's Stone after an attempt to revive their deceased mother goes awry and leaves them in damaged physical forms.",
     "Two young alchemists lose their limbs and body in a forbidden human transmutation ritual.",
     "Complete happy resolution, brothers restored, conspiracy defeated", 9.1,
     "https://cdn.myanimelist.net/images/anime/1208/94745l.jpg"),
    ("tt2098220", "Hunter x Hunter", 2011, "Yoshihiro Togashi", "Megumi Han, Mariya Ise, Miyuki Sawashiro",
     "Action, Adventure, Fantasy",
     "Gon Freecss aspires to become a Hunter, an exceptional being capable of greatness, in hopes of finding his father who left him behind years ago.",
     "Young boy leaves his island home to pass the deadly Hunter Examination and find his dad.",
     "Uplifting reunion, emotional friendship, bittersweet ant arc", 9.0,
     "https://cdn.myanimelist.net/images/anime/1337/99013l.jpg"),
    ("tt0988824", "Naruto: Shippuden", 2007, "Masashi Kishimoto", "Junko Takeuchi, Noriaki Sugiyama, Chie Nakamura",
     "Action, Adventure, Fantasy",
     "Naruto Uzumaki returns to Konoha after two and a half years of training to protect his friends from the criminal organization Akatsuki and save Sasuke.",
     "Teenage ninja returns stronger to rescue his rogue best friend from dark powers.",
     "Complete happy hero triumph, village peace, redeemed rival", 8.7,
     "https://cdn.myanimelist.net/images/anime/1565/111305l.jpg"),
    ("tt13706018", "Solo Leveling", 2024, "Chugong", "Taito Ban, Reina Ueda, Aleks Le",
     "Action, Adventure, Fantasy",
     "In a world where hunters battle deadly monsters inside dimensional gates, weakest hunter Sung Jinwoo survives a double dungeon and gains a mysterious system that lets him level up infinitely.",
     "Weakest E-rank hunter nearly dies in a hidden temple and awakens a secret RPG leveling system.",
     "Ongoing power progression, dark anti-hero rise", 8.3,
     "https://cdn.myanimelist.net/images/anime/1926/140799l.jpg"),
    ("tt13616990", "Chainsaw Man", 2022, "Tatsuki Fujimoto", "Kikunosuke Toya, Tomori Kusunoki, Shogo Sakata",
     "Action, Adventure, Horror, Supernatural",
     "Following a betrayal, a young man left for dead is reborn as a powerful devil-human hybrid after merging with his pet devil Pochita and is recruited into Public Safety.",
     "Impoverished teen merges with his chainsaw devil dog after being murdered by debt collectors.",
     "Ongoing chaotic dark action, shocking betrayals", 8.4,
     "https://cdn.myanimelist.net/images/anime/1806/126216l.jpg"),
    ("tt10233448", "Vinland Saga", 2019, "Makoto Yukimura", "Yuto Uemura, Kensho Ono, Akio Otsuka",
     "Action, Adventure, Drama",
     "Young Thorfinn joins the mercenary band of his father's killer Askeladd, seeking revenge through battle before discovering the true meaning of a warrior without a sword.",
     "Icelandic boy witnesses his father murdered by Vikings and swears vengeance on the battlefield.",
     "Bittersweet philosophical redemption, peaceful farming rebirth", 8.8,
     "https://cdn.myanimelist.net/images/anime/1500/103005l.jpg"),
    ("tt0994314", "Code Geass", 2006, "Ichiro Okouchi, Goro Taniguchi", "Jun Fukuyama, Takahiro Sakurai, Ami Koshimizu",
     "Action, Drama, Sci-Fi, Psychological",
     "An exiled prince is given the power of Geass to command anyone to obey him, leading a masked rebellion against the Holy Britannian Empire.",
     "Exiled student gains the hypnotic power of Absolute Obedience during a terrorist ambush.",
     "Complete legendary self-sacrifice, masterplan plot-twist, bittersweet peace", 8.7,
     "https://cdn.myanimelist.net/images/anime/1032/135088l.jpg"),
    ("tt5897304", "Mob Psycho 100", 2016, "ONE", "Setsuo Ito, Takahiro Sakurai, Akio Otsuka",
     "Action, Comedy, Supernatural",
     "A psychic middle school boy tries to live a normal life and keep his growing emotional powers under control while working for a con-artist spirit medium.",
     "Quiet middle schooler with explosive psychic powers works part-time exorcising ghosts.",
     "Complete wholesome growth, happy self-acceptance, uplifting finale", 8.6,
     "https://cdn.myanimelist.net/images/anime/8/80356l.jpg"),
    ("tt12590266", "Cyberpunk: Edgerunners", 2022, "Bartosz Sztybor, Masahiko Otsuka", "KENN, Tomoyo Kurosawa, Hiroki Touchi",
     "Action, Crime, Drama, Sci-Fi",
     "A street kid trying to survive in a technology and body modification-obsessed city of the future chooses to survive by becoming an edgerunner—a mercenary outlaw.",
     "Talented street kid loses his mother in Night City and installs military cyberware.",
     "Dark tragic sacrifice, bittersweet emotional ending, complete", 8.3,
     "https://cdn.myanimelist.net/images/anime/1818/126435l.jpg"),
    ("tt0434706", "Monster", 2004, "Naoki Urasawa", "Hidenobu Kiuchi, Mamiko Noto, Tsutomu Isobe",
     "Crime, Drama, Mystery, Psychological, Thriller",
     "A brilliant Japanese neurosurgeon living in Germany risks his career to save a young boy's life, only to discover years later that the boy grew into a charismatic serial killer.",
     "Top surgeon saves a young boy over the mayor and uncovers a chilling conspiracy years later.",
     "Dark psychological mystery, open-ended philosophical climax, complete", 8.7,
     "https://cdn.myanimelist.net/images/anime/10/18793l.jpg"),
    ("tt3741634", "Tokyo Ghoul", 2014, "Sui Ishida", "Natsuki Hanae, Sora Amamiya, Mamoru Miyano",
     "Action, Drama, Fantasy, Horror, Psychological",
     "A Tokyo college student is attacked by a ghoul, a superpowered human who feeds on human flesh, and survives an emergency organ transplant that turns him into a half-ghoul.",
     "Bookish college student barely survives a date with a monster and becomes a half-ghoul.",
     "Dark tragic transformation, bitter survival battles", 7.7,
     "https://cdn.myanimelist.net/images/anime/1498/134443l.jpg"),
    ("tt5626028", "My Hero Academia", 2016, "Kohei Horikoshi", "Daiki Yamashita, Kenta Miyake, Nobuhiko Okamoto",
     "Action, Adventure, Fantasy",
     "A superhero-loving boy without any powers is determined to enroll in a prestigious hero academy and learn what it really means to be a hero after inheriting One For All.",
     "Powerless boy inherits the quirk of the world's greatest superhero All Might.",
     "Uplifting heroic victory, ongoing final war against villains", 8.2,
     "https://cdn.myanimelist.net/images/anime/10/78745l.jpg"),
    ("tt3398540", "Haikyuu!!", 2014, "Haruichi Furudate", "Ayumu Murase, Kaito Ishikawa, Yoshimasa Hosoya",
     "Comedy, Drama, Sport",
     "Determined to be like the volleyball championship's star player nicknamed 'the small giant', Shoyo joins his school's volleyball club alongside his former rival.",
     "Short energetic middle schooler forms a volleyball duo with a genius setter.",
     "Uplifting teamwork triumph, inspiring sports journey", 8.7,
     "https://cdn.myanimelist.net/images/anime/7/76014l.jpg"),
    ("tt13706020", "Spy x Family", 2022, "Tatsuya Endo", "Takuya Eguchi, Atsumi Tanezaki, Saori Hayami",
     "Action, Comedy",
     "A spy on an undercover mission gets married and adopts a child as part of his cover. His wife and daughter have secrets of their own, and all three must strive to keep together.",
     "Master spy forms a fake family with an assassin wife and a telepathic adopted daughter.",
     "Happy wholesome comedy, ongoing heartwarming missions", 8.3,
     "https://cdn.myanimelist.net/images/anime/1441/122795l.jpg"),
    ("tt21209876", "Frieren: Beyond Journey's End", 2023, "Kanehito Yamada, Tsukasa Abe", "Atsumi Tanezaki, Kana Ichinose, Chiaki Kobayashi",
     "Adventure, Drama, Fantasy",
     "After a ten-year quest alongside the Hero's party to defeat the Demon King, the nearly immortal elf mage Frieren embarks on a new journey to understand human mortality and memories.",
     "Elven mage outlives her former adventuring companions and regrets not knowing them better.",
     "Bittersweet wholesome reflection, ongoing peaceful journey", 8.9,
     "https://cdn.myanimelist.net/images/anime/1015/138006l.jpg"),
    ("tt5311514", "Your Name.", 2016, "Makoto Shinkai", "Ryunosuke Kamiki, Mone Kamishiraishi, Ryo Narita",
     "Animation, Drama, Fantasy, Romance",
     "Two teenagers share a profound, magical connection upon discovering they are swapping bodies across distance and time, racing to prevent a comet disaster.",
     "Tokyo boy and rural girl wake up mysteriously swapping lives in each other's bodies.",
     "Happy emotional reunion, romantic plot-twist, complete movie", 8.4,
     "https://cdn.myanimelist.net/images/anime/5/87048l.jpg"),
    ("tt7441658", "Black Clover", 2017, "Yuki Tabata", "Gakuto Kajiwara, Nobunaga Shimazaki, Kana Yuki",
     "Action, Adventure, Comedy, Fantasy",
     "Asta and Yuno were abandoned together at the same church and have been inseparable since. As children, they promised that they would compete against each other to see who would become the next Emperor Magus.",
     "Magicless loud orphan receives a rare five-leaf clover anti-magic grimoire.",
     "Uplifting underdog triumph, ongoing magic knight battles", 8.2,
     "https://cdn.myanimelist.net/images/anime/2/88336l.jpg")
]

_sync_lock = threading.Lock()
_last_auto_sync = 0.0
_sync_page_cursor = 0
_sync_in_progress = False


def get_conn():
    conn = sqlite3.connect(DB_NAME, timeout=15)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def get_catalog_count() -> int:
    conn = get_conn()
    try:
        row = conn.execute("SELECT COUNT(*) FROM anime_catalog").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def init_db():
    os.makedirs(IMG_CACHE_DIR, exist_ok=True)
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS anime_catalog (
            imdb_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            release_year INTEGER,
            cast_stars TEXT,
            genres TEXT,
            story_plot TEXT,
            starting_hook TEXT,
            ending_tone TEXT,
            imdb_rating REAL,
            poster_url TEXT,
            imdb_url TEXT,
            last_updated TEXT NOT NULL,
            writers TEXT DEFAULT '',
            voice_artists TEXT DEFAULT ''
        )
    """)

    cols = {row[1] for row in cur.execute("PRAGMA table_info(anime_catalog)").fetchall()}
    if "writers" not in cols:
        cur.execute("ALTER TABLE anime_catalog ADD COLUMN writers TEXT DEFAULT ''")
    if "voice_artists" not in cols:
        cur.execute("ALTER TABLE anime_catalog ADD COLUMN voice_artists TEXT DEFAULT ''")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS watchlist (
            imdb_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            added_at TEXT NOT NULL,
            FOREIGN KEY (imdb_id) REFERENCES anime_catalog(imdb_id) ON DELETE CASCADE
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS app_settings (
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS wiki_cache (
            person_key TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            summary TEXT NOT NULL,
            image_url TEXT NOT NULL,
            wiki_url TEXT NOT NULL,
            other_works TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        )
    """)

    cur.execute(
        "INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES ('bg_wallpaper', ?)",
        (DEFAULT_BG_URL,)
    )
    cur.execute(
        "INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES ('bg_brightness', 'bright')"
    )

    today_str = str(date.today())
    for item in CURATED_ANIME:
        imdb_id, title, yr, writers, vas, genres, plot, start_h, end_t, rating, poster = item
        combined_cast = f"{writers}, {vas}".strip(", ")
        cur.execute("""
            INSERT INTO anime_catalog (
                imdb_id, title, release_year, cast_stars, writers, voice_artists,
                genres, story_plot, starting_hook, ending_tone, imdb_rating,
                poster_url, imdb_url, last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(imdb_id) DO UPDATE SET
                poster_url = CASE WHEN anime_catalog.poster_url = '' THEN excluded.poster_url ELSE anime_catalog.poster_url END,
                writers = CASE WHEN anime_catalog.writers = '' THEN excluded.writers ELSE anime_catalog.writers END,
                voice_artists = CASE WHEN anime_catalog.voice_artists = '' THEN excluded.voice_artists ELSE anime_catalog.voice_artists END
        """, (
            imdb_id, title, yr, combined_cast, writers, vas,
            genres, plot, start_h, end_t, rating, poster,
            f"https://www.imdb.com/title/{imdb_id}/", today_str
        ))

    conn.commit()
    conn.close()


def _initials_svg(name: str) -> bytes:
    parts = [p for p in re.findall(r"[A-Za-z0-9]+", name or "A")]
    initials = "".join(p[0].upper() for p in parts[:2]) or "AB"
    hue = sum(ord(c) for c in (name or "A")) % 360
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='160' height='160'>"
        f"<rect width='160' height='160' rx='80' fill='hsl({hue}, 55%, 26%)'/>"
        f"<text x='50%' y='54%' fill='white' font-family='Segoe UI, Arial, sans-serif' "
        f"font-size='54' font-weight='700' text-anchor='middle' dominant-baseline='middle'>{html.escape(initials)}</text>"
        f"</svg>"
    )
    return svg.encode("utf-8")


def _poster_placeholder_svg(label: str) -> bytes:
    safe_lbl = html.escape((label or "ANIMEBOX")[:28])
    hue = sum(ord(c) for c in (label or "A")) % 360
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='400' height='600'>"
        f"<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
        f"<stop offset='0%' stop-color='hsl({hue}, 48%, 16%)'/>"
        f"<stop offset='100%' stop-color='#090d16'/>"
        f"</linearGradient></defs>"
        f"<rect width='400' height='600' fill='url(#g)'/>"
        f"<text x='50%' y='47%' fill='#f8fafc' font-family='Segoe UI, Arial, sans-serif' "
        f"font-size='22' font-weight='700' text-anchor='middle'>{safe_lbl}</text>"
        f"<text x='50%' y='53%' fill='#94a3b8' font-family='Segoe UI, Arial, sans-serif' "
        f"font-size='14' text-anchor='middle'>ANIMEBOX OTT</text>"
        f"</svg>"
    )
    return svg.encode("utf-8")


def _disk_cache_paths(url: str):
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()
    data_path = os.path.join(IMG_CACHE_DIR, f"{h}.bin")
    meta_path = os.path.join(IMG_CACHE_DIR, f"{h}.ctype")
    return data_path, meta_path


def _read_disk_cache(url: str):
    if not url:
        return None, None
    data_path, meta_path = _disk_cache_paths(url)
    if os.path.exists(data_path) and os.path.exists(meta_path):
        try:
            with open(data_path, "rb") as f_bin, open(meta_path, "r", encoding="utf-8") as f_meta:
                data = f_bin.read()
                ctype = f_meta.read().strip() or "image/jpeg"
                if data and len(data) > 200:
                    return data, ctype
        except Exception:
            pass
    return None, None


def _write_disk_cache(url: str, data: bytes, ctype: str):
    if not url or not data or len(data) <= 200:
        return
    data_path, meta_path = _disk_cache_paths(url)
    try:
        with open(data_path, "wb") as f_bin, open(meta_path, "w", encoding="utf-8") as f_meta:
            f_bin.write(data)
            f_meta.write(ctype)
    except Exception:
        pass


def _download_image_bytes(url: str):
    if not url or not url.startswith("http"):
        return None, None
    cached_data, cached_ctype = _read_disk_cache(url)
    if cached_data and cached_ctype:
        return cached_data, cached_ctype

    try:
        parsed_u = urllib.parse.urlparse(url)
        origin = f"{parsed_u.scheme}://{parsed_u.netloc}/" if parsed_u.netloc else "https://myanimelist.net/"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "Referer": origin
            }
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
            data = resp.read()
            if data and len(data) > 200 and ctype.startswith("image/"):
                _write_disk_cache(url, data, ctype)
                return data, ctype
    except Exception:
        pass
    return None, None


def extract_youtube_id(url_or_id: str) -> str:
    val = (url_or_id or "").strip()
    if not val:
        return ""
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", val):
        return val
    try:
        parsed = urllib.parse.urlparse(val)
        host = (parsed.netloc or "").lower()
        if "youtu.be" in host:
            vid = parsed.path.lstrip("/").split("/")[0]
            return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else ""
        if "youtube.com" in host or "youtube-nocookie.com" in host:
            qs = urllib.parse.parse_qs(parsed.query)
            if "v" in qs and re.fullmatch(r"[A-Za-z0-9_-]{11}", qs["v"][0]):
                return qs["v"][0]
            parts = [p for p in parsed.path.split("/") if p]
            for marker in ("embed", "shorts", "live", "v"):
                if marker in parts:
                    idx = parts.index(marker)
                    if idx + 1 < len(parts) and re.fullmatch(r"[A-Za-z0-9_-]{11}", parts[idx + 1]):
                        return parts[idx + 1]
    except Exception:
        pass
    return ""


def _extract_page_thumbnail(page_url: str) -> str:
    try:
        req = urllib.request.Request(
            page_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=4) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "html" not in ctype and "xml" not in ctype:
                return ""
            raw_html = resp.read(250_000).decode("utf-8", errors="ignore")

        patterns = [
            r'<meta[^>]+(?:property|name)=["\']og:image(?::url)?["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image(?::url)?["\']',
            r'<meta[^>]+(?:property|name)=["\']twitter:image(?::src)?["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']twitter:image(?::src)?["\']',
            r'<link[^>]+rel=["\']image_src["\'][^>]+href=["\']([^"\']+)["\']',
        ]
        for pat in patterns:
            m = re.search(pat, raw_html, flags=re.IGNORECASE)
            if m and m.group(1).strip():
                found = html.unescape(m.group(1).strip())
                return urllib.parse.urljoin(page_url, found)
    except Exception:
        pass
    return ""


def resolve_thumbnail_url(source_url: str) -> str:
    src = (source_url or "").strip()
    if not src:
        return ""

    yt_id = extract_youtube_id(src)
    if yt_id:
        max_url = f"https://i.ytimg.com/vi/{yt_id}/maxresdefault.jpg"
        data, _ = _download_image_bytes(max_url)
        if data:
            return max_url
        return f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg"

    if not src.startswith("http"):
        return src

    if re.search(r"\.(jpg|jpeg|png|webp|gif|avif)(\?.*)?$", src, flags=re.IGNORECASE):
        return src

    og_img = _extract_page_thumbnail(src)
    return og_img or src


def fetch_reliable_poster(title_or_url: str) -> str:
    raw = (title_or_url or "").strip()
    if raw.startswith("http") or extract_youtube_id(raw):
        resolved = resolve_thumbnail_url(raw)
        if resolved:
            return resolved

    try:
        gql = json.dumps({
            "query": "query ($s: String) { Media(search: $s, type: ANIME) { coverImage { extraLarge large } } }",
            "variables": {"s": raw}
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://graphql.anilist.co",
            data=gql,
            headers={"Content-Type": "application/json", "User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            cover = (data.get("data", {}).get("Media") or {}).get("coverImage") or {}
            img = cover.get("extraLarge") or cover.get("large")
            if img:
                return img
    except Exception:
        pass

    try:
        q = urllib.parse.quote(raw)
        req = urllib.request.Request(
            f"https://api.jikan.moe/v4/anime?q={q}&limit=1&sfw=true",
            headers={"User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            jdata = json.loads(resp.read().decode("utf-8"))
            items = jdata.get("data", [])
            if items:
                jpg = (items[0].get("images") or {}).get("jpg") or {}
                return jpg.get("large_image_url") or jpg.get("image_url") or FALLBACK_POSTER
    except Exception:
        pass
    return FALLBACK_POSTER


def fetch_jikan_credits(title: str):
    writers_out = []
    vas_out = []
    try:
        q = urllib.parse.quote(title)
        req = urllib.request.Request(
            f"https://api.jikan.moe/v4/anime?q={q}&limit=1&sfw=true",
            headers={"User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            sdata = json.loads(resp.read().decode("utf-8"))
            items = sdata.get("data", [])
            if not items:
                return [], []
            mal_id = items[0].get("mal_id")
            if not mal_id:
                return [], []

        st_req = urllib.request.Request(
            f"https://api.jikan.moe/v4/anime/{mal_id}/staff",
            headers={"User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(st_req, timeout=3) as st_resp:
            st_data = json.loads(st_resp.read().decode("utf-8")).get("data", [])
            for entry in st_data:
                positions = " ".join(entry.get("positions", [])).lower()
                person_name = (entry.get("person") or {}).get("name", "").strip()
                if person_name and any(k in positions for k in ("original creator", "story", "script", "writer", "series composition")):
                    if person_name not in writers_out:
                        writers_out.append(person_name)
                if len(writers_out) >= 4:
                    break

        ch_req = urllib.request.Request(
            f"https://api.jikan.moe/v4/anime/{mal_id}/characters",
            headers={"User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(ch_req, timeout=3) as ch_resp:
            ch_data = json.loads(ch_resp.read().decode("utf-8")).get("data", [])
            for ch in ch_data:
                char_name = (ch.get("character") or {}).get("name", "").strip()
                for va in ch.get("voice_actors", []):
                    if va.get("language") == "Japanese":
                        va_name = (va.get("person") or {}).get("name", "").strip()
                        if va_name:
                            label = f"{va_name} (as {char_name})" if char_name else va_name
                            if label not in vas_out:
                                vas_out.append(label)
                        break
                if len(vas_out) >= 8:
                    break
    except Exception:
        pass
    return writers_out, vas_out


def _clean_person_name(raw_name: str) -> str:
    return re.sub(r"\s*\(.*?\)\s*", "", raw_name or "").strip()


def _jikan_person_portrait(person_name: str) -> str:
    try:
        q = urllib.parse.quote(person_name)
        req = urllib.request.Request(
            f"https://api.jikan.moe/v4/people?q={q}&limit=1",
            headers={"User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8")).get("data", [])
            if data:
                return ((data[0].get("images") or {}).get("jpg") or {}).get("image_url") or ""
    except Exception:
        pass
    return ""


def _extract_other_works(person_name: str, summary_text: str) -> str:
    works = []
    try:
        sq = urllib.parse.quote(f'"{person_name}" anime OR manga OR series OR film')
        url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={sq}&srlimit=6&format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "AnimeBoxOTT/1.4"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data.get("query", {}).get("search", []):
                t = (item.get("title") or "").strip()
                if t and t.lower() != person_name.lower() and "disambiguation" not in t.lower() and t not in works:
                    works.append(t)
                if len(works) >= 5:
                    break
    except Exception:
        pass

    if not works and summary_text:
        for m in re.findall(r'"([^"]{2,45})"', summary_text):
            if m not in works:
                works.append(m)
            if len(works) >= 5:
                break

    return ", ".join(works) if works else "Explore full filmography & bibliography on Wikipedia."


def fetch_wikipedia_person(raw_name: str) -> dict:
    clean_name = _clean_person_name(raw_name)
    key = clean_name.lower()
    if not key:
        return {
            "name": raw_name or "Creator / Artist",
            "summary": "No biography available.",
            "image_url": "",
            "wiki_url": "https://en.wikipedia.org/",
            "other_works": ""
        }

    conn = get_conn()
    cached = conn.execute(
        "SELECT display_name, summary, image_url, wiki_url, other_works FROM wiki_cache WHERE person_key = ?",
        (key,)
    ).fetchone()
    conn.close()
    if cached:
        return {
            "name": cached[0],
            "summary": cached[1],
            "image_url": cached[2],
            "wiki_url": cached[3],
            "other_works": cached[4]
        }

    display_name = clean_name
    summary = f"{clean_name} is credited in anime production or voice acting."
    image_url = ""
    wiki_url = f"https://en.wikipedia.org/wiki/Special:Search/{urllib.parse.quote(clean_name)}"

    search_candidates = [clean_name]
    if "," in clean_name:
        parts = [p.strip() for p in clean_name.split(",", 1)]
        if len(parts) == 2 and parts[1]:
            search_candidates.insert(0, f"{parts[1]} {parts[0]}")

    for cand in search_candidates:
        try:
            slug = urllib.parse.quote(cand.replace(" ", "_"))
            url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
            req = urllib.request.Request(url, headers={"User-Agent": "AnimeBoxOTT/1.4 (https://example.local)"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("type") == "disambiguation":
                    continue
                display_name = data.get("title") or cand
                summary = data.get("extract") or summary
                thumb = (data.get("thumbnail") or {}).get("source") or (data.get("originalimage") or {}).get("source")
                if thumb:
                    image_url = thumb
                wiki_url = ((data.get("content_urls") or {}).get("desktop") or {}).get("page") or (
                    f"https://en.wikipedia.org/wiki/{urllib.parse.quote(display_name.replace(' ', '_'))}"
                )
                break
        except Exception:
            continue

    if not image_url:
        image_url = _jikan_person_portrait(display_name)

    other_works = _extract_other_works(display_name, summary)

    try:
        conn = get_conn()
        conn.execute("""
            INSERT INTO wiki_cache (person_key, display_name, summary, image_url, wiki_url, other_works, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(person_key) DO UPDATE SET
                display_name = excluded.display_name,
                summary = excluded.summary,
                image_url = excluded.image_url,
                wiki_url = excluded.wiki_url,
                other_works = excluded.other_works,
                fetched_at = excluded.fetched_at
        """, (key, display_name, summary, image_url, wiki_url, other_works, str(date.today())))
        conn.commit()
        conn.close()
    except Exception:
        pass

    return {
        "name": display_name,
        "summary": summary,
        "image_url": image_url,
        "wiki_url": wiki_url,
        "other_works": other_works
    }


def fetch_people_parallel(names: list) -> dict:
    results = {}
    unique_names = []
    seen = set()
    for n in names:
        k = _clean_person_name(n).lower()
        if k and k not in seen:
            seen.add(k)
            unique_names.append(n)

    if not unique_names:
        return results

    with ThreadPoolExecutor(max_workers=6) as pool:
        fut_map = {pool.submit(fetch_wikipedia_person, name): name for name in unique_names}
        for fut in as_completed(fut_map, timeout=6):
            orig = fut_map[fut]
            try:
                results[_clean_person_name(orig).lower()] = fut.result(timeout=1)
            except Exception:
                results[_clean_person_name(orig).lower()] = fetch_wikipedia_person(orig)
    return results


def _upsert_anime_records(records: list):
    if not records:
        return 0
    today_str = str(date.today())
    conn = get_conn()
    cur = conn.cursor()
    saved = 0
    for rec in records:
        iid, title, yr, writers, vas, genres, plot, start_h, end_t, rating, poster, web_url = rec
        if not title:
            continue
        combined_cast = f"{writers}, {vas}".strip(", ") or "Anime Voice Cast"
        cur.execute("""
            INSERT INTO anime_catalog (
                imdb_id, title, release_year, cast_stars, writers, voice_artists,
                genres, story_plot, starting_hook, ending_tone, imdb_rating,
                poster_url, imdb_url, last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(imdb_id) DO UPDATE SET
                title = excluded.title,
                release_year = CASE WHEN excluded.release_year > 0 THEN excluded.release_year ELSE anime_catalog.release_year END,
                genres = CASE WHEN excluded.genres != '' THEN excluded.genres ELSE anime_catalog.genres END,
                story_plot = CASE WHEN length(excluded.story_plot) > length(anime_catalog.story_plot) THEN excluded.story_plot ELSE anime_catalog.story_plot END,
                imdb_rating = CASE WHEN excluded.imdb_rating > 0 THEN excluded.imdb_rating ELSE anime_catalog.imdb_rating END,
                poster_url = CASE WHEN excluded.poster_url != '' THEN excluded.poster_url ELSE anime_catalog.poster_url END,
                last_updated = excluded.last_updated
        """, (
            iid, title, yr, combined_cast, writers, vas,
            genres, plot, start_h, end_t, rating,
            poster, web_url, today_str
        ))
        saved += 1
    conn.commit()
    conn.close()
    return saved


def sync_from_jikan_endpoints(page: int = 1) -> int:
    safe_page = max(1, int(page))
    endpoints = [
        f"https://api.jikan.moe/v4/top/anime?page={safe_page}&limit=20&sfw=true",
        f"https://api.jikan.moe/v4/seasons/now?page={safe_page}&limit=20&sfw=true"
    ]
    batch = []
    seen_ids = set()

    for idx, ep in enumerate(endpoints):
        if idx > 0:
            time.sleep(0.5)
        try:
            req = urllib.request.Request(ep, headers={"User-Agent": "AnimeBoxOTT/1.4"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                items = payload.get("data", [])
                if not items and safe_page > 1:
                    fallback_ep = ep.replace(f"page={safe_page}", "page=1")
                    time.sleep(0.5)
                    fb_req = urllib.request.Request(fallback_ep, headers={"User-Agent": "AnimeBoxOTT/1.4"})
                    with urllib.request.urlopen(fb_req, timeout=5) as fb_resp:
                        items = json.loads(fb_resp.read().decode("utf-8")).get("data", [])

                for item in items:
                    mal_id = item.get("mal_id")
                    if not mal_id:
                        continue
                    aid = f"mal_{mal_id}"
                    if aid in seen_ids:
                        continue
                    seen_ids.add(aid)

                    title = item.get("title_english") or item.get("title") or "Unknown Anime"
                    yr = item.get("year") or ((item.get("aired") or {}).get("prop") or {}).get("from", {}).get("year") or 2025
                    genres_list = [g.get("name", "") for g in (item.get("genres") or []) if g.get("name")]
                    themes_list = [t.get("name", "") for t in (item.get("themes") or []) if t.get("name")]
                    genres = ", ".join((genres_list + themes_list)[:4]) or "Action, Adventure, Fantasy"
                    synopsis = (item.get("synopsis") or f"{title} ({yr}) — {genres} anime series.").strip()
                    synopsis = re.sub(r"\s*\[Written by MAL Rewrite\]\s*$", "", synopsis)
                    start_hook = synopsis[:170].rsplit(" ", 1)[0] + "..." if len(synopsis) > 170 else synopsis
                    status = item.get("status") or "Ongoing / Complete"
                    score = float(item.get("score") or 8.2)
                    jpg = ((item.get("images") or {}).get("jpg") or {})
                    poster = jpg.get("large_image_url") or jpg.get("image_url") or ""
                    mal_url = item.get("url") or f"https://myanimelist.net/anime/{mal_id}"

                    batch.append((
                        aid, title, yr, "", "", genres,
                        synopsis, start_hook, status, score, poster, mal_url
                    ))
        except Exception:
            continue

    return _upsert_anime_records(batch)


def sync_from_anilist_trending(page: int = 1) -> int:
    safe_page = max(1, int(page))
    query = """
    query ($page: Int) {
      Page(page: $page, perPage: 20) {
        media(type: ANIME, sort: [TRENDING_DESC, POPULARITY_DESC], isAdult: false) {
          id
          idMal
          title { english romaji }
          seasonYear
          genres
          description(asHtml: false)
          averageScore
          status
          siteUrl
          coverImage { extraLarge large }
        }
      }
    }
    """
    try:
        req = urllib.request.Request(
            "https://graphql.anilist.co",
            data=json.dumps({"query": query, "variables": {"page": safe_page}}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "AnimeBoxOTT/1.4"}
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            media_list = ((data.get("data") or {}).get("Page") or {}).get("media") or []
            batch = []
            for m in media_list:
                mal_id = m.get("idMal")
                aid = f"mal_{mal_id}" if mal_id else f"al_{m.get('id')}"
                t_obj = m.get("title") or {}
                title = t_obj.get("english") or t_obj.get("romaji") or "Unknown Anime"
                yr = m.get("seasonYear") or 2025
                genres = ", ".join((m.get("genres") or [])[:4]) or "Action, Adventure, Fantasy"
                raw_desc = m.get("description") or f"{title} ({yr}) — {genres} series."
                clean_desc = re.sub(r"<[^>]+>", "", raw_desc).strip()
                start_hook = clean_desc[:170].rsplit(" ", 1)[0] + "..." if len(clean_desc) > 170 else clean_desc
                status = (m.get("status") or "RELEASING").replace("_", " ").title()
                avg_score = m.get("averageScore")
                rating = round(float(avg_score) / 10.0, 1) if avg_score else 8.2
                cov = m.get("coverImage") or {}
                poster = cov.get("extraLarge") or cov.get("large") or ""
                site_url = m.get("siteUrl") or f"https://anilist.co/anime/{m.get('id')}"

                batch.append((
                    aid, title, yr, "", "", genres,
                    clean_desc, start_hook, status, rating, poster, site_url
                ))
            return _upsert_anime_records(batch)
    except Exception:
        return 0


def run_automatic_catalog_sync(force: bool = False):
    global _last_auto_sync, _sync_page_cursor, _sync_in_progress
    now = time.time()
    if not force and (now - _last_auto_sync) < AUTO_SYNC_INTERVAL_SEC:
        return
    if not _sync_lock.acquire(blocking=False):
        return
    _sync_in_progress = True
    try:
        page_to_fetch = (_sync_page_cursor % MAX_SYNC_PAGES) + 1
        _sync_page_cursor += 1
        _last_auto_sync = time.time()

        count_al = sync_from_anilist_trending(page=page_to_fetch)
        count_jk = sync_from_jikan_endpoints(page=page_to_fetch)
        total = count_al + count_jk
        if total > 0:
            conn = get_conn()
            rows = conn.execute("SELECT poster_url FROM anime_catalog WHERE poster_url != '' LIMIT 30").fetchall()
            conn.close()
            urls = [r[0] for r in rows if r[0].startswith("http")]
            if urls:
                with ThreadPoolExecutor(max_workers=6) as pool:
                    for u in urls:
                        pool.submit(_download_image_bytes, u)
    finally:
        _sync_in_progress = False
        _sync_lock.release()


def trigger_background_sync(force: bool = True):
    threading.Thread(target=lambda: run_automatic_catalog_sync(force=force), daemon=True).start()


def start_background_scheduler():
    def _worker():
        time.sleep(1.5)
        run_automatic_catalog_sync(force=True)
        while True:
            time.sleep(max(10, SCHEDULER_POLL_SEC))
            run_automatic_catalog_sync(force=False)

    t = threading.Thread(target=_worker, daemon=True)
    t.start()


def fetch_imdb_live(query: str) -> int:
    clean = re.sub(r"[^a-zA-Z0-9 ]", "", (query or "").strip().lower())
    if not clean:
        return 0
    url = f"https://v3.sg.media-imdb.com/suggestion/{clean[0]}/{urllib.parse.quote(clean)}.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        batch = []
        for d in data.get("d", [])[:4]:
            iid = d.get("id", "")
            if not iid.startswith("tt"):
                continue
            title = d.get("l") or "Unknown"
            yr = d.get("y") or 2024
            stars = d.get("s") or "Anime Voice Cast"
            poster = fetch_reliable_poster(title)
            plot = f"{title} ({yr}) starring {stars}. Live IMDb Catalog Entry."
            batch.append((
                iid, title, yr, "", stars,
                "Action, Adventure, Fantasy", plot, plot,
                "Complete / Ongoing IMDb Series", 8.1,
                poster, f"https://www.imdb.com/title/{iid}/"
            ))
        return _upsert_anime_records(batch)
    except Exception:
        return 0


STOPWORDS = {"the", "and", "to", "of", "a", "in", "is", "for", "with", "on", "as", "by", "at", "from", "an", "that", "his", "her"}


def tokenize(text: str):
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in STOPWORDS and len(w) > 2]


def cosine_sim(a: str, b: str) -> float:
    ta, tb = tokenize(a), tokenize(b)
    if not ta or not tb:
        return 0.0
    ca, cb = Counter(ta), Counter(tb)
    common = set(ca.keys()) & set(cb.keys())
    dot = sum(ca[w] * cb[w] for w in common)
    denom = math.sqrt(sum(v * v for v in ca.values())) * math.sqrt(sum(v * v for v in cb.values()))
    return dot / denom if denom else 0.0


def jaccard_sim(cat_a: str, cat_b: str) -> float:
    sa = {x.strip().lower() for x in (cat_a or "").split(",") if x.strip()}
    sb = {x.strip().lower() for x in (cat_b or "").split(",") if x.strip()}
    if not sa:
        return 0.5
    if not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def get_similar_shows(target_row, all_rows, limit=4):
    scored = []
    for r in all_rows:
        if r[0] == target_row[0]:
            continue
        g_sim = jaccard_sim(target_row[4], r[4])
        s_sim = cosine_sim(
            f"{target_row[5]} {target_row[6]} {target_row[7]}",
            f"{r[5]} {r[6]} {r[7]}"
        )
        pct = round(((0.45 * g_sim) + (0.55 * s_sim)) * 100, 1)
        scored.append((pct, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[:limit]


CSS_TEMPLATE = """
:root {{
    --accent: {accent};
    --secondary: {secondary};
    --card-min: {card_min};
    --poster-h: {poster_h};
    --list-poster-w: {list_poster_w};
    --title-sz: {title_sz};
    --text-sz: {text_sz};
    --meta-sz: {meta_sz};
    --btn-pad: {btn_pad};
    --btn-sz: {btn_sz};
    --icon-gap: {icon_gap};
    --grid-gap: {grid_gap};
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, sans-serif; }}
body {{ {bg_css} color: #f8fafc; min-height: 100vh; }}
.navbar {{
    position: sticky; top: 0; z-index: 100;
    display: flex; justify-content: space-between; align-items: center;
    flex-wrap: wrap; gap: 12px; padding: 14px 28px;
    background: rgba(9, 11, 18, 0.90); backdrop-filter: blur(14px);
    border-bottom: 1px solid rgba(255,255,255,0.12);
}}
.brand {{ font-size: 1.65rem; font-weight: 900; letter-spacing: 1.5px; text-decoration: none; color: #ffffff; }}
.brand span {{ color: var(--accent); }}
.nav-right {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
.top-search-btn {{
    background: var(--accent); color: #ffffff; border: none;
    padding: 8px 18px; border-radius: 999px; font-weight: 700; cursor: pointer; font-size: 0.9rem;
}}
.custom-toggle {{
    background: rgba(15,23,42,0.75); border: 1px solid var(--secondary);
    color: var(--secondary); padding: 7px 14px; border-radius: 999px; font-weight: 700; cursor: pointer;
}}
.add-toggle {{
    background: rgba(22, 163, 74, 0.25); border: 1px solid #4ade80;
    color: #4ade80; padding: 7px 14px; border-radius: 999px; font-weight: 700; cursor: pointer;
}}
.customizer-panel {{
    display: none; position: fixed; top: 68px; right: 28px; width: 340px; max-height: 85vh; overflow-y: auto;
    background: rgba(13, 17, 28, 0.96); border: 1px solid var(--accent);
    border-radius: 14px; padding: 18px; z-index: 200; box-shadow: 0 15px 40px rgba(0,0,0,0.85);
}}
.customizer-panel.open {{ display: block; }}
.add-modal {{
    display: none; background: rgba(13, 17, 28, 0.94); border: 1px solid #4ade80;
    border-radius: 14px; padding: 20px; margin-bottom: 22px; box-shadow: 0 12px 35px rgba(0,0,0,0.75);
}}
.add-modal.open {{ display: block; }}
.add-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 12px;
}}
.add-grid input, .add-grid textarea {{
    width: 100%; padding: 9px 11px; border-radius: 8px;
    border: 1px solid #334155; background: #0b0f19; color: #ffffff; font-size: 0.86rem;
}}
.cust-row {{ margin-bottom: 12px; font-size: 0.85rem; }}
.cust-btns {{ display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px; }}
.cust-btns a {{
    text-decoration: none; color: #e2e8f0; background: #1e293b;
    padding: 5px 10px; border-radius: 6px; font-size: 0.8rem; border: 1px solid #334155;
}}
.cust-btns a.active {{ border-color: var(--accent); background: var(--accent); color: #ffffff; font-weight: 700; }}
.container {{ max-width: 1400px; margin: 0 auto; padding: 22px 26px; }}
.story-studio {{
    display: none;
    background: rgba(15, 20, 34, 0.88); backdrop-filter: blur(12px);
    border: 1px solid rgba(255,255,255,0.18); border-left: 5px solid var(--accent);
    border-radius: 14px; padding: 18px 22px; margin-bottom: 22px;
}}
.story-studio.open {{ display: block; }}
.studio-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 12px; margin-top: 12px;
}}
.studio-grid input, .studio-grid select {{
    width: 100%; padding: 10px 12px; border-radius: 8px;
    border: 1px solid #475569; background: rgba(11, 15, 25, 0.9); color: #ffffff; font-size: 0.88rem;
}}
.studio-actions {{ display: flex; gap: 10px; margin-top: 12px; flex-wrap: wrap; align-items: center; }}
.watchlist-bar {{
    display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
    background: rgba(15, 20, 34, 0.78); backdrop-filter: blur(8px);
    padding: 10px 16px; border-radius: 10px;
    margin-bottom: 20px; border: 1px solid rgba(255,255,255,0.12);
}}
.wl-chip {{
    background: #1e293b; border: 1px solid var(--secondary);
    padding: 4px 10px; border-radius: 999px; font-size: 0.82rem; display: inline-flex; gap: 8px;
}}
.wl-chip a {{ color: #ffffff; text-decoration: none; }}
.similar-panel {{
    background: rgba(13, 20, 36, 0.92); border: 1px solid var(--secondary);
    border-radius: 14px; padding: 18px; margin-bottom: 24px;
}}
.sim-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; margin-top: 14px; }}
.sim-item {{ display: flex; gap: 12px; background: #0b0f19; padding: 10px; border-radius: 10px; border: 1px solid #1e293b; }}
.sim-item img {{ width: 64px; height: 92px; object-fit: cover; border-radius: 6px; cursor: zoom-in; }}
.ott-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(var(--card-min), 1fr)); gap: var(--grid-gap); }}
.ott-grid.list-mode {{ grid-template-columns: 1fr; }}
.ott-card {{
    background: rgba(15, 19, 32, 0.82); backdrop-filter: blur(10px);
    border: 1px solid rgba(255,255,255,0.14); border-radius: 14px;
    overflow: hidden; display: flex; flex-direction: column; transition: transform 0.2s, border-color 0.2s;
}}
.ott-card:hover {{ transform: translateY(-4px); border-color: var(--accent); }}
.ott-card.list-card {{ flex-direction: row; }}
.poster-wrap {{ position: relative; height: var(--poster-h); background: #090d16; overflow: hidden; }}
.list-card .poster-wrap {{ width: var(--list-poster-w); height: auto; flex-shrink: 0; }}
.poster-wrap img {{ width: 100%; height: 100%; object-fit: cover; display: block; cursor: zoom-in; }}
.badge-imdb {{
    position: absolute; top: 10px; left: 10px; background: #f5c518; color: #000000;
    font-weight: 800; padding: 3px 8px; border-radius: 5px; font-size: 0.78rem; pointer-events: none;
}}
.badge-match {{
    position: absolute; top: 10px; right: 10px; background: var(--accent); color: #ffffff;
    font-weight: 800; padding: 3px 8px; border-radius: 5px; font-size: 0.78rem; pointer-events: none;
}}
.badge-accent {{ background: var(--accent); color: #ffffff; padding: 2px 6px; border-radius: 4px; font-size: 0.75rem; }}
.card-body {{ padding: 16px; display: flex; flex-direction: column; flex: 1; }}
.card-title {{ font-size: var(--title-sz); font-weight: 800; margin-bottom: 4px; }}
.card-title a {{ color: #ffffff; text-decoration: none; }}
.card-title a:hover {{ color: var(--secondary); }}
.card-title .yr {{ color: #cbd5e1; font-weight: 500; font-size: 0.88em; }}
.card-genres {{ color: var(--secondary); font-size: var(--meta-sz); font-weight: 600; margin-bottom: 8px; }}
.card-plot {{ color: #e2e8f0; font-size: var(--text-sz); line-height: 1.45; margin-bottom: 10px; }}
.story-meta {{
    background: rgba(9, 13, 22, 0.78); padding: 8px 10px; border-radius: 8px;
    font-size: var(--meta-sz); color: #cbd5e1; margin-bottom: 12px; line-height: 1.4;
}}
.card-actions {{ display: flex; flex-wrap: wrap; gap: var(--icon-gap); margin-top: auto; align-items: center; }}
.btn-primary {{ background: #f5c518; color: #000000; text-decoration: none; padding: var(--btn-pad); border-radius: 6px; font-weight: 800; font-size: var(--btn-sz); }}
.btn-watch {{ background: var(--accent); color: #ffffff; text-decoration: none; padding: var(--btn-pad); border-radius: 6px; font-weight: 700; font-size: var(--btn-sz); }}
.btn-outline {{ background: rgba(15,23,42,0.6); border: 1px solid #64748b; color: #f1f5f9; text-decoration: none; padding: var(--btn-pad); border-radius: 6px; font-size: var(--btn-sz); }}
.btn-outline:hover {{ border-color: var(--secondary); color: var(--secondary); }}
.btn-saved {{ background: #065f46; color: #a7f3d0; padding: var(--btn-pad); border-radius: 6px; font-size: var(--btn-sz); font-weight: 700; }}
.link-mini {{ color: var(--secondary); font-size: 0.78rem; text-decoration: none; }}

.detail-screen {{
    background: rgba(12, 17, 30, 0.93); backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,0.16); border-top: 4px solid var(--accent);
    border-radius: 16px; padding: 24px; margin-bottom: 24px; box-shadow: 0 20px 45px rgba(0,0,0,0.65);
}}
.detail-hero {{ display: grid; grid-template-columns: minmax(220px, 290px) 1fr; gap: 24px; }}
@media (max-width: 760px) {{ .detail-hero {{ grid-template-columns: 1fr; }} }}
.detail-poster {{ width: 100%; max-height: 430px; object-fit: cover; border-radius: 12px; border: 1px solid rgba(255,255,255,0.15); cursor: zoom-in; }}
.people-section {{ margin-top: 24px; padding-top: 20px; border-top: 1px solid rgba(255,255,255,0.12); }}
.people-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 14px; margin-top: 12px; }}
.person-card {{
    background: rgba(9, 13, 24, 0.9); border: 1px solid #334155; border-radius: 12px;
    padding: 10px; text-align: center; transition: transform 0.2s, border-color 0.2s;
}}
.person-card:hover {{ transform: translateY(-3px); border-color: var(--secondary); }}
.person-card a {{ text-decoration: none; color: #f8fafc; display: block; }}
.person-avatar {{
    width: 84px; height: 84px; border-radius: 50%; object-fit: cover; object-position: top;
    margin: 0 auto 8px auto; display: block; border: 2px solid var(--secondary); background: #1e293b; cursor: zoom-in;
}}
.person-role {{ font-size: 0.72rem; color: var(--secondary); font-weight: 700; text-transform: uppercase; margin-top: 3px; }}
.wiki-box {{
    margin-top: 20px; background: rgba(15, 25, 45, 0.95); border: 1px solid var(--secondary);
    border-radius: 14px; padding: 18px; display: flex; gap: 18px; flex-wrap: wrap; align-items: flex-start;
}}
.wiki-portrait {{ width: 112px; height: 112px; border-radius: 12px; object-fit: cover; object-position: top; border: 2px solid var(--accent); flex-shrink: 0; cursor: zoom-in; }}

.lightbox-overlay {{
    display: none; position: fixed; inset: 0; z-index: 9999;
    background: rgba(3, 6, 12, 0.94); backdrop-filter: blur(10px);
    align-items: center; justify-content: center; flex-direction: column; padding: 20px;
}}
.lightbox-overlay.open {{ display: flex; }}
.lightbox-img {{
    max-width: 92vw; max-height: 82vh; object-fit: contain;
    border-radius: 12px; box-shadow: 0 24px 60px rgba(0,0,0,0.85);
    border: 1px solid rgba(255,255,255,0.18);
}}
.lightbox-caption {{
    margin-top: 12px; color: #f8fafc; font-weight: 700; font-size: 1rem; text-align: center;
}}
.lightbox-close {{
    position: fixed; top: 18px; right: 24px; background: rgba(15,23,42,0.9);
    color: #fff; border: 1px solid #64748b; border-radius: 999px;
    padding: 8px 16px; font-size: 0.9rem; font-weight: 700; cursor: pointer;
}}
.lightbox-close:hover {{ border-color: var(--accent); color: var(--accent); }}
"""


class AnimeBoxHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def is_admin(self) -> bool:
        cookie_header = self.headers.get("Cookie", "")
        if not cookie_header:
            return False
        try:
            c = cookies.SimpleCookie()
            c.load(cookie_header)
            return "animebox_admin" in c and c["animebox_admin"].value == ADMIN_TOKEN
        except Exception:
            return False

    def redirect(self, location: str, set_cookie: str = None):
        self.send_response(303)
        if set_cookie:
            self.send_header("Set-Cookie", set_cookie)
        self.send_header("Location", location)
        self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8", errors="ignore")
        form = urllib.parse.parse_qs(body)

        if parsed.path == "/admin_login":
            pwd = form.get("password", [""])[0]
            if pwd == ADMIN_PASSWORD:
                self.redirect("/?msg=admin_ok", f"animebox_admin={ADMIN_TOKEN}; Path=/; HttpOnly; SameSite=Lax")
            else:
                self.redirect("/?msg=admin_fail")
            return

        if parsed.path == "/admin_logout":
            self.redirect("/?msg=logged_out", "animebox_admin=; Path=/; Max-Age=0; SameSite=Lax")
            return

        if parsed.path == "/admin_bg":
            if not self.is_admin():
                self.redirect("/?msg=unauthorized")
                return
            preset_url = form.get("preset_bg", [""])[0].strip()
            custom_url = form.get("custom_bg", [""])[0].strip()
            brightness = form.get("bg_brightness", ["bright"])[0].strip()
            raw_bg = custom_url if custom_url else preset_url
            final_bg = resolve_thumbnail_url(raw_bg) if raw_bg and raw_bg != "NONE" else raw_bg

            conn = get_conn()
            if final_bg:
                conn.execute(
                    "INSERT INTO app_settings (setting_key, setting_value) VALUES ('bg_wallpaper', ?) "
                    "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
                    (final_bg,)
                )
            if brightness in ("bright", "balanced", "dark"):
                conn.execute(
                    "INSERT INTO app_settings (setting_key, setting_value) VALUES ('bg_brightness', ?) "
                    "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
                    (brightness,)
                )
            conn.commit()
            conn.close()
            self.redirect("/?msg=bg_updated")
            return

        if parsed.path == "/add_anime":
            title = form.get("title", [""])[0].strip()
            if title:
                raw_id = form.get("imdb_id", [""])[0].strip()
                imdb_id = raw_id if raw_id else f"custom_{int(datetime.now().timestamp())}"
                try:
                    year = int(form.get("year", ["2025"])[0] or 2025)
                except ValueError:
                    year = 2025
                try:
                    rating = float(form.get("rating", ["8.5"])[0] or 8.5)
                except ValueError:
                    rating = 8.5

                genres = form.get("genres", ["Action, Adventure"])[0].strip() or "Action, Adventure"
                writers = form.get("writers", [""])[0].strip()
                vas = form.get("voice_artists", form.get("cast", ["Voice Cast"]))[0].strip() or "Voice Cast"
                start_hook = form.get("start_hook", [""])[0].strip() or f"Opening arc of {title}."
                story_plot = form.get("story_plot", [""])[0].strip() or f"{title} ({year}) — {genres} series."
                ending_tone = form.get("ending_tone", [""])[0].strip() or "Complete / Ongoing"
                raw_poster = form.get("poster_url", [""])[0].strip()
                poster_url = resolve_thumbnail_url(raw_poster) if raw_poster else fetch_reliable_poster(title)
                web_link = form.get("web_link", [""])[0].strip() or (
                    f"https://www.imdb.com/title/{imdb_id}/" if imdb_id.startswith("tt")
                    else f"https://www.crunchyroll.com/search?q={urllib.parse.quote(title)}"
                )

                _upsert_anime_records([(
                    imdb_id, title, year, writers, vas, genres,
                    story_plot, start_hook, ending_tone, rating, poster_url, web_link
                )])
                self.redirect("/?msg=anime_added")
            else:
                self.redirect("/")
            return

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        admin_logged_in = self.is_admin()

        # Live JSON endpoint for continuous background sync & UI polling
        if parsed.path == "/api/sync":
            should_trigger = params.get("trigger", ["0"])[0] == "1"
            if should_trigger:
                trigger_background_sync(force=True)
            payload = json.dumps({
                "ok": True,
                "count": get_catalog_count(),
                "syncing": _sync_in_progress,
                "next_page": (_sync_page_cursor % MAX_SYNC_PAGES) + 1,
                "interval_sec": AUTO_SYNC_INTERVAL_SEC,
                "last_sync": _last_auto_sync
            }).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return

        # Google Search Console HTML file verification endpoint
        if GOOGLE_VERIFICATION_FILE and parsed.path.lstrip("/") == GOOGLE_VERIFICATION_FILE:
            token_name = os.path.splitext(GOOGLE_VERIFICATION_FILE)[0]
            body = f"google-site-verification: {token_name}.html\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(body)
            return

        # robots.txt for search engine crawlers
        if parsed.path == "/robots.txt":
            robots_txt = (
                "User-agent: *\n"
                "Allow: /\n"
                f"Sitemap: {SITE_BASE_URL}/sitemap.xml\n"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(robots_txt)
            return

        # sitemap.xml for search engine discovery
        if parsed.path == "/sitemap.xml":
            conn = get_conn()
            rows = conn.execute("SELECT imdb_id, last_updated FROM anime_catalog ORDER BY rowid DESC LIMIT 100").fetchall()
            conn.close()
            today_iso = str(date.today())
            urls_xml = [
                f"  <url><loc>{html.escape(SITE_BASE_URL)}/</loc><lastmod>{today_iso}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>"
            ]
            for iid, upd in rows:
                loc = f"{SITE_BASE_URL}/?detail={urllib.parse.quote(iid)}"
                lastmod = upd if upd else today_iso
                urls_xml.append(
                    f"  <url><loc>{html.escape(loc)}</loc><lastmod>{html.escape(lastmod)}</lastmod><changefreq>weekly</changefreq><priority>0.7</priority></url>"
                )
            xml_bytes = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(urls_xml)
                + "\n</urlset>\n"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/xml; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.end_headers()
            self.wfile.write(xml_bytes)
            return

        if parsed.path == "/avatar":
            raw_name = params.get("name", [""])[0].strip()
            clean_name = _clean_person_name(raw_name)
            key = clean_name.lower()
            img_bytes, ctype = None, None

            if key:
                conn = get_conn()
                row = conn.execute("SELECT image_url FROM wiki_cache WHERE person_key = ?", (key,)).fetchone()
                conn.close()
                img_url = row[0] if row and row[0] else ""
                if img_url:
                    img_bytes, ctype = _download_image_bytes(img_url)
                if not img_bytes:
                    info = fetch_wikipedia_person(clean_name)
                    if info.get("image_url"):
                        img_bytes, ctype = _download_image_bytes(info["image_url"])

            self.send_response(200)
            self.send_header("Cache-Control", "public, max-age=604800")
            if img_bytes and ctype:
                self.send_header("Content-Type", ctype)
                self.end_headers()
                self.wfile.write(img_bytes)
            else:
                self.send_header("Content-Type", "image/svg+xml")
                self.end_headers()
                self.wfile.write(_initials_svg(clean_name or raw_name))
            return

        if parsed.path == "/poster":
            iid = params.get("id", [""])[0].strip()
            title_q = params.get("title", [""])[0].strip()
            img_bytes, ctype = None, None

            if iid:
                c_get = get_conn()
                prow = c_get.execute("SELECT poster_url FROM anime_catalog WHERE imdb_id = ?", (iid,)).fetchone()
                c_get.close()
                if prow and prow[0]:
                    resolved_url = resolve_thumbnail_url(prow[0])
                    img_bytes, ctype = _download_image_bytes(resolved_url)
                    if resolved_url and resolved_url != prow[0] and resolved_url.startswith("http"):
                        c_upd = get_conn()
                        c_upd.execute("UPDATE anime_catalog SET poster_url = ? WHERE imdb_id = ?", (resolved_url, iid))
                        c_upd.commit()
                        c_upd.close()

            if not img_bytes and title_q:
                fresh_url = fetch_reliable_poster(title_q)
                if fresh_url.startswith("http"):
                    img_bytes, ctype = _download_image_bytes(fresh_url)
                    if img_bytes and iid:
                        c_upd = get_conn()
                        c_upd.execute("UPDATE anime_catalog SET poster_url = ? WHERE imdb_id = ?", (fresh_url, iid))
                        c_upd.commit()
                        c_upd.close()

            self.send_response(200)
            self.send_header("Cache-Control", "public, max-age=604800")
            if img_bytes and ctype:
                self.send_header("Content-Type", ctype)
                self.end_headers()
                self.wfile.write(img_bytes)
            else:
                self.send_header("Content-Type", "image/svg+xml")
                self.end_headers()
                self.wfile.write(_poster_placeholder_svg(title_q or iid or "ANIMEBOX"))
            return

        q_name = params.get("q", [""])[0].strip()
        q_cat = params.get("cat", [""])[0].strip()
        q_start = params.get("start", [""])[0].strip()
        q_plot = params.get("plot", [""])[0].strip()
        q_end = params.get("end", [""])[0].strip()
        detail_id = params.get("detail", [""])[0].strip()
        person_q = params.get("person", [""])[0].strip()
        sim_id = params.get("similar", [""])[0].strip()
        add_wl = params.get("add_wl", [""])[0].strip()
        del_wl = params.get("del_wl", [""])[0].strip()
        del_anime = params.get("del_anime", [""])[0].strip()
        sync_now = params.get("sync", [""])[0].strip()
        msg_code = params.get("msg", [""])[0].strip()

        theme = params.get("theme", ["crimson"])[0]
        view_mode = params.get("view", ["grid"])[0]
        card_sz = params.get("sz", ["medium"])[0]
        icon_sp = params.get("sp", ["normal"])[0]

        ui_qs = f"theme={theme}&view={view_mode}&sz={card_sz}&sp={icon_sp}"

        if sync_now == "1":
            trigger_background_sync(force=True)
            msg_code = msg_code or "sync_started"

        conn = get_conn()
        cur = conn.cursor()

        if del_anime and admin_logged_in:
            cur.execute("DELETE FROM anime_catalog WHERE imdb_id = ?", (del_anime,))
            conn.commit()

        if add_wl:
            row = cur.execute("SELECT title FROM anime_catalog WHERE imdb_id = ?", (add_wl,)).fetchone()
            if row:
                cur.execute(
                    "INSERT OR IGNORE INTO watchlist (imdb_id, title, added_at) VALUES (?, ?, ?)",
                    (add_wl, row[0], datetime.now().strftime("%Y-%m-%d %H:%M"))
                )
                conn.commit()

        if del_wl:
            cur.execute("DELETE FROM watchlist WHERE imdb_id = ?", (del_wl,))
            conn.commit()

        bg_row = cur.execute("SELECT setting_value FROM app_settings WHERE setting_key = 'bg_wallpaper'").fetchone()
        active_bg_url = bg_row[0] if bg_row else DEFAULT_BG_URL

        br_row = cur.execute("SELECT setting_value FROM app_settings WHERE setting_key = 'bg_brightness'").fetchone()
        active_brightness = br_row[0] if br_row else "bright"

        all_rows = cur.execute("SELECT * FROM anime_catalog ORDER BY rowid DESC").fetchall()
        wl_rows = cur.execute("""
            SELECT w.imdb_id, w.title, a.imdb_rating, a.imdb_url
            FROM watchlist w JOIN anime_catalog a ON w.imdb_id = a.imdb_id
        """).fetchall()
        wl_ids = {w[0] for w in wl_rows}

        if q_name:
            local_match = any(q_name.lower() in (r[1] or "").lower() for r in all_rows)
            if not local_match:
                fetch_imdb_live(q_name)
                all_rows = cur.execute("SELECT * FROM anime_catalog ORDER BY rowid DESC").fetchall()

        detail_html = ""
        page_title = "ANIMEBOX OTT — Customizable Anime Streaming Hub"
        meta_desc = "Discover, filter, and track anime by story premise, genre, creators, and voice artists on ANIMEBOX OTT."
        canonical_url = f"{SITE_BASE_URL}/"

        if detail_id:
            d_row = next((x for x in all_rows if x[0] == detail_id), None)
            if d_row:
                d_iid, d_title, d_yr, d_stars, d_genres, d_plot, d_start, d_end, d_rating, d_poster, d_imdb, d_upd = (
                    d_row[0], d_row[1], d_row[2], d_row[3], d_row[4], d_row[5],
                    d_row[6], d_row[7], d_row[8], d_row[9], d_row[10], d_row[11]
                )
                page_title = f"{d_title} ({d_yr}) — ANIMEBOX OTT"
                meta_desc = (d_plot or meta_desc)[:160]
                canonical_url = f"{SITE_BASE_URL}/?detail={urllib.parse.quote(d_iid)}"

                d_writers = (d_row[12] if len(d_row) > 12 and d_row[12] else "").strip()
                d_vas = (d_row[13] if len(d_row) > 13 and d_row[13] else "").strip()

                if not d_writers or not d_vas:
                    api_w, api_v = fetch_jikan_credits(d_title)
                    if not d_writers and api_w:
                        d_writers = ", ".join(api_w)
                    if not d_vas and api_v:
                        d_vas = ", ".join(api_v)
                    if not d_vas and d_stars and d_stars != "Anime Voice Cast":
                        d_vas = d_stars
                    cur.execute(
                        "UPDATE anime_catalog SET writers = ?, voice_artists = ? WHERE imdb_id = ?",
                        (d_writers, d_vas, d_iid)
                    )
                    conn.commit()

                writer_list = [w.strip() for w in d_writers.split(",") if w.strip()]
                va_list = [v.strip() for v in d_vas.split(",") if v.strip()]
                profiles_map = fetch_people_parallel(writer_list + va_list)

                person_cards = []
                for w_name in writer_list:
                    p_link = f"?detail={urllib.parse.quote(d_iid)}&person={urllib.parse.quote(w_name)}&{ui_qs}"
                    av_src = f"/avatar?name={urllib.parse.quote(_clean_person_name(w_name))}"
                    fb_svg = "data:image/svg+xml;utf8," + urllib.parse.quote(_initials_svg(w_name).decode("utf-8"))
                    person_cards.append(f"""
                    <div class="person-card">
                        <img class="person-avatar" src="{av_src}" onerror="this.onerror=null;this.src='{fb_svg}';" alt="{html.escape(w_name)}" data-caption="{html.escape(w_name)} — Writer / Creator">
                        <a href="{p_link}" title="Tap name for Wikipedia bio &amp; other works">
                            <div style="font-weight:700;font-size:0.86rem;">{html.escape(w_name)}</div>
                            <div class="person-role">Writer / Creator</div>
                        </a>
                    </div>
                    """)

                for v_name in va_list:
                    p_link = f"?detail={urllib.parse.quote(d_iid)}&person={urllib.parse.quote(v_name)}&{ui_qs}"
                    av_src = f"/avatar?name={urllib.parse.quote(_clean_person_name(v_name))}"
                    fb_svg = "data:image/svg+xml;utf8," + urllib.parse.quote(_initials_svg(v_name).decode("utf-8"))
                    person_cards.append(f"""
                    <div class="person-card">
                        <img class="person-avatar" src="{av_src}" onerror="this.onerror=null;this.src='{fb_svg}';" alt="{html.escape(v_name)}" data-caption="{html.escape(v_name)} — Voice Artist">
                        <a href="{p_link}" title="Tap name for Wikipedia bio &amp; other works">
                            <div style="font-weight:700;font-size:0.86rem;">{html.escape(v_name)}</div>
                            <div class="person-role">Voice Artist</div>
                        </a>
                    </div>
                    """)

                wiki_detail_box = ""
                if person_q:
                    p_data = profiles_map.get(_clean_person_name(person_q).lower()) or fetch_wikipedia_person(person_q)
                    p_portrait = f"/avatar?name={urllib.parse.quote(_clean_person_name(person_q))}"
                    p_fb_svg = "data:image/svg+xml;utf8," + urllib.parse.quote(_initials_svg(p_data["name"]).decode("utf-8"))
                    wiki_detail_box = f"""
                    <div class="wiki-box">
                        <img class="wiki-portrait" src="{p_portrait}" onerror="this.onerror=null;this.src='{p_fb_svg}';" alt="{html.escape(p_data['name'])}" data-caption="{html.escape(p_data['name'])}">
                        <div style="flex:1;min-width:240px;">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                                <h4 style="color:var(--secondary);font-size:1.1rem;">{html.escape(p_data['name'])} — Wikipedia Profile</h4>
                                <a href="?detail={urllib.parse.quote(d_iid)}&{ui_qs}" class="btn-outline">Close Bio</a>
                            </div>
                            <p style="margin-top:8px;font-size:0.88rem;line-height:1.5;color:#e2e8f0;">{html.escape(p_data['summary'])}</p>
                            <div style="margin-top:10px;font-size:0.84rem;color:#cbd5e1;">
                                <b>Other Notable Creations / Works:</b> {html.escape(p_data['other_works'])}
                            </div>
                            <div style="margin-top:12px;">
                                <a href="{html.escape(p_data['wiki_url'])}" target="_blank" class="btn-primary">Open Full Wikipedia Page</a>
                            </div>
                        </div>
                    </div>
                    """

                qt = urllib.parse.quote(d_title)
                d_poster_src = f"/poster?id={urllib.parse.quote(d_iid)}&title={qt}"
                d_wl_btn = (
                    '<span class="btn-saved">Saved in Watchlist</span>'
                    if d_iid in wl_ids else
                    f'<a class="btn-outline" href="?detail={urllib.parse.quote(d_iid)}&add_wl={urllib.parse.quote(d_iid)}&{ui_qs}">+ Watchlist</a>'
                )

                detail_html = f"""
                <div class="detail-screen">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;flex-wrap:wrap;gap:8px;">
                        <span class="badge-accent">FULL ANIME DOSSIER</span>
                        <a href="/?{ui_qs}" class="btn-outline">Back to All Anime</a>
                    </div>
                    <div class="detail-hero">
                        <img class="detail-poster" src="{d_poster_src}" alt="{html.escape(d_title)}" data-caption="{html.escape(d_title)} ({d_yr})">
                        <div>
                            <h2 style="font-size:1.8rem;font-weight:900;">{html.escape(d_title)} <span style="color:#94a3b8;font-size:1.1rem;">({d_yr})</span></h2>
                            <div style="margin:8px 0 12px 0;display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
                                <span class="badge-imdb" style="position:static;">Score {d_rating}</span>
                                <span style="color:var(--secondary);font-weight:700;">{html.escape(d_genres)}</span>
                            </div>
                            <p style="line-height:1.55;color:#e2e8f0;margin-bottom:14px;">{html.escape(d_plot)}</p>
                            <div class="story-meta" style="margin-bottom:16px;">
                                <div><b>Starting Hook:</b> {html.escape(d_start)}</div>
                                <div><b>Ending Tone:</b> {html.escape(d_end)}</div>
                                <div><b>Writers / Creators:</b> {html.escape(d_writers or 'Listed via Staff')}</div>
                                <div><b>Voice Artists:</b> {html.escape(d_vas or d_stars)}</div>
                            </div>
                            <div class="card-actions" style="margin-top:0;">
                                <a class="btn-primary" href="{html.escape(d_imdb)}" target="_blank">Source / IMDb</a>
                                <a class="btn-watch" href="https://www.crunchyroll.com/search?q={qt}" target="_blank">Crunchyroll</a>
                                <a class="btn-outline" href="https://animesalt.at/?s={qt}" target="_blank">AnimeSalt</a>
                                <a class="btn-outline" href="https://anikoto.cz/search?keyword={qt}" target="_blank">AniKoto</a>
                                <a class="btn-outline" href="https://animeworld.com.im/?s={qt}" target="_blank">AnimeWorld</a>
                                <a class="btn-outline" href="https://www.youtube.com/results?search_query={urllib.parse.quote(d_title + ' official anime trailer')}" target="_blank">Trailer</a>
                                <a class="btn-outline" href="?similar={urllib.parse.quote(d_iid)}&{ui_qs}">Similar Shows</a>
                                {d_wl_btn}
                            </div>
                        </div>
                    </div>

                    <div class="people-section">
                        <h3>Writers &amp; Voice Artists (Tap Photo for Fullscreen · Tap Name for Wikipedia Bio)</h3>
                        <div class="people-grid">
                            {"".join(person_cards) if person_cards else "<p style='color:#94a3b8;font-size:0.85rem;'>No creator or voice artist entries found.</p>"}
                        </div>
                        {wiki_detail_box}
                    </div>
                </div>
                """

        conn.commit()
        conn.close()

        ranked = []
        for r in all_rows:
            iid, title, yr, stars, genres, plot, start_h, end_t, rating, poster, imdb_url, updated = (
                r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11]
            )

            name_sim = 0.0
            if q_name:
                if q_name.lower() in title.lower():
                    name_sim = 1.0
                else:
                    name_sim = cosine_sim(q_name, title)

            cat_sim = jaccard_sim(q_cat, genres) if q_cat else 0.5
            start_sim = cosine_sim(q_start, start_h)
            plot_sim = cosine_sim(q_plot, plot)
            end_sim = cosine_sim(q_end, end_t)

            has_story_filter = any([q_cat, q_start, q_plot, q_end])
            if q_name and not has_story_filter:
                if name_sim < 0.15:
                    continue
                score_pct = round(min(99.9, (name_sim * 85) + (rating * 1.4)), 1)
            else:
                if q_cat and q_cat.lower() not in genres.lower() and cat_sim == 0:
                    continue
                weighted = (0.25 * name_sim) + (0.25 * cat_sim) + (0.20 * start_sim) + (0.15 * plot_sim) + (0.15 * end_sim)
                score_pct = round(min(99.9, (weighted * 100) + (rating * 1.6)), 1)

            ranked.append((score_pct, r))

        has_any_search = any([q_name, q_cat, q_start, q_plot, q_end])
        if has_any_search:
            ranked.sort(key=lambda x: x[0], reverse=True)

        banners = {
            "admin_ok": ("#065f46", "Admin Mode Unlocked! You can now change the global OTT background wallpaper & brightness."),
            "admin_fail": ("#991b1b", "Incorrect Admin Password."),
            "logged_out": ("#1e293b", "Logged out of Admin Mode."),
            "bg_updated": ("#0e7490", "Global OTT Background Wallpaper & Brightness updated in SQLite!"),
            "anime_added": ("#065f46", "Your custom anime has been saved to the SQLite database!"),
            "sync_started": ("#0e7490", "Continuous sync running in background — new anime will appear automatically without restarting."),
            "unauthorized": ("#991b1b", "Admin login required to change the background screen.")
        }
        toast_html = ""
        if msg_code in banners:
            b_color, b_text = banners[msg_code]
            toast_html = f"<div style='background:{b_color};padding:10px 18px;border-radius:10px;margin-bottom:16px;font-weight:600;'>{b_text}</div>"

        similar_html = ""
        if sim_id:
            target = next((x for x in all_rows if x[0] == sim_id), None)
            if target:
                sims = get_similar_shows(target, all_rows, limit=4)
                sim_cards = []
                for sp, sr in sims:
                    s_src = f"/poster?id={urllib.parse.quote(sr[0])}&title={urllib.parse.quote(sr[1])}"
                    s_det = f"?detail={urllib.parse.quote(sr[0])}&{ui_qs}"
                    sim_cards.append(f"""<div class="sim-item">
                        <img src="{s_src}" alt="{html.escape(sr[1])}" data-caption="{html.escape(sr[1])} ({sr[2]})">
                        <div>
                            <a href="{s_det}" style="color:#fff;text-decoration:none;"><b>{html.escape(sr[1])} ({sr[2]})</b></a><br>
                            <span class="badge-accent">{sp}% Similar</span>
                            <span class="badge-imdb" style="position:static;">Score {sr[8]}</span><br>
                            <small>{html.escape(sr[4])}</small><br>
                            <a href="{html.escape(sr[10])}" target="_blank" class="link-mini">Source Link</a>
                        </div>
                    </div>""")
                similar_html = f"""
                <div class="similar-panel">
                    <div style="display:flex;justify-content:space-between;align-items:center;">
                        <h3>Similar Shows to "{html.escape(target[1])}" (SQL + Story/Genre Match)</h3>
                        <a href="/?{ui_qs}" class="btn-outline">Close</a>
                    </div>
                    <div class="sim-grid">{"".join(sim_cards)}</div>
                </div>
                """

        themes = {
            "crimson": ("#ef4444", "#38bdf8"),
            "cyan":    ("#00e5ff", "#f43f5e"),
            "gold":    ("#f59e0b", "#38bdf8"),
            "purple":  ("#a855f7", "#22d3ee")
        }
        accent, secondary = themes.get(theme, themes["crimson"])

        size_presets = {
            "small":  ("230px", "220px", "140px", "0.98rem", "0.78rem", "0.72rem", "4px 8px",  "0.72rem"),
            "medium": ("310px", "320px", "200px", "1.15rem", "0.86rem", "0.80rem", "6px 11px", "0.80rem"),
            "large":  ("400px", "420px", "260px", "1.35rem", "0.96rem", "0.88rem", "8px 14px", "0.88rem")
        }
        card_min, poster_h, list_poster_w, title_sz, text_sz, meta_sz, btn_pad, btn_sz = size_presets.get(card_sz, size_presets["medium"])

        spacing_presets = {
            "tight":    ("3px",  "12px"),
            "normal":   ("7px",  "20px"),
            "spacious": ("13px", "28px")
        }
        icon_gap, grid_gap = spacing_presets.get(icon_sp, spacing_presets["normal"])

        brightness_overlays = {
            "bright":   "linear-gradient(180deg, rgba(7, 9, 15, 0.22) 0%, rgba(9, 11, 18, 0.36) 55%, rgba(5, 6, 11, 0.55) 100%)",
            "balanced": "linear-gradient(180deg, rgba(7, 9, 15, 0.48) 0%, rgba(9, 11, 18, 0.62) 55%, rgba(5, 6, 11, 0.78) 100%)",
            "dark":     "linear-gradient(180deg, rgba(7, 9, 15, 0.80) 0%, rgba(9, 11, 18, 0.91) 50%, rgba(5, 6, 11, 0.97) 100%)"
        }
        overlay_css = brightness_overlays.get(active_brightness, brightness_overlays["bright"])

        if active_bg_url == "NONE" or not active_bg_url:
            bg_css = "background: #080a10;"
        else:
            safe_bg = html.escape(active_bg_url, quote=True)
            bg_css = f"""
                background:
                    {overlay_css},
                    url("{safe_bg}");
                background-size: cover;
                background-attachment: fixed;
                background-position: center top;
            """

        if admin_logged_in:
            preset_options = "".join([
                f'<option value="{html.escape(url)}" {"selected" if active_bg_url==url else ""}>{name}</option>'
                for name, url in WALLPAPER_PRESETS.items()
            ])
            br_options = "".join([
                f'<option value="{k}" {"selected" if active_brightness==k else ""}>{label}</option>'
                for k, label in [
                    ("bright", "Bright / Vivid Wallpaper"),
                    ("balanced", "Balanced Brightness"),
                    ("dark", "Cinema Dark Overlay")
                ]
            ])
            admin_bg_section = f"""
            <div class="cust-row" style="border-top:1px solid #334155;padding-top:10px;margin-top:10px;">
                <b style="color:#4ade80;">Admin: Global Background Screen</b>
                <form method="POST" action="/admin_bg" style="margin-top:6px;">
                    <select name="preset_bg" style="width:100%;padding:6px;border-radius:6px;background:#0b0f19;color:#fff;border:1px solid #475569;margin-bottom:6px;">
                        {preset_options}
                    </select>
                    <input type="text" name="custom_bg" placeholder="Any image, site, or YouTube URL..." style="width:100%;padding:6px;border-radius:6px;background:#0b0f19;color:#fff;border:1px solid #475569;margin-bottom:6px;font-size:0.8rem;">
                    <select name="bg_brightness" style="width:100%;padding:6px;border-radius:6px;background:#0b0f19;color:#fff;border:1px solid #475569;margin-bottom:6px;">
                        {br_options}
                    </select>
                    <button type="submit" class="top-search-btn" style="width:100%;border-radius:6px;">Apply Background &amp; Brightness</button>
                </form>
                <form method="POST" action="/admin_logout" style="margin-top:8px;">
                    <button type="submit" class="btn-outline" style="width:100%;cursor:pointer;">Logout Admin</button>
                </form>
            </div>
            """
        else:
            admin_bg_section = """
            <div class="cust-row" style="border-top:1px solid #334155;padding-top:10px;margin-top:10px;">
                <b style="color:#f87171;">Background &amp; Brightness (Admin Only)</b>
                <p style="font-size:0.78rem;color:#94a3b8;margin:4px 0 6px 0;">Only admins can change the global background wallpaper and brightness.</p>
                <form method="POST" action="/admin_login" style="display:flex;gap:6px;">
                    <input type="password" name="password" placeholder="Admin password..." required style="flex:1;padding:6px;border-radius:6px;background:#0b0f19;color:#fff;border:1px solid #475569;font-size:0.8rem;">
                    <button type="submit" class="top-search-btn" style="padding:6px 10px;border-radius:6px;font-size:0.8rem;">Login</button>
                </form>
            </div>
            """

        wl_html = "".join([
            f"""<div class="wl-chip">
                <a href="?detail={urllib.parse.quote(w[0])}&{ui_qs}">{html.escape(w[1])}</a>
                <a href="?del_wl={html.escape(w[0])}&{ui_qs}" title="Remove">x</a>
            </div>"""
            for w in wl_rows
        ]) or "<span style='color:#94a3b8;font-size:0.85rem;'>No saved anime yet. Click '+ Watchlist' on any show.</span>"

        cards_html = []
        for idx_card, (match_pct, r) in enumerate(ranked[:36]):
            iid, title, yr, stars, genres, plot, start_h, end_t, rating, poster, imdb_url, updated = (
                r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11]
            )
            q_title = urllib.parse.quote(title)
            detail_url = f"?detail={urllib.parse.quote(iid)}&{ui_qs}"
            animesalt_url = f"https://animesalt.at/?s={q_title}"
            anikoto_url = f"https://anikoto.cz/search?keyword={q_title}"
            animeworld_url = f"https://animeworld.com.im/?s={q_title}"
            crunchy = f"https://www.crunchyroll.com/search?q={q_title}"
            yt = f"https://www.youtube.com/results?search_query={urllib.parse.quote(title + ' official anime trailer')}"
            safe_poster = f"/poster?id={urllib.parse.quote(iid)}&title={q_title}"
            eager_attr = "" if idx_card < 12 else 'loading="lazy"'
            wl_btn = (
                '<span class="btn-saved">Saved</span>'
                if iid in wl_ids else
                f'<a class="btn-outline" href="?add_wl={urllib.parse.quote(iid)}&{ui_qs}">+ Watchlist</a>'
            )
            admin_del_btn = (
                f'<a class="btn-outline" style="border-color:#ef4444;color:#f87171;" href="?del_anime={urllib.parse.quote(iid)}&{ui_qs}">Delete</a>'
                if admin_logged_in else ""
            )

            cards_html.append(f"""
            <div class="ott-card {'list-card' if view_mode == 'list' else ''}">
                <div class="poster-wrap">
                    <img src="{safe_poster}" alt="{html.escape(title)}" data-caption="{html.escape(title)} ({yr}) — Score {rating}" {eager_attr}>
                    <span class="badge-imdb">Score {rating}</span>
                    <span class="badge-match">{match_pct}% Match</span>
                </div>
                <div class="card-body">
                    <div class="card-title"><a href="{detail_url}">{html.escape(title)}</a> <span class="yr">({yr})</span></div>
                    <div class="card-genres">{html.escape(genres)}</div>
                    <p class="card-plot">{html.escape(plot)}</p>
                    <div class="story-meta">
                        <div><b>Start:</b> {html.escape(start_h)}</div>
                        <div><b>Ending:</b> {html.escape(end_t)}</div>
                    </div>
                    <div class="card-actions">
                        <a class="btn-outline" href="{detail_url}">Details &amp; Cast</a>
                        <a class="btn-primary" href="{html.escape(imdb_url)}" target="_blank">Source</a>
                        <a class="btn-watch" href="{crunchy}" target="_blank">Watch</a>
                        <a class="btn-outline" href="{animesalt_url}" target="_blank">AnimeSalt</a>
                        <a class="btn-outline" href="{anikoto_url}" target="_blank">AniKoto</a>
                        <a class="btn-outline" href="{animeworld_url}" target="_blank">AnimeWorld</a>
                        <a class="btn-outline" href="{yt}" target="_blank">Trailer</a>
                        <a class="btn-outline" href="?similar={urllib.parse.quote(iid)}&{ui_qs}">Similar</a>
                        {wl_btn}
                        {admin_del_btn}
                    </div>
                </div>
            </div>
            """)

        rendered_css = CSS_TEMPLATE.format(
            accent=accent, secondary=secondary, bg_css=bg_css,
            card_min=card_min, poster_h=poster_h, list_poster_w=list_poster_w,
            title_sz=title_sz, text_sz=text_sz, meta_sz=meta_sz,
            btn_pad=btn_pad, btn_sz=btn_sz, icon_gap=icon_gap, grid_gap=grid_gap
        )
        cat_options = "".join([
            f'<option value="{c}" {"selected" if q_cat==c else ""}>{c}</option>'
            for c in ["Action", "Adventure", "Supernatural", "Fantasy", "Psychological", "Mystery", "Drama", "Sci-Fi", "Comedy", "Romance", "Horror", "Sport"]
        ])

        google_meta_tag = (
            f'<meta name="google-site-verification" content="{html.escape(GOOGLE_SITE_VERIFICATION, quote=True)}" />'
            if GOOGLE_SITE_VERIFICATION else ""
        )

        page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="description" content="{html.escape(meta_desc, quote=True)}">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{html.escape(canonical_url, quote=True)}">
{google_meta_tag}
<title>{html.escape(page_title)}</title>
<style>{rendered_css}</style>
</head>
<body data-catalog-count="{len(all_rows)}">

<nav class="navbar">
    <a class="brand" href="/?{ui_qs}">ANIME<span>BOX</span> OTT</a>
    <div class="nav-right">
        <button class="top-search-btn" onclick="document.getElementById('searchDrawer').classList.toggle('open')">Search &amp; Story Filter</button>
        <button class="add-toggle" onclick="document.getElementById('addAnimeBox').classList.toggle('open')">+ Add Anime</button>
        <button class="custom-toggle" onclick="document.getElementById('custPanel').classList.toggle('open')">
            {"Admin & Layout" if admin_logged_in else "Customize / Admin"}
        </button>
    </div>
</nav>

<div id="custPanel" class="customizer-panel">
    <h4 style="margin-bottom:12px;color:var(--secondary);">Customize OTT Display</h4>
    <div class="cust-row">
        <b>Accent Theme:</b>
        <div class="cust-btns">
            <a href="?theme=crimson&view={view_mode}&sz={card_sz}&sp={icon_sp}" class="{'active' if theme=='crimson' else ''}">Soul Crimson</a>
            <a href="?theme=cyan&view={view_mode}&sz={card_sz}&sp={icon_sp}" class="{'active' if theme=='cyan' else ''}">Getsuga Cyan</a>
            <a href="?theme=gold&view={view_mode}&sz={card_sz}&sp={icon_sp}" class="{'active' if theme=='gold' else ''}">Bankai Gold</a>
            <a href="?theme=purple&view={view_mode}&sz={card_sz}&sp={icon_sp}" class="{'active' if theme=='purple' else ''}">Hollow Purple</a>
        </div>
    </div>
    <div class="cust-row">
        <b>Card Layout:</b>
        <div class="cust-btns">
            <a href="?theme={theme}&view=grid&sz={card_sz}&sp={icon_sp}" class="{'active' if view_mode=='grid' else ''}">Grid Cards</a>
            <a href="?theme={theme}&view=list&sz={card_sz}&sp={icon_sp}" class="{'active' if view_mode=='list' else ''}">Wide List</a>
        </div>
    </div>
    <div class="cust-row">
        <b>Thumbnail &amp; Info Size:</b>
        <div class="cust-btns">
            <a href="?theme={theme}&view={view_mode}&sz=small&sp={icon_sp}" class="{'active' if card_sz=='small' else ''}">Compact</a>
            <a href="?theme={theme}&view={view_mode}&sz=medium&sp={icon_sp}" class="{'active' if card_sz=='medium' else ''}">Standard</a>
            <a href="?theme={theme}&view={view_mode}&sz=large&sp={icon_sp}" class="{'active' if card_sz=='large' else ''}">Large</a>
        </div>
    </div>
    <div class="cust-row">
        <b>Space Between Icons:</b>
        <div class="cust-btns">
            <a href="?theme={theme}&view={view_mode}&sz={card_sz}&sp=tight" class="{'active' if icon_sp=='tight' else ''}">Tight</a>
            <a href="?theme={theme}&view={view_mode}&sz={card_sz}&sp=normal" class="{'active' if icon_sp=='normal' else ''}">Normal</a>
            <a href="?theme={theme}&view={view_mode}&sz={card_sz}&sp=spacious" class="{'active' if icon_sp=='spacious' else ''}">Spacious</a>
        </div>
    </div>
    {admin_bg_section}
</div>

<div class="container">
    {toast_html}

    {detail_html}

    <form id="searchDrawer" class="story-studio {'open' if has_any_search else ''}" method="GET" action="/">
        <input type="hidden" name="theme" value="{theme}">
        <input type="hidden" name="view" value="{view_mode}">
        <input type="hidden" name="sz" value="{card_sz}">
        <input type="hidden" name="sp" value="{icon_sp}">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <h3>AI Search &amp; Story Matcher (Continuous AniList &amp; Jikan Sync + SQLite)</h3>
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
                <span id="liveSyncStatus" style="font-size:0.82rem;color:#cbd5e1;">{len(all_rows)} Anime Indexed | Live Sync Active</span>
                <button type="button" id="liveSyncBtn" class="btn-outline" style="cursor:pointer;">Sync Next Batch Now</button>
                <button type="button" id="autoRefreshToggle" class="btn-outline" style="cursor:pointer;">Auto-Refresh: ON</button>
                <button type="button" class="btn-outline" style="cursor:pointer;" onclick="document.getElementById('searchDrawer').classList.remove('open')">Close</button>
            </div>
        </div>
        <div class="studio-grid">
            <input type="text" name="q" value="{html.escape(q_name)}" placeholder="Anime Name (e.g., Mushoku Tensei, Bleach)">
            <select name="cat">
                <option value="">All Categories / Genres</option>
                {cat_options}
            </select>
            <input type="text" name="start" value="{html.escape(q_start)}" placeholder="How Story Starts (e.g., reincarnated as Rudeus)">
            <input type="text" name="plot" value="{html.escape(q_plot)}" placeholder="Core Story Plot (e.g., sword and sorcery, magic)">
            <input type="text" name="end" value="{html.escape(q_end)}" placeholder="Ending Vibe (e.g., redemption, happy, plot-twist)">
        </div>
        <div class="studio-actions">
            <button type="submit" class="top-search-btn">Find Matching Anime</button>
            <a href="/?{ui_qs}" class="btn-outline">Reset Filters</a>
            <a href="/?sync=1&{ui_qs}" class="btn-outline">Sync Trending Now</a>
        </div>
    </form>

    <div id="addAnimeBox" class="add-modal">
        <div style="display:flex;justify-content:space-between;align-items:center;">
            <h3 style="color:#4ade80;">Add Your Own Anime to SQLite Catalog</h3>
            <button class="btn-outline" style="cursor:pointer;" onclick="document.getElementById('addAnimeBox').classList.remove('open')">Close</button>
        </div>
        <form method="POST" action="/add_anime">
            <div class="add-grid">
                <input type="text" name="title" placeholder="Anime Title * (e.g., Kaiju No. 8)" required>
                <input type="text" name="imdb_id" placeholder="ID (optional, e.g., tt21975436)">
                <input type="number" name="year" placeholder="Release Year (e.g., 2024)" value="2024">
                <input type="number" step="0.1" min="1" max="10" name="rating" placeholder="Rating (e.g., 8.4)" value="8.5">
                <input type="text" name="genres" placeholder="Categories (e.g., Action, Sci-Fi, Supernatural)" required>
                <input type="text" name="writers" placeholder="Writer / Original Creator (e.g., Rifujin na Magonote)">
                <input type="text" name="voice_artists" placeholder="Voice Artists (e.g., Yumi Uchiyama, Konomi Kohara)">
                <input type="text" name="start_hook" placeholder="Starting Premise (How story begins) *" required>
                <input type="text" name="ending_tone" placeholder="Ending Vibe (e.g., happy, dark tragic, ongoing) *" required>
                <input type="text" name="poster_url" placeholder="Thumbnail / Image / Site / YouTube URL (optional)">
                <input type="url" name="web_link" placeholder="Streaming / Source Link (optional)">
            </div>
            <div style="margin-top:10px;">
                <textarea name="story_plot" rows="2" placeholder="Full Story / Plot Description *" required style="width:100%;padding:9px 11px;border-radius:8px;border:1px solid #334155;background:#0b0f19;color:#ffffff;font-size:0.86rem;"></textarea>
            </div>
            <div style="margin-top:10px;">
                <button type="submit" class="top-search-btn" style="background:#16a34a;">Save Anime to Database</button>
            </div>
        </form>
    </div>

    <div class="watchlist-bar">
        <b>Watchlist:</b>
        {wl_html}
    </div>

    {similar_html}

    <div class="ott-grid {'list-mode' if view_mode == 'list' else ''}">
        {"".join(cards_html)}
    </div>
</div>

<!-- Tap-to-Fullscreen Lightbox -->
<div id="imgLightbox" class="lightbox-overlay" role="dialog" aria-modal="true" onclick="if(event.target===this)closeLightbox()">
    <button class="lightbox-close" type="button" onclick="closeLightbox()">Close (Esc)</button>
    <img id="lightboxImg" class="lightbox-img" src="" alt="Fullscreen preview">
    <div id="lightboxCaption" class="lightbox-caption"></div>
</div>

<script>
(function() {{
    const overlay = document.getElementById("imgLightbox");
    const fullImg = document.getElementById("lightboxImg");
    const caption = document.getElementById("lightboxCaption");

    window.closeLightbox = function() {{
        overlay.classList.remove("open");
        fullImg.src = "";
    }};

    document.addEventListener("click", function(e) {{
        const target = e.target.closest("img.detail-poster, .poster-wrap img, .sim-item img, img.person-avatar, img.wiki-portrait");
        if (!target) return;
        e.preventDefault();
        e.stopPropagation();
        fullImg.src = target.currentSrc || target.src;
        caption.textContent = target.getAttribute("data-caption") || target.alt || "";
        overlay.classList.add("open");
    }});

    document.addEventListener("keydown", function(e) {{
        if (e.key === "Escape" && overlay.classList.contains("open")) {{
            closeLightbox();
        }}
    }});

    // Live catalog polling without server restarts
    const initialCount = Number(document.body.getAttribute("data-catalog-count") || "0");
    const statusEl = document.getElementById("liveSyncStatus");
    const syncBtn = document.getElementById("liveSyncBtn");
    const autoBtn = document.getElementById("autoRefreshToggle");
    let autoRefresh = true;
    let reloadScheduled = false;

    async function pollSync(triggerNow) {{
        try {{
            const url = triggerNow ? "/api/sync?trigger=1" : "/api/sync";
            const res = await fetch(url, {{ cache: "no-store" }});
            if (!res.ok) return;
            const data = await res.json();
            if (statusEl) {{
                const stateLabel = data.syncing ? "Syncing..." : `Page ${{data.next_page}} next`;
                statusEl.textContent = `${{data.count}} Anime Indexed | ${{stateLabel}}`;
            }}
            if (!reloadScheduled && typeof data.count === "number" && data.count > initialCount) {{
                reloadScheduled = true;
                if (statusEl) {{
                    statusEl.textContent = `${{data.count}} Anime Indexed | New anime found, updating...`;
                }}
                if (autoRefresh) {{
                    window.location.reload();
                }}
            }}
        }} catch (_) {{}}
    }}

    if (syncBtn) {{
        syncBtn.addEventListener("click", function() {{
            if (statusEl) statusEl.textContent = "Triggering next page sync...";
            pollSync(true);
            setTimeout(() => pollSync(false), 3500);
        }});
    }}

    if (autoBtn) {{
        autoBtn.addEventListener("click", function() {{
            autoRefresh = !autoRefresh;
            autoBtn.textContent = `Auto-Refresh: ${{autoRefresh ? "ON" : "OFF"}}`;
            if (autoRefresh) pollSync(false);
        }});
    }}

    setInterval(() => {{
        if (autoRefresh && !document.hidden) {{
            pollSync(false);
        }}
    }}, 15000);
}})();
</script>

</body>
</html>"""

        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(page_html.encode("utf-8"))


if __name__ == "__main__":
    init_db()
    start_background_scheduler()
    url = f"http://{HOST}:{PORT}"
    print(f"[ANIMEBOX OTT] Public Site URL: {SITE_BASE_URL}")
    print(f"[ANIMEBOX OTT] Listening on {HOST}:{PORT} — Press Ctrl+C to stop.")
    if HOST in ("127.0.0.1", "localhost"):
        threading.Timer(1.0, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")).start()
    ThreadingHTTPServer((HOST, PORT), AnimeBoxHandler).serve_forever()
