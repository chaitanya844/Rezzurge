import sys
import os
import psutil
import subprocess
import urllib.request
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QProgressBar, QFrame, QGridLayout, QGraphicsDropShadowEffect,
    QPushButton, QScrollArea, QLineEdit
)
from PySide6.QtCore import QTimer, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPixmap

BASE_PATH = os.path.dirname(os.path.abspath(__file__))
COVER_CACHE_DIR = os.path.join(BASE_PATH, ".cover_cache")

def get_gpu_name():
    try:
        # Querying Windows Management Instrumentation for the GPU name
        output = subprocess.check_output("wmic path win32_VideoController get name", shell=True, text=True)
        lines = [line.strip() for line in output.split('\n') if line.strip()]
        if len(lines) > 1:
            return lines[1]
    except Exception:
        pass
    return "Integrated Graphics"

class GPUWorker(QThread):
    gpu_updated = Signal(float)
    
    def __init__(self):
        super().__init__()
        self.running = True
        
    def run(self):
        has_nvidia = True
        while self.running:
            gpu_usage = 0.0
            if has_nvidia:
                try:
                    output = subprocess.check_output(
                        "nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits",
                        shell=True,
                        text=True,
                        stderr=subprocess.DEVNULL
                    )
                    gpu_usage = float(output.strip())
                except Exception:
                    has_nvidia = False
            
            if not has_nvidia:
                try:
                    cmd = "powershell -Command \"(Get-Counter '\\GPU Engine(*3D*)\\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples.CookedValue | Measure-Object -Sum | Select-Object -ExpandProperty Sum\""
                    output = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
                    val = output.strip()
                    if val:
                        gpu_usage = float(val)
                except Exception:
                    pass
            
            self.gpu_updated.emit(gpu_usage)
            self.msleep(1000)


class CoverLoaderWorker(QThread):
    """Downloads game cover images from Steam CDN in the background."""
    image_ready = Signal(str, bytes)  # game_title, raw_image_bytes

    def __init__(self, games_to_load):
        super().__init__()
        self.games = games_to_load  # list of (title, steam_id)
        self.running = True

    def run(self):
        os.makedirs(COVER_CACHE_DIR, exist_ok=True)
        for title, steam_id in self.games:
            if not self.running:
                break

            cache_path = os.path.join(COVER_CACHE_DIR, f"{steam_id}.jpg")

            # Use cached file if available
            if os.path.exists(cache_path) and os.path.getsize(cache_path) > 1000:
                try:
                    with open(cache_path, 'rb') as f:
                        data = f.read()
                    self.image_ready.emit(title, data)
                    continue
                except Exception:
                    pass

            # Try Steam library portrait cover first (600x900), then header (460x215)
            urls = [
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{steam_id}/library_600x900.jpg",
                f"https://cdn.cloudflare.steamstatic.com/steam/apps/{steam_id}/header.jpg",
            ]
            for url in urls:
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        data = resp.read()
                    if len(data) > 1000:  # valid image
                        with open(cache_path, 'wb') as f:
                            f.write(data)
                        self.image_ready.emit(title, data)
                        break
                except Exception:
                    continue


class GameRecommendationsWindow(QWidget):
    def __init__(self, pc_specs):
        super().__init__()
        self.pc_specs = pc_specs
        self.game_cards = []       # (title, card_widget) for search
        self.cover_labels = {}     # title -> QLabel for image updates
        self.cover_loader = None
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("PC Analysis & Game Recommendations")
        self.resize(560, 750)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(12)
        
        self.setStyleSheet("""
            QWidget {
                background-color: #0d1117;
                color: #e6edf3;
                font-family: 'Segoe UI', 'Arial', sans-serif;
            }
            QLabel {
                background-color: transparent;
            }
        """)
        
        games_list = [
            {"title": "Red Dead Redemption 2", "rating": "9.7", "tier": 3,
             "desc": "A legendary Western tale of outlaw Arthur Morgan and his gang navigating the end of the Wild West.",
             "initials": "RDR2", "steam_id": 1174180},
            {"title": "The Witcher 3: Wild Hunt", "rating": "9.7", "tier": 2,
             "desc": "An expansive dark fantasy RPG following Geralt of Rivia on his quest to find his adoptive daughter.",
             "initials": "W3", "steam_id": 292030},
            {"title": "The Last of Us Part I", "rating": "9.6", "tier": 3,
             "desc": "A deeply emotional post-apocalyptic narrative of survival, bonding, and loss across America.",
             "initials": "TLOU", "steam_id": 1888930},
            {"title": "God of War", "rating": "9.6", "tier": 2,
             "desc": "Kratos battles Norse gods while training his son Atreus in this breathtaking story of fatherhood.",
             "initials": "GOW", "steam_id": 1593500},
            {"title": "Grand Theft Auto V", "rating": "9.5", "tier": 2,
             "desc": "The intertwined criminal stories of Michael, Franklin, and Trevor in the sunny satire of Los Santos.",
             "initials": "GTA5", "steam_id": 271590},
            {"title": "Cyberpunk 2077", "rating": "8.6", "tier": 3,
             "desc": "An action adventure set in the neon-drenched dystopian megacity of Night City.",
             "initials": "CP77", "steam_id": 1091500},
            {"title": "Elden Ring", "rating": "9.5", "tier": 3,
             "desc": "A majestic fantasy masterpiece set in the Lands Between, offering unmatched exploration and lore.",
             "initials": "ER", "steam_id": 1245620},
            {"title": "Detroit: Become Human", "rating": "9.0", "tier": 2,
             "desc": "A branching cinematic thriller exploring sentience and humanity from the perspective of androids.",
             "initials": "DBH", "steam_id": 1222140},
            {"title": "Skyrim: Special Edition", "rating": "9.4", "tier": 1,
             "desc": "The legendary open-world sandbox RPG where you become the dragon-slaying Dovahkiin.",
             "initials": "TES5", "steam_id": 489830},
            {"title": "Portal 2", "rating": "9.5", "tier": 1,
             "desc": "A witty, mind-bending physics puzzler with one of gaming's greatest stories and villains.",
             "initials": "P2", "steam_id": 620},
            {"title": "Baldur's Gate 3", "rating": "9.6", "tier": 3,
             "desc": "Assemble a party and return to the Forgotten Realms in a tale of fellowship, betrayal, and sacrifice.",
             "initials": "BG3", "steam_id": 1086940},
            {"title": "Spider-Man Remastered", "rating": "9.2", "tier": 2,
             "desc": "Swing through New York City as Peter Parker battles classic supervillains in this cinematic masterpiece.",
             "initials": "MSM", "steam_id": 1817070},
            {"title": "Alan Wake 2", "rating": "8.5", "tier": 3,
             "desc": "A nightmare horror game following FBI agent Saga Anderson and trapped writer Alan Wake.",
             "initials": "AW2", "steam_id": 2198510},
            {"title": "Ghost of Tsushima", "rating": "9.3", "tier": 2,
             "desc": "Jin Sakai must choose between samurai honor and guerrilla war to save Tsushima Island.",
             "initials": "GOT", "steam_id": 2215430},
            {"title": "Hades", "rating": "9.0", "tier": 1,
             "desc": "Defy the god of the dead as you hack and slash your way out of the Underworld.",
             "initials": "HD", "steam_id": 1145360},
            {"title": "Hollow Knight", "rating": "9.0", "tier": 1,
             "desc": "An atmospheric Metroidvania inside the ruined, beautiful insect kingdom of Hallownest.",
             "initials": "HK", "steam_id": 367520},
            {"title": "BioShock Infinite", "rating": "9.2", "tier": 1,
             "desc": "Booker DeWitt must rescue Elizabeth from the breathtaking flying city of Columbia.",
             "initials": "BI", "steam_id": 8870},
            {"title": "Horizon Zero Dawn", "rating": "8.7", "tier": 2,
             "desc": "Explore a lush post-apocalyptic world ruled by mysterious, giant robotic machines.",
             "initials": "HZD", "steam_id": 1151640},
            {"title": "Mass Effect Legendary Edition", "rating": "9.5", "tier": 2,
             "desc": "Command the Normandy and lead a crew of heroes against ancient synthetic Reapers.",
             "initials": "ME", "steam_id": 1328670},
            {"title": "Life is Strange", "rating": "8.3", "tier": 1,
             "desc": "Max Caulfield discovers she can rewind time, setting off a chain of emotional choices.",
             "initials": "LIS", "steam_id": 319630},
            {"title": "Stardew Valley", "rating": "9.0", "tier": 1,
             "desc": "Inherit your grandfather's old farm plot and build a cozy life in a charming valley.",
             "initials": "SV", "steam_id": 413150},
            {"title": "Outer Wilds", "rating": "9.5", "tier": 2,
             "desc": "A space-exploration mystery about a solar system trapped in an endless 22-minute time loop.",
             "initials": "OW", "steam_id": 753640},
            {"title": "SOMA", "rating": "8.7", "tier": 2,
             "desc": "A disturbing sci-fi horror story set in an underwater facility, questioning the nature of consciousness.",
             "initials": "SOMA", "steam_id": 282140},
            {"title": "A Plague Tale: Innocence", "rating": "8.4", "tier": 2,
             "desc": "Amicia and her brother Hugo flee the Inquisition and swarms of rats in medieval France.",
             "initials": "APT1", "steam_id": 752590},
            {"title": "A Plague Tale: Requiem", "rating": "8.9", "tier": 3,
             "desc": "The sequel following Amicia and Hugo's struggle for survival in a gorgeous, rat-infested world.",
             "initials": "APT2", "steam_id": 1182900},
            {"title": "What Remains of Edith Finch", "rating": "8.9", "tier": 1,
             "desc": "A collection of mysterious, beautifully acted short stories about the cursed Finch family.",
             "initials": "WREF", "steam_id": 501300},
            {"title": "Dishonored", "rating": "8.9", "tier": 1,
             "desc": "A supernatural assassin seeks revenge against those who framed him for the Empress's murder.",
             "initials": "DH1", "steam_id": 205100},
            {"title": "Dishonored 2", "rating": "8.7", "tier": 2,
             "desc": "Choose Emily or Corvo and use supernatural powers to reclaim the throne in Karnaca.",
             "initials": "DH2", "steam_id": 403640},
            {"title": "Prey", "rating": "8.0", "tier": 2,
             "desc": "Fight hostile aliens aboard a space station using your wits, weapons, and mind-bending abilities.",
             "initials": "PREY", "steam_id": 480490},
            {"title": "Control", "rating": "8.1", "tier": 2,
             "desc": "Jesse Faden explores the shifting hallways of the Federal Bureau of Control with telekinetic powers.",
             "initials": "CTRL", "steam_id": 870780},
            {"title": "Undertale", "rating": "9.1", "tier": 1,
             "desc": "A beloved indie RPG where nobody has to die, featuring deep story branches and lovable characters.",
             "initials": "UT", "steam_id": 391540},
            {"title": "Firewatch", "rating": "8.2", "tier": 1,
             "desc": "A fire lookout in the Wyoming wilderness unravels a mystery with his supervisor over a walkie-talkie.",
             "initials": "FW", "steam_id": 383870},
            {"title": "The Walking Dead: Season 1", "rating": "9.2", "tier": 1,
             "desc": "Lee Everett protects young Clementine in a heartbreaking narrative-driven zombie apocalypse.",
             "initials": "TWD", "steam_id": 207610},
            {"title": "The Wolf Among Us", "rating": "8.9", "tier": 1,
             "desc": "Sheriff Bigby Wolf investigates a series of brutal murders among exiled fairytale characters.",
             "initials": "TWAU", "steam_id": 250320},
            {"title": "Heavy Rain", "rating": "8.8", "tier": 1,
             "desc": "A gripping psychological thriller following four characters trying to stop the Origami Killer.",
             "initials": "HR", "steam_id": 960910},
            {"title": "Beyond: Two Souls", "rating": "7.9", "tier": 2,
             "desc": "Live the extraordinary life of Jodie Holmes, connected to a mysterious entity named Aiden.",
             "initials": "B2S", "steam_id": 960990},
            {"title": "Fallout: New Vegas", "rating": "9.3", "tier": 1,
             "desc": "Track down your would-be killers across the post-apocalyptic Mojave Wasteland.",
             "initials": "FNV", "steam_id": 22380},
            {"title": "Fallout 4", "rating": "8.6", "tier": 2,
             "desc": "As the sole survivor of Vault 111, navigate the dangerous ruins of post-nuclear Boston.",
             "initials": "FO4", "steam_id": 377160},
            {"title": "Star Wars Jedi: Fallen Order", "rating": "8.4", "tier": 2,
             "desc": "A surviving Jedi Padawan must complete his training and rebuild the Jedi Order under the Empire.",
             "initials": "JFO", "steam_id": 1172380},
            {"title": "Star Wars Jedi: Survivor", "rating": "8.6", "tier": 3,
             "desc": "Cal Kestis continues his fight against the Empire in this expansive action-adventure sequel.",
             "initials": "JS", "steam_id": 1774580},
            {"title": "Uncharted: Legacy of Thieves", "rating": "9.0", "tier": 2,
             "desc": "Play as Nathan Drake and Chloe Frazer in their globetrotting cinematic treasure-hunting adventures.",
             "initials": "UC4", "steam_id": 1659420},
            {"title": "God of War Ragnarok", "rating": "9.5", "tier": 3,
             "desc": "Kratos and Atreus must journey to each of the Nine Realms in search of answers as Ragnarok looms.",
             "initials": "GOWR", "steam_id": 2322010},
            {"title": "Hellblade: Senua's Sacrifice", "rating": "8.5", "tier": 2,
             "desc": "A Celtic warrior journeys into Viking hell to fight for the soul of her dead lover.",
             "initials": "HB1", "steam_id": 414340},
            {"title": "Senua's Saga: Hellblade II", "rating": "8.2", "tier": 3,
             "desc": "A visually breathtaking continuation of Senua's brutal journey through myth and torment.",
             "initials": "HB2", "steam_id": 1924980},
            {"title": "Death Stranding", "rating": "8.4", "tier": 2,
             "desc": "Sam Bridges must traverse a ravaged wasteland to reconnect a fractured humanity.",
             "initials": "DS", "steam_id": 1190460},
            {"title": "Resident Evil 4 Remake", "rating": "9.2", "tier": 3,
             "desc": "Leon S. Kennedy rescues the US President's kidnapped daughter from a nightmarish cult.",
             "initials": "RE4", "steam_id": 2050650},
            {"title": "Resident Evil Village", "rating": "8.5", "tier": 2,
             "desc": "Ethan Winters searches for his kidnapped daughter in a mysterious village filled with monsters.",
             "initials": "RE8", "steam_id": 1196590},
            {"title": "Persona 5 Royal", "rating": "9.5", "tier": 1,
             "desc": "Join the Phantom Thieves of Hearts as they reform corrupt adults in modern-day Tokyo.",
             "initials": "P5R", "steam_id": 1687950},
            {"title": "Final Fantasy VII Remake", "rating": "8.8", "tier": 2,
             "desc": "Cloud Strife joins a rebel group to fight a corrupt mega-corporation draining the planet's life.",
             "initials": "FF7", "steam_id": 1462040},
            {"title": "Cyberpunk: Phantom Liberty", "rating": "9.3", "tier": 3,
             "desc": "A high-stakes spy thriller expansion following V on a deadly mission in the walled district of Dogtown.",
             "initials": "PL", "steam_id": 1091500}
        ]

        # Calculate compatibility scores based on the PC specs
        pc_tier = self.pc_specs["tier"]
        for game in games_list:
            if pc_tier >= game["tier"]:
                game["score"] = 2  # Perfect Match
            elif pc_tier == game["tier"] - 1:
                game["score"] = 1  # Playable
            else:
                game["score"] = 0  # Upgrade Suggested

        # Sort dynamically so compatible games appear at the top
        games_list = sorted(games_list, key=lambda x: x["score"], reverse=True)
        playable_count = sum(1 for game in games_list if game["score"] >= 1)
        
        # Header - PC specs info
        specs_card = QFrame()
        specs_card.setStyleSheet("""
            QFrame {
                background-color: #161b22;
                border-radius: 12px;
                border: 1px solid #30363d;
            }
        """)
        specs_layout = QVBoxLayout(specs_card)
        specs_layout.setContentsMargins(15, 15, 15, 15)
        
        title_lbl = QLabel("📋 DETECTED PC SPECIFICATIONS")
        title_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #58a6ff; letter-spacing: 0.5px;")
        specs_layout.addWidget(title_lbl)
        
        details_layout = QHBoxLayout()
        
        specs_text = f"<b>CPU:</b> {self.pc_specs['cores']}<br/>" \
                     f"<b>RAM:</b> {self.pc_specs['ram']}<br/>" \
                     f"<b>GPU:</b> {self.pc_specs['gpu']}"
        specs_detail_lbl = QLabel(specs_text)
        specs_detail_lbl.setStyleSheet("font-size: 13px; color: #e6edf3; line-height: 18px;")
        
        badge_lbl = QLabel(self.pc_specs['rating'].upper() + "\nPC")
        badge_lbl.setAlignment(Qt.AlignCenter)
        
        if self.pc_specs['tier'] == 3:
            badge_color = "color: #7ee787; border: 2px solid #7ee787; background-color: #0d1f0d;"
        elif self.pc_specs['tier'] == 2:
            badge_color = "color: #58a6ff; border: 2px solid #58a6ff; background-color: #0d1825;"
        else:
            badge_color = "color: #8b949e; border: 2px solid #8b949e; background-color: #161b22;"
            
        badge_lbl.setStyleSheet(badge_color + " font-size: 13px; font-weight: bold; border-radius: 8px; padding: 10px; min-width: 100px;")
        
        details_layout.addWidget(specs_detail_lbl)
        details_layout.addStretch()
        details_layout.addWidget(badge_lbl)
        specs_layout.addLayout(details_layout)

        summary_lbl = QLabel(f"✅ <b>Match Summary:</b> {playable_count} of {len(games_list)} games are playable on this system.")
        summary_lbl.setStyleSheet("font-size: 12px; color: #58a6ff; margin-top: 8px; border-top: 1px solid #30363d; padding-top: 8px;")
        specs_layout.addWidget(summary_lbl)
        
        main_layout.addWidget(specs_card)
        self.add_shadow(specs_card)

        # Search Bar
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("🔍 Search games by title...")
        self.search_bar.setStyleSheet("""
            QLineEdit {
                background-color: #161b22;
                color: #e6edf3;
                border: 1px solid #30363d;
                border-radius: 8px;
                padding: 10px;
                font-size: 13px;
                font-family: 'Segoe UI', sans-serif;
            }
            QLineEdit:focus {
                border: 1px solid #58a6ff;
            }
        """)
        self.search_bar.textChanged.connect(self.filter_games)
        main_layout.addWidget(self.search_bar)
        
        # Games List Scroll Area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background: #0d1117;
                width: 8px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #30363d;
                min-height: 20px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background: #58a6ff;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                border: none;
                background: none;
            }
        """)
        
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background-color: transparent;")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 5, 0)
        scroll_layout.setSpacing(10)

        # Build list of games to fetch covers for
        games_to_load = []

        for idx, game in enumerate(games_list, 1):
            game_card = QFrame()
            game_card.setObjectName("game-card")
            game_card.setStyleSheet("""
                QFrame#game-card {
                    background-color: #161b22;
                    border-radius: 10px;
                    border: 1px solid #30363d;
                }
                QFrame#game-card:hover {
                    border: 1px solid #58a6ff;
                }
            """)
            
            card_layout = QHBoxLayout(game_card)
            card_layout.setContentsMargins(10, 10, 10, 10)
            card_layout.setSpacing(12)
            
            # Cover art label — starts with initials, gets replaced with image
            cover = QLabel(game["initials"])
            cover.setFixedSize(70, 95)
            cover.setAlignment(Qt.AlignCenter)
            cover.setStyleSheet("""
                QLabel {
                    background-color: #21262d;
                    border-radius: 6px;
                    font-size: 13px;
                    font-weight: bold;
                    font-family: 'Segoe UI', sans-serif;
                    color: #58a6ff;
                    border: 1px solid #30363d;
                }
            """)
            # Store reference so we can update it when the image loads
            self.cover_labels[game["title"]] = cover
            games_to_load.append((game["title"], game["steam_id"]))
            
            text_widget = QWidget()
            text_layout = QVBoxLayout(text_widget)
            text_layout.setContentsMargins(0, 0, 0, 0)
            text_layout.setSpacing(4)
            
            title_header = QHBoxLayout()
            title_header.setSpacing(8)
            
            title_lbl = QLabel(f"{idx}. {game['title']}")
            title_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #e6edf3;")
            
            rating_lbl = QLabel(f"⭐ {game['rating']}")
            rating_lbl.setStyleSheet("font-size: 10px; font-weight: bold; color: #f0c040; background-color: #21262d; border-radius: 4px; padding: 2px 5px; border: 1px solid #30363d;")
            
            title_header.addWidget(title_lbl)
            title_header.addWidget(rating_lbl)
            title_header.addStretch()
            
            desc_lbl = QLabel(game["desc"])
            desc_lbl.setWordWrap(True)
            desc_lbl.setStyleSheet("font-size: 11px; color: #8b949e; line-height: 14px;")
            
            badge = QLabel()
            badge.setAlignment(Qt.AlignCenter)
            
            if game["score"] == 2:
                badge.setText("Perfect Match")
                badge.setStyleSheet("font-size: 9px; font-weight: bold; color: #7ee787; background-color: #0d1f0d; border-radius: 4px; padding: 2px 6px; border: 1px solid #7ee787;")
            elif game["score"] == 1:
                badge.setText("Playable (Med Settings)")
                badge.setStyleSheet("font-size: 9px; font-weight: bold; color: #58a6ff; background-color: #0d1825; border-radius: 4px; padding: 2px 6px; border: 1px solid #58a6ff;")
            else:
                badge.setText("Upgrade Suggested")
                badge.setStyleSheet("font-size: 9px; font-weight: bold; color: #f85149; background-color: #1f0d0d; border-radius: 4px; padding: 2px 6px; border: 1px solid #f85149;")
                
            badge_layout = QHBoxLayout()
            badge_layout.addWidget(badge)
            badge_layout.addStretch()
            
            text_layout.addLayout(title_header)
            text_layout.addWidget(desc_lbl)
            text_layout.addLayout(badge_layout)
            
            card_layout.addWidget(cover)
            card_layout.addWidget(text_widget, 1)
            
            scroll_layout.addWidget(game_card)
            self.add_shadow(game_card)
            
            self.game_cards.append((game["title"], game_card))
            
        scroll.setWidget(scroll_content)
        main_layout.addWidget(scroll)

        # Start background cover image loading
        self.cover_loader = CoverLoaderWorker(games_to_load)
        self.cover_loader.image_ready.connect(self.on_cover_loaded)
        self.cover_loader.start()
        
    def on_cover_loaded(self, title, image_bytes):
        """Called when a cover image finishes downloading. Updates the label."""
        if title in self.cover_labels:
            label = self.cover_labels[title]
            pixmap = QPixmap()
            pixmap.loadFromData(image_bytes)
            if not pixmap.isNull():
                scaled = pixmap.scaled(70, 95, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                # Crop to exact size if needed
                if scaled.width() > 70 or scaled.height() > 95:
                    x = (scaled.width() - 70) // 2
                    y = (scaled.height() - 95) // 2
                    scaled = scaled.copy(x, y, 70, 95)
                label.setPixmap(scaled)
                label.setText("")  # Clear initials text

    def add_shadow(self, widget):
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(10)
        shadow.setColor(QColor(0, 0, 0, 60))
        shadow.setOffset(0, 3)
        widget.setGraphicsEffect(shadow)

    def filter_games(self, text):
        search_text = text.lower().strip()
        for title, card in self.game_cards:
            if search_text in title.lower():
                card.show()
            else:
                card.hide()

    def closeEvent(self, event):
        if self.cover_loader and self.cover_loader.isRunning():
            self.cover_loader.running = False
            self.cover_loader.quit()
            self.cover_loader.wait(2000)
        super().closeEvent(event)


class SystemMonitorApp(QWidget):
    def __init__(self):
        super().__init__()
        self.rec_window = None
        
        self.gpu_worker = GPUWorker()
        self.gpu_worker.gpu_updated.connect(self.on_gpu_updated)
        self.gpu_worker.start()
        
        self.init_ui()
        
        self.prev_net = psutil.net_io_counters()
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)
        
        psutil.cpu_percent(interval=None)
        
        self.update_stats()

    def init_ui(self):
        self.setWindowTitle("System Performance Monitor")
        self.resize(500, 800)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        self.setStyleSheet("""
            QWidget {
                background-color: #0d1117;
                color: #e6edf3;
                font-family: 'Segoe UI', 'Arial', sans-serif;
            }
            QLabel {
                background-color: transparent;
            }
        """)
        
        # Header
        header_widget = QWidget()
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 5)
        header_layout.setSpacing(4)
        
        self.title_label = QLabel("SYSTEM MONITOR")
        self.title_label.setObjectName("header-title")
        self.title_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #58a6ff; letter-spacing: 1px;")
        
        self.subtitle_label = QLabel("Real-time performance analytics")
        self.subtitle_label.setObjectName("header-subtitle")
        self.subtitle_label.setStyleSheet("font-size: 12px; color: #8b949e;")
        
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.subtitle_label)
        main_layout.addWidget(header_widget)
        
        card_style = """
            QFrame#card {
                background-color: #161b22;
                border-radius: 12px;
                border: 1px solid #30363d;
            }
            QFrame#card:hover {
                border: 1px solid #58a6ff;
            }
        """
        
        label_title_style = "font-size: 13px; font-weight: bold; color: #58a6ff;"
        label_val_style = "font-size: 18px; font-weight: bold; color: #e6edf3;"
        
        bar_base_style = """
            QProgressBar {
                background-color: #21262d;
                border-style: none;
                border-radius: 4px;
                height: 14px;
                text-align: center;
                color: transparent;
            }
            QProgressBar::chunk {
                border-radius: 4px;
            }
        """
        
        # CPU
        self.cpu_card = QFrame()
        self.cpu_card.setObjectName("card")
        self.cpu_card.setStyleSheet(card_style)
        cpu_layout = QVBoxLayout(self.cpu_card)
        cpu_layout.setContentsMargins(15, 12, 15, 15)
        
        cpu_header = QHBoxLayout()
        cpu_title = QLabel("💻 CPU USAGE")
        cpu_title.setStyleSheet(label_title_style)
        self.cpu_val = QLabel("0.0%")
        self.cpu_val.setStyleSheet(label_val_style)
        cpu_header.addWidget(cpu_title)
        cpu_header.addStretch()
        cpu_header.addWidget(self.cpu_val)
        
        self.cpu_bar = QProgressBar()
        self.cpu_bar.setStyleSheet(bar_base_style + """
            QProgressBar::chunk {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0, stop:0 #1a6bcc, stop:1 #58a6ff);
            }
        """)
        self.cpu_bar.setValue(0)
        
        cpu_layout.addLayout(cpu_header)
        cpu_layout.addWidget(self.cpu_bar)
        main_layout.addWidget(self.cpu_card)
        self.add_shadow(self.cpu_card)
        
        # GPU
        self.gpu_card = QFrame()
        self.gpu_card.setObjectName("card")
        self.gpu_card.setStyleSheet(card_style)
        gpu_layout = QVBoxLayout(self.gpu_card)
        gpu_layout.setContentsMargins(15, 12, 15, 15)
        
        gpu_header = QHBoxLayout()
        gpu_title = QLabel("🎮 GPU USAGE")
        gpu_title.setStyleSheet(label_title_style)
        self.gpu_val = QLabel("0.0%")
        self.gpu_val.setStyleSheet(label_val_style)
        gpu_header.addWidget(gpu_title)
        gpu_header.addStretch()
        gpu_header.addWidget(self.gpu_val)
        
        self.gpu_bar = QProgressBar()
        self.gpu_bar.setStyleSheet(bar_base_style + """
            QProgressBar::chunk {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0, stop:0 #238636, stop:1 #7ee787);
            }
        """)
        self.gpu_bar.setValue(0)
        
        gpu_layout.addLayout(gpu_header)
        gpu_layout.addWidget(self.gpu_bar)
        main_layout.addWidget(self.gpu_card)
        self.add_shadow(self.gpu_card)
        
        # RAM
        self.ram_card = QFrame()
        self.ram_card.setObjectName("card")
        self.ram_card.setStyleSheet(card_style)
        ram_layout = QVBoxLayout(self.ram_card)
        ram_layout.setContentsMargins(15, 12, 15, 15)
        
        ram_header = QHBoxLayout()
        ram_title = QLabel("🧠 RAM USAGE")
        ram_title.setStyleSheet(label_title_style)
        self.ram_val = QLabel("0.0%")
        self.ram_val.setStyleSheet(label_val_style)
        ram_header.addWidget(ram_title)
        ram_header.addStretch()
        ram_header.addWidget(self.ram_val)
        
        self.ram_bar = QProgressBar()
        self.ram_bar.setStyleSheet(bar_base_style + """
            QProgressBar::chunk {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0, stop:0 #6e40c9, stop:1 #bc8cff);
            }
        """)
        self.ram_bar.setValue(0)
        
        ram_layout.addLayout(ram_header)
        ram_layout.addWidget(self.ram_bar)
        main_layout.addWidget(self.ram_card)
        self.add_shadow(self.ram_card)
        
        # Disk
        self.disk_card = QFrame()
        self.disk_card.setObjectName("card")
        self.disk_card.setStyleSheet(card_style)
        disk_layout = QVBoxLayout(self.disk_card)
        disk_layout.setContentsMargins(15, 12, 15, 15)
        
        disk_header = QHBoxLayout()
        disk_title = QLabel("💾 DISK USAGE")
        disk_title.setStyleSheet(label_title_style)
        self.disk_val = QLabel("0.0%")
        self.disk_val.setStyleSheet(label_val_style)
        disk_header.addWidget(disk_title)
        disk_header.addStretch()
        disk_header.addWidget(self.disk_val)
        
        self.disk_bar = QProgressBar()
        self.disk_bar.setStyleSheet(bar_base_style + """
            QProgressBar::chunk {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0, stop:0 #0e6577, stop:1 #39d2c0);
            }
        """)
        self.disk_bar.setValue(0)
        
        disk_layout.addLayout(disk_header)
        disk_layout.addWidget(self.disk_bar)
        main_layout.addWidget(self.disk_card)
        self.add_shadow(self.disk_card)
        
        # Network
        self.net_card = QFrame()
        self.net_card.setObjectName("card")
        self.net_card.setStyleSheet(card_style)
        net_layout = QVBoxLayout(self.net_card)
        net_layout.setContentsMargins(15, 12, 15, 15)
        
        net_title = QLabel("🌐 NETWORK PERFORMANCE")
        net_title.setStyleSheet(label_title_style)
        net_layout.addWidget(net_title)
        
        net_info_layout = QGridLayout()
        net_info_layout.setSpacing(10)
        net_info_layout.setContentsMargins(5, 5, 5, 5)
        
        lbl_style = "font-size: 12px; color: #8b949e;"
        val_style = "font-size: 14px; font-weight: bold; color: #7ee787;"
        val_style_alt = "font-size: 14px; font-weight: bold; color: #f0883e;"
        
        dl_label = QLabel("Download Speed:")
        dl_label.setStyleSheet(lbl_style)
        self.lbl_dl_speed = QLabel("0 KB/s")
        self.lbl_dl_speed.setStyleSheet(val_style)
        
        ul_label = QLabel("Upload Speed:")
        ul_label.setStyleSheet(lbl_style)
        self.lbl_ul_speed = QLabel("0 KB/s")
        self.lbl_ul_speed.setStyleSheet(val_style_alt)
        
        tot_recv_label = QLabel("Total Received:")
        tot_recv_label.setStyleSheet(lbl_style)
        self.lbl_tot_recv = QLabel("0 MB")
        self.lbl_tot_recv.setStyleSheet("font-size: 12px; color: #e6edf3;")
        
        tot_sent_label = QLabel("Total Sent:")
        tot_sent_label.setStyleSheet(lbl_style)
        self.lbl_tot_sent = QLabel("0 MB")
        self.lbl_tot_sent.setStyleSheet("font-size: 12px; color: #e6edf3;")
        
        net_info_layout.addWidget(dl_label, 0, 0)
        net_info_layout.addWidget(self.lbl_dl_speed, 0, 1)
        net_info_layout.addWidget(ul_label, 0, 2)
        net_info_layout.addWidget(self.lbl_ul_speed, 0, 3)
        net_info_layout.addWidget(tot_recv_label, 1, 0)
        net_info_layout.addWidget(self.lbl_tot_recv, 1, 1)
        net_info_layout.addWidget(tot_sent_label, 1, 2)
        net_info_layout.addWidget(self.lbl_tot_sent, 1, 3)
        
        net_layout.addLayout(net_info_layout)
        main_layout.addWidget(self.net_card)
        self.add_shadow(self.net_card)
        
        # Battery
        self.battery_card = QFrame()
        self.battery_card.setObjectName("card")
        self.battery_card.setStyleSheet(card_style)
        battery_layout = QVBoxLayout(self.battery_card)
        battery_layout.setContentsMargins(15, 12, 15, 15)
        
        battery_header = QHBoxLayout()
        self.battery_title = QLabel("🔋 BATTERY STATUS")
        self.battery_title.setStyleSheet(label_title_style)
        self.battery_val = QLabel("100% (Plugged in)")
        self.battery_val.setStyleSheet(label_val_style)
        battery_header.addWidget(self.battery_title)
        battery_header.addStretch()
        battery_header.addWidget(self.battery_val)
        
        self.battery_bar = QProgressBar()
        self.battery_bar.setStyleSheet(bar_base_style + """
            QProgressBar::chunk {
                background-color: qlineargradient(spread:pad, x1:0, y1:0, x2:1, y2:0, stop:0 #9e6a03, stop:1 #f0c040);
            }
        """)
        self.battery_bar.setValue(100)
        
        battery_layout.addLayout(battery_header)
        battery_layout.addWidget(self.battery_bar)
        main_layout.addWidget(self.battery_card)
        self.add_shadow(self.battery_card)
        
        # Game Recommendations Button
        self.btn_analyze = QPushButton("🔍 Analyze PC & Recommend Games")
        self.btn_analyze.setStyleSheet("""
            QPushButton {
                background-color: #238636;
                color: #ffffff;
                font-family: 'Segoe UI', sans-serif;
                font-size: 14px;
                font-weight: bold;
                border-radius: 10px;
                padding: 12px;
                border: none;
            }
            QPushButton:hover {
                background-color: #2ea043;
            }
            QPushButton:pressed {
                background-color: #196c2e;
            }
        """)
        self.btn_analyze.clicked.connect(self.open_recommendations)
        main_layout.addWidget(self.btn_analyze)

    def add_shadow(self, widget):
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setColor(QColor(0, 0, 0, 70))
        shadow.setOffset(0, 4)
        widget.setGraphicsEffect(shadow)
        
    def format_bytes(self, num_bytes):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if num_bytes < 1024.0:
                return f"{num_bytes:.1f} {unit}"
            num_bytes /= 1024.0
        return f"{num_bytes:.1f} PB"

    def on_gpu_updated(self, val):
        self.gpu_bar.setValue(int(val))
        self.gpu_val.setText(f"{val:.1f}%")

    def update_stats(self):
        # CPU
        cpu = psutil.cpu_percent(interval=None)
        self.cpu_bar.setValue(int(cpu))
        self.cpu_val.setText(f"{cpu:.1f}%")
        
        # RAM
        memory = psutil.virtual_memory()
        self.ram_bar.setValue(int(memory.percent))
        self.ram_val.setText(f"{memory.percent:.1f}%")
        
        # Disk
        disk = psutil.disk_usage('/')
        self.disk_bar.setValue(int(disk.percent))
        self.disk_val.setText(f"{disk.percent:.1f}%")
        
        # Network
        net = psutil.net_io_counters()
        dl_bytes = net.bytes_recv - self.prev_net.bytes_recv
        ul_bytes = net.bytes_sent - self.prev_net.bytes_sent
        self.prev_net = net
        
        self.lbl_dl_speed.setText(f"{self.format_bytes(dl_bytes)}/s")
        self.lbl_ul_speed.setText(f"{self.format_bytes(ul_bytes)}/s")
        self.lbl_tot_recv.setText(self.format_bytes(net.bytes_recv))
        self.lbl_tot_sent.setText(self.format_bytes(net.bytes_sent))
        
        # Battery
        battery = psutil.sensors_battery()
        if battery is not None:
            self.battery_bar.show()
            self.battery_bar.setValue(int(battery.percent))
            status = "Plugged in" if battery.power_plugged else "Discharging"
            self.battery_val.setText(f"{battery.percent:.0f}% ({status})")
            self.battery_title.setText("🔋 BATTERY STATUS")
        else:
            self.battery_bar.hide()
            self.battery_val.setText("N/A")
            self.battery_title.setText("🔋 BATTERY (Not Detected)")

    def analyze_system(self):
        total_ram_gb = psutil.virtual_memory().total / (1024**3)
        cores = psutil.cpu_count(logical=False) or psutil.cpu_count() or 4
        gpu = get_gpu_name()
        
        gpu_lower = gpu.lower()
        is_high_gpu = any(x in gpu_lower for x in ["rtx 30", "rtx 40", "rx 6", "rx 7", "geforce rtx", "radeon rx"])
        
        if total_ram_gb >= 15.5 and cores >= 6 and (is_high_gpu or "rtx" in gpu_lower):
            rating = "High-End Gaming"
            tier = 3
        elif total_ram_gb >= 7.5 and cores >= 4:
            rating = "Mid-Range"
            tier = 2
        else:
            rating = "Low-End"
            tier = 1
            
        return {
            "ram": f"{total_ram_gb:.1f} GB",
            "cores": f"{cores} Physical Cores",
            "gpu": gpu,
            "rating": rating,
            "tier": tier
        }

    def open_recommendations(self):
        if self.rec_window is not None and self.rec_window.isVisible():
            self.rec_window.raise_()
            self.rec_window.activateWindow()
            return
            
        specs = self.analyze_system()
        self.rec_window = GameRecommendationsWindow(specs)
        
        main_geo = self.geometry()
        self.rec_window.setGeometry(
            main_geo.x() + main_geo.width() + 10,
            main_geo.y(),
            560,
            750
        )
        self.rec_window.show()

    def closeEvent(self, event):
        self.gpu_worker.running = False
        self.gpu_worker.quit()
        self.gpu_worker.wait()
        super().closeEvent(event)

def run_monitor():
    app = QApplication(sys.argv)
    monitor = SystemMonitorApp()
    monitor.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    run_monitor()
