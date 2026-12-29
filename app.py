# ==========================================
#          IMPORTY
# ==========================================

import discord
from discord.ext import commands, tasks
from discord import app_commands
import yt_dlp
import datetime
import asyncio
import random
import time
import os
import sys
import json
import logging
import re
from typing import Optional
import tempfile
import subprocess
import requests
from dotenv import load_dotenv
import wave
import struct
import io
import shutil
from pathlib import Path

try:
    from discord.ext import voice_recv
    HAS_VOICE_RECV = True
except ImportError:
    HAS_VOICE_RECV = False
    voice_recv = None

try:
    import speech_recognition as sr
    HAS_SPEECH_RECOGNITION = True
except ImportError:
    HAS_SPEECH_RECOGNITION = False
    sr = None

# --- Patch: nie wywalaj bota przy uszkodzonych pakietach Opus (voice_recv) ---
def _patch_opus_safe_decode():
    try:
        import discord.opus as _opus
        if getattr(_opus.Decoder, "_zenith_safe_decode", False):
            return
        _orig = _opus.Decoder.decode

        def _safe_decode(self, data, *, fec=False):
            try:
                return _orig(self, data, fec=fec)
            except _opus.OpusError:
                # cisza zamiast crasha routera (corrupted stream)
                try:
                    frame = getattr(self, "SAMPLE_SIZE", 960) * getattr(self, "CHANNELS", 2) * 2
                except Exception:
                    frame = 3840
                return b"\x00" * frame
            except Exception:
                return b"\x00" * 3840

        _opus.Decoder.decode = _safe_decode
        _opus.Decoder._zenith_safe_decode = True
    except Exception as e:
        print(f"Opus safe-decode patch skip: {e}")

_patch_opus_safe_decode()

# Mniej spamu z voice_recv (RTCP / extra keys)
logging.getLogger("discord.ext.voice_recv.gateway").setLevel(logging.ERROR)
logging.getLogger("discord.ext.voice_recv.reader").setLevel(logging.ERROR)
logging.getLogger("discord.ext.voice_recv.router").setLevel(logging.ERROR)
logging.getLogger("discord.ext.voice_recv").setLevel(logging.ERROR)

# ==========================================
#          WCZYTYWANIE .env
# ==========================================

load_dotenv(override=True)

def _clean_token(raw: str) -> str:
    token = (raw or "").strip().strip('"').strip("'")
    if token.lower().startswith("bot "):
        token = token[4:].strip()
    return token

TOKEN = _clean_token(os.getenv('DISCORD_TOKEN') or os.getenv('TOKEN') or '')
if not TOKEN or TOKEN in {"WKLEJ_NOWY_TOKEN_TUTAJ", "twoj_token"}:
    print("❌ BŁĄD: Brak prawdziwego DISCORD_TOKEN w pliku .env!")
    print("Discord Developer Portal → aplikacja → Bot → Reset Token.")
    print("Wklej sam token, bez słowa Bot i bez cudzysłowów.")
    sys.exit(1)
if TOKEN.count(".") != 2:
    print("❌ DISCORD_TOKEN ma zły format (Improper token).")
    print("To nie jest token bota. Zresetuj go w portalu i wklej cały, w jednej linii.")
    sys.exit(1)

# ==========================================
#          KONFIGURACJA Z .env
# ==========================================

def _sid(*keys):
    for key in keys:
        raw = (os.getenv(key) or "").strip()
        if raw.isdigit() and int(raw):
            return int(raw)
    return None


def _sids(*keys):
    for key in keys:
        raw = os.getenv(key) or ""
        ids = [int(x) for x in raw.replace(" ", "").split(",") if x.strip().isdigit() and int(x)]
        if ids:
            return ids
    return []


BOT_NAME = os.getenv('BOT_NAME', 'ZenithMC')
GUILD_ID = _sid('GUILD_ID')

KANAL_MUZYCZNY = _sid('KANAL_MUZYCZNY')
KANAL_EVENTY = _sid('KANAL_EVENTY', 'CH_LOGS')
KANAL_ANKIETY = _sid('KANAL_ANKIETY')
KANAL_PROPONUJ = _sid('KANAL_PROPONUJ', 'CH_SUGGESTIONS')
PROPONUJ_ROLE_IDS = _sids('PROPONUJ_ROLE_ID', 'ROLES_STAFF')
KANAL_POWITAN = _sid('KANAL_POWITAN')
KANAL_BOOST = _sid('KANAL_BOOST', 'CH_BOOST_EMBED')
CHANNEL_WYNIKOW_ID = _sid('CHANNEL_WYNIKOW_ID', 'CH_FORMS_RESULTS')
KANAL_LICZENIE = _sid('KANAL_LICZENIE', 'CH_COUNTING')
KANAL_PYTANIA = _sid('KANAL_PYTANIA')
KANAL_WSPOLPRACA = _sid('KANAL_WSPOLPRACA', 'CH_PARTNERSHIPS')
REGULAMIN_CHANNEL_ID = _sid('REGULAMIN_CHANNEL_ID')
REGULAMIN_URL = os.getenv('REGULAMIN_URL', '').strip()
REGULAMIN_ROLE_ID = _sid('REGULAMIN_ROLE_ID', 'ROLE_VERIFIED')
TICKET_CHANNEL_ID = _sid('TICKET_CHANNEL_ID')
TICKET_PING_ROLE_ID = _sid('TICKET_PING_ROLE_ID', 'ROLE_ADMIN_PING')
TICKET_LOG_CHANNEL_ID = _sid('TICKET_LOG_CHANNEL_ID', 'CH_LOGS')
VERIFICATION_CHANNEL_ID = _sid('VERIFICATION_CHANNEL_ID', 'CH_VERIFICATION')

# Poczekalnia (powiadomienia o graczu czekającym na pomoc)
POCZEKALNIA_VC_ID = _sid('POCZEKALNIA_VC_ID', 'CH_WAITING_ROOM')
POCZEKALNIA_PING_ROLE_ID = _sid('POCZEKALNIA_PING_ROLE_ID', 'ROLE_ADMIN_PING')
POCZEKALNIA_NOTIFY_CHANNEL_ID = _sid('POCZEKALNIA_NOTIFY_CHANNEL_ID', 'CH_ADMIN_PING')
KANAL_NAGRAN = _sid('KANAL_NAGRAN', 'CH_RECORDINGS_LOG')
NAGRANIE_MAX_MINUT = int(os.getenv('NAGRANIE_MAX_MINUT', '5') or 5)
WAITING_PING_COOLDOWN = int(os.getenv('WAITING_PING_COOLDOWN', '45') or 45)
POWITANIE_OGG = Path(os.getenv('AUDIO_LOBBY_PATH') or os.getenv('POWITANIE_OGG') or 'powitanie.ogg')
CH_CLOSED_TICKETS_CATEGORY = _sid('CH_CLOSED_TICKETS_CATEGORY')
CLOSED_TICKET_RETENTION_DAYS = int(os.getenv('CLOSED_TICKET_RETENTION_DAYS', '35') or 35)
PARTNERSHIP_REQUIREMENTS_URL = os.getenv('PARTNERSHIP_REQUIREMENTS_URL', '').strip()
PARTNERSHIP_TICKET_URL = os.getenv('PARTNERSHIP_TICKET_URL', '').strip()


# REKRUTACJA
LOGO_URL = os.getenv('LOGO_URL', 'https://i.imgur.com/GKTBOce.png')
BANNER_URL = os.getenv('BANNER_URL', '')

AUTO_ROLES = [int(x.strip()) for x in os.getenv('AUTO_ROLES', '').split(',') if x.strip()]
VERIFICATION_ROLE_ID = int(os.getenv('VERIFICATION_ROLE_ID', 0)) or None
VERIFIED_ROLE_ID = int(os.getenv('VERIFIED_ROLE_ID', '1569047284384010450')) or VERIFICATION_ROLE_ID
VERIFICATION_BANNER_URL = os.getenv('VERIFICATION_BANNER_URL', '').strip() or os.getenv('BANNER_URL', '').strip()
MUTE_ROLE_ID = int(os.getenv('MUTE_ROLE_ID', 0)) or None
WEZWANIE_STRIP_ROLE_ID = int(os.getenv('WEZWANIE_STRIP_ROLE_ID', 0)) or None
WEZWANIE_ROLE_ID = int(os.getenv('WEZWANIE_ROLE_ID', 0)) or None
WEZWANIE_ALLOWED_ROLES = [int(x.strip()) for x in os.getenv('WEZWANIE_ALLOWED_ROLES', '').split(',') if x.strip()]
WEZWANIE_LOG_CHANNEL_ID = int(os.getenv('WEZWANIE_LOG_CHANNEL_ID', 0)) or None
WEZWANIE_VC_ID = int(os.getenv('WEZWANIE_VC_ID', 0)) or None
LINK_IGNORE_ROLES = [int(x.strip()) for x in os.getenv('LINK_IGNORE_ROLES', '').split(',') if x.strip()]

MAX_BASS_LEVEL = int(os.getenv('MAX_BASS_LEVEL', 500))
MAX_VOLUME = int(os.getenv('MAX_VOLUME', 200))
DEFAULT_VOLUME = int(os.getenv('DEFAULT_VOLUME', 100))
MAX_QUEUE_SIZE = int(os.getenv('MAX_QUEUE_SIZE', 50))
VOICE_IDLE_TIMEOUT = int(os.getenv('VOICE_IDLE_TIMEOUT', 300))

MINECRAFT_SERVER_IP = os.getenv('MINECRAFT_SERVER_IP', 'zenithmc.pl')
# Port opcjonalny – jeśli nie ustawisz w .env, używany jest domyślny 25565
_port_env = os.getenv('MINECRAFT_SERVER_PORT', '').strip()
MINECRAFT_SERVER_PORT = int(_port_env) if _port_env else 25565

LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

# Właściciele bota (mogą używać /listaserwery i /opuscserwer)
# W .env: OWNER_IDS=123456789,987654321
OWNER_IDS = [int(x.strip()) for x in os.getenv('OWNER_IDS', '').split(',') if x.strip()]


# ==========================================
#          KONFIGURACJA LOGÓW
# ==========================================

LOG_FORMAT = '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s'
DATE_FORMAT = '%Y-%m-%d %H:%M:%S'

logger = logging.getLogger('ZenithMC')
logger.setLevel(getattr(logging, LOG_LEVEL.upper(), logging.INFO))

file_handler = logging.FileHandler('logs.log', encoding='utf-8')
file_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
logger.addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter(LOG_FORMAT, DATE_FORMAT))
logger.addHandler(console_handler)

# ==========================================
#          ANTY-SPAM
# ==========================================

ANTI_SPAM_CONFIG = {
    "enabled": True,
    "max_messages": 5,
    "interval": 10,
    "punishment": "mute",
    "punishment_time": 300,
    "ignore_roles": [int(x.strip()) for x in os.getenv('ANTI_SPAM_IGNORE_ROLES', '').split(',') if x.strip()],
    "block_links": True,
    "allowed_domains": ["youtube.com", "youtu.be", "twitch.tv", "discord.com/channels"],
    "link_punishment": "warn",
    "block_invites": True,
    "invite_punishment": "mute",
    "invite_punishment_time": 600,
    "ignored_channels": [int(x.strip()) for x in os.getenv('ANTI_SPAM_IGNORED_CHANNELS', '').split(',') if x.strip()]
}

# ==========================================
#          EVENTY
# ==========================================

AUTO_EVENTS = {
    "walentynki": {"name": "Walentynki", "emoji": "❤️", "color": "pink", "start_date": (2,1), "end_date": (2,28), "commands": ["zagraj","garaz","podlej"], "description": "Zbieraj róże, podlewaj kwiaty i szukaj skarbów w garażu sąsiada!", "rewards": ["róże","monety","skarb"]},
    "boze_narodzenie": {"name": "Boże Narodzenie", "emoji": "🎄", "color": "red", "start_date": (12,1), "end_date": (12,31), "commands": ["mikolaj","prezent","choinka","piernik"], "description": "Uściskaj Mikołaja, odbierz prezent i udekoruj choinkę!", "rewards": ["prezenty","monety","bonus XP"]},
    "nowy_rok": {"name": "Nowy Rok", "emoji": "🎆", "color": "gold", "start_date": (12,28), "end_date": (1,5), "commands": ["fajerwerki","szampan","postanowienia"], "description": "Odpal fajerwerki, wznieś toast i złóż postanowienia!", "rewards": ["monety","bonus XP","role"]},
    "wielkanoc": {"name": "Wielkanoc", "emoji": "🐣", "color": "green", "start_date": (3,20), "end_date": (4,10), "commands": ["jajko","zajaczek","koszyczek"], "description": "Szukaj jajek, spotkaj zajączka i zapełnij koszyczek!", "rewards": ["czekoladki","monety","rola"]},
    "halloween": {"name": "Halloween", "emoji": "🎃", "color": "orange", "start_date": (10,25), "end_date": (11,2), "commands": ["dynia","cukierek","duch"], "description": "Wytnij dynię, zbieraj cukierki i spotkaj ducha!", "rewards": ["cukierki","monety","straszne skarby"]},
    "letnie_wakacje": {"name": "Letnie Wakacje", "emoji": "🏖️", "color": "blue", "start_date": (6,20), "end_date": (9,1), "commands": ["plaza","lody","wakacyjny_raj"], "description": "Idź na plażę, zjedz lody i wybierz się na wakacyjny raj!", "rewards": ["muszelki","monety","bonus XP"]}
}

# ==========================================
#          PRACA
# ==========================================

JOBS = {
    "gornik": {"name": "⛏️ Górnik", "min_salary": 50, "max_salary": 150, "cooldown": 3600, "description": "Wydobywasz węgiel i diamenty!", "items": ["węgiel","diament","złoto"]},
    "rybak": {"name": "🎣 Rybak", "min_salary": 40, "max_salary": 120, "cooldown": 3600, "description": "Łowisz ryby na sprzedaż!", "items": ["śledź","łosoś","tuńczyk"]},
    "kucharz": {"name": "🍳 Kucharz", "min_salary": 30, "max_salary": 100, "cooldown": 3600, "description": "Gotujesz pyszne dania!", "items": ["zupa","stek","deser"]},
    "haker": {"name": "💻 Haker", "min_salary": 100, "max_salary": 300, "cooldown": 7200, "description": "Włamujesz się do systemów!", "items": ["kod","baza danych","serwer"]},
    "detektyw": {"name": "🕵️ Detektyw", "min_salary": 60, "max_salary": 200, "cooldown": 5400, "description": "Rozwiązujesz tajemnicze sprawy!", "items": ["dowód","tajemnica","ślad"]}
}

# ==========================================
#          GRY
# ==========================================

GAME_COOLDOWNS = {"ukradnij": 300, "ruletka": 60, "rzutmoneta": 30, "karty": 120}

# ==========================================
#          IMPREZY
# ==========================================

PARTY_CONFIG = {"cost": 20, "duration": 3600, "cooldown": 86400,
    "rewards": {"money": {"min": 50, "max": 200}, "xp": {"min": 30, "max": 100}, "items": ["🍺 Piwo", "🍕 Pizza", "🎵 Muzyka", "💃 Taniec", "🎤 Karaoke"]}}

# ==========================================
#          ŁOWIENIE RYBEK
# ==========================================

FISHING_CONFIG = {
    "enabled": True, "cooldown": 300, "fishing_rod_cost": 100,
    "fish_types": {
        "common1": {"name": "🐟 Płoć", "emoji": "🐟", "chance": 8, "min": 5, "max": 12, "rarity": "Pospolita", "color": 0x808080},
        "common2": {"name": "🐟 Ukleja", "emoji": "🐟", "chance": 7, "min": 4, "max": 10, "rarity": "Pospolita", "color": 0x808080},
        "uncommon1": {"name": "🐠 Okoń", "emoji": "🐠", "chance": 6, "min": 15, "max": 28, "rarity": "Niezbyt pospolita", "color": 0x32CD32},
        "rare1": {"name": "🎣 Szczupak", "emoji": "🎣", "chance": 4, "min": 35, "max": 55, "rarity": "Rzadka", "color": 0x1E90FF},
        "epic1": {"name": "🐡 Karp", "emoji": "🐡", "chance": 2, "min": 80, "max": 120, "rarity": "Epicka", "color": 0x9B59B6},
        "legendary1": {"name": "🐉 Złota Rybka", "emoji": "🐉", "chance": 1.5, "min": 200, "max": 350, "rarity": "Legendarna", "color": 0xFFD700},
        "mythic1": {"name": "🌊 Lewiatan", "emoji": "🌊", "chance": 0.5, "min": 1000, "max": 2000, "rarity": "Mityczna", "color": 0xFF4500}
    },
    "shop_items": {"fishing_rod": {"name": "🎣 Wędka", "cost": 100}, "bait": {"name": "🐛 Przynęta", "cost": 50},
                   "super_bait": {"name": "🪱 Super Przynęta", "cost": 150}, "golden_rod": {"name": "✨ Złota Wędka", "cost": 500},
                   "lucky_charm": {"name": "🍀 Szczęśliwy amulet", "cost": 300}}
}

START_MONEY = 100
DAILY_REWARD = 50
# System poziomów usunięty

# ==========================================
#          BAZA DANYCH (JSON)
# ==========================================

class Database:
    def __init__(self):
        self.data = {}
        self.load()
    
    def load(self):
        try:
            with open('data.json', 'r') as f:
                self.data = json.load(f)
        except:
            self.data = {
                'users': {}, 'guilds': {}, 'economy': {}, 'daily': {},
                'warns': {}, 'mutes': {}, 'rewards': {}, 'fishing': {},
                'music_queues': {}, 'volume_levels': {}, 'events': {},
                'suggestions': {}, 'polls': {}, 'spam_tracker': {},
                'event_claims': {}, 'ai_channel': {},
                'music_library': {}, 'contests': {},
                'features': {}, 'changelog': []
            }
            self.save()
    
    def save(self):
        with open('data.json', 'w') as f:
            json.dump(self.data, f, indent=4)
    
    def get_user(self, user_id):
        user_id = str(user_id)
        if user_id not in self.data['users']:
            self.data['users'][user_id] = {
                'money': START_MONEY,
                'level': 1,
                'xp': 0,
                'total_xp': 0,
                'warns': 0,
                'joined_at': str(datetime.datetime.now()),
                'last_daily': None,
                'work_last_time': None,
                'work_job': None,
                'game_last_time': {},
                'last_party': 0,
                'party_active': False,
                'party_end': None,
                'events': {
                    'fresh_roses': 0, 'wilted_roses': 0, 'has_water_can': True,
                    'game_last_play': None, 'water_last_use': None, 'memory_field': None,
                    'found_treasures': [], 'candies': 0, 'eggs': 0, 'presents': 0,
                    'węgiel': 0, 'diament': 0, 'złoto': 0, 'śledź': 0, 'łosoś': 0,
                    'tuńczyk': 0, 'zupa': 0, 'stek': 0, 'deser': 0, 'kod': 0,
                    'baza danych': 0, 'serwer': 0, 'dowód': 0, 'tajemnica': 0, 'ślad': 0
                },
                'fishing': {
                    'has_rod': False, 'has_golden_rod': False, 'has_lucky_charm': False,
                    'bait': 0, 'super_bait': 0, 'fish_caught': [], 'last_fish': None,
                    'total_fish': 0, 'total_value': 0
                },
                'ai_conversations': []
            }
            self.save()
        return self.data['users'][user_id]
    
    def get_library(self, user_id):
        uid = str(user_id)
        if uid not in self.data['music_library']:
            self.data['music_library'][uid] = []
        return self.data['music_library'][uid]
    
    def add_to_library(self, user_id, song_data):
        uid = str(user_id)
        if uid not in self.data['music_library']:
            self.data['music_library'][uid] = []
        for s in self.data['music_library'][uid]:
            if s.get('url') == song_data.get('url'):
                return False
        self.data['music_library'][uid].append(song_data)
        self.save()
        return True
    
    def remove_from_library(self, user_id, index):
        uid = str(user_id)
        lib = self.get_library(uid)
        if 1 <= index <= len(lib):
            removed = lib.pop(index-1)
            self.save()
            return removed
        return None
    
    def set_ai_channel(self, guild_id, channel_id):
        guild_id = str(guild_id)
        if 'ai_channel' not in self.data:
            self.data['ai_channel'] = {}
        self.data['ai_channel'][guild_id] = str(channel_id)
        self.save()
    
    def get_ai_channel(self, guild_id):
        guild_id = str(guild_id)
        return self.data.get('ai_channel', {}).get(guild_id)
    
    def remove_ai_channel(self, guild_id):
        guild_id = str(guild_id)
        if 'ai_channel' in self.data and guild_id in self.data['ai_channel']:
            del self.data['ai_channel'][guild_id]
            self.save()
            return True
        return False
    
    def add_money(self, user_id, amount):
        u = self.get_user(user_id)
        u['money'] += amount
        self.save()
    
    def remove_money(self, user_id, amount):
        u = self.get_user(user_id)
        if u['money'] >= amount:
            u['money'] -= amount
            self.save()
            return True
        return False
    
    def add_xp(self, user_id, amount):
        u = self.get_user(user_id)
        u['xp'] += amount
        u['total_xp'] += amount
        leveled = False
        while u['xp'] >= u['level'] * 100:
            u['xp'] -= u['level'] * 100
            u['level'] += 1
            leveled = True
            u['money'] += 50
        self.save()
        return leveled, u['level']-1, u['level']
    
    def add_warn(self, user_id, reason, moderator):
        uid = str(user_id)
        if uid not in self.data['warns']:
            self.data['warns'][uid] = []
        warn = {'reason': reason, 'moderator': moderator, 'date': str(datetime.datetime.now()), 'warn_id': len(self.data['warns'][uid])+1}
        self.data['warns'][uid].append(warn)
        u = self.get_user(user_id)
        u['warns'] = len(self.data['warns'][uid])
        self.save()
        return warn
    
    def add_mute(self, user_id, duration, reason):
        uid = str(user_id)
        self.data['mutes'][uid] = {'end_time': time.time()+duration, 'reason': reason, 'duration': duration}
        self.save()
    
    def is_muted(self, user_id):
        uid = str(user_id)
        if uid in self.data['mutes']:
            if time.time() < self.data['mutes'][uid]['end_time']:
                return True
            else:
                del self.data['mutes'][uid]
                self.save()
        return False
    
    def can_work(self, user_id):
        u = self.get_user(user_id)
        last = u.get('work_last_time')
        if not last:
            return True, 0
        elapsed = time.time() - last
        if elapsed >= 3600:
            return True, 0
        return False, 3600 - elapsed
    
    def set_work(self, user_id, job, salary, item):
        u = self.get_user(user_id)
        u['work_last_time'] = time.time()
        u['work_job'] = job
        self.add_money(user_id, salary)
        self.add_event_item(user_id, item, 1)
        self.save()
    
    def can_play_game(self, user_id, game):
        u = self.get_user(user_id)
        last = u['game_last_time'].get(game, 0)
        cd = GAME_COOLDOWNS.get(game, 60)
        elapsed = time.time() - last
        if elapsed >= cd:
            return True, 0
        return False, cd - elapsed
    
    def set_game_played(self, user_id, game):
        u = self.get_user(user_id)
        u['game_last_time'][game] = time.time()
        self.save()
    
    def can_party(self, user_id):
        u = self.get_user(user_id)
        last = u.get('last_party', 0)
        elapsed = time.time() - last
        if elapsed >= PARTY_CONFIG["cooldown"]:
            return True, 0
        return False, PARTY_CONFIG["cooldown"] - elapsed
    
    def start_party(self, user_id):
        u = self.get_user(user_id)
        u['last_party'] = time.time()
        u['party_active'] = True
        u['party_end'] = time.time() + PARTY_CONFIG["duration"]
        self.save()
    
    def end_party(self, user_id):
        u = self.get_user(user_id)
        u['party_active'] = False
        u['party_end'] = None
        self.save()
    
    def is_party_active(self, user_id):
        u = self.get_user(user_id)
        if u.get('party_active') and time.time() < u.get('party_end', 0):
            return True
        self.end_party(user_id)
        return False
    
    def add_suggestion(self, sid, uid, content, cid, author_name="", image_url=""):
        self.data['suggestions'][str(sid)] = {
            'user_id': uid,
            'content': content,
            'channel_id': cid,
            'status': 'pending',
            'created_at': str(datetime.datetime.now()),
            'upvotes': 0,
            'downvotes': 0,
            'voters': [],
            'author_name': author_name,
            'image_url': image_url or "",
        }
        self.save()
        return sid
    
    def update_suggestion_status(self, sid, status):
        if str(sid) in self.data['suggestions']:
            self.data['suggestions'][str(sid)]['status'] = status
            self.save()
            return True
        return False
    
    def vote_suggestion(self, sid, user_id, vote_type):
        sug = self.data['suggestions'].get(str(sid))
        if not sug:
            return False, "Sugestia nie istnieje"
        if str(user_id) in sug.get('voters', []):
            return False, "Już głosowałeś"
        if vote_type == 'up':
            sug['upvotes'] = sug.get('upvotes', 0) + 1
        elif vote_type == 'down':
            sug['downvotes'] = sug.get('downvotes', 0) + 1
        else:
            return False, "Nieprawidłowy typ głosu"
        sug.setdefault('voters', []).append(str(user_id))
        self.save()
        return True, "Głos oddany!"
    
    def add_poll(self, pid, uid, q, opts, cid):
        self.data['polls'][str(pid)] = {
            'user_id': uid, 'question': q, 'options': opts,
            'votes': [0]*len(opts), 'voters': [],
            'channel_id': cid, 'created_at': str(datetime.datetime.now())
        }
        self.save()
        return pid
    
    def get_poll(self, pid):
        return self.data['polls'].get(str(pid))
    
    def vote_poll(self, pid, uid, opt_idx):
        poll = self.get_poll(pid)
        if not poll:
            return False, "Ankieta nie istnieje"
        if uid in poll['voters']:
            return False, "Już głosowałeś"
        if opt_idx < 0 or opt_idx >= len(poll['options']):
            return False, "Nieprawidłowa opcja"
        poll['votes'][opt_idx] += 1
        poll['voters'].append(uid)
        self.save()
        return True, "Głos oddany!"
    
    def has_user_claimed_event(self, user_id, event_name, cmd):
        return self.data.get('event_claims', {}).get(str(user_id), {}).get(event_name, {}).get(cmd, False)
    
    def mark_user_claimed_event(self, user_id, event_name, cmd):
        self.data.setdefault('event_claims', {}).setdefault(str(user_id), {}).setdefault(event_name, {})[cmd] = True
        self.save()
    
    def add_message_tracker(self, user_id, channel_id):
        now = time.time()
        self.data.setdefault('spam_tracker', {}).setdefault(user_id, {}).setdefault(channel_id, []).append(now)
        if len(self.data['spam_tracker'][user_id][channel_id]) > 20:
            self.data['spam_tracker'][user_id][channel_id] = self.data['spam_tracker'][user_id][channel_id][-20:]
        self.save()
    
    def get_message_tracker(self, user_id, channel_id):
        return self.data.get('spam_tracker', {}).get(user_id, {}).get(channel_id, [])
    
    def can_fish(self, user_id):
        u = self.get_user(user_id)
        last = u['fishing'].get('last_fish')
        if not last:
            return True
        return time.time() - last >= 300
    
    def set_fished(self, user_id):
        u = self.get_user(user_id)
        u['fishing']['last_fish'] = time.time()
        self.save()
    
    def add_fish(self, user_id, name, value, rarity):
        u = self.get_user(user_id)
        u['fishing']['fish_caught'].append({
            'name': name, 'value': value, 'rarity': rarity,
            'time': str(datetime.datetime.now())
        })
        u['fishing']['total_fish'] += 1
        u['fishing']['total_value'] += value
        self.save()
    
    def add_bait(self, user_id, amt):
        u = self.get_user(user_id)
        u['fishing']['bait'] += amt
        self.save()
    
    def use_bait(self, user_id):
        u = self.get_user(user_id)
        if u['fishing']['bait'] > 0:
            u['fishing']['bait'] -= 1
            self.save()
            return True
        return False
    
    def add_super_bait(self, user_id, amt):
        u = self.get_user(user_id)
        u['fishing']['super_bait'] += amt
        self.save()
    
    def use_super_bait(self, user_id):
        u = self.get_user(user_id)
        if u['fishing']['super_bait'] > 0:
            u['fishing']['super_bait'] -= 1
            self.save()
            return True
        return False
    
    def buy_item(self, user_id, item_id):
        u = self.get_user(user_id)
        if item_id == "fishing_rod":
            if u['money'] >= 100:
                u['money'] -= 100
                u['fishing']['has_rod'] = True
                self.save()
                return True, "Kupiłeś wędkę! 🎣"
            return False, "Nie masz 100💰!"
        elif item_id == "bait":
            if u['money'] >= 50:
                u['money'] -= 50
                self.add_bait(user_id, 1)
                return True, "Kupiłeś przynętę! 🐛"
            return False, "Nie masz 50💰!"
        elif item_id == "super_bait":
            if u['money'] >= 150:
                u['money'] -= 150
                self.add_super_bait(user_id, 1)
                return True, "Kupiłeś super przynętę! 🪱"
            return False, "Nie masz 150💰!"
        elif item_id == "golden_rod":
            if u['money'] >= 500:
                u['money'] -= 500
                u['fishing']['has_golden_rod'] = True
                return True, "Kupiłeś Złotą Wędkę! ✨"
            return False, "Nie masz 500💰!"
        elif item_id == "lucky_charm":
            if u['money'] >= 300:
                u['money'] -= 300
                u['fishing']['has_lucky_charm'] = True
                return True, "Kupiłeś Szczęśliwy Amulet! 🍀"
            return False, "Nie masz 300💰!"
        return False, "Nie ma takiego przedmiotu!"
    
    def add_event_item(self, user_id, item, amt):
        u = self.get_user(user_id)
        if item in u['events']:
            u['events'][item] += amt
        else:
            u['events'][item] = amt
        self.save()
    
    def add_fresh_rose(self, user_id, amt):
        return self.add_event_item(user_id, 'fresh_roses', amt)
    
    def add_wilted_rose(self, user_id, amt):
        return self.add_event_item(user_id, 'wilted_roses', amt)
    
    def can_play_memory_game(self, user_id):
        u = self.get_user(user_id)
        last = u['events'].get('game_last_play')
        if not last:
            return True
        return time.time() - last >= 600
    
    def set_memory_game_played(self, user_id):
        u = self.get_user(user_id)
        u['events']['game_last_play'] = time.time()
        self.save()
    
    def can_water(self, user_id):
        u = self.get_user(user_id)
        last = u['events'].get('water_last_use')
        if not last:
            return True
        return time.time() - last >= 3600
    
    def set_water_used(self, user_id):
        u = self.get_user(user_id)
        u['events']['water_last_use'] = time.time()
        self.save()
    
    def set_memory_field(self, user_id, field):
        u = self.get_user(user_id)
        u['events']['memory_field'] = field
        self.save()
    
    def get_memory_field(self, user_id):
        return self.get_user(user_id)['events'].get('memory_field')
    
    def clear_memory_field(self, user_id):
        u = self.get_user(user_id)
        u['events']['memory_field'] = None
        self.save()
    
    def add_ai_conversation(self, user_id, msg, resp):
        u = self.get_user(user_id)
        u.setdefault('ai_conversations', []).append({
            'message': msg, 'response': resp, 'timestamp': str(datetime.datetime.now())
        })
        if len(u['ai_conversations']) > 20:
            u['ai_conversations'] = u['ai_conversations'][-20:]
        self.save()
    
    # KONKURSY
    def add_contest(self, contest_id, data):
        self.data['contests'][str(contest_id)] = data
        self.save()
    
    def get_contest(self, contest_id):
        return self.data['contests'].get(str(contest_id))
    
    def remove_contest(self, contest_id):
        if str(contest_id) in self.data['contests']:
            del self.data['contests'][str(contest_id)]
            self.save()
            return True
        return False

    # --- PRZEŁĄCZNIKI FUNKCJI ---
    DEFAULT_FEATURES = {
        "ai": True,
        "music": True,
        "economy": True,
        "fishing": True,
        "games": True,
        "events": True,
        "antispam": True,
        "welcome": True,
        "boost": True,
        "tts": True,
        "verification": True,
    }

    def get_features(self, guild_id):
        gid = str(guild_id)
        self.data.setdefault("features", {})
        if gid not in self.data["features"]:
            self.data["features"][gid] = dict(self.DEFAULT_FEATURES)
            self.save()
        # uzupełnij brakujące klucze
        for k, v in self.DEFAULT_FEATURES.items():
            if k not in self.data["features"][gid]:
                self.data["features"][gid][k] = v
        return self.data["features"][gid]

    def is_feature_enabled(self, guild_id, feature):
        feats = self.get_features(guild_id)
        return bool(feats.get(feature, True))

    def toggle_feature(self, guild_id, feature):
        feats = self.get_features(guild_id)
        if feature not in feats:
            feats[feature] = True
        feats[feature] = not feats[feature]
        self.save()
        return feats[feature]

    def set_feature(self, guild_id, feature, enabled: bool):
        feats = self.get_features(guild_id)
        feats[feature] = bool(enabled)
        self.save()
        return feats[feature]


    # --- CHANGELOG ---
    def get_changelog(self):
        self.data.setdefault('changelog', [])
        return self.data['changelog']

    def add_changelog_entry(self, title, text, author_id=None):
        self.data.setdefault('changelog', [])
        entry = {
            'id': int(time.time() * 1000) % 1000000000,
            'title': title,
            'text': text,
            'author_id': author_id,
            'date': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),
        }
        self.data['changelog'].insert(0, entry)  # najnowsze na górze
        # max 30 wpisów
        self.data['changelog'] = self.data['changelog'][:30]
        self.save()
        return entry

    def remove_changelog_entry(self, entry_id):
        self.data.setdefault('changelog', [])
        before = len(self.data['changelog'])
        self.data['changelog'] = [e for e in self.data['changelog'] if str(e.get('id')) != str(entry_id)]
        self.save()
        return len(self.data['changelog']) < before

    def clear_changelog(self):
        self.data['changelog'] = []
        self.save()


db = Database()

# ==========================================
#          FUNKCJE POMOCNICZE
# ==========================================

bass_boost_enabled = {}
bass_boost_level = {}
current_playing = {}
repeat_mode = {}
shuffle_mode = {}
music_queues = {}
volume_levels = {}
voice_idle_timer = {}
panel_messages = {}
play_start_time = {}
reloading = {}

# Sterowanie głosem (bez nagrywania rozmów)
STT_TMP_DIR = Path("stt_tmp")
STT_TMP_DIR.mkdir(exist_ok=True)
voice_listen = {}           # guild_id -> {sink, channel_id, vc}
voice_control_enabled = {}
voice_last_commands = {}
_voice_stay_out = set()     # po ręcznym wyjściu nie wracaj sam


async def leave_voice(guild: discord.Guild):
    """Rozłącza bota z VC i blokuje auto-reconnect."""
    if not guild:
        return
    gid = guild.id
    _voice_stay_out.add(gid)
    voice_control_enabled[gid] = False
    rec = voice_listen.pop(gid, None)
    if rec and rec.get("sink"):
        try:
            rec["sink"].cleanup()
        except Exception:
            pass
    vc = guild.voice_client
    if vc:
        try:
            if hasattr(vc, "stop_listening"):
                vc.stop_listening()
        except Exception:
            pass
        try:
            if vc.is_playing() or vc.is_paused():
                vc.stop()
        except Exception:
            pass
        try:
            await vc.disconnect(force=True)
        except Exception:
            pass
    try:
        await guild.change_voice_state(channel=None)
    except Exception:
        pass
    music_queues[gid] = []
    current_playing.pop(gid, None)
    repeat_mode.pop(gid, None)
    shuffle_mode.pop(gid, None)
    voice_idle_timer.pop(gid, None)


async def connect_voice(channel: discord.VoiceChannel, *, recv: bool = False):
    """Łączy z VC bez auto-reconnect (żeby kick/stop nie wciągał bota z powrotem)."""
    guild = channel.guild
    gid = guild.id
    _voice_stay_out.discard(gid)
    vc = guild.voice_client
    if vc and vc.is_connected() and vc.channel and vc.channel.id == channel.id:
        return vc
    if vc:
        try:
            await vc.disconnect(force=True)
        except Exception:
            pass
        await asyncio.sleep(0.35)
    kwargs = {
        "reconnect": False,
        "timeout": 20,
        "self_deaf": not recv,
        "self_mute": False,
    }
    if recv and HAS_VOICE_RECV and voice_recv:
        kwargs["cls"] = voice_recv.VoiceRecvClient
    return await channel.connect(**kwargs)


async def send_log(guild, embed, file=None):
    """Wysyła log na kanał KANAL_EVENTY"""
    if KANAL_EVENTY:
        channel = guild.get_channel(KANAL_EVENTY)
        if channel:
            try:
                await channel.send(embed=embed, file=file)
                logger.info(f"Log wysłany na kanał #{channel.name}")
            except Exception as e:
                logger.error(f"Nie udało się wysłać loga: {e}")
        else:
            logger.warning(f"Nie znaleziono kanału o ID {KANAL_EVENTY}")
    else:
        logger.warning("KANAL_EVENTY nie jest ustawiony w .env")

def log_action(action_type, guild_id=None, user_id=None, target_id=None, details=None, status="SUCCESS"):
    log_msg = f"[{action_type}]"
    if guild_id:
        log_msg += f" Guild:{guild_id}"
    if user_id:
        log_msg += f" User:{user_id}"
    if target_id:
        log_msg += f" Target:{target_id}"
    if details:
        log_msg += f" {details}"
    if status != "SUCCESS":
        log_msg += f" [{status}]"
    
    if status == "ERROR":
        logger.error(log_msg)
    elif status == "WARNING":
        logger.warning(log_msg)
    else:
        logger.info(log_msg)

def get_ffmpeg_options(guild_id):
    base = {
        'before_options': '-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
        'options': '-vn -loglevel warning'
    }
    if bass_boost_enabled.get(guild_id, False):
        level = min(bass_boost_level.get(guild_id, 8), MAX_BASS_LEVEL)
        # Bass + lekka kompresja/limiter żeby nie było przesterowania
        if level > 20:
            base['options'] = f'-vn -loglevel warning -af "bass=g={level}:f=100,acompressor=threshold=-20dB:ratio=4:attack=20:release=250,alimiter=limit=0.9"'
        else:
            base['options'] = f'-vn -loglevel warning -af "bass=g={level}:f=100"'
    return base

def is_url(text):
    return bool(re.match(r'^https?://[^\s]+$', text.strip(), re.I))

def get_minecraft_status(ip=None, port=None):
    """Pobiera pełny status serwera Minecraft. Zwraca dict lub None."""
    ip = ip or MINECRAFT_SERVER_IP
    port = port if port is not None else MINECRAFT_SERVER_PORT
    try:
        if port and int(port) != 25565:
            url = f"https://api.mcsrvstat.us/2/{ip}:{port}"
        else:
            url = f"https://api.mcsrvstat.us/2/{ip}"
        response = requests.get(url, timeout=6)
        if response.status_code != 200:
            return None
        data = response.json()
        players = data.get('players') or {}
        motd_list = (data.get('motd') or {}).get('clean') or ['']
        motd = motd_list[0] if motd_list else ''
        return {
            'online': bool(data.get('online')),
            'players_online': players.get('online', 0) if data.get('online') else 0,
            'players_max': players.get('max', 0) if data.get('online') else 0,
            'player_list': players.get('list') or [],
            'motd': motd,
            'version': data.get('version') or '?',
            'protocol': (data.get('protocol') or {}).get('name') if isinstance(data.get('protocol'), dict) else data.get('protocol'),
            'hostname': data.get('hostname') or ip,
            'ip': data.get('ip') or ip,
            'port': data.get('port') or port,
            'software': data.get('software') or '',
            'icon': data.get('icon'),
        }
    except Exception as e:
        logger.error(f"Błąd pobierania statusu Minecraft: {e}")
        return None


def get_minecraft_players(ip=None, port=None):
    """Kompatybilność wsteczna – zwraca (online, max, motd) lub (None, None, None)."""
    status = get_minecraft_status(ip, port)
    if not status or not status.get('online'):
        return None, None, None
    return status['players_online'], status['players_max'], status['motd']


def create_server_status_embed(status=None):
    """Tworzy ładny embed ze statusem serwera."""
    if status is None:
        status = get_minecraft_status()
    ip_display = MINECRAFT_SERVER_IP

    if not status:
        embed = discord.Embed(
            title="Status serwera",
            description=f"Nie udało się pobrać statusu serwera `{ip_display}`.",
            color=0xED4245
        )
        embed.set_footer(text=BOT_NAME)
        return embed

    if status['online']:
        color = 0x57F287
        state = "Online"
        players = f"**{status['players_online']}** / **{status['players_max']}**"
    else:
        color = 0xED4245
        state = "Offline"
        players = "—"

    embed = discord.Embed(
        title="Status serwera Minecraft",
        description=f"**Adres:** `{ip_display}`",
        color=color
    )
    embed.add_field(name="Status", value=state, inline=True)
    embed.add_field(name="Gracze", value=players, inline=True)
    embed.add_field(name="Wersja", value=str(status.get('version') or '?'), inline=True)

    if status.get('motd'):
        embed.add_field(name="MOTD", value=status['motd'][:200], inline=False)

    player_list = status.get('player_list') or []
    if player_list:
        names = ", ".join(player_list[:20])
        if len(player_list) > 20:
            names += f" (+{len(player_list) - 20})"
        embed.add_field(name="Lista graczy", value=names, inline=False)

    if status.get('software'):
        embed.add_field(name="Silnik", value=status['software'], inline=True)

    embed.set_footer(text=f"{BOT_NAME} • {ip_display}")
    embed.timestamp = datetime.datetime.now()
    return embed

def get_random_fish(has_bait=False, has_golden=False, has_super=False, has_lucky=False):
    fish = FISHING_CONFIG["fish_types"]
    items, chances = [], []
    for k, f in fish.items():
        c = f["chance"]
        if has_bait and f["rarity"] in ["Rzadka","Epicka","Legendarna","Mityczna"]:
            c += 2
        if has_super and f["rarity"] in ["Epicka","Legendarna","Mityczna"]:
            c += 5
        if has_golden and f["rarity"] in ["Legendarna","Mityczna"]:
            c += 3
        if has_lucky and f["rarity"] == "Mityczna":
            c *= 2
        items.append((k, f))
        chances.append(c)
    total = sum(chances)
    r = random.uniform(0, total)
    cum = 0
    for i, c in enumerate(chances):
        cum += c
        if r <= cum:
            k, f = items[i]
            val = random.randint(f["min"], f["max"])
            return k, f["name"], f["emoji"], val, f["rarity"], f["color"]
    return "common1", "🐟 Płoć", "🐟", random.randint(5,12), "Pospolita", 0x808080

def get_random_treasure():
    return random.choice([
        {"name": "💰 Stara moneta", "value": 50, "type": "money", "emoji": "💰"},
        {"name": "💍 Złoty pierścionek", "value": 100, "type": "money", "emoji": "💍"},
        {"name": "📜 Stary list", "value": 25, "type": "money", "emoji": "📜"},
        {"name": "🌹 Świeża róża", "value": 1, "type": "fresh", "emoji": "🌹"},
        {"name": "🥀 Zwiędła róża", "value": 1, "type": "wilted", "emoji": "🥀"},
        {"name": "💎 Kryształ", "value": 200, "type": "money", "emoji": "💎"},
        {"name": "🏺 Stara waza", "value": 150, "type": "money", "emoji": "🏺"},
    ])

def get_poll_emoji(idx):
    emojis = ["1️⃣","2️⃣","3️⃣","4️⃣","5️⃣","6️⃣","7️⃣","8️⃣","9️⃣","🔟"]
    return emojis[idx] if idx < len(emojis) else "🔢"

def is_event_active(event_name):
    if event_name not in AUTO_EVENTS:
        return False
    e = AUTO_EVENTS[event_name]
    now = datetime.datetime.now()
    start = (e["start_date"][0], e["start_date"][1])
    end = (e["end_date"][0], e["end_date"][1])
    cur = (now.month, now.day)
    if start[0] == end[0]:
        return start[0] == cur[0] and start[1] <= cur[1] <= end[1]
    else:
        if cur[0] == start[0] and cur[1] >= start[1]:
            return True
        if cur[0] == end[0] and cur[1] <= end[1]:
            return True
        return False

def get_active_events():
    return [(name, e) for name, e in AUTO_EVENTS.items() if is_event_active(name)]

def contains_discord_invite(text):
    return bool(re.search(r'discord\.(?:gg|com/invite|me)/\S+', text, re.I))

def contains_link(text):
    urls = re.findall(r'https?://[^\s]+', text, re.I)
    if not urls:
        return False
    allowed = ANTI_SPAM_CONFIG.get("allowed_domains", [])
    for url in urls:
        domain = re.search(r'https?://(?:www\.)?([^/]+)', url, re.I)
        if domain:
            d = domain.group(1).lower()
            if not any(ad in d for ad in allowed):
                return True
    return False

async def apply_punishment(guild, member, action, reason, duration=None):
    if action == "warn":
        db.add_warn(member.id, reason, "Auto-mod")
        embed = discord.Embed(
            title="⚠️ Ostrzeżenie",
            description=f"{member.mention} otrzymał ostrzeżenie za: {reason}",
            color=discord.Color.orange()
        )
        await send_log(guild, embed)
        try:
            await member.send(f"⚠️ Ostrzeżenie za: {reason}")
        except:
            pass
    elif action == "mute":
        role = guild.get_role(MUTE_ROLE_ID) if MUTE_ROLE_ID else None
        if role:
            await member.add_roles(role, reason=reason)
            if duration:
                db.add_mute(member.id, duration, reason)
                embed = discord.Embed(
                    title="🔇 Wyciszenie",
                    description=f"{member.mention} został wyciszony na {duration//60} minut za: {reason}",
                    color=discord.Color.orange()
                )
                await send_log(guild, embed)
                async def unmute():
                    await asyncio.sleep(duration)
                    await member.remove_roles(role)
                asyncio.create_task(unmute())
    elif action == "kick":
        await member.kick(reason=reason)
        embed = discord.Embed(
            title="👢 Wyrzucenie",
            description=f"{member.mention} został wyrzucony za: {reason}",
            color=discord.Color.orange()
        )
        await send_log(guild, embed)
    elif action == "ban":
        await member.ban(reason=reason)
        embed = discord.Embed(
            title="🔨 Ban",
            description=f"{member.mention} został zbanowany za: {reason}",
            color=discord.Color.red()
        )
        await send_log(guild, embed)

# ==========================================
#          MUZYKA – KOLEJKI I ODTWARZANIE
# ==========================================

YDL_OPTIONS = {
    'format': 'bestaudio/best',
    'quiet': True,
    'no_warnings': True,
    'noplaylist': True,
    'extract_flat': False,
    'ignoreerrors': False,
    'default_search': 'ytsearch',
    'geo_bypass': True,
    'nocheckcertificate': True,
    'source_address': '0.0.0.0',
    'extractor_args': {
        'youtube': {'player_client': ['tv', 'web']},
    },
}

async def play_next(guild_id):
    if repeat_mode.get(guild_id) == 'one' and guild_id in current_playing:
        song = current_playing[guild_id]
        if song:
            await play_song(guild_id, song)
            return
    q = music_queues.get(guild_id, [])
    if q:
        if shuffle_mode.get(guild_id, False):
            random.shuffle(q)
        song = q.pop(0)
        music_queues[guild_id] = q
        await play_song(guild_id, song)

async def play_song(guild_id, song):
    guild = bot.get_guild(guild_id)
    if not guild:
        return False
    if guild_id in _voice_stay_out:
        return False
    vc = guild.voice_client
    if not vc or not vc.is_connected():
        logger.error("play_song: brak połączenia VC")
        return False
    current_playing[guild_id] = song
    play_start_time[guild_id] = time.time()

    def after(err):
        if err:
            logger.error(f"Błąd odtwarzania: {err}")
        if reloading.get(guild_id) or guild_id in _voice_stay_out:
            return
        current_playing.pop(guild_id, None)
        play_start_time.pop(guild_id, None)
        asyncio.run_coroutine_threadsafe(play_next(guild_id), bot.loop)

    try:
        try:
            if hasattr(vc, "stop_listening"):
                vc.stop_listening()
        except Exception:
            pass
        if vc.is_playing() or vc.is_paused():
            vc.stop()
            await asyncio.sleep(0.15)
        if song.get('is_radio') or song.get('stream_url'):
            url = song.get('stream_url') or song.get('url')
        else:
            def _extract():
                with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                    info = ydl.extract_info(song['url'], download=False)
                    if info is None:
                        raise Exception("Nie udało się pobrać informacji o utworze")
                    if 'entries' in info and info['entries']:
                        info = info['entries'][0]
                    stream = info.get('url')
                    if not stream:
                        raise Exception("Nie znaleziono strumienia audio")
                    return stream, info.get('title')
            url, title = await asyncio.get_event_loop().run_in_executor(None, _extract)
            if title:
                song['title'] = song.get('title') or title
        ffmpeg_opts = get_ffmpeg_options(guild_id)
        if song.get('is_radio'):
            before = ffmpeg_opts.get('before_options', '')
            if '-reconnect' not in before:
                before = '-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 ' + before
            ffmpeg_opts['before_options'] = before.strip()
        source = discord.FFmpegPCMAudio(url, **ffmpeg_opts)
        vol = min(volume_levels.get(guild_id, DEFAULT_VOLUME), MAX_VOLUME)
        source = discord.PCMVolumeTransformer(source, volume=vol / 100)
        vc.play(source, after=after)
        embed = discord.Embed(
            title="🎵 Odtwarzanie",
            description=f"**{song.get('title')}**",
            color=discord.Color.green()
        )
        embed.add_field(name="🎤 Zamówił", value=f"<@{song.get('requester')}>")
        await send_log(guild, embed)
        await update_panel(guild_id)
        return True
    except Exception as e:
        logger.error(f"Błąd odtwarzania: {e}")
        current_playing.pop(guild_id, None)
        play_start_time.pop(guild_id, None)
        return False

async def fade_volume(vc, target_volume, steps=8, delay=0.08):
    """Płynnie zmienia głośność (fade in/out)"""
    if not vc or not vc.source or not isinstance(vc.source, discord.PCMVolumeTransformer):
        return
    current = vc.source.volume
    step = (target_volume - current) / steps
    for _ in range(steps):
        current += step
        vc.source.volume = max(0.0, min(1.0, current))
        await asyncio.sleep(delay)
    vc.source.volume = target_volume


async def reload_current_song(guild_id):
    """Przeładowuje aktualny utwór z nowymi opcjami bassu – z fade i kontynuacją od aktualnej pozycji"""
    if guild_id not in current_playing:
        return
    song = current_playing[guild_id]
    if not song:
        return
    guild = bot.get_guild(guild_id)
    if not guild:
        return
    vc = guild.voice_client
    if not vc or not (vc.is_playing() or vc.is_paused()):
        return

    # Oblicz aktualny czas odtwarzania
    elapsed = 0
    if guild_id in play_start_time:
        elapsed = time.time() - play_start_time[guild_id]
    if song.get('duration'):
        elapsed = min(elapsed, song['duration'])

    # Zapamiętaj aktualną głośność
    current_vol = volume_levels.get(guild_id, DEFAULT_VOLUME)
    target_vol = min(current_vol, MAX_VOLUME) / 100.0
    # Przyciszenie, nie cisza – muzyka ma być lekko słyszalna
    quiet_vol = max(0.12, target_vol * 0.15)

    reloading[guild_id] = True

    try:
        # 1. Lekko przycisz (fade), nie wyciszaj do zera
        await fade_volume(vc, quiet_vol, steps=5, delay=0.05)

        # 2. Zatrzymaj i przygotuj nowe źródło
        vc.stop()

        ffmpeg_opts = get_ffmpeg_options(guild_id)
        before = ffmpeg_opts.get('before_options', '')
        if elapsed > 0.5:
            # Seek do aktualnej pozycji + mały zapas
            before = f'-ss {max(0, elapsed - 0.3):.2f} ' + before
        ffmpeg_opts['before_options'] = before

        if song.get('is_radio') or song.get('stream_url'):
            url = song.get('stream_url') or song.get('url')
        else:
            with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                info = ydl.extract_info(song['url'], download=False)
                if info is None:
                    raise Exception("Nie udało się pobrać informacji o utworze")
                if 'entries' in info:
                    info = info['entries'][0]
                url = info.get('url')
                if not url:
                    raise Exception("Nie znaleziono strumienia audio")

        source = discord.FFmpegPCMAudio(url, **ffmpeg_opts)
        # Start od przyciszonej głośności – dalej słychać muzykę
        source = discord.PCMVolumeTransformer(source, volume=quiet_vol)

        def new_after(err):
            if err:
                logger.error(f"Błąd odtwarzania po przeładowaniu: {err}")
            if guild_id in reloading:
                del reloading[guild_id]
            if guild_id in current_playing:
                del current_playing[guild_id]
            if guild_id in play_start_time:
                del play_start_time[guild_id]
            asyncio.run_coroutine_threadsafe(play_next(guild_id), bot.loop)

        vc.play(source, after=new_after)
        # Korekta czasu startu (żeby elapsed liczył się dalej poprawnie)
        play_start_time[guild_id] = time.time() - elapsed

        # 3. Podnieś głośność (fade in)
        await fade_volume(vc, target_vol, steps=8, delay=0.07)

        if guild_id in reloading:
            del reloading[guild_id]

    except Exception as e:
        logger.error(f"Błąd przeładowania: {e}")
        if guild_id in reloading:
            del reloading[guild_id]
        # W razie błędu spróbuj wznowić normalnie
        try:
            if vc and not vc.is_playing():
                await play_song(guild_id, song)
        except Exception:
            if guild_id in current_playing:
                del current_playing[guild_id]
            if guild_id in play_start_time:
                del play_start_time[guild_id]
            await play_next(guild_id)

async def update_panel(guild_id):
    if guild_id not in panel_messages:
        return
    msg_id = panel_messages[guild_id]
    try:
        guild = bot.get_guild(guild_id)
        if not guild:
            return
        channel = guild.get_channel(KANAL_MUZYCZNY) if KANAL_MUZYCZNY else bot.get_channel(KANAL_MUZYCZNY)
        if not channel:
            return
        msg = await channel.fetch_message(msg_id)
        if msg:
            embed = await create_panel_embed(guild_id)
            view = MusicControlView(guild_id)
            await msg.edit(embed=embed, view=view)
    except Exception as e:
        logger.error(f"Nie udało się zaktualizować panelu: {e}")

async def create_panel_embed(guild_id):
    vc = bot.get_guild(guild_id).voice_client
    if not vc or not vc.is_playing():
        embed = discord.Embed(
            title="🎵  Panel Sterowania",
            description="⏸️ Bot obecnie nic nie odtwarza.",
            color=discord.Color.dark_gray()
        )
        embed.set_footer(text=BOT_NAME)
        return embed
    song = current_playing.get(guild_id)
    if not song:
        embed = discord.Embed(
            title="🎵  Panel Sterowania",
            description="❓ Brak informacji o aktualnym utworze.",
            color=discord.Color.dark_gray()
        )
        embed.set_footer(text=BOT_NAME)
        return embed
    title = song.get('title', 'Nieznany')
    url = song.get('url', '')
    requester = f"<@{song.get('requester', 0)}>"
    vol = volume_levels.get(guild_id, DEFAULT_VOLUME)
    repeat = repeat_mode.get(guild_id, 'off')
    shuffle = "🟢 Wł." if shuffle_mode.get(guild_id, False) else "🔴 Wył."
    bass = bass_boost_enabled.get(guild_id, False)
    bass_level = bass_boost_level.get(guild_id, 8) if bass else 0
    bass_text = f"🟢 {bass_level} dB" if bass else "🔴 Wyłączony"
    embed = discord.Embed(
        title="🎵  Panel Sterowania",
        description=f"**[{title}]({url})**\n👤 Zamówił: {requester}",
        color=discord.Color.blue()
    )
    embed.add_field(name="🔊 Głośność", value=f"**{vol}%**", inline=True)
    embed.add_field(name="🔁 Powtarzanie", value=f"**{repeat.upper()}**", inline=True)
    embed.add_field(name="🔀 Losowo", value=shuffle, inline=True)
    embed.add_field(name="🔊 Bass Boost", value=bass_text, inline=True)
    embed.set_footer(text=f"{BOT_NAME} • Użyj przycisków do sterowania")
    return embed

async def check_voice_activity(guild_id):
    guild = bot.get_guild(guild_id)
    if not guild:
        return
    vc = guild.voice_client
    if not vc or not vc.is_connected():
        return
    channel = vc.channel
    members = [m for m in channel.members if not m.bot]
    if len(members) == 0:
        if vc.is_playing() and not vc.is_paused():
            vc.pause()
            logger.info(f"⏸️ Pauza w {guild.name} – kanał pusty")
        if guild_id not in voice_idle_timer:
            voice_idle_timer[guild_id] = time.time()
    else:
        if vc.is_paused():
            vc.resume()
            logger.info(f"▶️ Wznowiono w {guild.name} – ktoś wszedł")
        if guild_id in voice_idle_timer:
            del voice_idle_timer[guild_id]

async def disconnect_if_idle(guild_id):
    guild = bot.get_guild(guild_id)
    if not guild:
        return
    vc = guild.voice_client
    if not vc or not vc.is_connected():
        return
    if guild_id in voice_idle_timer:
        idle_time = time.time() - voice_idle_timer[guild_id]
        if idle_time >= VOICE_IDLE_TIMEOUT:
            await leave_voice(guild)
            logger.info(f"👋 Rozłączono z {guild.name} – brak aktywności przez {VOICE_IDLE_TIMEOUT//60} minut")

# ==========================================
#          DYNAMICZNE KOMENDY EVENTOWE
# ==========================================

async def add_event_command(cmd_name, desc, event_name, emoji):
    existing = bot.tree.get_command(cmd_name)
    if existing:
        return
    async def cmd_func(interaction):
        if not is_event_active(event_name):
            await interaction.response.send_message(f"❌ Event {AUTO_EVENTS[event_name]['name']} nie jest aktywny!", ephemeral=True)
            return
        if db.has_user_claimed_event(str(interaction.user.id), event_name, cmd_name):
            await interaction.response.send_message(f"❌ Użyłeś już komendy **{cmd_name}** w tym evencie!", ephemeral=True)
            return
        reward = random.randint(50, 200)
        db.add_money(interaction.user.id, reward)
        reward_text = f"**{reward}💰**"
        db.mark_user_claimed_event(str(interaction.user.id), event_name, cmd_name)
        event = AUTO_EVENTS[event_name]
        color = getattr(discord.Color, event["color"], discord.Color.blue)
        messages = [f"🎉 Świętujesz {event['name']} na naszym serwerze!", f"✨ Magia {event['name']} jest w powietrzu!", f"🎊 Wykorzystujesz wyjątkowy czas {event['name']}!"]
        embed = discord.Embed(title=f"{event['emoji']} {event['name']} {event['emoji']}", description=f"{random.choice(messages)}\n\nUżyłeś komendy **{cmd_name}**!", color=color(), timestamp=datetime.datetime.now())
        embed.add_field(name="🎁 Otrzymałeś", value=reward_text, inline=True)
        embed.set_footer(text=f"{event['name']} - tylko teraz!")
        await interaction.response.send_message(embed=embed)
        log_action("EVENT", interaction.guild_id, interaction.user.id, details=f"Komenda: {cmd_name}, Event: {event_name}, Nagroda: {reward_text}")
    bot.tree.add_command(discord.app_commands.Command(name=cmd_name, description=desc, callback=cmd_func))
    logger.info(f"✅ Dodano komendę eventową: /{cmd_name}")

async def load_event_commands():
    try:
        for event_name, event in AUTO_EVENTS.items():
            if is_event_active(event_name):
                for cmd in event['commands']:
                    await add_event_command(cmd, f"{event['emoji']} {event['name']} - {cmd}", event_name, event['emoji'])
        await bot.tree.sync()
    except Exception as e:
        logger.error(f"Błąd podczas ładowania komend eventowych: {e}")

# ==========================================
#          BOT
# ==========================================

class Bot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.voice_states = True
        intents.guilds = True
        intents.moderation = True
        super().__init__(command_prefix='!', intents=intents)
    
    async def setup_hook(self):
        logger.info(f'✅ Start systemu {BOT_NAME}')
        self.daily_check.start()
        self.event_check.start()
        self.party_check.start()
        self.voice_activity_check.start()
        self.add_view(VerificationView())
        self.add_view(RegulaminView())
        self.add_view(PoczekalniaPingView())
        self.add_view(TicketOpenView())
        self.add_view(TicketManageView())
        self.add_view(SuggestionPanel())
        self.add_view(PytaniePanel())
        try:
            synced = await self.tree.sync()
            logger.info(f"Zsynchronizowano {len(synced)} komend globalnych (ZenithMC)")
        except Exception as e:
            logger.error(f"Sync komend: {e}")
    
    @tasks.loop(minutes=5)
    async def event_check(self):
        if not self.is_ready():
            return
        try:
            await load_event_commands()
        except Exception as e:
            logger.error(f"Błąd w event_check: {e}")
    
    @tasks.loop(hours=24)
    async def daily_check(self):
        now = datetime.datetime.now()
        for uid, user in db.data['users'].items():
            last = user.get('last_daily')
            if last:
                lt = datetime.datetime.fromisoformat(last)
                if (now - lt).days >= 1:
                    db.add_money(uid, DAILY_REWARD)
                    user['last_daily'] = str(now)
                    db.save()
                    logger.info(f"Daily bonus przyznany dla {uid}")
    
    @tasks.loop(minutes=1)
    async def party_check(self):
        for uid, user in db.data['users'].items():
            if user.get('party_active') and time.time() > user.get('party_end', 0):
                db.end_party(uid)
                logger.info(f"Impreza zakończona dla {uid}")

    @tasks.loop(seconds=30)
    async def voice_activity_check(self):
        for guild in self.guilds:
            vc = guild.voice_client
            if vc and vc.is_connected():
                await check_voice_activity(guild.id)
                await disconnect_if_idle(guild.id)

bot = Bot()

# ==========================================
#          EVENTY BOTA – ROZBUDOWANE LOGI
# ==========================================

@bot.event
async def on_ready():
    await load_event_commands()
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="ZenithMC - Twoja ulubiona sieć serwerów! 🏄"
        ),
        status=discord.Status.online
    )
    logger.info(f"🚀 {BOT_NAME} JEST AKTYWNY!")
    logger.info(f"🎵 Muzyka | 🎣 Rybki | 📢 Ogłoszenia | 🎮 Eventy | 💼 Praca | 🎲 Gry | 🎉 Imprezy | 🤖 AI | 🔊 TTS | 🔊 Bass Boost (max {MAX_BASS_LEVEL} dB) | 🔊 Głośność (max {MAX_VOLUME}%)")
    logger.info(f"📎 Obsługa linków: YouTube, SoundCloud, Vimeo, Twitch i inne")
    logger.info(f"📚 Biblioteka muzyczna: /zapisz, /biblioteka, /odtwórz, /usun")
    logger.info(f"🎛️ Panel sterowania: /panel")
    logger.info(f"🔨 Moderacja: /ban, /kick")
    logger.info("Weryfikacja: /weryfikacja (admin)")
    logger.info(f"🏆 Konkursy: /konkurs (admin)")
    logger.info(f"🤖 AI: odpowiada na pytania, podaje liczbę graczy na Discordzie i na Minecraft ({MINECRAFT_SERVER_IP})")
    logger.info(f"🛡️ Anti-spam: włączony | Anti-link: {ANTI_SPAM_CONFIG['block_links']} (z wyjątkami) | Anti-invite: {ANTI_SPAM_CONFIG['block_invites']}")
    logger.info("🔐 UWAGA: Token wczytany z pliku .env!")
    logger.info("📝 Logi zapisywane do pliku logs.log i na kanał Discord (KANAL_EVENTY)")

    if KANAL_EVENTY:
        for guild in bot.guilds:
            channel = guild.get_channel(KANAL_EVENTY)
            if channel:
                logger.info(f"✅ Kanał logów znaleziony: #{channel.name} na serwerze {guild.name}")
            else:
                logger.warning(f"⚠️ Nie znaleziono kanału logów (ID: {KANAL_EVENTY}) na serwerze {guild.name}")

    await start_panel_api()

# ---------- LOGI: CZŁONKOWIE ----------

def _avatar_url(user, size: int = 512) -> str:
    avatar = user.display_avatar
    try:
        return avatar.with_size(size).url
    except Exception:
        return avatar.url


def create_welcome_embed(member: discord.Member) -> discord.Embed:
    """Powitanie bez pinga. Duże zdjęcie to avatar tej osoby."""
    total = member.guild.member_count or 0
    created = member.created_at.strftime("%Y-%m-%d %H:%M:%S")
    nick = member.display_name
    avatar = _avatar_url(member, 512)

    if REGULAMIN_URL:
        regulamin = f"[REGULAMIN]({REGULAMIN_URL})"
    elif REGULAMIN_CHANNEL_ID:
        regulamin = f"<#{REGULAMIN_CHANNEL_ID}>"
    else:
        regulamin = "REGULAMIN"

    embed = discord.Embed(
        title=f"Witaj {nick} !",
        description=(
            "**WITAMY NA DISCORDZIE ZENITHMC.PL**\n"
            f"**PAMIĘTAJ ABY PRZECZYTAĆ {regulamin}**\n\n"
            "**MAMY NADZIEJĘ, ŻE ZOSTANIESZ Z NAMI NA DŁUŻEJ!**"
        ),
        color=0xE67E22,
    )
    embed.set_author(name=nick, icon_url=avatar)
    embed.add_field(name="📅 Konto stworzone", value=created, inline=True)
    embed.add_field(name="👥 Osób na serwerze", value=str(total), inline=True)
    embed.set_thumbnail(url=avatar)
    embed.set_image(url=avatar)
    embed.set_footer(text="ZENITHMC - SERWER Z PASJI NIE Z PIENIĘDZY • POWITANIA")
    return embed


def create_boost_embed(member: discord.Member) -> discord.Embed:
    guild = member.guild
    boosts = guild.premium_subscription_count or 0
    tier = guild.premium_tier or 0
    tier_name = {0: "Brak", 1: "Poziom 1", 2: "Poziom 2", 3: "Poziom 3"}.get(tier, f"Poziom {tier}")
    embed = discord.Embed(
        title="Serwer został wzmocniony",
        description=(
            f"**{member.display_name}** właśnie wzmocnił **{guild.name}**.\n\n"
            "Dziękujemy. Dzięki Tobie serwer ma więcej miejsca, lepszą jakość i ładniejszy wygląd."
        ),
        color=0xFF73FA,
        timestamp=datetime.datetime.now(),
    )
    embed.set_author(name=str(member), icon_url=member.display_avatar.url)
    embed.add_field(name="Od", value=member.display_name, inline=True)
    embed.add_field(name="Wzmocnienia", value=str(boosts), inline=True)
    embed.add_field(name="Poziom serwera", value=tier_name, inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    if BANNER_URL:
        embed.set_image(url=BANNER_URL)
    embed.set_footer(text=f"{BOT_NAME} • Dziękujemy za boosta")
    return embed


async def send_boost_thanks(member: discord.Member):
    if not db.is_feature_enabled(member.guild.id, "boost"):
        return
    channel_id = KANAL_BOOST or KANAL_POWITAN or KANAL_EVENTY
    channel = member.guild.get_channel(channel_id) if channel_id else None
    if not channel:
        logger.warning("Brak kanału na podziękowanie za boosta (KANAL_BOOST)")
        return
    try:
        await channel.send(embed=create_boost_embed(member))
        logger.info(f"Podziękowanie za boosta: {member}")
    except Exception as e:
        logger.error(f"Błąd embeda boosta: {e}")


@bot.event
async def on_member_join(member):
    # Nadawanie automatycznych ról
    for role_id in AUTO_ROLES:
        role = member.guild.get_role(role_id)
        if role:
            try:
                await member.add_roles(role)
                logger.info(f"✅ Nadano rolę {role.name} dla {member.name}")
            except:
                pass

    channel = member.guild.get_channel(KANAL_POWITAN) if KANAL_POWITAN else None
    if channel and db.is_feature_enabled(member.guild.id, "welcome"):
        try:
            embed = create_welcome_embed(member)
            await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            logger.info(f"Wysłano powitanie dla {member} na #{channel.name}")
        except Exception as e:
            logger.error(f"Błąd wysyłania powitania: {e}")
    elif not channel:
        logger.warning("Brak KANAL_POWITAN – powitanie nie zostało wysłane")

    # LOG: Dołączenie
    embed = discord.Embed(
        title="👋 Nowy użytkownik",
        description=f"{member.mention} dołączył na serwer!",
        color=discord.Color.green(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Konto utworzone", value=member.created_at.strftime("%Y-%m-%d %H:%M"), inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    await send_log(member.guild, embed)

@bot.event
async def on_member_remove(member):
    embed = discord.Embed(
        title="👋 Użytkownik wyszedł",
        description=f"{member.mention} opuścił serwer.",
        color=discord.Color.red(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="ID", value=member.id, inline=True)
    embed.add_field(name="Dołączył", value=member.joined_at.strftime("%Y-%m-%d %H:%M") if member.joined_at else "Nieznany", inline=True)
    embed.set_thumbnail(url=member.display_avatar.url)
    await send_log(member.guild, embed)

@bot.event
async def on_member_update(before, after):
    if before.premium_since is None and after.premium_since is not None:
        await send_boost_thanks(after)

    # Zmiana nicku
    if before.display_name != after.display_name:
        embed = discord.Embed(
            title="✏️ Zmiana nicku",
            description=f"{before.mention} zmienił nick",
            color=discord.Color.orange(),
            timestamp=datetime.datetime.now()
        )
        embed.add_field(name="Stary nick", value=before.display_name, inline=True)
        embed.add_field(name="Nowy nick", value=after.display_name, inline=True)
        await send_log(after.guild, embed)

    # Zmiana ról
    before_roles = set(before.roles)
    after_roles = set(after.roles)
    added = after_roles - before_roles
    removed = before_roles - after_roles

    for role in added:
        if role.name != "@everyone":
            embed = discord.Embed(
                title="➕ Dodano rolę",
                description=f"{after.mention} otrzymał rolę {role.mention}",
                color=discord.Color.green(),
                timestamp=datetime.datetime.now()
            )
            embed.add_field(name="Rola", value=role.name, inline=True)
            await send_log(after.guild, embed)

    for role in removed:
        if role.name != "@everyone":
            embed = discord.Embed(
                title="➖ Usunięto rolę",
                description=f"{after.mention} stracił rolę {role.mention}",
                color=discord.Color.red(),
                timestamp=datetime.datetime.now()
            )
            embed.add_field(name="Rola", value=role.name, inline=True)
            await send_log(after.guild, embed)

# ---------- LOGI: KANAŁY GŁOSOWE ----------

@bot.event
async def on_voice_state_update(member, before, after):
    # Bot wyszedł z VC. Nie traktuj chwilowego 4006 jak ręcznego wyjścia
    # i nie kasuj kolejki — discord.py sam zrywa handshake i łączy się jeszcze raz.
    if member.id == (bot.user.id if bot.user else 0):
        return
    if member.bot:
        return

    if before.channel != after.channel:
        embed = discord.Embed(
            title="🎤 Zmiana kanału głosowego",
            description=f"{member.mention}",
            color=discord.Color.blue(),
            timestamp=datetime.datetime.now()
        )
        if before.channel is None:
            embed.add_field(name="📥 Dołączył", value=f"Na kanał: {after.channel.name if after.channel else 'None'}")
        elif after.channel is None:
            embed.add_field(name="📤 Opuścił", value=f"Z kanału: {before.channel.name if before.channel else 'None'}")
        else:
            embed.add_field(name="🔄 Przeniósł się", value=f"Z {before.channel.name} → {after.channel.name}")
        await send_log(member.guild, embed)

        # Gracz wszedł do poczekalni → prawdziwy ping roli
        wait_vc = _poczekalnia_vc(member.guild)
        if wait_vc:
            joined_wait = after.channel and after.channel.id == wait_vc.id
            left_wait = before.channel and before.channel.id == wait_vc.id
            if joined_wait and (not before.channel or before.channel.id != wait_vc.id):
                await notify_poczekalnia_join(member, after.channel)
            elif left_wait and (not after.channel or after.channel.id != wait_vc.id):
                await notify_poczekalnia_leave(member)
        try:
            await obsluz_nagranie_poczekalni(member, before, after)
        except Exception as e:
            logger.error(f"Nagranie poczekalni: {e}")

    # Zmiana wyciszenia/ogłuszenia (opcjonalnie)
    if before.mute != after.mute:
        embed = discord.Embed(
            title="🔇 Zmiana wyciszenia",
            description=f"{member.mention}",
            color=discord.Color.orange(),
            timestamp=datetime.datetime.now()
        )
        status = "wyciszony" if after.mute else "odciszony"
        embed.add_field(name="Status", value=status)
        await send_log(member.guild, embed)

# ---------- LOGI: KANAŁY TEKSTOWE ----------

@bot.event
async def on_guild_channel_create(channel):
    embed = discord.Embed(
        title="📢 Nowy kanał",
        description=f"Utworzono kanał: {channel.mention} ({channel.type})",
        color=discord.Color.green(),
        timestamp=datetime.datetime.now()
    )
    await send_log(channel.guild, embed)

@bot.event
async def on_guild_channel_delete(channel):
    embed = discord.Embed(
        title="🗑️ Usunięty kanał",
        description=f"Usunięto kanał: {channel.name} ({channel.type})",
        color=discord.Color.red(),
        timestamp=datetime.datetime.now()
    )
    await send_log(channel.guild, embed)

@bot.event
async def on_guild_channel_update(before, after):
    if before.name != after.name:
        embed = discord.Embed(
            title="✏️ Zmiana kanału",
            description=f"{before.mention} → {after.mention}",
            color=discord.Color.orange(),
            timestamp=datetime.datetime.now()
        )
        embed.add_field(name="Stara nazwa", value=before.name)
        embed.add_field(name="Nowa nazwa", value=after.name)
        await send_log(after.guild, embed)

# ---------- LOGI: WIADOMOŚCI (POPRAWIONE) ----------

def _normalize_pl(text: str) -> str:
    t = text.lower()
    for a, b in [("ą", "a"), ("ę", "e"), ("ć", "c"), ("ń", "n"), ("ó", "o"), ("ś", "s"), ("ż", "z"), ("ź", "z"), ("ł", "l")]:
        t = t.replace(a, b)
    return t


async def handle_voice_text_command(message) -> bool:
    """Obsługa poleceń tekstowych do muzyki/VC. Zwraca True jeśli obsłużono."""
    if not message.content:
        return False
    txt = _normalize_pl(message.content.strip())
    # krótkie, konkretne komendy – nie reaguj na długie zdania przypadkiem
    if len(txt) > 80:
        return False

    vc = message.guild.voice_client
    author = message.author
    same_channel = (
        vc and vc.is_connected()
        and author.voice and author.voice.channel
        and author.voice.channel.id == vc.channel.id
    )
    can_control = same_channel or (author.guild_permissions.move_members if message.guild else False)

    leave_phrases = [
        "bot wyjdz", "bot wyjdz z tad", "bot wyjdz stad", "bot wyjdz z kanalu",
        "bot opusc", "bot opusc kanal", "bot leave", "wyjdz bot", "spadaj bot",
        "bot disconnect", "bot rozlacz", "bot wylacz sie", "bot idz sobie",
        "wyjdz z kanalu", "opusc kanal",
    ]
    stop_phrases = ["bot stop", "stop muzyki", "zatrzymaj muzyke", "bot zatrzymaj", "wylacz muzyke", "stop bot"]
    skip_phrases = ["bot skip", "pomin", "pomin piosenke", "nastepna", "next song", "bot next"]
    pause_phrases = ["bot pauza", "pauza", "bot pause", "zatrzymaj", "wstrzymaj"]
    resume_phrases = ["bot wznów", "bot wznow", "wznow", "wznów", "bot play", "graj dalej", "kontynuuj"]

    async def _need_same():
        await message.channel.send("Musisz być na kanale głosowym ze mną.", delete_after=6)

    # WYJDŹ
    if any(p in txt for p in leave_phrases):
        if not vc or not vc.is_connected():
            await message.channel.send("Nie jestem na żadnym kanale głosowym.", delete_after=6)
            return True
        if not can_control:
            await _need_same()
            return True
        try:
            await leave_voice(message.guild)
            await message.channel.send("Wychodzę z kanału głosowego.", delete_after=8)
        except Exception as e:
            logger.error(f"Błąd wychodzenia z VC: {e}")
            await message.channel.send("Nie udało się wyjść z kanału.", delete_after=6)
        return True

    # STOP (muzyka, bez wychodzenia)
    if any(p == txt or txt.startswith(p + " ") for p in stop_phrases) or txt in ("stop",):
        if not vc or not vc.is_connected():
            await message.channel.send("Nic teraz nie gram.", delete_after=6)
            return True
        if not can_control:
            await _need_same()
            return True
        music_queues[message.guild.id] = []
        current_playing.pop(message.guild.id, None)
        if vc.is_playing() or vc.is_paused():
            vc.stop()
        await message.channel.send("Zatrzymano muzykę.", delete_after=6)
        return True

    # SKIP
    if any(p == txt or txt.startswith(p + " ") for p in skip_phrases) or txt in ("skip", "pomin"):
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await message.channel.send("Nic nie gram.", delete_after=6)
            return True
        if not can_control:
            await _need_same()
            return True
        vc.stop()
        await message.channel.send("Pominięto.", delete_after=6)
        return True

    # PAUZA
    if any(p == txt or txt.startswith(p + " ") for p in pause_phrases) or txt == "pauza":
        if not vc or not vc.is_playing():
            await message.channel.send("Nic nie gra albo już jest pauza.", delete_after=6)
            return True
        if not can_control:
            await _need_same()
            return True
        vc.pause()
        await message.channel.send("Pauza.", delete_after=6)
        return True

    # WZNOWIENIE
    if any(p == txt or txt.startswith(p + " ") for p in resume_phrases):
        if not vc or not vc.is_paused():
            await message.channel.send("Nic nie jest w pauzie.", delete_after=6)
            return True
        if not can_control:
            await _need_same()
            return True
        vc.resume()
        await message.channel.send("Wznowiono.", delete_after=6)
        return True

    return False


@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if not message.guild:
        return

    if KANAL_LICZENIE and message.channel.id == KANAL_LICZENIE:
        await _handle_liczenie(message)
        return

    if KANAL_PROPONUJ and message.channel.id == KANAL_PROPONUJ:
        text = (message.content or "").strip()
        if text.startswith("!") or text.startswith("/"):
            await bot.process_commands(message)
            return
        await _suggestion_from_message(message)
        return

    if KANAL_PYTANIA and message.channel.id == KANAL_PYTANIA:
        text = (message.content or "").strip()
        if text.startswith("!") or text.startswith("/"):
            await bot.process_commands(message)
            return
        await _pytanie_from_message(message)
        return

    member = message.author

    # NAJPIERW polecenia muzyki/VC – działają zawsze, także podczas grania
    try:
        if await handle_voice_text_command(message):
            return
    except Exception as e:
        logger.error(f"Błąd voice text command: {e}")

    # Anti-spam
    if ANTI_SPAM_CONFIG["enabled"] and db.is_feature_enabled(message.guild.id, "antispam"):
        if message.channel.id in ANTI_SPAM_CONFIG["ignored_channels"]:
            await bot.process_commands(message)
            return
        if any(r.id in ANTI_SPAM_CONFIG["ignore_roles"] for r in member.roles):
            await bot.process_commands(message)
            return
        
        if ANTI_SPAM_CONFIG["block_links"] and contains_link(message.content):
            if any(r.id in LINK_IGNORE_ROLES for r in member.roles):
                pass
            else:
                await message.delete()
                await apply_punishment(message.guild, member, ANTI_SPAM_CONFIG["link_punishment"], "Wysłanie linka")
                await message.channel.send(f"⚠️ {member.mention}, nie wolno wysyłać linków!", delete_after=5)
                return
        
        if ANTI_SPAM_CONFIG["block_invites"] and contains_discord_invite(message.content):
            await message.delete()
            await apply_punishment(message.guild, member, ANTI_SPAM_CONFIG["invite_punishment"], "Reklama serwera", ANTI_SPAM_CONFIG["invite_punishment_time"])
            await message.channel.send(f"⚠️ {member.mention}, nie wolno reklamować innych serwerów!", delete_after=5)
            return
        
        db.add_message_tracker(str(member.id), str(message.channel.id))
        timestamps = db.get_message_tracker(str(member.id), str(message.channel.id))
        now = time.time()
        recent = [t for t in timestamps if now - t <= ANTI_SPAM_CONFIG["interval"]]
        if len(recent) > ANTI_SPAM_CONFIG["max_messages"]:
            await message.delete()
            await apply_punishment(message.guild, member, ANTI_SPAM_CONFIG["punishment"], "Spam", ANTI_SPAM_CONFIG["punishment_time"])
            await message.channel.send(f"⚠️ {member.mention}, nie spamuj!", delete_after=5)
            return
    
    # System poziomów usunięty

    # Automatyczne AI na ustawionym kanale – bez komendy /ai
    if message.content and not message.content.startswith(('!', '/', '.')):
        if db.is_feature_enabled(message.guild.id, "ai") and is_ai_channel(message.guild.id, message.channel.id):
            try:
                async with message.channel.typing():
                    embed = get_ai_response(message.content, message.guild)
                    await message.reply(embed=embed, mention_author=False)
                    db.add_ai_conversation(member.id, message.content, embed.description or "")
            except Exception as e:
                logger.error(f"Błąd auto-AI: {e}")
            return  # nie przetwarzaj dalej jako komendy
    
    await bot.process_commands(message)

@bot.event
async def on_message_delete(message):
    if message.author.bot:
        return
    if not message.guild:
        return
    msg_preview = message.content[:100] + ("..." if len(message.content) > 100 else "") if message.content else "[Załącznik/Embed]"
    embed = discord.Embed(
        title="🗑️ Usunięta wiadomość",
        description=f"{message.author.mention} usunął wiadomość w {message.channel.mention}",
        color=discord.Color.red(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="Treść", value=msg_preview or "[Załącznik/Embed]")
    embed.set_footer(text=f"ID: {message.id}")
    await send_log(message.guild, embed)

@bot.event
async def on_message_edit(before, after):
    if before.author.bot:
        return
    if not before.guild:
        return
    if before.content == after.content:
        return
    embed = discord.Embed(
        title="✏️ Edytowana wiadomość",
        description=f"{before.author.mention} edytował wiadomość w {before.channel.mention}",
        color=discord.Color.orange(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="Przed", value=before.content[:100] + ("..." if len(before.content) > 100 else "") if before.content else "[brak]", inline=False)
    embed.add_field(name="Po", value=after.content[:100] + ("..." if len(after.content) > 100 else "") if after.content else "[brak]", inline=False)
    embed.set_footer(text=f"ID: {before.id}")
    await send_log(before.guild, embed)

# ---------- LOGI: MODERACJA ----------

@bot.event
async def on_member_ban(guild, user):
    embed = discord.Embed(
        title="🔨 Ban",
        description=f"Użytkownik {user.mention} został zbanowany",
        color=discord.Color.red(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="ID", value=user.id, inline=True)
    await send_log(guild, embed)

@bot.event
async def on_member_unban(guild, user):
    embed = discord.Embed(
        title="🔓 Unban",
        description=f"Użytkownik {user.mention} został odbanowany",
        color=discord.Color.green(),
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="ID", value=user.id, inline=True)
    await send_log(guild, embed)

# ==========================================
#          KOMENDY
# ==========================================

# ---------------- TESTY ----------------

@bot.tree.command(name="testlog", description="🧪 Wysyła testowy log na kanał logów")
async def testlog(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🧪 Test log",
        description="Jeśli widzisz tę wiadomość, logi działają poprawnie!",
        color=discord.Color.green(),
        timestamp=datetime.datetime.now()
    )
    embed.set_footer(text=f"{BOT_NAME} | Test")
    await send_log(interaction.guild, embed)
    await interaction.response.send_message("✅ Testowy log został wysłany na kanał logów!", ephemeral=True)

@bot.tree.command(name="testpowitanie", description="Wysyła testowe powitanie (admin)")
async def testpowitanie(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    channel = interaction.guild.get_channel(KANAL_POWITAN) if KANAL_POWITAN else interaction.channel
    if not channel:
        await interaction.response.send_message("Nie ustawiono kanału powitalnego (KANAL_POWITAN).", ephemeral=True)
        return
    embed = create_welcome_embed(interaction.user)
    await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
    await interaction.response.send_message(f"Testowe powitanie wysłane na {channel.mention}.", ephemeral=True)


# ---------------- WERYFIKACJA ----------------

# tymczasowe zadania zadań anty-bot (user_id -> odpowiedź)
_verify_answers = {}


def create_verification_embed():
    """Panel weryfikacji 1:1 – autor, opis, obraz na dole, stopka."""
    embed = discord.Embed(
        description=(
            "Witaj na serwerze **Zenithmc.pl**.\n"
            "Aby uzyskać pełny dostęp do wszystkich sekcji, wymagane jest przejście krótkiej "
            "weryfikacji anty-botowej.\n"
            "Kliknij przycisk poniżej, aby wygenerować zadanie i zatwierdzić regulamin."
        ),
        color=0x5865F2
    )
    embed.set_author(name="👋 ZENITHMC.PL × WERYFIKACJA")
    banner = VERIFICATION_BANNER_URL or BANNER_URL or LOGO_URL
    if banner:
        embed.set_image(url=banner)
    embed.set_footer(text="©Vr00x")
    return embed


class VerificationModal(discord.ui.Modal, title="Weryfikacja anty-botowa"):
    def __init__(self, answer: int, question: str):
        super().__init__()
        self.expected = answer
        self.odpowiedz = discord.ui.TextInput(
            label=question,
            placeholder="Wpisz wynik...",
            required=True,
            max_length=10
        )
        self.add_item(self.odpowiedz)

    async def on_submit(self, interaction: discord.Interaction):
        if not db.is_feature_enabled(interaction.guild_id, "verification"):
            await interaction.response.send_message("Weryfikacja jest wyłączona.", ephemeral=True)
            return
        try:
            given = int(str(self.odpowiedz.value).strip())
        except ValueError:
            await interaction.response.send_message("Podaj liczbę całkowitą.", ephemeral=True)
            return
        if given != self.expected:
            await interaction.response.send_message(
                "Błędna odpowiedź. Kliknij ponownie **Zweryfikuj się** i spróbuj jeszcze raz.",
                ephemeral=True
            )
            return

        role = interaction.guild.get_role(VERIFICATION_ROLE_ID) if VERIFICATION_ROLE_ID else None
        if not role:
            await interaction.response.send_message(
                "Rola weryfikacyjna nie jest skonfigurowana (VERIFICATION_ROLE_ID).",
                ephemeral=True
            )
            return
        if role in interaction.user.roles:
            await interaction.response.send_message("Jesteś już zweryfikowany.", ephemeral=True)
            return
        try:
            await interaction.user.add_roles(role, reason="Weryfikacja anty-botowa")
            await interaction.response.send_message(
                f"Zweryfikowano pomyślnie. Otrzymałeś rolę {role.mention}.\n"
                "Dziękujemy za zapoznanie się z regulaminem.",
                ephemeral=True
            )
            log_embed = discord.Embed(
                title="Weryfikacja",
                description=f"{interaction.user.mention} przeszedł weryfikację anty-botową.",
                color=0x57F287,
                timestamp=datetime.datetime.now()
            )
            log_embed.set_thumbnail(url=interaction.user.display_avatar.url)
            await send_log(interaction.guild, log_embed)
            log_action("VERIFICATION", interaction.guild_id, interaction.user.id, details=role.name)
        except Exception as e:
            await interaction.response.send_message(f"Błąd nadawania roli: {e}", ephemeral=True)


class VerificationView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Zweryfikuj się",
        style=discord.ButtonStyle.primary,
        emoji="✅",
        custom_id="zenith_verify_btn"
    )
    async def verify_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not db.is_feature_enabled(interaction.guild_id, "verification"):
            await interaction.response.send_message("Weryfikacja jest wyłączona przez administrację.", ephemeral=True)
            return
        role = interaction.guild.get_role(VERIFICATION_ROLE_ID) if VERIFICATION_ROLE_ID else None
        if role and role in interaction.user.roles:
            await interaction.response.send_message("Jesteś już zweryfikowany.", ephemeral=True)
            return
        # proste zadanie matematyczne
        a, b = random.randint(2, 12), random.randint(2, 12)
        op = random.choice(["+", "-"])
        if op == "+":
            answer = a + b
            question = f"Ile wynosi {a} + {b}?"
        else:
            if a < b:
                a, b = b, a
            answer = a - b
            question = f"Ile wynosi {a} - {b}?"
        await interaction.response.send_modal(VerificationModal(answer, question))

    @discord.ui.button(
        label="Instrukcja",
        style=discord.ButtonStyle.secondary,
        emoji="ℹ️",
        custom_id="zenith_verify_help"
    )
    async def help_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        regulamin = "regulamin serwera"
        if REGULAMIN_URL:
            regulamin = f"[regulamin]({REGULAMIN_URL})"
        elif REGULAMIN_CHANNEL_ID:
            regulamin = f"<#{REGULAMIN_CHANNEL_ID}>"

        embed = discord.Embed(
            title="Instrukcja weryfikacji",
            description=(
                "1. Kliknij **Zweryfikuj się**\n"
                "2. Rozwiąż krótkie zadanie matematyczne (ochrona przed botami)\n"
                "3. Po poprawnej odpowiedzi otrzymasz dostęp do kanałów\n\n"
                f"Korzystając z serwera akceptujesz {regulamin}."
            ),
            color=0x5865F2
        )
        embed.set_footer(text="©Vr00x • ZenithMC")
        await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="weryfikacja", description="Wysyła panel weryfikacji (admin)")
async def weryfikacja(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    if not db.is_feature_enabled(interaction.guild_id, "verification"):
        await interaction.response.send_message("Weryfikacja jest wyłączona w panelu funkcji.", ephemeral=True)
        return
    await interaction.response.defer()
    embed = create_verification_embed()
    view = VerificationView()
    await interaction.followup.send(embed=embed, view=view)
    log_action("VERIFICATION_PANEL", interaction.guild_id, interaction.user.id)



# ---------------- REGULAMIN (AKCEPTACJA) ----------------

def build_regulamin_embeds() -> list:
    """Pełny regulamin ZenithMC – podzielony na embedy (limit Discorda)."""
    embeds = []

    e1 = discord.Embed(
        title="Regulamin Discord",
        color=0x5865F2
    )
    e1.set_author(name="Regulamin Discord", icon_url=LOGO_URL if LOGO_URL else None)
    e1.add_field(
        name="§1 Zasady Discorda",
        value=(
            "**1.1** Powielanie na kanałach tekstowych tych samych wiadomości (spam) jest zabronione.\n"
            "**1.2** Obrażanie graczy serwera, niezależnie od ich wieku, jest niedozwolone.\n"
            "**1.3** Wysyłanie treści o charakterze 18+ jest zakazane.\n"
            "**1.4** Spamowanie wiadomościami na kanałach głosowych jest zabronione.\n"
            "**1.5** Udostępnianie linków do niebezpiecznych stron, treści phishingowych, wirusów "
            "oraz innych nieodpowiednich materiałów jest zakazane.\n"
            "**1.6** Prowokowanie kłótni i poruszanie tematów kontrowersyjnych jest niedozwolone.\n"
            "**1.7** Podszywanie się pod graczy lub członków administracji jest zabronione.\n"
            "**1.8** Udostępnianie danych osobowych innych użytkowników bez ich zgody "
            "(adresy, numery telefonów) jest surowo karane.\n"
            "**1.9** Reklamowanie innych serwerów, produktów bądź usług bez zgody administracji jest zabronione.\n"
            "**1.10** Wyższa Administracja nie toleruje negatywnego wpływu graczy na działanie "
            "serwera, a w razie potrzeby może wyciągać wnioski bezpośrednio z regulaminu."
        ),
        inline=False
    )
    embeds.append(e1)

    e2 = discord.Embed(
        title="Regulamin Minecraft",
        color=0xE74C3C
    )
    e2.add_field(
        name="§2 Zasady serwera Minecraft",
        value=(
            "**2.1** Używanie cheatów (wszelkiego rodzaju), modyfikacji dających przewagę w grze "
            "(np. macro, autoclicker) jest surowo zabronione.\n"
            "**2.2** Spamowanie na chacie w grze jest zabronione.\n"
            "**2.3** Wykorzystywanie błędów serwera w celu uzyskania korzyści jest zakazane.\n"
            "**2.4** Obrażanie graczy lub członków administracji jest niedozwolone.\n"
            "**2.5** Budowanie struktur o charakterze wulgarnym, obraźliwym lub dyskryminującym jest zabronione.\n"
            "**2.6** Handel w grze za prawdziwe pieniądze jest zakazany (dopuszczalna tylko waluta serwerowa w grze).\n"
            "**2.7** Handel przedmiotami za walutę na innych serwerach jest zakazany.\n"
            "**2.8** Bugowanie się blokami jest zakazane i będzie karane.\n"
            "**2.9** Utrudnianie gry (griefowanie) jest zabronione."
        ),
        inline=False
    )
    e2.add_field(
        name="Modyfikacje zabronione",
        value=(
            "❌ ElytraSwapper\n"
            "❌ AutoTotem\n"
            "❌ Cheaty (wszelkiego rodzaju)\n"
            "❌ InventoryMove\n"
            "❌ Swing Through (i podobne – bicie przez schematy)\n"
            "❌ Minimapa (ukazująca pozycje graczy)\n"
            "❌ FastPlace"
        ),
        inline=False
    )
    embeds.append(e2)

    e3 = discord.Embed(
        title="Regulamin ItemShop",
        color=0x2ECC71
    )
    e3.add_field(
        name="§3 Zasady ItemShopu",
        value=(
            "**3.1** Zakupione przedmioty i usługi na serwerze nie podlegają zwrotowi.\n"
            "**3.2** Administracja nie odpowiada za błędy dokonane podczas zakupu "
            "(np. wpisanie niepoprawnego nicku).\n"
            "**3.3** Próby oszustwa przy płatnościach skutkują permanentną blokadą konta.\n"
            "**3.4** Administracja zastrzega sobie prawo do zmiany oferty bez wcześniejszego uprzedzenia."
        ),
        inline=False
    )
    e3.add_field(
        name="\u200b",
        value="**Dołączenie do serwera oznacza akceptację powyższych zasad.**",
        inline=False
    )
    e3.set_footer(text="ZenithMC • Regulamin")
    embeds.append(e3)
    return embeds


class RegulaminDeclineConfirmView(discord.ui.View):
    """Potwierdzenie odrzucenia regulaminu → kick."""
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id

    @discord.ui.button(label="Tak, odrzucam – wyrzuć mnie", style=discord.ButtonStyle.danger, emoji="⛔")
    async def confirm_kick(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("To nie Twoje potwierdzenie.", ephemeral=True)
            return
        try:
            await interaction.response.send_message(
                "Odrzuciłeś regulamin. Za chwilę zostaniesz **wyrzucony** z serwera.",
                ephemeral=True
            )
            reason = "Odrzucenie regulaminu serwera"
            try:
                await interaction.user.send(
                    f"Zostałeś wyrzucony z **{interaction.guild.name}**, ponieważ odrzuciłeś regulamin.\n"
                    "Możesz dołączyć ponownie, gdy zaakceptujesz zasady."
                )
            except Exception:
                pass
            await interaction.guild.kick(interaction.user, reason=reason)
            log_action("REGULAMIN_DECLINE_KICK", interaction.guild_id, interaction.user.id)
            log_embed = discord.Embed(
                title="Odrzucenie regulaminu",
                description=f"{interaction.user.mention} odrzucił regulamin i został wyrzucony.",
                color=0xE74C3C,
                timestamp=datetime.datetime.now()
            )
            await send_log(interaction.guild, log_embed)
        except discord.Forbidden:
            await interaction.followup.send(
                "Nie mam uprawnień do wyrzucania członków (brak uprawnienia Kick Members / hierarchia ról).",
                ephemeral=True
            )
        except Exception as e:
            try:
                await interaction.followup.send(f"Błąd: {e}", ephemeral=True)
            except Exception:
                pass
        self.stop()

    @discord.ui.button(label="Anuluj – zostaję", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("To nie Twoje potwierdzenie.", ephemeral=True)
            return
        await interaction.response.send_message(
            "Anulowano. Nadal jesteś na serwerze – przeczytaj regulamin i kliknij **Akceptuję**, gdy będziesz gotowy.",
            ephemeral=True
        )
        self.stop()


class RegulaminView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Akceptuję",
        style=discord.ButtonStyle.success,
        emoji="✅",
        custom_id="zenith_regulamin_accept"
    )
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        role_id = REGULAMIN_ROLE_ID or VERIFICATION_ROLE_ID
        role = interaction.guild.get_role(role_id) if role_id else None
        if not role:
            await interaction.response.send_message(
                "Zaakceptowałeś regulamin, ale rola nie jest ustawiona.\n"
                "Admin: wpisz `REGULAMIN_ROLE_ID` w `.env` (ID roli po akceptacji).",
                ephemeral=True
            )
            return
        member = interaction.user
        if role in member.roles:
            await interaction.response.send_message(
                f"Regulamin już zaakceptowany. Masz rolę {role.mention}.",
                ephemeral=True
            )
            return
        try:
            await member.add_roles(role, reason="Akceptacja regulaminu ZenithMC")
        except discord.Forbidden:
            await interaction.response.send_message(
                "Zaakceptowałeś regulamin, ale bot nie może nadać roli (hierarchia albo brak uprawnienia Manage Roles).",
                ephemeral=True
            )
            return
        except Exception as e:
            await interaction.response.send_message(f"Błąd nadawania roli: {e}", ephemeral=True)
            return
        await interaction.response.send_message(
            f"{member.mention}, **zaakceptowałeś regulamin** ZenithMC.\n"
            f"Otrzymałeś rolę {role.mention}.\n"
            "Miłej gry!",
            ephemeral=True
        )
        log_action("REGULAMIN_ACCEPT", interaction.guild_id, member.id, details=role.name)
        log_embed = discord.Embed(
            title="Akceptacja regulaminu",
            description=f"{member.mention} zaakceptował regulamin i dostał rolę {role.mention}.",
            color=0x57F287,
            timestamp=datetime.datetime.now()
        )
        await send_log(interaction.guild, log_embed)

    @discord.ui.button(
        label="Nie Akceptuję",
        style=discord.ButtonStyle.danger,
        emoji="❌",
        custom_id="zenith_regulamin_decline"
    )
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        warn = discord.Embed(
            title="Czy na pewno chcesz odrzucić regulamin?",
            description=(
                "Jeśli **potwierdzisz** odrzucenie regulaminu, zostaniesz "
                "**automatycznie wyrzucony** z serwera Discord.\n\n"
                "Możesz dołączyć ponownie później i zaakceptować zasady.\n\n"
                "Na pewno chcesz kontynuować?"
            ),
            color=0xE74C3C
        )
        view = RegulaminDeclineConfirmView(interaction.user.id)
        await interaction.response.send_message(embed=warn, view=view, ephemeral=True)


@bot.tree.command(name="regulamin", description="Wysyła panel regulaminu z akceptacją (admin)")
async def regulamin_cmd(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    embeds = build_regulamin_embeds()
    view = RegulaminView()
    # pierwszy embed(y) bez przycisków, ostatni z przyciskami
    await interaction.response.defer(ephemeral=True)
    for emb in embeds[:-1]:
        await interaction.channel.send(embed=emb)
    await interaction.channel.send(embed=embeds[-1], view=view)
    await interaction.followup.send("Panel regulaminu wysłany.", ephemeral=True)
    log_action("REGULAMIN_PANEL", interaction.guild_id, interaction.user.id)

# ---------------- KONKURS ----------------

@bot.tree.command(name="konkurs", description="🏆 Tworzy konkurs (admin)")
@app_commands.describe(ilosc_osob="Liczba uczestników", czas="Czas trwania w minutach", nagroda="Nagroda dla zwycięzcy")
async def konkurs(interaction: discord.Interaction, ilosc_osob: int, czas: int, nagroda: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Tylko admin!", ephemeral=True)
        return
    
    if ilosc_osob < 1:
        await interaction.response.send_message("❌ Liczba uczestników musi być większa niż 0!", ephemeral=True)
        return
    if czas < 1:
        await interaction.response.send_message("❌ Czas musi być większy niż 0 minut!", ephemeral=True)
        return
    
    contest_id = int(time.time())
    end_time = datetime.datetime.now() + datetime.timedelta(minutes=czas)
    
    data = {
        "creator": interaction.user.id,
        "ilosc_osob": ilosc_osob,
        "czas": czas,
        "nagroda": nagroda,
        "end_time": end_time.isoformat(),
        "participants": [],
        "winner": None,
        "active": True
    }
    db.add_contest(contest_id, data)
    
    embed = discord.Embed(
        title="🏆 NOWY KONKURS!",
        description=f"**Organizator:** {interaction.user.mention}\n**Liczba uczestników:** {ilosc_osob}\n**Czas trwania:** {czas} minut\n**Nagroda:** {nagroda}\n\n**Kliknij przycisk poniżej aby dołączyć!**",
        color=0x9B59B6,
        timestamp=datetime.datetime.now()
    )
    embed.set_thumbnail(url=LOGO_URL if LOGO_URL else None)
    embed.set_footer(text=f"ID: {contest_id} | Konkurs zakończy się o {end_time.strftime('%H:%M')}")
    
    view = ContestView(contest_id, ilosc_osob, end_time, nagroda)
    await interaction.response.send_message(embed=embed, view=view)
    log_action("CONTEST_CREATE", interaction.guild_id, interaction.user.id, details=f"Konkurs #{contest_id}, {ilosc_osob} os., {czas} min, nagroda: {nagroda}")

class ContestView(discord.ui.View):
    def __init__(self, contest_id, max_participants, end_time, prize):
        super().__init__(timeout=None)
        self.contest_id = contest_id
        self.max_participants = max_participants
        self.end_time = end_time
        self.prize = prize
    
    @discord.ui.button(label="🏆 Dołącz do konkursu", style=discord.ButtonStyle.success, emoji="🏆")
    async def join_contest(self, interaction: discord.Interaction, button: discord.ui.Button):
        contest = db.get_contest(self.contest_id)
        if not contest or not contest.get("active", False):
            await interaction.response.send_message("❌ Ten konkurs już się zakończył!", ephemeral=True)
            self.disable_all()
            return
        
        if datetime.datetime.now() > datetime.datetime.fromisoformat(contest["end_time"]):
            contest["active"] = False
            db.save()
            await interaction.response.send_message("❌ Konkurs już się zakończył!", ephemeral=True)
            self.disable_all()
            return
        
        if len(contest["participants"]) >= contest["ilosc_osob"]:
            await interaction.response.send_message("❌ Konkurs jest już pełny!", ephemeral=True)
            return
        
        if interaction.user.id in contest["participants"]:
            await interaction.response.send_message("❌ Już dołączyłeś do tego konkursu!", ephemeral=True)
            return
        
        contest["participants"].append(interaction.user.id)
        db.save()
        await interaction.response.send_message(f"✅ Dołączyłeś do konkursu! ( {len(contest['participants'])}/{contest['ilosc_osob']} )", ephemeral=True)
        
        if len(contest["participants"]) >= contest["ilosc_osob"]:
            winner_id = random.choice(contest["participants"])
            contest["winner"] = winner_id
            contest["active"] = False
            db.save()
            winner = interaction.guild.get_member(winner_id)
            embed = discord.Embed(
                title="🏆 KONKURS ROZSTRZYGNIĘTY!",
                description=f"**Zwycięzca:** {winner.mention if winner else 'Nieznany'}\n**Nagroda:** {self.prize}\n\nGratulacje! 🎉",
                color=0x9B59B6,
                timestamp=datetime.datetime.now()
            )
            embed.set_thumbnail(url=LOGO_URL if LOGO_URL else None)
            embed.set_footer(text=f"Konkurs #{self.contest_id}")
            await interaction.channel.send(embed=embed)
            self.disable_all()
            log_action("CONTEST_FINISH", interaction.guild_id, winner_id, details=f"Konkurs #{self.contest_id}, nagroda: {self.prize}")
    
    def disable_all(self):
        for child in self.children:
            child.disabled = True

# ---------------- MUZYKA ----------------

@bot.tree.command(name="graj", description="🎵 Odtwarza muzykę z YouTube, Spotify, SoundCloud i innych")
async def graj(interaction: discord.Interaction, zapytanie: str):
    if not await require_feature(interaction, "music"):
        return
    if not interaction.user.voice:
        await interaction.response.send_message("❌ Musisz być na kanale głosowym!", ephemeral=True)
        return
    await interaction.response.defer()
    try:
        vc = await connect_voice(interaction.user.voice.channel)
        
        ydl_opts = YDL_OPTIONS.copy()
        
        if is_url(zapytanie):
            search_query = zapytanie
            ydl_opts['default_search'] = None
            # Specjalna obsługa Spotify – yt-dlp często lepiej radzi sobie z tytułem
            if 'spotify.com' in zapytanie.lower() or 'open.spotify.com' in zapytanie.lower():
                # Najpierw spróbuj wyciągnąć info, a w razie problemów użyj wyszukiwania
                pass
        else:
            search_query = f"ytsearch:{zapytanie}"
        
        def fetch():
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                return ydl.extract_info(search_query, download=False)
        
        info = await asyncio.get_event_loop().run_in_executor(None, fetch)
        
        # Fallback dla Spotify i innych trudnych linków – wyszukaj po tytule
        if info is None or (isinstance(info, dict) and 'entries' in info and not info.get('entries')):
            if is_url(zapytanie) and any(x in zapytanie.lower() for x in ['spotify.com', 'soundcloud.com', 'deezer.com', 'tidal.com', 'apple.com/music']):
                # Spróbuj wyciągnąć tytuł i wyszukać na YouTube
                try:
                    with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True, 'extract_flat': True}) as ydl:
                        meta = ydl.extract_info(zapytanie, download=False)
                    title = None
                    if meta:
                        if 'entries' in meta and meta['entries']:
                            title = meta['entries'][0].get('title') or meta['entries'][0].get('track')
                        else:
                            title = meta.get('title') or meta.get('track') or meta.get('artist')
                    if title:
                        search_query = f"ytsearch:{title}"
                        ydl_opts = YDL_OPTIONS.copy()
                        info = await asyncio.get_event_loop().run_in_executor(None, lambda: yt_dlp.YoutubeDL(ydl_opts).extract_info(search_query, download=False))
                except Exception:
                    pass
        
        if info is None:
            await interaction.followup.send("❌ Nie znaleziono utworu! Spróbuj innego linku lub nazwy utworu.")
            return
        if 'entries' in info and info['entries']:
            info = info['entries'][0]
        elif 'entries' in info and not info['entries']:
            await interaction.followup.send("❌ Nie znaleziono utworu!")
            return
        
        song = {
            'title': info.get('title', 'Nieznany tytuł'),
            'url': info.get('webpage_url') or info.get('url') or zapytanie,
            'duration': info.get('duration', 0),
            'requester': interaction.user.id
        }
        if not song['url']:
            await interaction.followup.send("❌ Nie znaleziono linku do utworu!")
            return
        
        q = music_queues.get(interaction.guild_id, [])
        if vc.is_playing() or vc.is_paused():
            if len(q) >= MAX_QUEUE_SIZE:
                await interaction.followup.send("❌ Kolejka pełna!")
                return
            q.append(song)
            music_queues[interaction.guild_id] = q
            embed = discord.Embed(
                title="📝 Dodano do kolejki",
                description=f"[{song['title']}]({song['url']})\nPozycja: {len(q)}",
                color=discord.Color.green()
            )
            embed.set_footer(text=BOT_NAME)
            await interaction.followup.send(embed=embed)
        else:
            music_queues[interaction.guild_id] = []
            ok = await play_song(interaction.guild_id, song)
            if not ok:
                await interaction.followup.send(
                    "❌ Nie udało się puścić utworu (YouTube/FFmpeg). Spróbuj inny tytuł albo stację `/radio`."
                )
                return
            embed = discord.Embed(
                title="🎵 Teraz gram",
                description=f"[{song['title']}]({song['url']})",
                color=discord.Color.green()
            )
            dur = str(datetime.timedelta(seconds=song['duration'])) if song['duration'] else "?"
            embed.add_field(name="⏱️ Długość", value=dur)
            embed.add_field(name="🎤 Zamówił", value=interaction.user.mention)
            if bass_boost_enabled.get(interaction.guild_id, False):
                level = bass_boost_level.get(interaction.guild_id, 8)
                embed.add_field(name="🔊 Bass Boost", value=f"Włączony ({level} dB)", inline=False)
            vol = volume_levels.get(interaction.guild_id, DEFAULT_VOLUME)
            embed.add_field(name="🔊 Głośność", value=f"{vol}%", inline=True)
            embed.set_footer(text=BOT_NAME)
            await interaction.followup.send(embed=embed, view=MusicQueuePanel(interaction.guild_id))
            if interaction.guild_id not in panel_messages:
                await send_panel(interaction)
    except Exception as e:
        await interaction.followup.send(f"❌ Błąd: {str(e)}")




# ---------------- STEROWANIE GŁOSEM (bez nagrywania) ----------------
# pip install discord-ext-voice-recv SpeechRecognition

class PCMCollector:
    def __init__(self, guild_id):
        self.guild_id = guild_id
        self.user_pcm = {}
        self.active = True

    def write(self, user, data: bytes):
        if not self.active or not data:
            return
        uid = getattr(user, "id", None) or user
        if uid not in self.user_pcm:
            self.user_pcm[uid] = bytearray()
        self.user_pcm[uid].extend(data)
        # nie trzymaj wiecej niz ~8s na usera
        max_len = 48000 * 2 * 2 * 8
        if len(self.user_pcm[uid]) > max_len:
            self.user_pcm[uid] = self.user_pcm[uid][-max_len:]

    def stop(self):
        self.active = False


def pcm_to_wav_bytes(pcm_data: bytes, sample_rate=48000, channels=2, sample_width=2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_data)
    return buf.getvalue()


def pcm_stereo48k_to_mono16k(pcm_data: bytes) -> bytes:
    if not pcm_data or len(pcm_data) < 4:
        return b""
    n = len(pcm_data) - (len(pcm_data) % 4)
    pcm_data = pcm_data[:n]
    samples = struct.unpack("<" + "h" * (n // 2), pcm_data)
    mono = [int((samples[i] + samples[i + 1]) / 2) for i in range(0, len(samples) - 1, 2)]
    down = mono[::3]
    if not down:
        return b""
    return struct.pack("<" + "h" * len(down), *down)


def transcribe_pcm_command(pcm_chunk: bytes) -> str:
    if not HAS_SPEECH_RECOGNITION:
        return ""
    mono = pcm_stereo48k_to_mono16k(pcm_chunk)
    if len(mono) < 16000:
        return ""
    wav = pcm_to_wav_bytes(mono, sample_rate=16000, channels=1, sample_width=2)
    try:
        tmp = STT_TMP_DIR / f"cmd_{int(time.time() * 1000)}.wav"
        tmp.write_bytes(wav)
        recognizer = sr.Recognizer()
        recognizer.energy_threshold = 300
        with sr.AudioFile(str(tmp)) as source:
            try:
                recognizer.adjust_for_ambient_noise(source, duration=0.2)
            except Exception:
                pass
            audio = recognizer.record(source)
        try:
            text = recognizer.recognize_google(audio, language="pl")
        except Exception:
            text = ""
        try:
            tmp.unlink()
        except Exception:
            pass
        return (text or "").strip()
    except Exception as e:
        logger.error(f"STT error: {e}")
        return ""


VOICE_COMMAND_MAP = [
    (["stop", "stopu", "stopem", "stop muzyki", "zatrzymaj", "wyłącz muzykę", "wylacz muzyke", "wylacz"], "stop"),
    (["pomiń", "pomin", "skip", "skipp", "następna", "nastepna", "next"], "skip"),
    (["pauza", "pause", "pauze", "wstrzymaj"], "pause"),
    (["wznów", "wznow", "resume", "graj dalej", "kontynuuj"], "resume"),
    (["wyjdź", "wyjdz", "opuść", "opusc", "leave", "spadaj", "rozlacz"], "leave"),
]


def match_voice_command(text: str):
    t = _normalize_pl(text.strip())
    if not t or len(t) > 60:
        return None
    for phrases, cmd in VOICE_COMMAND_MAP:
        for p in phrases:
            if p in t or t == p:
                return cmd
    return None


async def execute_voice_command(guild: discord.Guild, cmd: str, channel=None):
    vc = guild.voice_client
    if not vc:
        return
    gid = guild.id
    if cmd == "stop":
        music_queues[gid] = []
        current_playing.pop(gid, None)
        if vc.is_playing() or vc.is_paused():
            vc.stop()
        if channel:
            await channel.send("Komenda głosowa: **stop**", delete_after=8)
    elif cmd == "skip":
        if vc.is_playing() or vc.is_paused():
            vc.stop()
        if channel:
            await channel.send("Komenda głosowa: **pomiń**", delete_after=8)
    elif cmd == "pause":
        if vc.is_playing():
            vc.pause()
        if channel:
            await channel.send("Komenda głosowa: **pauza**", delete_after=8)
    elif cmd == "resume":
        if vc.is_paused():
            vc.resume()
        if channel:
            await channel.send("Komenda głosowa: **wznów**", delete_after=8)
    elif cmd == "leave":
        await leave_voice(guild)
        if channel:
            await channel.send("Komenda głosowa: **wyjdź**", delete_after=8)


class BasicAudioSink:
    def __init__(self, guild_id):
        self.collector = PCMCollector(guild_id)
        self.guild_id = guild_id

    def wants_opus(self):
        return False

    def write(self, user, data):
        pcm = getattr(data, "pcm", None) or data
        if isinstance(pcm, (bytes, bytearray)):
            self.collector.write(user, bytes(pcm))

    def cleanup(self):
        self.collector.stop()


async def start_voice_listen(guild: discord.Guild, voice_channel: discord.VoiceChannel):
    if not HAS_VOICE_RECV:
        return None, "Brak discord-ext-voice-recv. Zainstaluj: `pip install discord-ext-voice-recv SpeechRecognition`"
    if not HAS_SPEECH_RECOGNITION:
        return None, "Brak SpeechRecognition. Zainstaluj: `pip install SpeechRecognition`"

    _patch_opus_safe_decode()

    vc = guild.voice_client
    if vc and vc.is_connected():
        try:
            if hasattr(vc, "stop_listening"):
                vc.stop_listening()
        except Exception:
            pass
        # Nie rozłączaj jeśli już jest na kanale — to zabija muzykę
        if vc.channel and vc.channel.id != voice_channel.id:
            await vc.move_to(voice_channel)
        elif HAS_VOICE_RECV and voice_recv and not isinstance(vc, voice_recv.VoiceRecvClient):
            if vc.is_playing() or vc.is_paused():
                return vc, "Bot już gra muzykę — sterowanie głosem na tym połączeniu bez recv."
            try:
                await vc.disconnect()
                await asyncio.sleep(0.4)
            except Exception:
                pass
            vc = None

    if not vc or not vc.is_connected():
        try:
            vc = await connect_voice(voice_channel, recv=True)
        except Exception as e:
            return None, f"Nie udało się połączyć: {e}"

    sink = BasicAudioSink(guild.id)

    def _on_voice(user, data):
        try:
            if user is None:
                return
            pcm = getattr(data, "pcm", None)
            if pcm is None and isinstance(data, (bytes, bytearray)):
                pcm = bytes(data)
            if not pcm:
                return
            # pomiń same zera / bardzo krótkie ramki
            if len(pcm) < 64 or pcm == b"\x00" * len(pcm):
                return
            sink.write(user, pcm)
        except Exception:
            pass  # nigdy nie wywalaj wątku voice_recv

    try:
        vc.listen(voice_recv.BasicSink(_on_voice))
    except Exception as e1:
        logger.warning(f"BasicSink: {e1}")
        try:
            vc.listen(sink)
        except Exception as e2:
            return vc, f"Nasłuch nie działa: {e2}"

    voice_listen[guild.id] = {"sink": sink, "channel_id": voice_channel.id, "vc": vc}
    return vc, None


async def voice_control_loop(guild: discord.Guild, text_channel):
    gid = guild.id
    logger.info(f"Voice control START guild={gid}")
    fail_streak = 0
    while voice_control_enabled.get(gid):
        try:
            await asyncio.sleep(2.5)
            if not voice_control_enabled.get(gid):
                break
            rec = voice_listen.get(gid)
            vc = guild.voice_client
            if not vc or not vc.is_connected():
                # Nie łącz ponownie — user rozłączył bota albo kick
                logger.info(f"Voice control: VC rozłączony, kończę pętlę guild={gid}")
                break
            if not rec:
                fail_streak += 1
                if fail_streak >= 5:
                    break
                continue
            sink = rec.get("sink")
            if not sink:
                continue
            fail_streak = 0
            for uid, pcm in list(sink.collector.user_pcm.items()):
                min_bytes = int(48000 * 2 * 2 * 1.2)
                if len(pcm) < min_bytes:
                    continue
                chunk = bytes(pcm[-int(48000 * 2 * 2 * 2.5):])
                try:
                    text = await asyncio.get_event_loop().run_in_executor(None, transcribe_pcm_command, chunk)
                    if len(pcm) > 48000 * 2 * 2 * 6:
                        sink.collector.user_pcm[uid] = bytearray(pcm[-48000 * 2 * 2 * 2:])
                    if not text:
                        continue
                    logger.info(f"Voice STT uid={uid}: {text!r}")
                    cmd = match_voice_command(text)
                    if not cmd:
                        continue
                    now = time.time()
                    if now - voice_last_commands.get(gid, 0) < 2.5:
                        continue
                    voice_last_commands[gid] = now
                    await execute_voice_command(guild, cmd, text_channel)
                    sink.collector.user_pcm[uid] = bytearray()
                except Exception as e:
                    logger.error(f"Voice control STT error: {e}")
        except Exception as e:
            logger.error(f"Voice control loop error: {e}")
            fail_streak += 1
            if fail_streak >= 8:
                break
            await asyncio.sleep(1)
    voice_control_enabled[gid] = False
    logger.info(f"Voice control END guild={gid}")


@bot.tree.command(name="sterowanie-glosem", description="Włącza/wyłącza komendy głosowe na VC (admin)")
@app_commands.describe(stan="wlacz lub wylacz")
async def sterowanie_glosem(interaction: discord.Interaction, stan: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    s = _normalize_pl(stan)
    enable = s in ("wlacz", "on", "true", "1", "tak", "enable")
    disable = s in ("wylacz", "off", "false", "0", "nie", "disable")
    if not enable and not disable:
        await interaction.response.send_message("Podaj: `wlacz` albo `wylacz`.", ephemeral=True)
        return

    if enable:
        if not interaction.user.voice:
            await interaction.response.send_message("Dołącz do VC, potem włącz sterowanie.", ephemeral=True)
            return
        if not HAS_VOICE_RECV or not HAS_SPEECH_RECOGNITION:
            await interaction.response.send_message(
                "Brak bibliotek.\n```bash\npip install discord-ext-voice-recv SpeechRecognition\n```\nPotem restart i `/glos-status`.",
                ephemeral=True
            )
            return
        if interaction.guild.id not in voice_listen:
            vc, err = await start_voice_listen(interaction.guild, interaction.user.voice.channel)
            if err and not vc:
                await interaction.response.send_message(err, ephemeral=True)
                return
        voice_control_enabled[interaction.guild_id] = True
        asyncio.create_task(voice_control_loop(interaction.guild, interaction.channel))
        await interaction.response.send_message(
            "Sterowanie głosem **WŁĄCZONE** (bez nagrywania rozmów).\nMów: **stop** · **pomiń** · **pauza** · **wznów** · **wyjdź**"
        )
    else:
        voice_control_enabled[interaction.guild_id] = False
        rec = voice_listen.pop(interaction.guild_id, None)
        if rec and rec.get("sink"):
            rec["sink"].cleanup()
        await interaction.response.send_message("Sterowanie głosem **WYŁĄCZONE**.")


@bot.tree.command(name="glos-status", description="Status sterowania głosem / bibliotek")
async def glos_status(interaction: discord.Interaction):
    ctrl = voice_control_enabled.get(interaction.guild.id, False)
    listening = interaction.guild.id in voice_listen
    embed = discord.Embed(title="Status sterowania głosem", color=0x9B59B6)
    embed.add_field(name="discord-ext-voice-recv", value="OK" if HAS_VOICE_RECV else "BRAK", inline=True)
    embed.add_field(name="SpeechRecognition", value="OK" if HAS_SPEECH_RECOGNITION else "BRAK", inline=True)
    embed.add_field(name="Nasłuch", value="ON" if listening else "OFF", inline=True)
    embed.add_field(name="Sterowanie", value="ON" if ctrl else "OFF", inline=True)
    embed.add_field(name="Nagrywanie rozmów", value="WYŁĄCZONE", inline=False)
    embed.add_field(name="Instalacja", value="```bash\npip install discord-ext-voice-recv SpeechRecognition\n```", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)

# ---------------- RADIO ----------------

# Szybkie skróty (popularne) + pełne wyszukiwanie przez Radio Browser API (dziesiątki tysięcy stacji)
RADIO_PRESETS = {
    "rmf": {"name": "RMF FM", "url": "https://rs6-krk2-cyfronet.rmfstream.pl/RMFFM48", "desc": "PL • Hity"},
    "rmfmaxxx": {"name": "RMF MAXXX", "url": "https://rs6-krk2-cyfronet.rmfstream.pl/RMFMAXXX48", "desc": "PL • Dance"},
    "zet": {"name": "Radio ZET", "url": "https://r.dcs.redcdn.pl/sc/o2/Eurozet/live/audio.livex", "desc": "PL"},
    "eska": {"name": "Radio ESKA", "url": "https://proxy.datacenter.by/eska.mp3", "desc": "PL"},
    "vox": {"name": "VOX FM", "url": "https://radio.stream.wp.pl/radio_voxfm_hd", "desc": "PL • Disco"},
    "trojka": {"name": "Polskie Radio Trójka", "url": "http://mp3.polskieradio.pl:8904/;stream", "desc": "PL • PR3"},
    "jedynka": {"name": "Polskie Radio Jedynka", "url": "http://mp3.polskieradio.pl:8900/;stream", "desc": "PL • PR1"},
    "lofi": {"name": "Lofi Hip Hop", "url": "https://play.streamafrica.net/lofi", "desc": "Chill"},
    "synthwave": {"name": "NightRide FM", "url": "https://stream.nightride.fm/nightride.mp3", "desc": "Synthwave"},
    "jazz": {"name": "Jazz Radio", "url": "https://jazzradio.ice.infomaniak.ch/jazzradio-high.mp3", "desc": "Jazz"},
}

RADIO_BROWSER_MIRRORS = [
    "https://de1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
]


def search_radio_stations(query: str, limit: int = 12, country: str = None):
    """Szuka stacji w globalnej bazie Radio Browser (wszystkie publiczne stacje)."""
    params = {
        "name": query,
        "limit": limit,
        "hidebroken": "true",
        "order": "clickcount",
        "reverse": "true",
    }
    if country:
        params["countrycode"] = country
    headers = {"User-Agent": f"{BOT_NAME}/1.0"}
    for base in RADIO_BROWSER_MIRRORS:
        try:
            r = requests.get(
                f"{base}/json/stations/search",
                params=params,
                headers=headers,
                timeout=8,
            )
            if r.status_code == 200:
                data = r.json()
                results = []
                for s in data:
                    url = s.get("url_resolved") or s.get("url")
                    if not url:
                        continue
                    results.append({
                        "name": s.get("name") or "Nieznana stacja",
                        "url": url,
                        "desc": ", ".join(filter(None, [
                            s.get("country"),
                            s.get("language"),
                            s.get("tags", "")[:40] if s.get("tags") else None,
                        ])) or "Radio",
                        "favicon": s.get("favicon") or None,
                        "votes": s.get("votes") or 0,
                        "bitrate": s.get("bitrate") or 0,
                    })
                return results
        except Exception as e:
            logger.warning(f"Radio Browser mirror fail {base}: {e}")
            continue
    return []


async def play_radio_station(interaction: discord.Interaction, station: dict, already_deferred=False):
    if not await require_feature(interaction, "music"):
        return
    if not interaction.user.voice:
        msg = "Musisz być na kanale głosowym!"
        if already_deferred:
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
        return

    if not already_deferred:
        await interaction.response.defer()

    try:
        vc = interaction.guild.voice_client
        if not vc or not vc.is_connected():
            vc = await connect_voice(interaction.user.voice.channel)
        elif vc.channel != interaction.user.voice.channel:
            await vc.move_to(interaction.user.voice.channel)

        music_queues[interaction.guild_id] = []
        if vc.is_playing() or vc.is_paused():
            vc.stop()

        song = {
            "title": f"Radio: {station['name']}",
            "url": station["url"],
            "stream_url": station["url"],
            "duration": 0,
            "requester": interaction.user.id,
            "is_radio": True,
        }
        await play_song(interaction.guild_id, song)

        embed = discord.Embed(
            title="Stacja radiowa",
            description=f"**{station['name']}**\n{station.get('desc', '')}",
            color=0xE67E22
        )
        embed.add_field(name="Zamówił", value=interaction.user.mention, inline=True)
        vol = volume_levels.get(interaction.guild_id, DEFAULT_VOLUME)
        embed.add_field(name="Głośność", value=f"{vol}%", inline=True)
        if station.get("bitrate"):
            embed.add_field(name="Bitrate", value=f"{station['bitrate']} kbps", inline=True)
        if station.get("favicon"):
            try:
                embed.set_thumbnail(url=station["favicon"])
            except Exception:
                pass
        embed.set_footer(text=f"{BOT_NAME} • /radio <nazwa> szuka we wszystkich stacjach świata")
        await interaction.followup.send(embed=embed)
        if interaction.guild_id not in panel_messages:
            await send_panel(interaction)
    except Exception as e:
        logger.error(f"Błąd radia: {e}")
        await interaction.followup.send(f"Nie udało się uruchomić radia: {e}")


class RadioSearchView(discord.ui.View):
    """Przyciski wyboru stacji z wyników wyszukiwania."""
    def __init__(self, stations: list, user_id: int):
        super().__init__(timeout=120)
        self.stations = stations
        self.user_id = user_id
        for i, s in enumerate(stations[:10]):
            label = (s["name"][:70] + "…") if len(s["name"]) > 70 else s["name"]
            btn = discord.ui.Button(
                label=f"{i+1}. {label}"[:80],
                style=discord.ButtonStyle.secondary,
                row=i // 5
            )
            btn.callback = self._make_cb(i)
            self.add_item(btn)

    def _make_cb(self, index: int):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id != self.user_id:
                await interaction.response.send_message("To nie Twoje wyszukiwanie.", ephemeral=True)
                return
            station = self.stations[index]
            await play_radio_station(interaction, station, already_deferred=False)
        return callback


@bot.tree.command(name="radio", description="Radio – szuka WSZYSTKICH stacji świata lub włącza preset")
@app_commands.describe(stacja="Nazwa stacji (np. RMF, BBC, Lofi) albo 'lista' / link do streamu")
async def radio(interaction: discord.Interaction, stacja: str = None):
    if not await require_feature(interaction, "music"):
        return

    # Lista presetów
    if not stacja or stacja.lower() in ("lista", "list", "help", "pomoc", "presety"):
        embed = discord.Embed(
            title="Radio",
            description=(
                "Możesz włączyć **dowolną stację z całego świata**.\n"
                "Wpisz: `/radio nazwa stacji` — np. `/radio BBC Radio 1`\n\n"
                "**Szybkie presety:**"
            ),
            color=0xE67E22
        )
        for key, s in RADIO_PRESETS.items():
            embed.add_field(name=f"{s['name']} (`{key}`)", value=s.get("desc", "—"), inline=True)
        embed.add_field(
            name="Własny stream",
            value="`/radio https://link-do-streamu.mp3`",
            inline=False
        )
        embed.set_footer(text=f"{BOT_NAME} • baza: Radio Browser (dziesiątki tysięcy stacji)")
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return

    stacja_raw = stacja.strip()
    key = stacja_raw.lower()

    # Własny link
    if key.startswith("url:") or is_url(stacja_raw):
        stream = stacja_raw[4:].strip() if key.startswith("url:") else stacja_raw
        if not is_url(stream):
            await interaction.response.send_message("Podaj poprawny link do streamu.", ephemeral=True)
            return
        await play_radio_station(interaction, {"name": "Własny stream", "url": stream, "desc": stream})
        return

    # Preset
    if key in RADIO_PRESETS:
        await play_radio_station(interaction, RADIO_PRESETS[key])
        return

    # Globalne wyszukiwanie
    await interaction.response.defer()
    results = await asyncio.get_event_loop().run_in_executor(
        None, lambda: search_radio_stations(stacja_raw, limit=10)
    )

    if not results:
        await interaction.followup.send(
            f"Nie znaleziono stacji dla **{stacja_raw}**.\n"
            f"Spróbuj innej nazwy albo podaj bezpośredni link do streamu.",
            ephemeral=True
        )
        return

    # Jedno dokładne trafienie – graj od razu
    exact = [s for s in results if s["name"].lower() == stacja_raw.lower()]
    if len(exact) == 1:
        await play_radio_station(interaction, exact[0], already_deferred=True)
        return
    if len(results) == 1:
        await play_radio_station(interaction, results[0], already_deferred=True)
        return

    embed = discord.Embed(
        title=f"Wyniki: {stacja_raw}",
        description="Kliknij przycisk z numerem stacji, którą chcesz włączyć.",
        color=0xE67E22
    )
    for i, s in enumerate(results[:10], 1):
        extra = f" • {s['bitrate']}kbps" if s.get("bitrate") else ""
        embed.add_field(
            name=f"{i}. {s['name'][:80]}",
            value=f"{s.get('desc', 'Radio')}{extra}",
            inline=False
        )
    embed.set_footer(text=f"Znaleziono {len(results)} stacji • Radio Browser")
    view = RadioSearchView(results[:10], interaction.user.id)
    await interaction.followup.send(embed=embed, view=view)


@bot.tree.command(name="stacje", description="Szybkie presety radiowe + jak szukać wszystkich stacji")
async def stacje(interaction: discord.Interaction):
    embed = discord.Embed(
        title="Stacje radiowe",
        description=(
            "Szukaj **dowolnej** stacji: `/radio nazwa`\n"
            "Przykłady: `/radio BBC`, `/radio Antyradio`, `/radio Chillhop`\n\n"
            "**Presety:**"
        ),
        color=0xE67E22
    )
    for key, s in RADIO_PRESETS.items():
        embed.add_field(name=f"{s['name']} (`{key}`)", value=s.get("desc", "—"), inline=True)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="skip", description="⏭️ Pomija utwór")
async def skip(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if not vc or not vc.is_playing():
        await interaction.response.send_message("❌ Nic nie gram!", ephemeral=True)
        return
    if not interaction.user.voice or interaction.user.voice.channel != vc.channel:
        await interaction.response.send_message("❌ Musisz być na kanale z botem!", ephemeral=True)
        return
    vc.stop()
    await interaction.response.send_message("⏭️ Pominięto!")

@bot.tree.command(name="stop", description="⏹️ Zatrzymuje muzykę")
async def stop(interaction: discord.Interaction):
    vc = interaction.guild.voice_client
    if vc and vc.is_connected():
        await leave_voice(interaction.guild)
        await interaction.response.send_message("👋 Rozłączono")
        if interaction.guild_id in panel_messages:
            try:
                channel = interaction.guild.get_channel(KANAL_MUZYCZNY) if KANAL_MUZYCZNY else interaction.channel
                if channel:
                    msg = await channel.fetch_message(panel_messages[interaction.guild_id])
                    await msg.delete()
            except:
                pass
            del panel_messages[interaction.guild_id]
    else:
        await interaction.response.send_message("❌ Bot nie jest na kanale!", ephemeral=True)

@bot.tree.command(name="głośność", description=f"🔊 Ustawia głośność (0-{MAX_VOLUME}%)")
async def glosnosc(interaction: discord.Interaction, poziom: int):
    if poziom < 0 or poziom > MAX_VOLUME:
        await interaction.response.send_message(f"❌ Poziom musi być między 0 a {MAX_VOLUME}!", ephemeral=True)
        return
    vc = interaction.guild.voice_client
    if vc and vc.source and isinstance(vc.source, discord.PCMVolumeTransformer):
        vc.source.volume = poziom / 100
        volume_levels[interaction.guild_id] = poziom
        await interaction.response.send_message(f"🔊 Głośność ustawiona na **{poziom}%**")
        await update_panel(interaction.guild_id)
    else:
        await interaction.response.send_message("❌ Bot nie odtwarza muzyki!", ephemeral=True)

# ---------------- BASS BOOST ----------------

@bot.tree.command(name="bass", description="🔊 Panel Bass Boost (0-500 dB)")
async def bass(interaction: discord.Interaction):
    guild_id = interaction.guild_id
    enabled = bass_boost_enabled.get(guild_id, False)
    level = bass_boost_level.get(guild_id, 8)
    status_emoji = "🟢" if enabled else "🔴"
    embed = discord.Embed(
        title="🔊  BASS BOOST",
        description=(
            f"{status_emoji} Status: **{'WŁĄCZONY' if enabled else 'WYŁĄCZONY'}**\n"
            f"🎚️ Poziom: **{level} dB**\n"
            f"📈 Maksymalny poziom: **{MAX_BASS_LEVEL} dB**\n\n"
            f"*Zmiana basu odbywa się płynnie (fade) – piosenka nie zaczyna się od nowa.*"
        ),
        color=discord.Color.purple()
    )
    embed.set_footer(text=f"{BOT_NAME} • Użyj przycisków poniżej")
    await interaction.response.send_message(embed=embed, view=BassControlView(guild_id))

class BassControlView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=None)
        self.guild_id = guild_id

    @discord.ui.button(label="🔊 5 dB", style=discord.ButtonStyle.primary)
    async def bass_5(self, inter, btn):
        bass_boost_level[self.guild_id] = 5
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("✅ Bass Boost ustawiony na **5 dB**", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔊 10 dB", style=discord.ButtonStyle.primary)
    async def bass_10(self, inter, btn):
        bass_boost_level[self.guild_id] = 10
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("✅ Bass Boost ustawiony na **10 dB**", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔊 15 dB", style=discord.ButtonStyle.danger)
    async def bass_15(self, inter, btn):
        bass_boost_level[self.guild_id] = 15
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("✅ Bass Boost ustawiony na **15 dB**", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔊 30 dB", style=discord.ButtonStyle.danger)
    async def bass_30(self, inter, btn):
        bass_boost_level[self.guild_id] = 30
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("⚠️ Bass Boost ustawiony na **30 dB**", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔊 100 dB", style=discord.ButtonStyle.danger)
    async def bass_100(self, inter, btn):
        bass_boost_level[self.guild_id] = 100
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("💥 Bass Boost ustawiony na **100 dB**", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔊 500 dB", style=discord.ButtonStyle.danger)
    async def bass_500(self, inter, btn):
        bass_boost_level[self.guild_id] = 500
        bass_boost_enabled[self.guild_id] = True
        await inter.response.send_message("💀 **500 dB** – używasz na własne ryzyko!", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    @discord.ui.button(label="🔇 Wyłącz", style=discord.ButtonStyle.secondary)
    async def bass_off(self, inter, btn):
        bass_boost_enabled[self.guild_id] = False
        await inter.response.send_message("🔇 Bass Boost wyłączony", ephemeral=True)
        await self.update_panel(inter)
        await reload_current_song(self.guild_id)

    async def update_panel(self, inter):
        enabled = bass_boost_enabled.get(self.guild_id, False)
        level = bass_boost_level.get(self.guild_id, 8)
        status_emoji = "🟢" if enabled else "🔴"
        embed = discord.Embed(
            title="🔊  BASS BOOST",
            description=(
                f"{status_emoji} Status: **{'WŁĄCZONY' if enabled else 'WYŁĄCZONY'}**\n"
                f"🎚️ Poziom: **{level} dB**\n"
                f"📈 Maksymalny poziom: **{MAX_BASS_LEVEL} dB**\n\n"
                f"*Zmiana basu odbywa się płynnie (fade) – piosenka nie zaczyna się od nowa.*"
            ),
            color=discord.Color.purple()
        )
        embed.set_footer(text=f"{BOT_NAME} • Użyj przycisków poniżej")
        await inter.message.edit(embed=embed, view=self)

@bot.tree.command(name="bassset", description="🔊 Ustaw poziom Bass Boost (0-500)")
async def bassset(interaction: discord.Interaction, poziom: int):
    if poziom < 0 or poziom > MAX_BASS_LEVEL:
        await interaction.response.send_message(f"❌ Poziom musi być między 0 a {MAX_BASS_LEVEL}!", ephemeral=True)
        return
    guild_id = interaction.guild_id
    if poziom == 0:
        bass_boost_enabled[guild_id] = False
        msg = "🔇 Bass Boost wyłączony"
    else:
        bass_boost_level[guild_id] = poziom
        bass_boost_enabled[guild_id] = True
        msg = f"✅ Bass Boost ustawiony na **{poziom} dB**"
    await interaction.response.send_message(msg, ephemeral=True)
    await reload_current_song(guild_id)

# ---------------- PANEL STEROWANIA ----------------

async def send_panel(interaction):
    guild_id = interaction.guild_id
    embed = await create_panel_embed(guild_id)
    view = MusicControlView(guild_id)
    channel = interaction.channel
    msg = await channel.send(embed=embed, view=view)
    panel_messages[guild_id] = msg.id

@bot.tree.command(name="panel", description="🎛️ Wyświetla panel sterowania muzyką")
async def panel(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await send_panel(interaction)
    await interaction.followup.send("Panel wysłany!", ephemeral=True)

class MusicControlView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=None)
        self.guild_id = guild_id

    @discord.ui.button(label="Pauza", style=discord.ButtonStyle.primary, emoji="⏯️", custom_id="music_pause", row=0)
    async def pause_resume(self, inter: discord.Interaction, btn: discord.ui.Button):
        vc = inter.guild.voice_client
        if not vc:
            await inter.response.send_message("Bot nie jest na kanale!", ephemeral=True)
            return
        if vc.is_playing():
            vc.pause()
            await inter.response.send_message("Pauza", ephemeral=True)
        elif vc.is_paused():
            vc.resume()
            await inter.response.send_message("Wznowiono", ephemeral=True)
        else:
            await inter.response.send_message("Nic nie gra", ephemeral=True)
        await update_panel(self.guild_id)

    @discord.ui.button(label="Pomiń", style=discord.ButtonStyle.primary, emoji="⏭️", custom_id="music_skip", row=0)
    async def skip_btn(self, inter: discord.Interaction, btn: discord.ui.Button):
        vc = inter.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await inter.response.send_message("Nic nie gra", ephemeral=True)
            return
        vc.stop()
        await inter.response.send_message("Pominięto", ephemeral=True)
        await update_panel(self.guild_id)

    @discord.ui.button(label="Stop", style=discord.ButtonStyle.danger, emoji="⏹️", custom_id="music_stop", row=0)
    async def stop_btn(self, inter: discord.Interaction, btn: discord.ui.Button):
        vc = inter.guild.voice_client
        if vc and vc.is_connected():
            music_queues[self.guild_id] = []
            current_playing.pop(self.guild_id, None)
            repeat_mode.pop(self.guild_id, None)
            shuffle_mode.pop(self.guild_id, None)
            try:
                await leave_voice(inter.guild)
            except Exception:
                pass
            if self.guild_id in panel_messages:
                try:
                    msg = await inter.channel.fetch_message(panel_messages[self.guild_id])
                    await msg.delete()
                except Exception:
                    pass
                panel_messages.pop(self.guild_id, None)
            await inter.response.send_message("Zatrzymano i rozłączono")
        else:
            await inter.response.send_message("Bot nie jest na kanale", ephemeral=True)

    @discord.ui.button(label="Głośniej", style=discord.ButtonStyle.success, emoji="🔊", custom_id="music_volup", row=1)
    async def vol_up(self, inter: discord.Interaction, btn: discord.ui.Button):
        vc = inter.guild.voice_client
        if not vc or not vc.source:
            await inter.response.send_message("Nic nie gra", ephemeral=True)
            return
        current_vol = volume_levels.get(self.guild_id, DEFAULT_VOLUME)
        new_vol = min(current_vol + 10, MAX_VOLUME)
        if isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = new_vol / 100
        volume_levels[self.guild_id] = new_vol
        await inter.response.send_message(f"Głośność: {new_vol}%", ephemeral=True)
        await update_panel(self.guild_id)

    @discord.ui.button(label="Ciszej", style=discord.ButtonStyle.success, emoji="🔉", custom_id="music_voldown", row=1)
    async def vol_down(self, inter: discord.Interaction, btn: discord.ui.Button):
        vc = inter.guild.voice_client
        if not vc or not vc.source:
            await inter.response.send_message("Nic nie gra", ephemeral=True)
            return
        current_vol = volume_levels.get(self.guild_id, DEFAULT_VOLUME)
        new_vol = max(current_vol - 10, 0)
        if isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = new_vol / 100
        volume_levels[self.guild_id] = new_vol
        await inter.response.send_message(f"Głośność: {new_vol}%", ephemeral=True)
        await update_panel(self.guild_id)

    @discord.ui.button(label="Shuffle", style=discord.ButtonStyle.secondary, emoji="🔀", custom_id="music_shuffle", row=1)
    async def shuffle_btn(self, inter: discord.Interaction, btn: discord.ui.Button):
        shuffle_mode[self.guild_id] = not shuffle_mode.get(self.guild_id, False)
        status = "włączono" if shuffle_mode[self.guild_id] else "wyłączono"
        await inter.response.send_message(f"Losowa kolejność {status}", ephemeral=True)
        await update_panel(self.guild_id)

    @discord.ui.button(label="Repeat", style=discord.ButtonStyle.secondary, emoji="🔁", custom_id="music_repeat", row=1)
    async def repeat_btn(self, inter: discord.Interaction, btn: discord.ui.Button):
        modes = ['off', 'one', 'all']
        current = repeat_mode.get(self.guild_id, 'off')
        try:
            idx = modes.index(current)
        except ValueError:
            idx = 0
        new_mode = modes[(idx + 1) % 3]
        repeat_mode[self.guild_id] = new_mode
        await inter.response.send_message(f"Powtarzanie: {new_mode.upper()}", ephemeral=True)
        await update_panel(self.guild_id)

# ---------------- BIBLIOTEKA MUZYCZNA ----------------

@bot.tree.command(name="zapisz", description="💾 Zapisuje aktualnie odtwarzany utwór do biblioteki")
async def zapisz(interaction: discord.Interaction):
    guild_id = interaction.guild_id
    if guild_id not in current_playing:
        await interaction.response.send_message("❌ Bot nic nie odtwarza!", ephemeral=True)
        return
    song = current_playing[guild_id]
    if not song:
        await interaction.response.send_message("❌ Brak informacji o utworze.", ephemeral=True)
        return
    if db.add_to_library(interaction.user.id, song):
        await interaction.response.send_message(f"✅ **{song['title']}** zapisane w bibliotece!")
    else:
        await interaction.response.send_message("⚠️ Ten utwór już jest w bibliotece.", ephemeral=True)

@bot.tree.command(name="biblioteka", description="📚 Wyświetla bibliotekę muzyczną")
async def biblioteka(interaction: discord.Interaction):
    lib = db.get_library(interaction.user.id)
    if not lib:
        await interaction.response.send_message("📭 Biblioteka jest pusta.", ephemeral=True)
        return
    embed = discord.Embed(
        title="📚 BIBLIOTEKA MUZYCZNA",
        description=f"Liczba utworów: {len(lib)}",
        color=discord.Color.blue()
    )
    for i, s in enumerate(lib[:20], 1):
        title = s.get('title', 'Nieznany')
        url = s.get('url', '')
        embed.add_field(name=f"{i}. {title}", value=f"[Link]({url})", inline=False)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="odtwórz", description="▶️ Odtwarza utwór z biblioteki (podaj numer)")
async def odtwórz(interaction: discord.Interaction, numer: int):
    lib = db.get_library(interaction.user.id)
    if not lib or numer < 1 or numer > len(lib):
        await interaction.response.send_message("❌ Nieprawidłowy numer.", ephemeral=True)
        return
    song = lib[numer-1]
    if not interaction.user.voice:
        await interaction.response.send_message("❌ Musisz być na kanale głosowym!", ephemeral=True)
        return
    vc = interaction.guild.voice_client
    if not vc or not vc.is_connected():
        vc = await connect_voice(interaction.user.voice.channel)
    q = music_queues.get(interaction.guild_id, [])
    if vc.is_playing() or vc.is_paused():
        if len(q) >= MAX_QUEUE_SIZE:
            await interaction.response.send_message("❌ Kolejka pełna!", ephemeral=True)
            return
        q.append(song)
        music_queues[interaction.guild_id] = q
        await interaction.response.send_message(f"✅ **{song['title']}** dodane do kolejki.")
    else:
        music_queues[interaction.guild_id] = []
        await play_song(interaction.guild_id, song)
        await interaction.response.send_message(f"🎵 Teraz gram: **{song['title']}**")

@bot.tree.command(name="usun", description="🗑️ Usuwa utwór z biblioteki (podaj numer)")
async def usun(interaction: discord.Interaction, numer: int):
    removed = db.remove_from_library(interaction.user.id, numer)
    if removed:
        await interaction.response.send_message(f"🗑️ Usunięto: **{removed.get('title', 'utwór')}**")
    else:
        await interaction.response.send_message("❌ Nieprawidłowy numer.", ephemeral=True)

# ---------------- MODERACJA ----------------

@bot.tree.command(name="ban", description="🔨 Banuje użytkownika (admin)")
@app_commands.describe(uzytkownik="Użytkownik do zbanowania", powód="Powód bana")
async def ban(interaction: discord.Interaction, uzytkownik: discord.Member, powód: str = "Brak powodu"):
    if is_owner_id(uzytkownik.id):
        await interaction.response.send_message("Właściciel jest nietykalny.", ephemeral=True)
        return
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("❌ Brak uprawnień!", ephemeral=True)
        return
    if uzytkownik == interaction.user:
        await interaction.response.send_message("❌ Nie możesz zbanować siebie!", ephemeral=True)
        return
    try:
        await uzytkownik.ban(reason=f"{interaction.user} - {powód}")
        embed = discord.Embed(
            title="🔨 ZBANOWANO!",
            description=f"{uzytkownik.mention} został zbanowany przez {interaction.user.mention}",
            color=discord.Color.red()
        )
        embed.add_field(name="Powód", value=powód)
        await interaction.response.send_message(embed=embed)
        await send_log(interaction.guild, embed)
        log_action("BAN", interaction.guild_id, interaction.user.id, target_id=uzytkownik.id, details=f"Powód: {powód}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Błąd: {e}", ephemeral=True)

@bot.tree.command(name="kick", description="👢 Wyrzuca użytkownika (admin)")
@app_commands.describe(uzytkownik="Użytkownik do wyrzucenia", powód="Powód kicka")
async def kick(interaction: discord.Interaction, uzytkownik: discord.Member, powód: str = "Brak powodu"):
    if is_owner_id(uzytkownik.id):
        await interaction.response.send_message("Właściciel jest nietykalny.", ephemeral=True)
        return
    if not interaction.user.guild_permissions.kick_members:
        await interaction.response.send_message("❌ Brak uprawnień!", ephemeral=True)
        return
    if uzytkownik == interaction.user:
        await interaction.response.send_message("❌ Nie możesz wyrzucić siebie!", ephemeral=True)
        return
    try:
        await uzytkownik.kick(reason=f"{interaction.user} - {powód}")
        embed = discord.Embed(
            title="👢 WYRZUCONO!",
            description=f"{uzytkownik.mention} został wyrzucony przez {interaction.user.mention}",
            color=discord.Color.orange()
        )
        embed.add_field(name="Powód", value=powód)
        await interaction.response.send_message(embed=embed)
        await send_log(interaction.guild, embed)
        log_action("KICK", interaction.guild_id, interaction.user.id, target_id=uzytkownik.id, details=f"Powód: {powód}")
    except Exception as e:
        await interaction.response.send_message(f"❌ Błąd: {e}", ephemeral=True)

# ---------------- EKONOMIA ----------------

@bot.tree.command(name="portfel", description="💰 Stan konta")
async def portfel(interaction: discord.Interaction, uzytkownik: discord.Member = None):
    user = uzytkownik or interaction.user
    data = db.get_user(user.id)
    embed = discord.Embed(
        title="💰 PORTFEL",
        description=f"Stan konta {user.mention}",
        color=discord.Color.gold()
    )
    embed.add_field(name="💵 Monety", value=f"{data['money']}💰", inline=True)
    embed.add_field(name="📊 Poziom", value=data['level'], inline=True)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="daily", description="🎁 Dzienny bonus")
async def daily(interaction: discord.Interaction):
    if not await require_feature(interaction, "economy"):
        return
    user = db.get_user(interaction.user.id)
    now = datetime.datetime.now()
    last = user.get('last_daily')
    if last:
        lt = datetime.datetime.fromisoformat(last)
        if (now - lt).days < 1:
            h = 24 - (now - lt).seconds // 3600
            await interaction.response.send_message(f"❌ Następna nagroda za {h} godzin!", ephemeral=True)
            return
    db.add_money(interaction.user.id, DAILY_REWARD)
    user['last_daily'] = str(now)
    db.save()
    embed = discord.Embed(
        title="🎁 DZIENNY BONUS",
        description=f"Otrzymałeś **{DAILY_REWARD}💰**!",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)
    embed2 = discord.Embed(
        title="💰 Daily",
        description=f"{interaction.user.mention} odebrał daily ({DAILY_REWARD}💰)",
        color=discord.Color.gold()
    )
    await send_log(interaction.guild, embed2)

@bot.tree.command(name="sklep", description="🛒 Sklep")
async def sklep(interaction: discord.Interaction):
    embed = discord.Embed(title="🛒 SKLEP", color=discord.Color.gold())
    embed.add_field(name="🎣 Wędka", value="`/kup fishing_rod` - 100💰", inline=False)
    embed.add_field(name="🐛 Przynęta", value="`/kup bait` - 50💰", inline=False)
    embed.add_field(name="🪱 Super Przynęta", value="`/kup super_bait` - 150💰", inline=False)
    embed.add_field(name="✨ Złota Wędka", value="`/kup golden_rod` - 500💰", inline=False)
    embed.add_field(name="🍀 Szczęśliwy Amulet", value="`/kup lucky_charm` - 300💰", inline=False)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="kup", description="🛒 Kup przedmiot")
async def kup(interaction: discord.Interaction, przedmiot: str):
    success, msg = db.buy_item(interaction.user.id, przedmiot)
    if success:
        await interaction.response.send_message(f"✅ {msg}")
        embed = discord.Embed(
            title="🛒 Zakup",
            description=f"{interaction.user.mention} kupił: {przedmiot}",
            color=discord.Color.green()
        )
        await send_log(interaction.guild, embed)
    else:
        await interaction.response.send_message(f"❌ {msg}", ephemeral=True)

@bot.tree.command(name="praca", description="💼 Wybierz pracę i zarabiaj!")
async def praca(interaction: discord.Interaction, zawod: str):
    if zawod.lower() not in JOBS:
        await interaction.response.send_message(f"❌ Nie ma takiego zawodu!", ephemeral=True)
        return
    can, cd = db.can_work(interaction.user.id)
    if not can:
        h = int(cd//3600); m = int((cd%3600)//60)
        await interaction.response.send_message(f"❌ Możesz pracować za {h}h {m}m!", ephemeral=True)
        return
    job = JOBS[zawod.lower()]
    salary = random.randint(job["min_salary"], job["max_salary"])
    item = random.choice(job["items"])
    db.set_work(interaction.user.id, zawod.lower(), salary, item)
    embed = discord.Embed(
        title=f"{job['name']}",
        description=f"Zarobiłeś: **{salary}💰**\nZdobyłeś: **{item}**",
        color=discord.Color.green()
    )
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)
    embed2 = discord.Embed(
        title="💼 Praca",
        description=f"{interaction.user.mention} pracuje jako {job['name']} (zarobek: {salary}💰)",
        color=discord.Color.blue()
    )
    await send_log(interaction.guild, embed2)

# ---------------- GRY ----------------

@bot.tree.command(name="ukradnij", description="💰 Spróbuj ukraść pieniądze")
async def ukradnij(interaction: discord.Interaction, uzytkownik: discord.Member):
    if uzytkownik == interaction.user:
        await interaction.response.send_message("❌ Nie możesz ukraść sam sobie!", ephemeral=True)
        return
    can, cd = db.can_play_game(interaction.user.id, "ukradnij")
    if not can:
        m = int(cd//60); s = int(cd%60)
        await interaction.response.send_message(f"❌ Możesz ukraść za {m}m {s}s!", ephemeral=True)
        return
    db.set_game_played(interaction.user.id, "ukradnij")
    success = random.random() < 0.5
    victim_money = db.get_user(uzytkownik.id)['money']
    if success and victim_money > 0:
        stolen = random.randint(10, min(100, victim_money))
        db.remove_money(uzytkownik.id, stolen)
        db.add_money(interaction.user.id, stolen)
        await interaction.response.send_message(f"💰 UKRADZIONE! Ukradłeś **{stolen}💰** od {uzytkownik.mention}!")
    else:
        await interaction.response.send_message(f"😢 NIE UDAŁO SIĘ! Zostałeś złapany!")

@bot.tree.command(name="ruletka", description="🔫 Rosyjska ruletka")
async def ruletka(interaction: discord.Interaction):
    can, cd = db.can_play_game(interaction.user.id, "ruletka")
    if not can:
        await interaction.response.send_message(f"❌ Możesz zagrać za {int(cd)}s!", ephemeral=True)
        return
    db.set_game_played(interaction.user.id, "ruletka")
    chambers = [False]*6
    chambers[random.randint(0,5)] = True
    shot = random.choice(chambers)
    if shot:
        lost = db.get_user(interaction.user.id)['money'] // 2
        db.remove_money(interaction.user.id, lost)
        await interaction.response.send_message(f"💀 BUM! Straciłeś **{lost}💰**!")
    else:
        db.add_money(interaction.user.id, 100)
        await interaction.response.send_message("🍀 KLIK! Pusta komora! Wygrywasz **100💰**!")

@bot.tree.command(name="rzutmoneta", description="🪙 Rzuć monetą")
async def rzutmoneta(interaction: discord.Interaction, zaklad: int):
    if zaklad <= 0:
        await interaction.response.send_message("❌ Zakład musi być większy od 0!", ephemeral=True)
        return
    can, cd = db.can_play_game(interaction.user.id, "rzutmoneta")
    if not can:
        await interaction.response.send_message(f"❌ Możesz rzucić monetą za {int(cd)}s!", ephemeral=True)
        return
    user_money = db.get_user(interaction.user.id)['money']
    if user_money < zaklad:
        await interaction.response.send_message(f"❌ Nie masz wystarczająco pieniędzy!", ephemeral=True)
        return
    db.set_game_played(interaction.user.id, "rzutmoneta")
    result = random.choice(["orzeł","reszka"])
    win = random.choice([True,False])
    db.remove_money(interaction.user.id, zaklad)
    if win:
        wygrana = zaklad*2
        db.add_money(interaction.user.id, wygrana)
        await interaction.response.send_message(f"🪙 {result}! WYGRANA! Otrzymujesz **{wygrana}💰**!")
    else:
        await interaction.response.send_message(f"🪙 {result}! PRZEGRANA! Traciłeś **{zaklad}💰**!")

@bot.tree.command(name="karty", description="🃏 Zagraj w karty")
async def karty(interaction: discord.Interaction, zaklad: int):
    if zaklad <= 0:
        await interaction.response.send_message("❌ Zakład musi być większy od 0!", ephemeral=True)
        return
    can, cd = db.can_play_game(interaction.user.id, "karty")
    if not can:
        m = int(cd//60); s = int(cd%60)
        await interaction.response.send_message(f"❌ Możesz zagrać za {m}m {s}s!", ephemeral=True)
        return
    user_money = db.get_user(interaction.user.id)['money']
    if user_money < zaklad:
        await interaction.response.send_message(f"❌ Nie masz wystarczająco pieniędzy!", ephemeral=True)
        return
    db.set_game_played(interaction.user.id, "karty")
    cards = [2,3,4,5,6,7,8,9,10,"J","Q","K","A"]
    gracz = random.choice(cards)
    bot_card = random.choice(cards)
    def val(c):
        if c=="A": return 14
        if c=="K": return 13
        if c=="Q": return 12
        if c=="J": return 11
        return int(c)
    db.remove_money(interaction.user.id, zaklad)
    if val(gracz) > val(bot_card):
        wygrana = zaklad*2
        db.add_money(interaction.user.id, wygrana)
        await interaction.response.send_message(f"🃏 {gracz} vs {bot_card}! WYGRANA! Otrzymujesz **{wygrana}💰**!")
    elif val(gracz) < val(bot_card):
        await interaction.response.send_message(f"🃏 {gracz} vs {bot_card}! PRZEGRANA!")
    else:
        db.add_money(interaction.user.id, zaklad)
        await interaction.response.send_message(f"🃏 {gracz} vs {bot_card}! REMIS! Zwracamy **{zaklad}💰**!")

@bot.tree.command(name="impreza", description="🎉 Zorganizuj imprezę za 20💰!")
async def impreza(interaction: discord.Interaction):
    user_money = db.get_user(interaction.user.id)['money']
    if user_money < PARTY_CONFIG["cost"]:
        await interaction.response.send_message(f"❌ Potrzebujesz {PARTY_CONFIG['cost']}💰!", ephemeral=True)
        return
    can, cd = db.can_party(interaction.user.id)
    if not can:
        h = int(cd//3600); m = int((cd%3600)//60)
        await interaction.response.send_message(f"❌ Możesz zorganizować imprezę za {h}h {m}m!", ephemeral=True)
        return
    if db.is_party_active(interaction.user.id):
        await interaction.response.send_message("❌ Masz już aktywną imprezę!", ephemeral=True)
        return
    db.remove_money(interaction.user.id, PARTY_CONFIG["cost"])
    db.start_party(interaction.user.id)
    money_r = random.randint(PARTY_CONFIG["rewards"]["money"]["min"], PARTY_CONFIG["rewards"]["money"]["max"])
    xp_r = random.randint(PARTY_CONFIG["rewards"]["xp"]["min"], PARTY_CONFIG["rewards"]["xp"]["max"])
    item = random.choice(PARTY_CONFIG["rewards"]["items"])
    db.add_money(interaction.user.id, money_r)
    db.add_xp(interaction.user.id, xp_r)
    db.add_event_item(interaction.user.id, item, 1)
    embed = discord.Embed(
        title="🎉 IMPREZA!",
        description=f"{interaction.user.mention} zorganizował imprezę!\n💰 **{money_r}💰**\n⭐ **{xp_r} XP**\n🎁 **{item}**",
        color=discord.Color.purple()
    )
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

# ---------------- ŁOWIENIE RYBEK ----------------

@bot.tree.command(name="low", description="🎣 Łowienie rybek")
async def low(interaction: discord.Interaction):
    if not await require_feature(interaction, "fishing"):
        return
    user = db.get_user(interaction.user.id)
    if not user['fishing']['has_rod']:
        await interaction.response.send_message("❌ Nie masz wędki! `/kup fishing_rod`", ephemeral=True)
        return
    if not db.can_fish(interaction.user.id):
        last = user['fishing']['last_fish']
        wait = 300 - (time.time() - last)
        m = int(wait//60); s = int(wait%60)
        await interaction.response.send_message(f"❌ Poczekaj {m}m {s}s!", ephemeral=True)
        return
    has_bait = user['fishing']['bait'] > 0
    has_super = user['fishing']['super_bait'] > 0
    has_golden = user['fishing']['has_golden_rod']
    has_lucky = user['fishing']['has_lucky_charm']
    if has_bait:
        db.use_bait(interaction.user.id)
    if has_super:
        db.use_super_bait(interaction.user.id)
    key, name, emoji, value, rarity, color = get_random_fish(has_bait, has_golden, has_super, has_lucky)
    db.add_fish(interaction.user.id, name, value, rarity)
    db.add_money(interaction.user.id, value)
    db.set_fished(interaction.user.id)
    embed = discord.Embed(
        title="🎣 ZŁOWIŁEŚ RYBĘ!",
        description=f"{emoji} **{name}**",
        color=color
    )
    embed.add_field(name="💰 Wartość", value=f"{value}💰", inline=True)
    embed.add_field(name="⭐ Rzadkość", value=rarity, inline=True)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="statystyki", description="📊 Statystyki rybackie")
async def statystyki(interaction: discord.Interaction):
    f = db.get_user(interaction.user.id)['fishing']
    embed = discord.Embed(
        title="📊 STATYSTYKI RYBACKIE",
        description=f"Statystyki {interaction.user.mention}",
        color=discord.Color.blue()
    )
    embed.add_field(name="🎣 Wędka", value="✅" if f['has_rod'] else "❌", inline=True)
    embed.add_field(name="✨ Złota Wędka", value="✅" if f['has_golden_rod'] else "❌", inline=True)
    embed.add_field(name="🍀 Amulet", value="✅" if f['has_lucky_charm'] else "❌", inline=True)
    embed.add_field(name="🐛 Przynęty", value=str(f['bait']), inline=True)
    embed.add_field(name="🪱 Super przynęty", value=str(f['super_bait']), inline=True)
    embed.add_field(name="🐟 Złowione ryby", value=str(f['total_fish']), inline=True)
    embed.add_field(name="💰 Łączna wartość", value=f"{f['total_value']}💰", inline=True)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

# ---------------- EVENTY ----------------

@bot.tree.command(name="event-status", description="📊 Status eventów")
async def event_status(interaction: discord.Interaction):
    embed = discord.Embed(title="📊 STATUS EVENTÓW", color=discord.Color.blue())
    for name, e in AUTO_EVENTS.items():
        active = is_event_active(name)
        status = "✅ AKTYWNY" if active else "❌ NIEAKTYWNY"
        embed.add_field(name=f"{e['emoji']} {e['name']}", value=f"**Status:** {status}\n**Komendy:** {', '.join([f'`/{cmd}`' for cmd in e['commands']])}", inline=False)
    embed.set_footer(text=BOT_NAME)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="event-rozpocznij", description="🎉 Ręcznie rozpoczyna event (admin)")
async def event_rozpocznij(interaction: discord.Interaction, nazwa: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Tylko admin!", ephemeral=True)
        return
    if nazwa.lower() not in AUTO_EVENTS:
        await interaction.response.send_message(f"❌ Nie znaleziono eventu {nazwa}!", ephemeral=True)
        return
    e = AUTO_EVENTS[nazwa.lower()]
    now = datetime.datetime.now()
    AUTO_EVENTS[nazwa.lower()]["start_date"] = (now.month, now.day)
    AUTO_EVENTS[nazwa.lower()]["end_date"] = (now.month, now.day + 14)
    color = getattr(discord.Color, e["color"], discord.Color.blue)
    embed = discord.Embed(
        title=f"{e['emoji']} {e['name']} ROZPOCZĘTY!",
        description=f"Event uruchomiony!",
        color=color()
    )
    await interaction.response.send_message(embed=embed)
    await load_event_commands()
    await interaction.followup.send("✅ Komendy eventowe załadowane!")

@bot.tree.command(name="event-zakoncz", description="🔚 Kończy event (admin)")
async def event_zakoncz(interaction: discord.Interaction, nazwa: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Tylko admin!", ephemeral=True)
        return
    if nazwa.lower() not in AUTO_EVENTS:
        await interaction.response.send_message(f"❌ Nie znaleziono eventu {nazwa}!", ephemeral=True)
        return
    e = AUTO_EVENTS[nazwa.lower()]
    AUTO_EVENTS[nazwa.lower()]["start_date"] = (1, 1)
    AUTO_EVENTS[nazwa.lower()]["end_date"] = (1, 1)
    embed = discord.Embed(
        title=f"{e['emoji']} {e['name']} ZAKOŃCZONY!",
        description=f"Event zakończony!",
        color=discord.Color.gray()
    )
    await interaction.response.send_message(embed=embed)
    await bot.tree.sync()

# ---------------- AI ----------------

def get_ai_response(pytanie: str, guild) -> discord.Embed:
    """Generuje odpowiedź AI i zwraca gotowy embed"""
    pyt_low = pytanie.lower().strip()

    # --- Liczba osób na Discordzie ---
    # Łapie m.in.: ile osób, ile na dc, ile na discord, ilu graczy, ile członków itd.
    discord_count_triggers = [
        "ile osób", "ilu osób", "ile osob", "ilu osob",
        "ile graczy", "ilu graczy",
        "ile członków", "ilu członków", "ile czlonkow", "ilu czlonkow",
        "ile na dc", "ilu na dc", "ile na discord", "ilu na discord",
        "ile jest osób", "ilu jest osób", "ile jest graczy", "ilu jest graczy",
        "ile ludzi", "ilu ludzi", "ile memberów",
        "ile nas jest", "ilu nas jest", "ile osób online", "ile osób na serwerze",
        "ile osób na dc", "ile osób na discord", "ilu osób na dc", "ilu osób na discord",
        "ile na serwerze", "ilu na serwerze", "ile osób jest",
    ]

    is_discord_count = any(t in pyt_low for t in discord_count_triggers)
    # Dodatkowe luźne dopasowanie: "ile" + (dc|discord|osób|osob|graczy|ludzi)
    if not is_discord_count and "ile" in pyt_low:
        if any(w in pyt_low for w in ["dc", "discord", "osób", "osob", "graczy", "ludzi", "człon", "czlon"]):
            is_discord_count = True
    if not is_discord_count and "ilu" in pyt_low:
        if any(w in pyt_low for w in ["dc", "discord", "osób", "osob", "graczy", "ludzi", "człon", "czlon"]):
            is_discord_count = True

    # Minecraft ma priorytet jeśli wyraźnie o niego chodzi
    is_minecraft = "minecraft" in pyt_low or ("serwer" in pyt_low and ("mc" in pyt_low or "minecraft" in pyt_low))

    if is_discord_count and not is_minecraft:
        count = guild.member_count
        odp = f"Aktualnie na serwerze Discord jest **{count}** osób!"
        embed = discord.Embed(
            title="AI",
            description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
            color=discord.Color.blue()
        )
        embed.set_footer(text=BOT_NAME)
        return embed

    # --- Status Minecraft ---
    if is_minecraft or (
        ("minecraft" in pyt_low or "serwer" in pyt_low)
        and any(w in pyt_low for w in ["graczy", "osób", "osob", "ile", "ilu", "online", "status"])
    ) or any(t in pyt_low for t in ["status serwera", "status mc", "czy serwer działa", "czy serwer online"]):
        status = get_minecraft_status()
        if status and status.get("online"):
            odp = (
                f"Serwer Minecraft `{MINECRAFT_SERVER_IP}` jest **online**.\n"
                f"Gracze: **{status['players_online']}** / **{status['players_max']}**"
            )
            if status.get("motd"):
                odp += f"\nMOTD: {status['motd']}"
            if status.get("version"):
                odp += f"\nWersja: {status['version']}"
        elif status and not status.get("online"):
            odp = f"Serwer Minecraft `{MINECRAFT_SERVER_IP}` jest obecnie **offline**."
        else:
            odp = f"Nie mogę połączyć się z serwerem Minecraft `{MINECRAFT_SERVER_IP}`."
        embed = discord.Embed(
            title="AI",
            description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
            color=discord.Color.blue()
        )
        embed.set_footer(text=BOT_NAME)
        return embed

    # --- Exkalibur5 (VCEO, opłaca hosting) ---
    if any(w in pyt_low for w in ("exkalibur", "excalibur", "vceo", "hosting")):
        odp = (
            "**Exkalibur5** to **VCEO** **ZenithMC** i osoba, która opłaca hosting serwera."
        )
        embed = discord.Embed(
            title="AI",
            description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
            color=discord.Color.blue()
        )
        embed.set_footer(text=BOT_NAME)
        return embed

    # --- ! _nixy11 (developer) ---
    if any(w in pyt_low for w in ("nixy", "deweloper", "developer", "programista", "programiste")):
        odp = "**! _nixy11** to developer **ZenithMC**."
        embed = discord.Embed(
            title="AI",
            description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
            color=discord.Color.blue()
        )
        embed.set_footer(text=BOT_NAME)
        return embed

    # --- Administracja / właściciele ---
    staff_info = {
        "exkalibur5": (
            "**Exkalibur5** to **VCEO** **ZenithMC** i osoba, która opłaca hosting serwera."
        ),
        "exkalibur": (
            "**Exkalibur5** to **VCEO** **ZenithMC** i osoba, która opłaca hosting serwera."
        ),
        "nixy11": "**! _nixy11** to developer **ZenithMC**.",
        "nixy": "**! _nixy11** to developer **ZenithMC**.",
        "wojciech_gamepl": (
            "**Wojciech_GamePL** to główny właściciel **ZenithMC**. "
            "To on stoi na czele całego projektu i odpowiada za jego rozwój."
        ),
        "wojciech": (
            "**Wojciech_GamePL** to główny właściciel **ZenithMC**. "
            "To on stoi na czele całego projektu i odpowiada za jego rozwój."
        ),
        "właściciel": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**."
        ),
        "wlasciciel": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**."
        ),
        "owner": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**."
        ),
        "kto jest właścicielem": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**."
        ),
        "kto jest wlascicielem": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**."
        ),
        "kto to wojciech": (
            "**Wojciech_GamePL** to główny właściciel **ZenithMC**."
        ),
        "kim jest wojciech": (
            "**Wojciech_GamePL** to główny właściciel **ZenithMC**."
        ),
        "admini": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**. "
            "Pozostałych członków administracji znajdziesz na liście ról serwera."
        ),
        "administracja": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**. "
            "Pozostałych członków administracji znajdziesz na liście ról serwera."
        ),
        "kto jest adminem": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**. "
            "Pełną listę administracji znajdziesz w rolach serwera."
        ),
        "kto jest adm": (
            "Głównym właścicielem **ZenithMC** jest **Wojciech_GamePL**. "
            "**VCEO** i osobą opłacającą hosting jest **Exkalibur5**. "
            "Pełną listę administracji znajdziesz w rolach serwera."
        ),
    }
    for key, odp in staff_info.items():
        if key in pyt_low:
            embed = discord.Embed(
                title="AI",
                description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
                color=discord.Color.blue()
            )
            embed.set_footer(text=BOT_NAME)
            return embed

    odpowiedzi = {
        "jak się masz": "Dziękuję, mam się świetnie! A Ty?",
        "co robisz": "Pomagam użytkownikom na serwerze, gram muzykę, prowadzę eventy i odpowiadam na pytania!",
        "jak masz na imię": f"Nazywam się {BOT_NAME}! Miło mi Cię poznać!",
        "co potrafisz": "Potrafię grać muzykę, prowadzić eventy, odpowiadać na pytania, pomagać w moderacji i wiele więcej!",
        "dziękuję": "Nie ma za co! Cieszę się, że mogłem pomóc!",
        "dziekuje": "Nie ma za co! Cieszę się, że mogłem pomóc!",
        "hej": "Hej! W czym mogę pomóc?",
        "cześć": "Cześć! Jak mogę Ci pomóc?",
        "czesc": "Cześć! Jak mogę Ci pomóc?",
        "siema": "Siema! Co u Ciebie?",
    }
    for k, v in odpowiedzi.items():
        if k in pyt_low:
            embed = discord.Embed(
                title="AI",
                description=f"**Ty:** {pytanie}\n\n**Bot:** {v}",
                color=discord.Color.blue()
            )
            embed.set_footer(text=BOT_NAME)
            return embed

    odp = random.choice([
        "Ciekawe pytanie! Niestety nie mam jeszcze odpowiedzi, ale się uczę!",
        "Hmm, to dobre pytanie! Może spróbuj zadać je inaczej?",
        "Nie wiem jeszcze odpowiedzi na to pytanie, ale zapamiętam je!"
    ])
    embed = discord.Embed(
        title="AI",
        description=f"**Ty:** {pytanie}\n\n**Bot:** {odp}",
        color=discord.Color.purple()
    )
    embed.set_footer(text=BOT_NAME)
    return embed


def is_ai_channel(guild_id, channel_id) -> bool:
    """Sprawdza czy dany kanał jest ustawiony jako kanał AI"""
    ai_ch = db.get_ai_channel(str(guild_id))
    if ai_ch is None:
        return False
    return str(channel_id) == str(ai_ch)


async def require_feature(interaction, feature: str) -> bool:
    """Zwraca True jeśli funkcja włączona, inaczej wysyła komunikat i False."""
    if db.is_feature_enabled(interaction.guild_id, feature):
        return True
    labels = globals().get("FEATURE_LABELS") or {}
    name = labels.get(feature, (feature,))[0] if isinstance(labels.get(feature, feature), tuple) else feature
    try:
        await interaction.response.send_message(
            f"Funkcja **{name}** jest obecnie wyłączona przez administrację.",
            ephemeral=True
        )
    except discord.InteractionResponded:
        await interaction.followup.send(
            f"Funkcja **{name}** jest obecnie wyłączona przez administrację.",
            ephemeral=True
        )
    return False


@bot.tree.command(name="ai", description="Zapytaj AI")
async def ai(interaction: discord.Interaction, pytanie: str):
    if not await require_feature(interaction, "ai"):
        return
    ai_ch = db.get_ai_channel(str(interaction.guild_id))
    if ai_ch is not None and str(interaction.channel_id) != str(ai_ch):
        channel = interaction.guild.get_channel(int(ai_ch))
        await interaction.response.send_message(
            f"AI odpowiada tylko na kanale {channel.mention if channel else 'ustawionym przez admina'}.",
            ephemeral=True
        )
        return

    await interaction.response.defer()
    embed = get_ai_response(pytanie, interaction.guild)
    await interaction.followup.send(embed=embed)
    db.add_ai_conversation(interaction.user.id, pytanie, embed.description or "")


@bot.tree.command(name="setaichannel", description="Ustawia kanał dla AI (admin)")
async def setaichannel(interaction: discord.Interaction, kanał: discord.TextChannel):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    db.set_ai_channel(interaction.guild_id, kanał.id)
    embed = discord.Embed(
        title="Ustawiono kanał AI",
        description=(
            f"AI będzie teraz odpowiadać **tylko** na kanale {kanał.mention}.\n\n"
            f"Na tym kanale **nie musisz** używać komendy `/ai` – "
            f"wystarczy napisać normalną wiadomość, a bot odpowie automatycznie."
        ),
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="removeaichannel", description="Usuwa kanał AI (admin)")
async def removeaichannel(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    if db.remove_ai_channel(interaction.guild_id):
        embed = discord.Embed(
            title="Usunięto kanał AI",
            description="AI nie jest już przypisane do konkretnego kanału. Używaj komendy `/ai`.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)
    else:
        await interaction.response.send_message("Nie był ustawiony żaden kanał dla AI.", ephemeral=True)

# ---------------- TTS ----------------

@bot.tree.command(name="tts", description="🔊 Bot mówi na kanale głosowym")
async def tts(interaction: discord.Interaction, tekst: str):
    if not await require_feature(interaction, "tts"):
        return
    if len(tekst) > 200:
        await interaction.response.send_message("❌ Tekst za długi (max 200 znaków)!", ephemeral=True)
        return
    if not interaction.user.voice:
        await interaction.response.send_message("❌ Musisz być na kanale głosowym!", ephemeral=True)
        return
    await interaction.response.defer()
    try:
        channel = interaction.user.voice.channel
        vc = interaction.guild.voice_client
        if vc is None or not vc.is_connected():
            vc = await connect_voice(channel)
        elif vc.channel != channel:
            await vc.move_to(channel)
        
        was_playing = vc.is_playing()
        if was_playing:
            vc.pause()
        
        from gtts import gTTS
        clean_text = tekst[:200]
        tts = gTTS(text=clean_text, lang='pl', slow=False)
        with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
            tts.save(tmp.name)
            source = discord.FFmpegPCMAudio(tmp.name)
            vc.play(source)
            
            async def resume_after():
                await asyncio.sleep(len(clean_text) * 0.3 + 1)
                if was_playing:
                    try:
                        vc.resume()
                    except:
                        pass
                try:
                    os.unlink(tmp.name)
                except:
                    pass
            asyncio.create_task(resume_after())
        
        embed = discord.Embed(
            title="🔊 TTS",
            description=f"**Tekst:** {clean_text}\n\n🎙️ Bot mówi na kanale {channel.mention}!",
            color=discord.Color.green()
        )
        embed.set_footer(text=BOT_NAME)
        await interaction.followup.send(embed=embed)
    except ImportError:
        await interaction.followup.send("❌ Brak gTTS. Zainstaluj: `pip install gtts`", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"❌ Błąd TTS: {str(e)}", ephemeral=True)

# ---------------- ANKIETY ----------------

@bot.tree.command(name="ankieta", description="📊 Tworzy ankietę (admin)")
async def ankieta(interaction: discord.Interaction, pytanie: str, opcje: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Tylko admin!", ephemeral=True)
        return
    opts = [o.strip() for o in opcje.split(',')]
    if len(opts) < 2 or len(opts) > 10:
        await interaction.response.send_message("❌ Ankieta musi mieć 2-10 opcji!", ephemeral=True)
        return
    pid = int(time.time())
    db.add_poll(pid, interaction.user.id, pytanie, opts, interaction.channel_id)

    class PollView(discord.ui.View):
        def __init__(self, pid, opts):
            super().__init__(timeout=None)
            self.pid = pid
            for i, o in enumerate(opts):
                self.add_item(PollButton(pid, i, o, get_poll_emoji(i)))

    class PollButton(discord.ui.Button):
        def __init__(self, pid, idx, text, emoji):
            super().__init__(label=text[:50], style=discord.ButtonStyle.secondary, emoji=emoji, custom_id=f"poll_{pid}_{idx}")
            self.pid = pid
            self.idx = idx
        async def callback(self, inter):
            ok, msg = db.vote_poll(self.pid, str(inter.user.id), self.idx)
            if ok:
                await inter.response.send_message(f"✅ {msg}", ephemeral=True)
                poll = db.get_poll(self.pid)
                if poll:
                    total = sum(poll['votes'])
                    embed = discord.Embed(title=f"📊 {poll['question']}", color=discord.Color.blue())
                    for i, (opt, v) in enumerate(zip(poll['options'], poll['votes'])):
                        p = (v/total*100) if total>0 else 0
                        bar = "█" * int(p//5) + "░" * (20 - int(p//5))
                        embed.add_field(name=f"{get_poll_emoji(i)} {opt}", value=f"{bar} {v} głosów ({p:.1f}%)", inline=False)
                    embed.set_footer(text=f"{BOT_NAME} | Łącznie głosów: {total}")
                    await inter.message.edit(embed=embed)
            else:
                await inter.response.send_message(f"❌ {msg}", ephemeral=True)

    embed = discord.Embed(title=f"📊 {pytanie}", color=discord.Color.blue())
    for i, opt in enumerate(opts):
        embed.add_field(name=f"{get_poll_emoji(i)} {opt}", value="0 głosów (0%)", inline=False)
    embed.set_footer(text=f"{BOT_NAME} | ID: {pid} | Głosuj klikając w przycisk!")
    ch = interaction.guild.get_channel(KANAL_ANKIETY) if KANAL_ANKIETY else interaction.channel
    await ch.send(embed=embed, view=PollView(pid, opts))
    await interaction.response.send_message(f"✅ Ankieta utworzona na {ch.mention}!", ephemeral=True)

# ---------------- PROPONUJ ----------------

def _suggestion_sid_from_message(message: discord.Message):
    if not message or not message.embeds:
        return None
    footer = message.embeds[0].footer.text if message.embeds[0].footer else ""
    if not footer or "ID:" not in footer:
        return None
    raw = footer.split("ID:")[-1].strip().split()[0]
    return int(raw) if raw.isdigit() else None


def build_suggestion_embed(sid) -> discord.Embed:
    sug = db.data['suggestions'].get(str(sid), {})
    status = sug.get('status', 'pending')
    title = "Propozycja"
    color = 0xF1C40F
    if status == "accepted":
        title = "Propozycja — zaakceptowana"
        color = 0x57F287
    elif status == "rejected":
        title = "Propozycja — odrzucona"
        color = 0xED4245
    embed = discord.Embed(
        title=title,
        description=sug.get('content') or "—",
        color=color,
        timestamp=datetime.datetime.now(),
    )
    embed.add_field(name="Osoba", value=sug.get("author_name") or "Gracz", inline=False)
    embed.add_field(name="Tak", value=str(sug.get('upvotes', 0)), inline=True)
    embed.add_field(name="Nie", value=str(sug.get('downvotes', 0)), inline=True)
    if status == "accepted":
        embed.add_field(name="Decyzja", value="Zaakceptowano", inline=False)
    elif status == "rejected":
        embed.add_field(name="Decyzja", value="Odrzucono", inline=False)
    image = sug.get('image_url') or ""
    if image:
        embed.set_image(url=image)
    embed.set_footer(text=f"{BOT_NAME} | ID: {sid}")
    return embed


async def publish_suggestion(channel: discord.TextChannel, author: discord.abc.User, content: str, image_url: str = "", file: discord.File = None):
    sid = int(time.time() * 1000)
    stored_image = f"attachment://{file.filename}" if file is not None else image_url
    db.add_suggestion(sid, author.id, content[:1000], channel.id, getattr(author, "display_name", str(author)), stored_image)
    message = await channel.send(
        embed=build_suggestion_embed(sid),
        view=SuggestionPanel(),
        file=file,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    for emoji in ("✅", "❌"):
        try:
            await message.add_reaction(emoji)
        except Exception:
            pass
    return message


async def _suggestion_from_message(message: discord.Message):
    content = (message.content or "").strip()
    file = None
    for attachment in message.attachments:
        name = attachment.filename.lower()
        if (attachment.content_type or "").startswith("image") or name.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
            data = await attachment.read()
            file = discord.File(io.BytesIO(data), filename=attachment.filename)
            break
    if not content and file is None:
        return
    if not content:
        content = "Propozycja ze zdjęciem"
    try:
        await publish_suggestion(message.channel, message.author, content, file=file)
    except Exception as e:
        logger.error(f"Propozycja z kanału: {e}")
        return
    try:
        await message.delete()
    except Exception:
        pass


class SuggestionPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _decide(self, interaction: discord.Interaction, status: str):
        member = interaction.user if isinstance(interaction.user, discord.Member) else None
        ma_role = bool(member and any(r.id in PROPONUJ_ROLE_IDS for r in member.roles))
        if not member or not (member.guild_permissions.administrator or ma_role):
            await interaction.response.send_message("Tylko ranga z PROPONUJ_ROLE_ID albo administrator.", ephemeral=True)
            return
        sid = _suggestion_sid_from_message(interaction.message)
        if sid is None:
            await interaction.response.send_message("Nie rozpoznano propozycji.", ephemeral=True)
            return
        db.update_suggestion_status(sid, status)
        up, down = await _count_suggestion_reactions(interaction.message)
        sug = db.data['suggestions'].get(str(sid))
        if sug is not None:
            sug['upvotes'] = up
            sug['downvotes'] = down
            db.save()
        await interaction.response.edit_message(embed=build_suggestion_embed(sid), view=self)
        word = "Zaakceptowano." if status == "accepted" else "Odrzucono."
        await interaction.followup.send(word, ephemeral=True)

    @discord.ui.button(label="Akceptuj", style=discord.ButtonStyle.success, custom_id="zenith_sug_ok")
    async def akceptuj(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._decide(interaction, "accepted")

    @discord.ui.button(label="Odrzuć", style=discord.ButtonStyle.danger, custom_id="zenith_sug_no")
    async def odrzuc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._decide(interaction, "rejected")


@bot.tree.command(name="proponuj", description="Wysyła propozycję na kanał propozycji")
async def proponuj(interaction: discord.Interaction, propozycja: str):
    if len(propozycja) > 1000:
        await interaction.response.send_message("Propozycja za długa (max 1000 znaków).", ephemeral=True)
        return
    channel = interaction.guild.get_channel(KANAL_PROPONUJ) if KANAL_PROPONUJ else interaction.channel
    await publish_suggestion(channel, interaction.user, propozycja)
    await interaction.response.send_message(f"Propozycja wysłana na {channel.mention}.", ephemeral=True)


async def _count_suggestion_reactions(message: discord.Message):
    up = down = 0
    bot_id = bot.user.id if bot.user else None
    for reaction in message.reactions:
        emoji = str(reaction.emoji)
        if emoji not in ("✅", "❌"):
            continue
        count = 0
        async for user in reaction.users():
            if user.bot or (bot_id and user.id == bot_id):
                continue
            count += 1
        if emoji == "✅":
            up = count
        else:
            down = count
    return up, down


async def _sync_suggestion_reactions(message: discord.Message):
    sid = _suggestion_sid_from_message(message)
    if sid is None:
        return None
    sug = db.data['suggestions'].get(str(sid))
    if not sug:
        return None
    up, down = await _count_suggestion_reactions(message)
    sug['upvotes'] = up
    sug['downvotes'] = down
    db.save()
    try:
        await message.edit(embed=build_suggestion_embed(sid), view=SuggestionPanel())
    except Exception:
        pass
    return sid


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if not bot.user or payload.user_id == bot.user.id:
        return
    if str(payload.emoji) not in ("✅", "❌"):
        return
    channel = bot.get_channel(payload.channel_id)
    if channel is None:
        return
    try:
        message = await channel.fetch_message(payload.message_id)
    except Exception:
        return
    if _suggestion_sid_from_message(message) is None:
        return
    await _sync_suggestion_reactions(message)


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if not bot.user or payload.user_id == bot.user.id:
        return
    if str(payload.emoji) not in ("✅", "❌"):
        return
    channel = bot.get_channel(payload.channel_id)
    if channel is None:
        return
    try:
        message = await channel.fetch_message(payload.message_id)
    except Exception:
        return
    if _suggestion_sid_from_message(message) is None:
        return
    await _sync_suggestion_reactions(message)


# ---------------- PYTANIA TAK / NIE ----------------

PYTANIA_FILE = Path("pytania.json")


def _load_pytania() -> dict:
    if not PYTANIA_FILE.exists():
        return {}
    try:
        with open(PYTANIA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_pytania(data: dict):
    try:
        with open(PYTANIA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception as e:
        logger.error(f"Zapis pytań: {e}")


def _pytanie_sid(message: discord.Message):
    if not message or not message.embeds or not message.embeds[0].footer:
        return None
    footer = message.embeds[0].footer.text or ""
    if "PYT:" not in footer:
        return None
    raw = footer.split("PYT:")[-1].strip().split()[0]
    return raw if raw.isdigit() else None


def build_pytanie_embed(sid: str) -> discord.Embed:
    item = _load_pytania().get(str(sid), {})
    answer = item.get("answer")
    answer_text = {"tak": "Tak", "nie": "Nie"}.get(answer, "Czeka na osobę niżej")
    embed = discord.Embed(
        title="Pytanie",
        description=item.get("question") or "—",
        color=0x57F287 if answer == "tak" else 0xED4245 if answer == "nie" else 0xF1C40F,
        timestamp=datetime.datetime.now(),
    )
    embed.add_field(name="Osoba", value=item.get("name") or "Gracz", inline=False)
    embed.add_field(name="Odpowiedź", value=answer_text, inline=False)
    embed.set_footer(text=f"{BOT_NAME} | PYT:{sid}")
    return embed


async def publish_pytanie(channel: discord.abc.Messageable, osoba: discord.abc.User, tresc: str):
    sid = str(int(time.time() * 1000))
    data = _load_pytania()
    data[sid] = {
        "user_id": osoba.id,
        "name": getattr(osoba, "display_name", None) or getattr(osoba, "name", "Gracz"),
        "question": tresc[:300],
        "answer": "",
        "next_posted": False,
    }
    _save_pytania(data)
    await channel.send(
        embed=build_pytanie_embed(sid),
        view=PytaniePanel(),
        allowed_mentions=discord.AllowedMentions.none(),
    )


async def _pytanie_from_message(message: discord.Message):
    target = next((member for member in message.mentions if not member.bot), None)
    text = message.content or ""
    for member in message.mentions:
        text = text.replace(member.mention, " ")
        text = text.replace(f"<@!{member.id}>", " ")
    text = " ".join(text.split())
    if not target or not text:
        await message.channel.send(
            "Oznacz osobę i napisz pytanie, np. `@nick Czy lubi kebaby?`",
            delete_after=8,
        )
        return
    try:
        await publish_pytanie(message.channel, target, text)
    except Exception as e:
        logger.error(f"Pytanie z kanału: {e}")
        return
    try:
        await message.delete()
    except Exception:
        pass


class NextPersonView(discord.ui.View):
    def __init__(self, question: str, channel_id: int, previous_message_id: int, sid: str):
        super().__init__(timeout=180)
        self.question = question
        self.channel_id = channel_id
        self.previous_message_id = previous_message_id
        self.sid = sid

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="Kogo dotyczy następne pytanie?", min_values=1, max_values=1)
    async def pick(self, interaction: discord.Interaction, select: discord.ui.UserSelect):
        member = select.values[0]
        if getattr(member, "bot", False):
            await interaction.response.send_message("Wybierz gracza, nie bota.", ephemeral=True)
            return
        channel = interaction.guild.get_channel(self.channel_id) if interaction.guild else None
        if channel is None:
            await interaction.response.send_message("Nie ma kanału na następne pytanie.", ephemeral=True)
            return
        await publish_pytanie(channel, member, self.question)
        data = _load_pytania()
        if self.sid in data:
            data[self.sid]["next_posted"] = True
            _save_pytania(data)
        await interaction.response.send_message(
            f"Następne pytanie poszło do {getattr(member, 'display_name', member)}.",
            ephemeral=True,
        )


class NextQuestionModal(discord.ui.Modal, title="Następne pytanie"):
    def __init__(self, source: discord.Message, sid: str):
        super().__init__()
        self.source = source
        self.sid = sid
        self.pytanie = discord.ui.TextInput(
            label="Propozycja następnego pytania",
            style=discord.TextStyle.paragraph,
            placeholder="np. Czy lubi kebaby?",
            required=True,
            min_length=3,
            max_length=300,
        )
        self.add_item(self.pytanie)

    async def on_submit(self, interaction: discord.Interaction):
        view = NextPersonView(self.pytanie.value.strip(), self.source.channel.id, self.source.id, self.sid)
        await interaction.response.send_message(
            "Wybierz osobę do następnego pytania.",
            view=view,
            ephemeral=True,
        )


class PytaniePanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _answer(self, interaction: discord.Interaction, answer: str):
        sid = _pytanie_sid(interaction.message)
        if not sid:
            await interaction.response.send_message("Nie rozpoznano pytania.", ephemeral=True)
            return
        data = _load_pytania()
        item = data.get(sid)
        if not item:
            await interaction.response.send_message("To pytanie już nie istnieje.", ephemeral=True)
            return
        if interaction.user.id != int(item.get("user_id") or 0):
            await interaction.response.send_message("To pytanie jest do osoby niżej.", ephemeral=True)
            return
        if item.get("next_posted"):
            await interaction.response.send_message("Na to pytanie już odpowiedziano.", ephemeral=True)
            return
        item["answer"] = answer
        data[sid] = item
        _save_pytania(data)
        try:
            await interaction.message.edit(embed=build_pytanie_embed(sid), view=self)
        except Exception:
            pass
        await interaction.response.send_modal(NextQuestionModal(interaction.message, sid))

    @discord.ui.button(label="Tak", style=discord.ButtonStyle.success, emoji="✅", custom_id="zenith_pyt_tak")
    async def tak(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._answer(interaction, "tak")

    @discord.ui.button(label="Nie", style=discord.ButtonStyle.danger, emoji="❌", custom_id="zenith_pyt_nie")
    async def nie(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._answer(interaction, "nie")


@bot.tree.command(name="pytanie", description="Pytanie tak/nie do wybranej osoby")
@app_commands.describe(osoba="Osoba, która klika Tak albo Nie", tresc="Treść, np. Czy lubi kebaby?")
async def pytanie_cmd(interaction: discord.Interaction, osoba: discord.Member, tresc: str):
    if osoba.bot:
        await interaction.response.send_message("Wybierz gracza, nie bota.", ephemeral=True)
        return
    channel = interaction.guild.get_channel(KANAL_PYTANIA) if KANAL_PYTANIA else interaction.channel
    await publish_pytanie(channel, osoba, tresc.strip())
    await interaction.response.send_message(f"Pytanie wysłane do {osoba.display_name}.", ephemeral=True)


# ---------------- ZMIANY / CHANGELOG ----------------

DEFAULT_CHANGELOG = [
    {
        "id": 0,
        "title": "Panel funkcji i monitoring",
        "text": "Panel admina `/panel-funkcji`, status MC `/serwer`, AI bez komendy, weryfikacja w panelu funkcji.",
        "date": "2026-03",
        "author_id": None,
    },
    {
        "id": 0,
        "title": "Muzyka i weryfikacja",
        "text": "Weryfikacja przyciskiem, płynny bass boost, Spotify/SoundCloud, IP zenithmc.pl.",
        "date": "2026-03",
        "author_id": None,
    },
]


def build_changelog_embed():
    entries = db.get_changelog()
    if not entries:
        entries = DEFAULT_CHANGELOG

    embed = discord.Embed(
        title="Lista zmian",
        description=f"Co nowego w **{BOT_NAME}**\n\nAdmin: `/dodajzmiane` • `/usunzmiane`",
        color=0x5865F2
    )
    if LOGO_URL:
        embed.set_thumbnail(url=LOGO_URL)

    for entry in entries[:15]:
        title = entry.get("title") or "Aktualizacja"
        text = entry.get("text") or ""
        date = entry.get("date") or ""
        eid = entry.get("id")
        id_line = f"\nID: `{eid}`" if eid and eid != 0 else ""
        value = f"*{date}*\n{text}{id_line}"
        if len(value) > 1020:
            value = value[:1017] + "..."
        embed.add_field(name=title, value=value, inline=False)

    embed.set_footer(text=f"{BOT_NAME} • /zmiany")
    embed.timestamp = datetime.datetime.now()
    return embed


@bot.tree.command(name="zmiany", description="Lista ostatnich zmian w bocie")
async def zmiany(interaction: discord.Interaction):
    await interaction.response.send_message(embed=build_changelog_embed())


@bot.tree.command(name="changelog", description="Lista zmian (alias /zmiany)")
async def changelog_cmd(interaction: discord.Interaction):
    await interaction.response.send_message(embed=build_changelog_embed())


@bot.tree.command(name="dodajzmiane", description="Dodaje wpis do listy zmian (admin)")
@app_commands.describe(
    tytul="Krótki tytuł zmiany",
    tresc="Opis co się zmieniło"
)
async def dodajzmiane(interaction: discord.Interaction, tytul: str, tresc: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    if len(tytul) > 100:
        await interaction.response.send_message("Tytuł max 100 znaków.", ephemeral=True)
        return
    if len(tresc) > 900:
        await interaction.response.send_message("Treść max 900 znaków.", ephemeral=True)
        return

    entry = db.add_changelog_entry(tytul, tresc, interaction.user.id)
    embed = discord.Embed(
        title="Dodano zmianę",
        description=f"**{entry['title']}**\n{entry['text']}\n\nID: `{entry['id']}` • {entry['date']}",
        color=0x57F287
    )
    embed.set_footer(text=f"Dodane przez {interaction.user.display_name}")
    await interaction.response.send_message(embed=embed)
    log_action("CHANGELOG_ADD", interaction.guild_id, interaction.user.id, details=tytul)


@bot.tree.command(name="usunzmiane", description="Usuwa wpis ze zmian po ID (admin)")
@app_commands.describe(id_wpisu="ID wpisu z /zmiany")
async def usunzmiane(interaction: discord.Interaction, id_wpisu: str):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    if db.remove_changelog_entry(id_wpisu):
        await interaction.response.send_message(f"Usunięto wpis o ID `{id_wpisu}`.", ephemeral=True)
        log_action("CHANGELOG_REMOVE", interaction.guild_id, interaction.user.id, details=str(id_wpisu))
    else:
        await interaction.response.send_message("Nie znaleziono wpisu o takim ID.", ephemeral=True)


@bot.tree.command(name="wyczysczmiany", description="Czyści całą listę zmian (admin)")
async def wyczysczmiany(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    db.clear_changelog()
    await interaction.response.send_message("Lista zmian została wyczyszczona.", ephemeral=True)

# ---------------- STATUS ----------------



# ---------------- PANEL FUNKCJI (ADMIN) ----------------

FEATURE_LABELS = {
    "ai": ("AI", "Automatyczne odpowiedzi AI"),
    "music": ("Muzyka", "Odtwarzanie muzyki"),
    "economy": ("Ekonomia", "Portfel, daily, praca, sklep"),
    "fishing": ("Łowienie", "System rybek"),
    "games": ("Gry", "Ruletka, karty, moneta, kradzież"),
    "events": ("Eventy", "Eventy sezonowe"),
    "antispam": ("Anti-spam", "Ochrona przed spamem i linkami"),
    "welcome": ("Powitania", "Wiadomości powitalne"),
    "boost": ("Boosty", "Podziękowanie za wzmocnienie serwera"),
    "tts": ("TTS", "Text-to-speech na kanale głosowym"),
    "verification": ("Weryfikacja", "Panel weryfikacji anty-botowej"),
}


def create_features_embed(guild_id):
    feats = db.get_features(guild_id)
    lines = []
    for key, (name, desc) in FEATURE_LABELS.items():
        enabled = feats.get(key, True)
        icon = "ON " if enabled else "OFF"
        status = "Włączone" if enabled else "Wyłączone"
        lines.append(f"`{icon}` **{name}** — {status}\n*{desc}*")
    embed = discord.Embed(
        title="Panel funkcji",
        description="Kliknij przycisk, aby włączyć lub wyłączyć daną funkcję.\n\n" + "\n\n".join(lines),
        color=0x5865F2
    )
    embed.set_footer(text=f"{BOT_NAME} • tylko administratorzy")
    return embed


class FeaturePanelView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=None)
        self.guild_id = guild_id
        # Dynamiczne przyciski w 2 rzedach
        keys = list(FEATURE_LABELS.keys())
        for i, key in enumerate(keys):
            enabled = db.is_feature_enabled(guild_id, key)
            label = FEATURE_LABELS[key][0]
            style = discord.ButtonStyle.success if enabled else discord.ButtonStyle.secondary
            btn = discord.ui.Button(
                label=label,
                style=style,
                custom_id=f"feat_{key}_{guild_id}",
                row=i // 5
            )
            btn.callback = self._make_callback(key)
            self.add_item(btn)

    def _make_callback(self, feature_key):
        async def callback(interaction: discord.Interaction):
            if not interaction.user.guild_permissions.administrator:
                await interaction.response.send_message("Tylko administrator.", ephemeral=True)
                return
            new_state = db.toggle_feature(interaction.guild_id, feature_key)
            name = FEATURE_LABELS[feature_key][0]
            state_txt = "włączona" if new_state else "wyłączona"
            # odswiez panel
            embed = create_features_embed(interaction.guild_id)
            view = FeaturePanelView(interaction.guild_id)
            await interaction.response.edit_message(embed=embed, view=view)
            await interaction.followup.send(f"**{name}** jest teraz **{state_txt}**.", ephemeral=True)
        return callback


@bot.tree.command(name="panel-funkcji", description="Panel wlacznia/wylaczania funkcji bota (admin)")
async def panel_funkcji(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    embed = create_features_embed(interaction.guild_id)
    view = FeaturePanelView(interaction.guild_id)
    await interaction.response.send_message(embed=embed, view=view)


@bot.tree.command(name="funkcje", description="Panel funkcji bota (admin) – alias")
async def funkcje(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    embed = create_features_embed(interaction.guild_id)
    view = FeaturePanelView(interaction.guild_id)
    await interaction.response.send_message(embed=embed, view=view)

# ---------------- STATUS SERWERA MINECRAFT ----------------

@bot.tree.command(name="serwer", description="Status serwera Minecraft ZenithMC")
async def serwer(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        status = await asyncio.get_event_loop().run_in_executor(None, get_minecraft_status)
        embed = create_server_status_embed(status)
        await interaction.followup.send(embed=embed)
    except Exception as e:
        logger.error(f"Błąd /serwer: {e}")
        await interaction.followup.send("Nie udało się pobrać statusu serwera.", ephemeral=True)


@bot.tree.command(name="status-mc", description="Status serwera Minecraft (to samo co /serwer)")
async def status_mc(interaction: discord.Interaction):
    await interaction.response.defer()
    try:
        status = await asyncio.get_event_loop().run_in_executor(None, get_minecraft_status)
        embed = create_server_status_embed(status)
        await interaction.followup.send(embed=embed)
    except Exception as e:
        logger.error(f"Błąd /status-mc: {e}")
        await interaction.followup.send("Nie udało się pobrać statusu serwera.", ephemeral=True)

@bot.tree.command(name="status", description="📊 Status bota")
async def status(interaction: discord.Interaction):
    embed = discord.Embed(title=f"📊 STATUS {BOT_NAME}", color=discord.Color.blue())
    embed.add_field(name="🎵 Muzyka", value="✅ Aktywna", inline=True)
    embed.add_field(name="🎣 Rybki", value="✅ Aktywne", inline=True)
    embed.add_field(name="💼 Praca", value="✅ Aktywna", inline=True)
    embed.add_field(name="🎲 Gry", value="✅ Aktywne", inline=True)
    embed.add_field(name="🎉 Imprezy", value="✅ Aktywne", inline=True)
    embed.add_field(name="✅ Weryfikacja", value="✅ Aktywna (przycisk)", inline=True)
    embed.add_field(name="🏄 Rekrutacja", value="✅ Aktywna", inline=True)
    embed.add_field(name="🏆 Konkursy", value="✅ Aktywne", inline=True)
    embed.add_field(name="📝 Propozycje", value="✅ Aktywne", inline=True)
    embed.add_field(name="📊 Ankiety", value="✅ Aktywne", inline=True)
    embed.add_field(name="🤖 AI", value="✅ Aktywny", inline=True)
    embed.add_field(name="🛡️ Anti-spam", value="✅ Włączony", inline=True)
    embed.add_field(name="🔊 Głośność", value=f"max {MAX_VOLUME}%", inline=True)
    embed.add_field(name="🔊 Bass Boost", value=f"max {MAX_BASS_LEVEL} dB", inline=True)
    embed.add_field(name="👥 Użytkownicy", value=str(len(interaction.guild.members)), inline=True)
    embed.add_field(name="🎮 Minecraft", value=f"`{MINECRAFT_SERVER_IP}`", inline=True)
    await interaction.response.send_message(embed=embed)

# ---------------- PANEL MUZYKI (kolejka) ----------------

class MusicQueuePanel(discord.ui.View):
    def __init__(self, gid):
        super().__init__(timeout=None)
        self.gid = gid

        pause_btn = discord.ui.Button(
            label="⏸️",
            style=discord.ButtonStyle.secondary,
            emoji="⏸️",
            custom_id=f"pause_{gid}"
        )
        pause_btn.callback = self.pause_callback
        self.add_item(pause_btn)

        stop_btn = discord.ui.Button(
            label="⏹️",
            style=discord.ButtonStyle.danger,
            emoji="⏹️",
            custom_id=f"stop_{gid}"
        )
        stop_btn.callback = self.stop_callback
        self.add_item(stop_btn)

    async def pause_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = interaction.guild.voice_client
        if not vc or not interaction.user.voice or interaction.user.voice.channel != vc.channel:
            await interaction.response.send_message("❌ Nie jesteś na kanale!", ephemeral=True)
            return
        if vc.is_playing():
            vc.pause()
            button.label = "▶️"
            await interaction.response.edit_message(view=self)
        elif vc.is_paused():
            vc.resume()
            button.label = "⏸️"
            await interaction.response.edit_message(view=self)

    async def stop_callback(self, interaction: discord.Interaction, button: discord.ui.Button):
        vc = interaction.guild.voice_client
        if not vc or not interaction.user.voice or interaction.user.voice.channel != vc.channel:
            await interaction.response.send_message("❌ Nie jesteś na kanale!", ephemeral=True)
            return
        await leave_voice(interaction.guild)
        music_queues[interaction.guild_id] = []
        await interaction.response.send_message("👋 Rozłączono")

# ---------------- PING ----------------


# ---------------- ZARZĄDZANIE SERWERAMI (OWNER) ----------------

async def is_bot_owner(interaction: discord.Interaction) -> bool:
    """Sprawdza czy użytkownik jest właścicielem bota."""
    if interaction.user.id in OWNER_IDS:
        return True
    try:
        app = await bot.application_info()
        if app.team:
            member_ids = [m.id for m in (app.team.members or [])]
            if interaction.user.id in member_ids:
                return True
        if app.owner and interaction.user.id == app.owner.id:
            return True
    except Exception:
        pass
    return False


@bot.tree.command(name="listaserwery", description="Lista serwerów, na których jest bot (owner)")
async def listaserwery(interaction: discord.Interaction):
    if not await is_bot_owner(interaction):
        await interaction.response.send_message("Tylko właściciel bota.", ephemeral=True)
        return

    guilds = sorted(bot.guilds, key=lambda g: g.member_count or 0, reverse=True)
    if not guilds:
        await interaction.response.send_message("Bot nie jest na żadnym serwerze.", ephemeral=True)
        return

    embed = discord.Embed(
        title="Lista serwerów",
        description=f"Bot jest na **{len(guilds)}** serwerach.",
        color=0x5865F2
    )

    # Discord limit: max 25 fields, opis max ~4096
    lines = []
    for i, g in enumerate(guilds[:40], 1):
        members = g.member_count or "?"
        lines.append(f"**{i}.** {g.name}\nID: `{g.id}` • osób: **{members}**")

    # Podziel na pola po ~10 wpisów
    chunk = []
    field_num = 1
    for line in lines:
        chunk.append(line)
        if len(chunk) >= 8:
            embed.add_field(
                name=f"Serwery ({field_num})",
                value="\n\n".join(chunk),
                inline=False
            )
            chunk = []
            field_num += 1
    if chunk:
        embed.add_field(
            name=f"Serwery ({field_num})" if field_num > 1 else "Serwery",
            value="\n\n".join(chunk),
            inline=False
        )

    if len(guilds) > 40:
        embed.set_footer(text=f"{BOT_NAME} • pokazano 40/{len(guilds)} • /opuscserwer <id>")
    else:
        embed.set_footer(text=f"{BOT_NAME} • /opuscserwer <id>")

    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="opuscserwer", description="Bot opuszcza serwer o podanym ID (owner)")
@app_commands.describe(serwer_id="ID serwera, który bot ma opuścić")
async def opuscserwer(interaction: discord.Interaction, serwer_id: str):
    if not await is_bot_owner(interaction):
        await interaction.response.send_message("Tylko właściciel bota.", ephemeral=True)
        return

    serwer_id = serwer_id.strip()
    try:
        gid = int(serwer_id)
    except ValueError:
        await interaction.response.send_message("Podaj poprawne ID serwera (sama liczba).", ephemeral=True)
        return

    guild = bot.get_guild(gid)
    if not guild:
        await interaction.response.send_message(
            f"Bot nie jest na serwerze o ID `{gid}`.\nUżyj `/listaserwery`, aby zobaczyć listę.",
            ephemeral=True
        )
        return

    name = guild.name
    members = guild.member_count or "?"

    # Potwierdzenie w embedzie
    embed = discord.Embed(
        title="Opuszczanie serwera",
        description=(
            f"Bot opuszcza serwer:\n"
            f"**{name}**\n"
            f"ID: `{gid}`\n"
            f"Osoby: **{members}**"
        ),
        color=0xED4245
    )
    embed.set_footer(text=BOT_NAME)

    try:
        await guild.leave()
        embed.description += "\n\n**Serwer został opuszczony.**"
        await interaction.response.send_message(embed=embed, ephemeral=True)
        log_action("LEAVE_GUILD", guild_id=gid, user_id=interaction.user.id, details=f"Nazwa: {name}")
        logger.info(f"Bot opuścił serwer {name} ({gid}) na żądanie {interaction.user}")
    except Exception as e:
        await interaction.response.send_message(f"Nie udało się opuścić serwera: {e}", ephemeral=True)


@bot.tree.command(name="opusc", description="Alias – bot opuszcza serwer po ID (owner)")
@app_commands.describe(serwer_id="ID serwera")
async def opusc(interaction: discord.Interaction, serwer_id: str):
    # Wywołaj tę samą logikę
    if not await is_bot_owner(interaction):
        await interaction.response.send_message("Tylko właściciel bota.", ephemeral=True)
        return
    serwer_id = serwer_id.strip()
    try:
        gid = int(serwer_id)
    except ValueError:
        await interaction.response.send_message("Podaj poprawne ID serwera.", ephemeral=True)
        return
    guild = bot.get_guild(gid)
    if not guild:
        await interaction.response.send_message(f"Bot nie jest na serwerze `{gid}`.", ephemeral=True)
        return
    name = guild.name
    try:
        await guild.leave()
        embed = discord.Embed(
            title="Opuszczono serwer",
            description=f"**{name}**\nID: `{gid}`",
            color=0xED4245
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        log_action("LEAVE_GUILD", guild_id=gid, user_id=interaction.user.id, details=f"Nazwa: {name}")
    except Exception as e:
        await interaction.response.send_message(f"Błąd: {e}", ephemeral=True)

@bot.tree.command(name="ping", description="🏓 Sprawdź opóźnienie bota")
async def ping_slash(interaction: discord.Interaction):
    await interaction.response.send_message(f"🏓 Pong! Opóźnienie: {round(bot.latency * 1000)}ms", ephemeral=True)


# ==========================================
#          POCZEKALNIA (powiadomienia)
# ==========================================

_poczekalnia_cooldown = {}  # user_id -> last notify ts


def _poczekalnia_role(guild: discord.Guild):
    if POCZEKALNIA_PING_ROLE_ID:
        return guild.get_role(POCZEKALNIA_PING_ROLE_ID)
    # fallback po nazwie
    for r in guild.roles:
        if r.name.lower() in ("poczekalnia.ping", "poczekalnia ping"):
            return r
    return None


def _poczekalnia_notify_channel(guild: discord.Guild):
    if POCZEKALNIA_NOTIFY_CHANNEL_ID:
        ch = guild.get_channel(POCZEKALNIA_NOTIFY_CHANNEL_ID)
        if ch:
            return ch
    for ch in guild.text_channels:
        n = ch.name.lower()
        if "powiadom" in n or "poczekaln" in n:
            return ch
    return None


def _poczekalnia_vc(guild: discord.Guild):
    if POCZEKALNIA_VC_ID:
        return guild.get_channel(POCZEKALNIA_VC_ID)
    for ch in guild.voice_channels:
        if "poczekaln" in ch.name.lower():
            return ch
    return None


class PoczekalniaPingView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Odbierz / Oddaj powiadomienia",
        style=discord.ButtonStyle.primary,
        emoji="🔔",
        custom_id="zenith_poczekalnia_toggle"
    )
    async def toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        role = _poczekalnia_role(interaction.guild)
        if not role:
            await interaction.response.send_message(
                "Rola powiadomień nie jest skonfigurowana (`POCZEKALNIA_PING_ROLE_ID`).",
                ephemeral=True
            )
            return
        member = interaction.user
        if not isinstance(member, discord.Member):
            await interaction.response.send_message("Ta komenda działa tylko na serwerze.", ephemeral=True)
            return
        try:
            if role in member.roles:
                await member.remove_roles(role, reason="Wyłączenie powiadomień poczekalni")
                await interaction.response.send_message(
                    f"Wyłączono powiadomienia. Zabrano rolę {role.mention}.",
                    ephemeral=True
                )
            else:
                await member.add_roles(role, reason="Włączenie powiadomień poczekalni")
                await interaction.response.send_message(
                    f"Włączono powiadomienia. Otrzymałeś {role.mention}.\n"
                    "Dostaniesz ping, gdy gracz wejdzie na poczekalnię.",
                    ephemeral=True
                )
            log_action("POCZEKALNIA_ROLE", interaction.guild_id, member.id, details=role.name)
        except discord.Forbidden:
            await interaction.response.send_message(
                "Nie mam uprawnień do nadawania tej roli (hierarchia ról).",
                ephemeral=True
            )
        except Exception as e:
            await interaction.response.send_message(f"Błąd: {e}", ephemeral=True)


def build_poczekalnia_panel(guild: discord.Guild):
    role = _poczekalnia_role(guild)
    vc = _poczekalnia_vc(guild)
    notify = _poczekalnia_notify_channel(guild)

    embed = discord.Embed(
        title="Powiadomienia o Poczekalni",
        description=(
            "Kliknij poniższy przycisk, aby włączyć lub wyłączyć rolę powiadomień "
            "o wejściu gracza do poczekalni."
        ),
        color=0xF1C40F
    )
    embed.set_footer(text=f"{BOT_NAME} • Poczekalnia")

    info = discord.Embed(
        title="Jak to działa?",
        description=(
            "Jeżeli chcesz otrzymywać powiadomienia, kiedy gracz potrzebuje pomocy, "
            "kliknij przycisk **Poczekalnia** pod tą wiadomością!\n\n"
            f"Po kliknięciu otrzymasz rolę {role.mention if role else '`poczekalnia.ping`'}.\n"
            "Dzięki niej dostaniesz powiadomienie na kanale "
            f"{notify.mention if notify else '`# | POWIADOMIENIA`'}, "
            "gdy ktoś wejdzie na "
            f"{vc.mention if vc else '` | POCzekalnia`'}.\n\n"
            "Pozwoli Ci to przenosić graczy szybciej od innych administratorów, "
            "dzięki czemu szybciej dostaniesz awans!"
        ),
        color=0x2C2F33
    )
    return embed, info, vc


async def notify_poczekalnia_join(member: discord.Member, vc: discord.VoiceChannel):
    role = _poczekalnia_role(member.guild)
    # helperzy z rolą ping nie triggerują alertu (sami dyżurują)
    if role and role in member.roles:
        return
    now = time.time()
    last = _poczekalnia_cooldown.get(member.id, 0)
    if now - last < WAITING_PING_COOLDOWN:
        return
    _poczekalnia_cooldown[member.id] = now

    channel = _poczekalnia_notify_channel(member.guild)
    if not channel:
        logger.warning("Poczekalnia: brak kanału powiadomień (POCZEKALNIA_NOTIFY_CHANNEL_ID)")
        return
    if not role:
        logger.warning("Poczekalnia: brak roli ping (POCZEKALNIA_PING_ROLE_ID / nazwa poczekalnia.ping)")
        ping = f"{member.mention} wszedł na poczekalnię."
        mentions = discord.AllowedMentions(users=True)
    else:
        ping = f"{role.mention} {member.mention} wszedł na poczekalnię i potrzebuje pomocy."
        mentions = discord.AllowedMentions(roles=[role], users=True)

    embed = discord.Embed(
        title="Gracz w poczekalni",
        description=(
            f"{member.mention} (**{member.display_name}**) wszedł na {vc.mention}.\n"
            "Potrzebuje pomocy — przenieś go na odpowiedni kanał."
        ),
        color=0xF1C40F,
        timestamp=datetime.datetime.now()
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text=f"{BOT_NAME} • Poczekalnia")
    try:
        await channel.send(content=ping, embed=embed, allowed_mentions=mentions)
        log_action("POCZEKALNIA_JOIN", member.guild.id, member.id, details=vc.name)
    except Exception as e:
        logger.error(f"Poczekalnia notify: {e}")


async def notify_poczekalnia_leave(member: discord.Member):
    # opcjonalnie cichy log – bez pingu
    log_action("POCZEKALNIA_LEAVE", member.guild.id, member.id)


# ---------- POCZEKALNIA: powitanie + nagranie głosu ----------

_rec_sessions = {}
_rec_follow = {}
_rec_sinks = {}
NAGRANIA_DIR = Path("nagrania")


class _RecSink:
    def wants_opus(self):
        return False

    def write(self, user, data):
        uid = getattr(user, "id", None)
        ses = _rec_sessions.get(uid)
        if not ses or ses.get("done"):
            return
        pcm = getattr(data, "pcm", None)
        if pcm is None and isinstance(data, (bytes, bytearray)):
            pcm = bytes(data)
        if not pcm or len(pcm) < 64:
            return
        if pcm == b"\x00" * len(pcm):
            return
        ses["chunks"].append(bytes(pcm))

    def cleanup(self):
        pass


def _muzyka_blokuje(guild: discord.Guild, channel_id: int) -> bool:
    vc = guild.voice_client
    if not vc or not vc.is_connected():
        return False
    if not (vc.is_playing() or vc.is_paused()):
        return False
    if guild.id not in current_playing:
        return False
    return not vc.channel or vc.channel.id != channel_id


def _wav_header(length: int, channels: int = 2, rate: int = 48000) -> bytes:
    header = bytearray(44)
    header[0:4] = b"RIFF"
    header[4:8] = (36 + length).to_bytes(4, "little")
    header[8:12] = b"WAVE"
    header[12:16] = b"fmt "
    header[16:20] = (16).to_bytes(4, "little")
    header[20:22] = (1).to_bytes(2, "little")
    header[22:24] = channels.to_bytes(2, "little")
    header[24:28] = rate.to_bytes(4, "little")
    header[28:32] = (rate * channels * 2).to_bytes(4, "little")
    header[32:34] = (channels * 2).to_bytes(2, "little")
    header[34:36] = (16).to_bytes(2, "little")
    header[36:40] = b"data"
    header[40:44] = length.to_bytes(4, "little")
    return bytes(header)


async def _rec_log(guild: discord.Guild, text: str):
    logger.info(text)
    if not KANAL_NAGRAN:
        return
    channel = guild.get_channel(KANAL_NAGRAN)
    if not channel:
        return
    try:
        await channel.send(f"🛠️ {text}"[:1900], allowed_mentions=discord.AllowedMentions.none())
    except Exception as e:
        logger.error(f"Kanał nagrań: {e}")


async def _rec_ensure(channel: discord.VoiceChannel):
    if not HAS_VOICE_RECV or not voice_recv:
        await _rec_log(channel.guild, "Brak discord-ext-voice-recv. Nagranie poczekalni nie działa.")
        return None
    if _muzyka_blokuje(channel.guild, channel.id):
        await _rec_log(channel.guild, "Bot gra muzykę, więc nie przełączam go do nagrania.")
        return None
    guild = channel.guild
    vc = guild.voice_client
    playing = bool(vc and (vc.is_playing() or vc.is_paused()) and guild.id in current_playing)
    if vc and vc.is_connected() and vc.channel and vc.channel.id == channel.id and not isinstance(vc, voice_recv.VoiceRecvClient) and not playing:
        try:
            await vc.disconnect(force=True)
        except Exception:
            pass
        await asyncio.sleep(0.4)
    vc = await connect_voice(channel, recv=True)
    if not isinstance(vc, voice_recv.VoiceRecvClient):
        return vc
    if not vc.is_listening():
        sink = _rec_sinks.setdefault(guild.id, _RecSink())

        def _on_voice(user, data):
            try:
                sink.write(user, data)
            except Exception:
                pass

        vc.listen(voice_recv.BasicSink(_on_voice))
    return vc


async def _rec_play_welcome(channel: discord.VoiceChannel):
    if not POWITANIE_OGG.exists():
        await _rec_log(channel.guild, "Brak pliku powitanie.ogg obok bota.")
        return
    vc = channel.guild.voice_client
    if not vc or not vc.is_connected():
        return
    await asyncio.sleep(2)
    if vc.is_playing() or vc.is_paused():
        return
    try:
        source = discord.FFmpegOpusAudio(str(POWITANIE_OGG))
        vc.play(source)
        await _rec_log(channel.guild, "Odtwarzam powitanie")
    except Exception as e:
        await _rec_log(channel.guild, f"Powitanie nie działa: {e}")


async def _rec_send(member: discord.Member, chunks: list):
    pcm = b"".join(chunks)
    seconds = len(pcm) / float(48000 * 2 * 2)
    if len(pcm) < 48000 * 2 * 2:
        await _rec_log(member.guild, f"Nic nie nagrałem ({seconds:.1f} s dźwięku)")
        return
    if not KANAL_NAGRAN:
        await _rec_log(member.guild, "Ustaw KANAL_NAGRAN w .env")
        return
    channel = member.guild.get_channel(KANAL_NAGRAN)
    if not channel:
        return
    NAGRANIA_DIR.mkdir(exist_ok=True)
    base = NAGRANIA_DIR / f"{member.id}-{int(time.time())}"
    wav = base.with_suffix(".wav")
    mp3 = base.with_suffix(".mp3")
    wav.write_bytes(_wav_header(len(pcm)) + pcm)
    send_path = wav
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-i", str(wav), "-b:a", "64k", str(mp3),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
        if proc.returncode == 0 and mp3.exists():
            send_path = mp3
            wav.unlink(missing_ok=True)
    except Exception as e:
        await _rec_log(member.guild, f"Konwersja na MP3 nieudana, wysyłam WAV: {e}")
    try:
        await channel.send(
            content=f"🎙️ Wiadomość od {member} ({member})",
            file=discord.File(str(send_path)),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    finally:
        try:
            send_path.unlink(missing_ok=True)
        except Exception:
            pass


async def _rec_finish(user_id: int):
    ses = _rec_sessions.pop(user_id, None)
    if not ses:
        return
    ses["done"] = True
    task = ses.get("task")
    if task and not task.done():
        task.cancel()
    await _rec_send(ses["member"], ses["chunks"])


async def _rec_timer(user_id: int, in_call: bool):
    try:
        while True:
            await asyncio.sleep(max(30, NAGRANIE_MAX_MINUT * 60))
            ses = _rec_sessions.get(user_id)
            if not ses or ses.get("done"):
                return
            if in_call:
                chunks = ses["chunks"]
                ses["chunks"] = []
                await _rec_send(ses["member"], chunks)
            else:
                await _rec_finish(user_id)
                return
    except asyncio.CancelledError:
        return


async def _rec_start(member: discord.Member, channel: discord.VoiceChannel, in_call: bool = False):
    if not channel or member.bot or member.id in _rec_sessions:
        return
    if not KANAL_NAGRAN or not POCZEKALNIA_VC_ID:
        return
    ses = {
        "member": member,
        "channel_id": channel.id,
        "in_call": in_call,
        "chunks": [],
        "done": False,
        "task": None,
    }
    _rec_sessions[member.id] = ses
    try:
        text = (
            f"{member.mention}, rozmowa jest nagrywana (Twój głos) i trafi do administracji. Jeśli się nie zgadzasz, wyjdź z kanału."
            if in_call else
            f"{member.mention}, Twoja wiadomość będzie nagrana i trafi do administracji. Jeśli się nie zgadzasz, wyjdź z kanału."
        )
        await channel.send(text, allowed_mentions=discord.AllowedMentions(users=True))
        if ses["done"] or member.id not in _rec_sessions:
            return
        vc = await _rec_ensure(channel)
        if vc is None or member.id not in _rec_sessions:
            _rec_sessions.pop(member.id, None)
            return
        if not in_call:
            asyncio.create_task(_rec_play_welcome(channel))
        await _rec_log(member.guild, f"Nagrywam: {member} ({channel.name})")
        ses["task"] = asyncio.create_task(_rec_timer(member.id, in_call))
    except Exception as e:
        await _rec_log(member.guild, f"Błąd ({channel.name}): {e}")
        _rec_sessions.pop(member.id, None)


async def _rec_return(guild: discord.Guild):
    if any(s.get("in_call") for s in _rec_sessions.values()):
        return
    _rec_follow.pop(guild.id, None)
    if not POCZEKALNIA_VC_ID:
        return
    channel = guild.get_channel(POCZEKALNIA_VC_ID)
    if not isinstance(channel, discord.VoiceChannel):
        return
    waiting = [m for m in channel.members if not m.bot]
    if not waiting:
        return
    for member in waiting:
        await _rec_start(member, channel, False)


async def obsluz_nagranie_poczekalni(member: discord.Member, before, after):
    if not POCZEKALNIA_VC_ID or not KANAL_NAGRAN:
        return
    wait_id = POCZEKALNIA_VC_ID
    if before.channel and before.channel.id != (after.channel.id if after.channel else None):
        ses = _rec_sessions.get(member.id)
        if ses and ses["channel_id"] == (before.channel.id if before.channel else None):
            await _rec_finish(member.id)

    moved_from_wait = before.channel and before.channel.id == wait_id and after.channel and after.channel.id != wait_id
    joined_wait = after.channel and after.channel.id == wait_id and (not before.channel or before.channel.id != wait_id)
    if moved_from_wait:
        follow = _rec_follow.get(member.guild.id)
        if follow in (None, after.channel.id):
            _rec_follow[member.guild.id] = after.channel.id
            for uid, ses in list(_rec_sessions.items()):
                if not ses.get("in_call"):
                    await _rec_finish(uid)
            await _rec_start(member, after.channel, True)
        else:
            await _rec_log(member.guild, f"Bot jest już na innej rozmowie, nie nagrywam: {member}")
    elif joined_wait and not _rec_follow.get(member.guild.id):
        await _rec_start(member, after.channel, False)

    if not _rec_follow.get(member.guild.id) and not _rec_sessions:
        vc = member.guild.voice_client
        if vc and not (vc.is_playing() or vc.is_paused()):
            try:
                vc.stop()
            except Exception:
                pass
    await _rec_return(member.guild)


@bot.command(name="poczekalnia", aliases=["poczekalnia_panel"])
async def poczekalnia_cmd(ctx: commands.Context):
    if not ctx.author.guild_permissions.administrator:
        await ctx.send("Tylko administrator.")
        return
    embed, info, vc = build_poczekalnia_panel(ctx.guild)
    await ctx.send(embed=embed, view=PoczekalniaPingView())
    await ctx.send(embed=info)
    if vc:
        await ctx.send(f"{vc.mention}")


@bot.tree.command(name="poczekalnia", description="Wysyła panel powiadomień o poczekalni (admin)")
async def poczekalnia_slash(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Tylko administrator.", ephemeral=True)
        return
    embed, info, vc = build_poczekalnia_panel(interaction.guild)
    await interaction.response.send_message(embed=embed, view=PoczekalniaPingView())
    await interaction.channel.send(embed=info)
    if vc:
        await interaction.channel.send(f"{vc.mention}")


# ==========================================
#          WEZWANIE (/wezwij Administrator)
# ==========================================

WEZWANIE_ALLOWED_NAMES = (
    "właściciel",
    "wlasciciel",
    "headadmin",
    "head admin",
    "opiekun administracji",
    "opiekun administraji",
)


def _wezwij_allowed_roles(guild: discord.Guild):
    found = []
    if WEZWANIE_ALLOWED_ROLES:
        for rid in WEZWANIE_ALLOWED_ROLES:
            r = guild.get_role(rid)
            if r:
                found.append(r)
    if found:
        return found
    for r in guild.roles:
        n = r.name.lower().replace("•", " ").replace("|", " ")
        n = " ".join(n.split())
        if any(key in n for key in WEZWANIE_ALLOWED_NAMES):
            found.append(r)
    return found


def _wezwij_can_use(member: discord.Member) -> bool:
    if member.guild_permissions.administrator:
        return True
    allowed = _wezwij_allowed_roles(member.guild)
    if allowed and any(r in member.roles for r in allowed):
        return True
    return _staff_ok(member)


def _admin_ranks_to_strip(member: discord.Member):
    keep = set()
    if WEZWANIE_ROLE_ID:
        keep.add(WEZWANIE_ROLE_ID)
    out = []
    for r in member.roles:
        if r.is_default() or r.managed or r.id in keep:
            continue
        p = r.permissions
        if p.administrator or p.manage_guild or p.kick_members or p.ban_members or p.manage_roles:
            out.append(r)
    return out


def build_wezwij_help_embed(guild: discord.Guild) -> discord.Embed:
    roles = _wezwij_allowed_roles(guild)
    if roles:
        perms = "\n".join(r.mention for r in roles)
    else:
        perms = (
            "@Właściciel • ZENITHMC\n"
            "@HeadAdmin • ZENITHMC\n"
            "@Opiekun Administracji • ZENITHMC"
        )
    embed = discord.Embed(
        description=(
            "Aby wezwać Administratora wpisz `/wezwij` (Administrator) (Powód)\n"
            "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500"
            "\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\n"
            "Permisje do tej komendy posiada:\n"
            f"{perms}"
        ),
        color=0xC9A227,
    )
    return embed


def _wezwanie_log_channel(guild: discord.Guild):
    if WEZWANIE_LOG_CHANNEL_ID:
        ch = guild.get_channel(WEZWANIE_LOG_CHANNEL_ID)
        if ch:
            return ch
    for ch in guild.text_channels:
        n = ch.name.lower()
        if "wezwania" in n or "wezwanie" in n:
            return ch
    if KANAL_EVENTY:
        return guild.get_channel(KANAL_EVENTY)
    return None


def _wezwanie_vc(guild: discord.Guild):
    if WEZWANIE_VC_ID:
        ch = guild.get_channel(WEZWANIE_VC_ID)
        if ch:
            return ch
    for ch in guild.voice_channels:
        n = ch.name.lower()
        if "wezwania" in n or "wezwanie" in n:
            return ch
    return None


async def send_wezwanie_log(guild: discord.Guild, embed: discord.Embed):
    """Zawsze wrzuca log wezwania na kanał wezwań (nie zwykłe eventy)."""
    channel = _wezwanie_log_channel(guild)
    if not channel:
        logger.error("Brak kanału logów wezwań (WEZWANIE_LOG_CHANNEL_ID / nazwa z 'wezwania')")
        return False
    try:
        await channel.send(embed=embed)
        logger.info(f"Log wezwania wysłany na #{channel.name}")
        return True
    except Exception as e:
        logger.error(f"Nie udało się wysłać logu wezwania: {e}")
        return False


def build_wezwanie_log_embed(
    staff: discord.Member,
    target: discord.Member,
    powod: str,
    given_role: Optional[discord.Role],
) -> discord.Embed:
    role_txt = given_role.mention if given_role else "@nieznana rola"
    embed = discord.Embed(
        title="NOWE WEZWANIE",
        description=(
            f"⚠️ **Osoba wezwana:** {target.mention}\n"
            f"👑 **Wezwał:** {staff.mention}\n"
            f"📋 **Powód:** {powod}\n"
            "⛔ Powód widoczny jest **tylko w logach**, Wzywany Administrator go "
            "**Nie widzi** Więc prosił bym o pisanie bez owijania.\n"
            f"❗ Nadana została rola {role_txt}, Oraz Administratorowi zabrano "
            "**Wszystkie rangi Administracyjne**"
        ),
        color=0x57F287,
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    return embed


def build_wezwanie_dm_embed(
    guild: discord.Guild,
    staff: discord.Member,
    target: discord.Member,
    given_role: Optional[discord.Role],
) -> discord.Embed:
    role_txt = given_role.mention if given_role else "@nieznana rola"
    vc = _wezwanie_vc(guild)
    if vc:
        kanal = f"{vc.mention}"
    else:
        kanal = "**🎤 WEZWANIA ADMINISTRACJA**"

    embed = discord.Embed(
        title="❗ WEZWANIE ❗",
        description=(
            f"👤 {target.mention} Zostałeś wezwany na rozmowę! 👤\n\n"
            "Jeżeli czytasz tą wiadomość, oznacza że Administracja wyższa ma z tobą coś do wyjaśnienia.\n\n"
            f"📋 Twoim **Obowiązkiem** Jest stawić się na kanale {kanal}\n\n"
            "❗ Jeżeli nie udasz się na kanał w **przeciągu 1 godziny** Zostaniesz "
            "**zdegradowany / wyrzucony**.\n\n"
            "Jeżeli twoje rangi Administracyjne zostały zabrane - **Nie przejmuj się**\n"
            "Prawdopodobnie zostały zabrane na czas wyjaśnienia sytuacji.\n"
            f"Otrzymałeś zamiast tego rolę {role_txt} Która uprawnia cię do dołączenia "
            "do tego specjalnego kanału głosowego.\n\n"
            f"🔵 Wezwał cię: {staff.mention}"
        ),
        color=0x57F287,
    )
    embed.set_author(name=staff.display_name, icon_url=staff.display_avatar.url)
    thumb = BANNER_URL or LOGO_URL
    if thumb:
        embed.set_thumbnail(url=thumb)
    return embed


async def do_wezwij(guild, channel, staff: discord.Member, target: discord.Member, powod: str):
    powod = (powod or "Wezwanie").strip()

    given_role = guild.get_role(WEZWANIE_ROLE_ID) if WEZWANIE_ROLE_ID else None
    stripped = _admin_ranks_to_strip(target)
    if stripped:
        try:
            await target.remove_roles(*stripped, reason=f"Wezwanie: {powod}")
        except Exception as e:
            logger.warning(f"Nie udało się zabrać rang admin przy wezwaniu: {e}")

    extra = guild.get_role(WEZWANIE_STRIP_ROLE_ID) if WEZWANIE_STRIP_ROLE_ID else None
    if extra and extra in target.roles:
        try:
            await target.remove_roles(extra, reason=f"Wezwanie: {powod}")
        except Exception:
            pass

    if given_role and given_role not in target.roles:
        try:
            await target.add_roles(given_role, reason=f"Wezwanie: {powod}")
        except Exception as e:
            logger.warning(f"Nie nadano roli wezwania: {e}")

    log_embed = build_wezwanie_log_embed(staff, target, powod, given_role)
    log_ok = await send_wezwanie_log(guild, log_embed)
    log_action("WEZWANIE", guild.id, staff.id, target.id, details=powod)

    if channel:
        log_ch = _wezwanie_log_channel(guild)
        if log_ok and log_ch:
            await channel.send(f"Wezwanie wysłane. Log: {log_ch.mention}", delete_after=12)
        elif not log_ok:
            await channel.send(embed=log_embed)
            await channel.send(
                "Nie znaleziono kanału logów wezwań. Ustaw `WEZWANIE_LOG_CHANNEL_ID` albo nazwij kanał z `wezwania`.",
                delete_after=20,
            )

    dm = build_wezwanie_dm_embed(guild, staff, target, given_role)
    try:
        await target.send(embed=dm)
        dm_ok = True
    except Exception:
        dm_ok = False
        if channel:
            await channel.send(
                f"Nie udało się wysłać DM do {target.mention} (zamknięte prywatne wiadomości).",
                delete_after=15,
            )
    return dm_ok

BACKUPS_DIR = Path(os.getenv("BACKUP_DIR", "backups"))
BACKUPS_DIR.mkdir(exist_ok=True)


def _backup_index_path():
    return BACKUPS_DIR / "index.json"


def load_backup_index():
    p = _backup_index_path()
    if not p.exists():
        return {"items": []}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"items": []}


def save_backup_index(idx):
    with open(_backup_index_path(), "w", encoding="utf-8") as f:
        json.dump(idx, f, indent=2, ensure_ascii=False)


def list_guild_backups(guild_id: int):
    idx = load_backup_index()
    items = [i for i in idx.get("items", []) if str(i.get("guild_id")) == str(guild_id)]
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


async def resolve_member(guild: discord.Guild, query: str):
    if not query:
        return None
    query = query.strip()
    m = re.search(r"<@!?(\d+)>", query)
    if m:
        mem = guild.get_member(int(m.group(1)))
        if mem:
            return mem
    if query.isdigit():
        mem = guild.get_member(int(query))
        if mem:
            return mem
        try:
            return await guild.fetch_member(int(query))
        except Exception:
            pass
    q = query.lower()
    exact = []
    partial = []
    for member in guild.members:
        names = [member.name, member.display_name]
        if member.global_name:
            names.append(member.global_name)
        if member.nick:
            names.append(member.nick)
        names_l = [n.lower() for n in names if n]
        if q in names_l:
            exact.append(member)
        elif any(n.startswith(q) or q in n for n in names_l):
            partial.append(member)
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        return exact[0]
    if len(partial) == 1:
        return partial[0]
    return None


def _staff_ok(member: discord.Member) -> bool:
    if member.guild_permissions.administrator or member.guild_permissions.manage_guild:
        return True
    if member.guild_permissions.kick_members or member.guild_permissions.manage_roles:
        return True
    return any(role.id in ROLES_STAFF for role in member.roles)


@bot.command(name="wezwij")
async def wezwij_cmd(ctx: commands.Context, nick: str = None, *, powod: str = None):
    if not _wezwij_can_use(ctx.author):
        await ctx.send("Nie masz permisji do tej komendy.")
        return
    if not nick:
        await ctx.send(embed=build_wezwij_help_embed(ctx.guild))
        return
    target = await resolve_member(ctx.guild, nick)
    if not target:
        await ctx.send(f"Nie znaleziono administratora `{nick}`.")
        return
    if target.bot:
        await ctx.send("Nie można wezwać bota.")
        return
    await do_wezwij(ctx.guild, ctx.channel, ctx.author, target, powod or "Wezwanie")


@bot.tree.command(name="wezwij", description="Wzywa administratora (powód tylko w logach)")
@app_commands.describe(administrator="Administrator do wezwania", powod="Powód (widoczny tylko w logach)")
async def wezwij_slash(
    interaction: discord.Interaction,
    administrator: discord.Member,
    powod: str,
):
    if not isinstance(interaction.user, discord.Member) or not _wezwij_can_use(interaction.user):
        await interaction.response.send_message("Nie masz permisji do tej komendy.", ephemeral=True)
        return
    if administrator.bot:
        await interaction.response.send_message("Nie można wezwać bota.", ephemeral=True)
        return
    await interaction.response.defer()
    await do_wezwij(interaction.guild, interaction.channel, interaction.user, administrator, powod)
    await interaction.followup.send("Wezwanie wysłane. Powód jest tylko w logach.", ephemeral=True)


@bot.tree.command(name="wezwij-panel", description="Wysyła panel instrukcji /wezwij (admin)")
async def wezwij_panel(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not _wezwij_can_use(interaction.user):
        await interaction.response.send_message("Nie masz permisji do tej komendy.", ephemeral=True)
        return
    await interaction.response.send_message(embed=build_wezwij_help_embed(interaction.guild))


# ==========================================
#          BACKUP (!backap / !backup)
# ==========================================

async def snapshot_guild(guild: discord.Guild) -> dict:
    roles = []
    for r in sorted(guild.roles, key=lambda x: x.position):
        if r.is_default() or r.managed:
            continue
        roles.append({
            "name": r.name,
            "color": r.color.value,
            "hoist": r.hoist,
            "mentionable": r.mentionable,
            "permissions": r.permissions.value,
            "position": r.position,
        })
    categories = []
    channels = []
    for ch in guild.channels:
        overwrites = []
        for target, ow in ch.overwrites.items():
            allow, deny = ow.pair()
            overwrites.append({
                "type": "role" if isinstance(target, discord.Role) else "member",
                "name": getattr(target, "name", str(getattr(target, "id", "?"))),
                "allow": allow.value,
                "deny": deny.value,
            })
        base = {
            "name": ch.name,
            "type": str(ch.type),
            "position": getattr(ch, "position", 0),
            "overwrites": overwrites,
        }
        if isinstance(ch, discord.CategoryChannel):
            categories.append(base)
        elif isinstance(ch, discord.TextChannel):
            base.update({
                "topic": ch.topic,
                "nsfw": ch.nsfw,
                "slowmode": ch.slowmode_delay,
                "category": ch.category.name if ch.category else None,
            })
            channels.append(base)
        elif isinstance(ch, discord.VoiceChannel):
            base.update({
                "bitrate": ch.bitrate,
                "user_limit": ch.user_limit,
                "category": ch.category.name if ch.category else None,
            })
            channels.append(base)
        elif isinstance(ch, discord.ForumChannel):
            base.update({
                "topic": getattr(ch, "topic", None),
                "category": ch.category.name if ch.category else None,
            })
            channels.append(base)
    return {
        "guild": {
            "id": guild.id,
            "name": guild.name,
            "description": guild.description,
        },
        "roles": roles,
        "categories": categories,
        "channels": channels,
        "bot_data": db.data,
        "features": db.data.get("features", {}).get(str(guild.id), {}),
    }


def create_backup_file(guild: discord.Guild, author: discord.Member, payload: dict, nazwa: str = None):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", (nazwa or "auto").strip())[:40] or "auto"
    bid = f"{guild.id}_{ts}_{slug}"
    filename = f"{bid}.json"
    path = BACKUPS_DIR / filename
    record = {
        "id": bid,
        "file": filename,
        "guild_id": guild.id,
        "guild_name": guild.name,
        "name": nazwa or f"Backup {ts}",
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "author_id": author.id,
        "author": str(author),
        "roles": len(payload.get("roles", [])),
        "channels": len(payload.get("channels", [])),
        "categories": len(payload.get("categories", [])),
    }
    payload["meta"] = record
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    idx = load_backup_index()
    idx.setdefault("items", []).append(record)
    save_backup_index(idx)
    return record


def read_backup(bid: str):
    idx = load_backup_index()
    rec = None
    for i in idx.get("items", []):
        if i.get("id") == bid or i.get("file") == bid or i.get("id", "").endswith(bid):
            rec = i
            break
    if not rec:
        # direct file
        p = BACKUPS_DIR / bid
        if not p.exists() and not bid.endswith(".json"):
            p = BACKUPS_DIR / f"{bid}.json"
        if p.exists():
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f), {"id": bid, "file": p.name}
        return None, None
    path = BACKUPS_DIR / rec["file"]
    if not path.exists():
        return None, rec
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f), rec


async def restore_backup(guild: discord.Guild, payload: dict, restore_structure: bool = True):
    notes = []
    bot_data = payload.get("bot_data")
    if isinstance(bot_data, dict):
        # zachowaj aktualne features innych gildii
        old_features = db.data.get("features", {})
        db.data = bot_data
        db.data.setdefault("features", {})
        for gid, feats in old_features.items():
            if gid != str(guild.id) and gid not in db.data["features"]:
                db.data["features"][gid] = feats
        db.save()
        notes.append("Przywrócono dane bota (ekonomia, ustawienia, funkcje).")
    else:
        notes.append("Brak danych bota w backupie.")

    if not restore_structure:
        return notes

    existing_roles = {r.name: r for r in guild.roles}
    created_roles = 0
    for r in payload.get("roles", []):
        if r["name"] in existing_roles:
            continue
        try:
            role = await guild.create_role(
                name=r["name"],
                colour=discord.Colour(r.get("color") or 0),
                hoist=r.get("hoist", False),
                mentionable=r.get("mentionable", False),
                permissions=discord.Permissions(r.get("permissions") or 0),
                reason="Przywracanie backupu"
            )
            existing_roles[r["name"]] = role
            created_roles += 1
        except Exception as e:
            notes.append(f"Rola `{r['name']}`: {e}")
    notes.append(f"Utworzono ról: {created_roles}.")

    existing_cats = {c.name: c for c in guild.categories}
    created_cats = 0
    for c in payload.get("categories", []):
        if c["name"] in existing_cats:
            continue
        try:
            cat = await guild.create_category(c["name"], reason="Przywracanie backupu")
            existing_cats[c["name"]] = cat
            created_cats += 1
        except Exception as e:
            notes.append(f"Kategoria `{c['name']}`: {e}")
    notes.append(f"Utworzono kategorii: {created_cats}.")

    existing_ch = {ch.name: ch for ch in guild.channels}
    created_ch = 0
    for ch in payload.get("channels", []):
        if ch["name"] in existing_ch:
            continue
        parent = existing_cats.get(ch.get("category")) if ch.get("category") else None
        ctype = ch.get("type", "text")
        try:
            if "voice" in ctype:
                new = await guild.create_voice_channel(
                    ch["name"],
                    category=parent,
                    bitrate=min(int(ch.get("bitrate") or 64000), guild.bitrate_limit),
                    user_limit=ch.get("user_limit") or 0,
                    reason="Przywracanie backupu"
                )
            else:
                new = await guild.create_text_channel(
                    ch["name"],
                    category=parent,
                    topic=ch.get("topic"),
                    nsfw=bool(ch.get("nsfw")),
                    slowmode_delay=int(ch.get("slowmode") or 0),
                    reason="Przywracanie backupu"
                )
            existing_ch[ch["name"]] = new
            created_ch += 1
        except Exception as e:
            notes.append(f"Kanał `{ch['name']}`: {e}")
    notes.append(f"Utworzono kanałów: {created_ch} (istniejące nie zostały usunięte).")
    return notes


async def cmd_backup_ustaw(ctx_or_inter, nazwa: str, author, guild, channel, is_slash=False):
    payload = await snapshot_guild(guild)
    rec = create_backup_file(guild, author, payload, nazwa)
    embed = discord.Embed(
        title="Backup zapisany",
        description=f"**{rec['name']}**\nID: `{rec['id']}`",
        color=0x2ECC71,
        timestamp=datetime.datetime.now()
    )
    embed.add_field(name="Role", value=str(rec["roles"]), inline=True)
    embed.add_field(name="Kategorie", value=str(rec["categories"]), inline=True)
    embed.add_field(name="Kanały", value=str(rec["channels"]), inline=True)
    embed.add_field(name="Autor", value=str(author), inline=False)
    embed.set_footer(text="Wczytaj: !backap_załaduj ID  ·  panel: !backup_panel")
    log_action("BACKUP_CREATE", guild.id, author.id, details=rec["id"])
    log_emb = discord.Embed(
        title="Utworzono backup",
        description=f"{author.mention} zapisał backup `{rec['id']}`",
        color=0x2ECC71
    )
    await send_log(guild, log_emb)
    return embed, rec


class BackupLoadConfirmView(discord.ui.View):
    def __init__(self, bid: str, user_id: int):
        super().__init__(timeout=60)
        self.bid = bid
        self.user_id = user_id

    @discord.ui.button(label="Tak, wczytaj", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("To nie Twoje potwierdzenie.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        payload, rec = read_backup(self.bid)
        if not payload:
            await interaction.followup.send("Nie znaleziono backupu.", ephemeral=True)
            return
        notes = await restore_backup(interaction.guild, payload, restore_structure=True)
        embed = discord.Embed(
            title="Backup wczytany",
            description="\n".join(f"• {n}" for n in notes),
            color=0x3498DB
        )
        embed.set_footer(text=f"ID: {self.bid}")
        await interaction.followup.send(embed=embed, ephemeral=True)
        log_action("BACKUP_LOAD", interaction.guild_id, interaction.user.id, details=self.bid)
        log_emb = discord.Embed(
            title="Wczytano backup",
            description=f"{interaction.user.mention} wczytał `{self.bid}`",
            color=0x3498DB
        )
        await send_log(interaction.guild, log_emb)
        self.stop()

    @discord.ui.button(label="Anuluj", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("To nie Twoje potwierdzenie.", ephemeral=True)
            return
        await interaction.response.send_message("Anulowano wczytywanie.", ephemeral=True)
        self.stop()


class BackupPanelView(discord.ui.View):
    def __init__(self, guild_id: int, user_id: int):
        super().__init__(timeout=180)
        self.guild_id = guild_id
        self.user_id = user_id
        self.selected = None
        items = list_guild_backups(guild_id)[:25]
        options = [
            discord.SelectOption(
                label=(i.get("name") or i["id"])[:100],
                value=i["id"],
                description=i.get("created_at", "")[:90]
            )
            for i in items
        ]
        if options:
            sel = discord.ui.Select(placeholder="Wybierz backup…", options=options, min_values=1, max_values=1)
            sel.callback = self._on_select
            self.add_item(sel)

    async def _guard(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Tylko osoba, która otworzyła panel.", ephemeral=True)
            return False
        if not isinstance(interaction.user, discord.Member) or not _staff_ok(interaction.user):
            await interaction.response.send_message("Brak uprawnień.", ephemeral=True)
            return False
        return True

    async def _on_select(self, interaction: discord.Interaction):
        if not await self._guard(interaction):
            return
        self.selected = interaction.data["values"][0]
        await interaction.response.send_message(f"Wybrano: `{self.selected}`", ephemeral=True)

    @discord.ui.button(label="Zapisz backup", style=discord.ButtonStyle.success, emoji="💾", row=1)
    async def btn_save(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        payload = await snapshot_guild(interaction.guild)
        rec = create_backup_file(interaction.guild, interaction.user, payload, "panel")
        await interaction.followup.send(f"Zapisano backup `{rec['id']}`", ephemeral=True)
        log_action("BACKUP_CREATE", interaction.guild_id, interaction.user.id, details=rec["id"])

    @discord.ui.button(label="Wczytaj wybrany", style=discord.ButtonStyle.primary, emoji="📥", row=1)
    async def btn_load(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        if not self.selected:
            await interaction.response.send_message("Najpierw wybierz backup z listy.", ephemeral=True)
            return
        warn = discord.Embed(
            title="Wczytać backup?",
            description=(
                f"ID: `{self.selected}`\n\n"
                "Przywróci dane bota oraz **brakujące** role/kanały.\n"
                "Istniejące kanały **nie** zostaną usunięte."
            ),
            color=0xE67E22
        )
        await interaction.response.send_message(
            embed=warn,
            view=BackupLoadConfirmView(self.selected, interaction.user.id),
            ephemeral=True
        )

    @discord.ui.button(label="Usuń wybrany", style=discord.ButtonStyle.danger, emoji="🗑️", row=1)
    async def btn_del(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        if not self.selected:
            await interaction.response.send_message("Najpierw wybierz backup z listy.", ephemeral=True)
            return
        idx = load_backup_index()
        rec = next((i for i in idx.get("items", []) if i.get("id") == self.selected), None)
        idx["items"] = [i for i in idx.get("items", []) if i.get("id") != self.selected]
        save_backup_index(idx)
        if rec:
            try:
                (BACKUPS_DIR / rec["file"]).unlink(missing_ok=True)
            except Exception:
                pass
        await interaction.response.send_message(f"Usunięto `{self.selected}`.", ephemeral=True)
        log_action("BACKUP_DELETE", interaction.guild_id, interaction.user.id, details=self.selected)

    @discord.ui.button(label="Odśwież listę", style=discord.ButtonStyle.secondary, row=2)
    async def btn_refresh(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._guard(interaction):
            return
        embed = build_backup_panel_embed(interaction.guild)
        view = BackupPanelView(interaction.guild.id, interaction.user.id)
        await interaction.response.edit_message(embed=embed, view=view)


def build_backup_panel_embed(guild: discord.Guild) -> discord.Embed:
    items = list_guild_backups(guild.id)[:10]
    last = items[0] if items else None
    embed = discord.Embed(
        title="ZENITHMC.PL  ×  BACKUP",
        description=(
            "Panel kopii zapasowej serwera.\n"
            "Kliknij przyciski poniżej, aby **zapisać**, **wczytać** lub **usunąć** backup.\n"
            "Wczytanie odtwarza dane bota i **brakujące** role/kanały — nic nie kasuje."
        ),
        color=0xF0B232,
        timestamp=datetime.datetime.now()
    )
    if LOGO_URL:
        embed.set_author(name="ZenithMC • Administracja", icon_url=LOGO_URL)
        embed.set_thumbnail(url=LOGO_URL)
    embed.add_field(
        name="Liczba kopii",
        value=f"**{len(items)}** zapisanych",
        inline=True
    )
    embed.add_field(
        name="Ostatni backup",
        value=(
            f"**{last.get('name')}**\n`{last.get('created_at', '—')}`"
            if last else "Brak"
        ),
        inline=True
    )
    embed.add_field(
        name="Ostatni autor",
        value=last.get("author", "—") if last else "—",
        inline=True
    )
    if not items:
        embed.add_field(
            name="Lista kopii",
            value="Brak zapisanych kopii.\nKliknij **Zapisz backup**, aby utworzyć pierwszą.",
            inline=False
        )
    else:
        lines = []
        for i, rec in enumerate(items, 1):
            lines.append(
                f"**{i}.** {rec.get('name')}\n"
                f"└ `{rec['id']}`\n"
                f"└ {rec.get('created_at')} • {rec.get('author')}\n"
                f"└ role `{rec.get('roles', 0)}` · kategorie `{rec.get('categories', 0)}` · kanały `{rec.get('channels', 0)}`"
            )
        embed.add_field(name="Ostatnie kopie", value="\n".join(lines)[:1024], inline=False)
    embed.set_footer(text="!backap ustaw  ·  !backap_załaduj ID  ·  ©Vr00x")
    return embed


@bot.group(name="backap", aliases=["backup"], invoke_without_command=True)
async def backap_group(ctx: commands.Context):
    if not _staff_ok(ctx.author):
        await ctx.send("Brak uprawnień.")
        return
    await ctx.send(
        "Backupy:\n"
        "`!backap ustaw [nazwa]` — zapisz kopię\n"
        "`!backap_załaduj [ID]` — wczytaj kopię\n"
        "`!backup_panel` — panel z przyciskami"
    )


@backap_group.command(name="ustaw")
async def backap_ustaw(ctx: commands.Context, *, nazwa: str = None):
    if not _staff_ok(ctx.author):
        await ctx.send("Brak uprawnień.")
        return
    async with ctx.typing():
        embed, rec = await cmd_backup_ustaw(ctx, nazwa, ctx.author, ctx.guild, ctx.channel)
    await ctx.send(embed=embed)


@bot.command(name="backap_załaduj", aliases=[
    "backup_załaduj", "backap_zaladuj", "backup_zaladuj", "backap_load", "backup_load"
])
async def backap_zaladuj(ctx: commands.Context, bid: str = None):
    if not _staff_ok(ctx.author):
        await ctx.send("Brak uprawnień.")
        return
    if not bid:
        items = list_guild_backups(ctx.guild.id)[:10]
        if not items:
            await ctx.send("Brak backupów. Najpierw `!backap ustaw`.")
            return
        lines = [f"• `{i['id']}` — {i.get('name')} ({i.get('created_at')})" for i in items]
        await ctx.send("Podaj ID:\n`!backap_załaduj ID`\n\n" + "\n".join(lines))
        return
    payload, rec = read_backup(bid)
    if not payload:
        await ctx.send(f"Nie znaleziono backupu `{bid}`.")
        return
    meta = payload.get("meta") or rec or {}
    warn = discord.Embed(
        title="Wczytać ten backup?",
        description=(
            f"**{meta.get('name', bid)}**\nID: `{meta.get('id', bid)}`\n"
            f"Z: {meta.get('created_at', '?')}\n\n"
            "Przywróci dane bota i brakujące role/kanały."
        ),
        color=0xE67E22
    )
    await ctx.send(embed=warn, view=BackupLoadConfirmView(meta.get("id", bid), ctx.author.id))


@bot.command(name="backup_panel", aliases=["backap_panel", "backuppanel"])
async def backup_panel_cmd(ctx: commands.Context):
    if not _staff_ok(ctx.author):
        await ctx.send("Brak uprawnień.")
        return
    embed = build_backup_panel_embed(ctx.guild)
    view = BackupPanelView(ctx.guild.id, ctx.author.id)
    await ctx.send(embed=embed, view=view)


@bot.tree.command(name="backup-panel", description="Panel backupów serwera (admin)")
async def backup_panel_slash(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not _staff_ok(interaction.user):
        await interaction.response.send_message("Brak uprawnień.", ephemeral=True)
        return
    embed = build_backup_panel_embed(interaction.guild)
    view = BackupPanelView(interaction.guild.id, interaction.user.id)
    await interaction.response.send_message(embed=embed, view=view)


@wezwij_cmd.error
@backap_ustaw.error
@backap_zaladuj.error
@backup_panel_cmd.error
async def prefix_cmd_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("Brak uprawnień.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("Brakuje argumentu. Sprawdź użycie komendy.")
    else:
        logger.error(f"Błąd komendy prefix: {error}")

# ==========================================
#          TICKETY
# ==========================================

def _ticket_emoji(env_name: str, fallback: str):
    """ID z .env, albo cały <:nazwa:id>. Jak puste — zwykła emotka zapasowa."""
    raw = (os.getenv(env_name) or "").strip()
    if not raw or raw == "0":
        return fallback, fallback
    match = re.fullmatch(r"<(a?):([A-Za-z0-9_]+):(\d+)>", raw)
    if match:
        emoji = discord.PartialEmoji(
            name=match.group(2),
            id=int(match.group(3)),
            animated=bool(match.group(1)),
        )
        return str(emoji), emoji
    if raw.isdigit():
        emoji = discord.PartialEmoji(name="e", id=int(raw))
        return str(emoji), emoji
    return raw, raw


def ticket_specs(public_only: bool = False):
    rows = [
        ("gracz", "Zglos gracza", "TICKET_EMOJI_GRACZ", "🔨", "Podaj nick gracza i co zrobił", "TICKET_CAT_GRACZ", ("zglos gracza", "zgłoś gracza", "gracz"), False),
        ("blad", "Zglos blad", "TICKET_EMOJI_BLAD", "💣", "Napisz co nie działa", "TICKET_CAT_BLAD", ("zglos blad", "zgłoś błąd", "blad", "błąd"), False),
        ("admin", "Zglos Administratora", "TICKET_EMOJI_ADMIN", "⚖️", "Podaj nick administratora i co się stało", "TICKET_CAT_ADMIN", ("zglos administratora", "zgłoś administratora", "administrator"), False),
        ("zarzad", "Zarzad", "TICKET_EMOJI_ZARZAD", "👑", "Napisz wiadomość do zarządu", "TICKET_CAT_ZARZAD", ("zarzad", "zarząd"), False),
        ("odwolanie", "Odwolanie", "TICKET_EMOJI_ODWOLANIE", "🚫", "Napisz od jakiej kary się odwołujesz", "TICKET_CAT_ODWOLANIE", ("odwolanie", "odwołanie"), False),
        ("partner", "Partnerstwo", "TICKET_EMOJI_PARTNER", "🤝", "Napisz propozycję partnerstwa", "TICKET_CAT_PARTNER", ("partnerstwo", "partner"), False),
        ("technik", "Do technika", "TICKET_EMOJI_TECHNIK", "🛠️", "Sprawa techniczna", "TICKET_CAT_TECHNIK", ("technik", "do technika"), True),
        ("dozarzadu", "Do zarządu", "TICKET_EMOJI_DO_ZARZADU", "👑", "Przekazanie do zarządu", "TICKET_CAT_DO_ZARZADU", ("do zarządu", "do zarzadu"), True),
    ]
    specs = []
    for key, label, emoji_env, fallback, hint, cat_env, names, extra in rows:
        emoji_text, emoji = _ticket_emoji(emoji_env, fallback)
        specs.append({
            "key": key,
            "label": label,
            "emoji": emoji,
            "emoji_text": emoji_text,
            "hint": hint,
            "env": cat_env,
            "names": names,
            "extra": extra,
        })
    if public_only:
        return [spec for spec in specs if not spec["extra"]]
    return specs


def _ticket_spec(key: str):
    for spec in ticket_specs():
        if spec["key"] == key:
            return spec
    return None


def _env_snowflake(name: str):
    alias = {
        "TICKET_CAT_GRACZ": "CAT_ZGLOS_GRACZA",
        "TICKET_CAT_BLAD": "CAT_ZGLOS_BLAD",
        "TICKET_CAT_ADMIN": "CAT_ZGLOS_ADM",
        "TICKET_CAT_ZARZAD": "CAT_ZARZAD",
        "TICKET_CAT_ODWOLANIE": "CAT_ODWOLANIE",
        "TICKET_CAT_PARTNER": "CAT_PARTNERSTWO",
        "TICKET_CAT_TECHNIK": "CAT_TARGET_TECHNIK",
        "TICKET_CAT_DO_ZARZADU": "CAT_TARGET_ZARZAD",
    }
    return _sid(name, alias.get(name, name))


def _ticket_category(guild: discord.Guild, spec: dict):
    cid = _env_snowflake(spec["env"])
    if cid:
        channel = guild.get_channel(cid)
        if isinstance(channel, discord.CategoryChannel):
            return channel
    for category in guild.categories:
        name = category.name.lower()
        if any(name == token or name.startswith(token) for token in spec["names"]):
            return category
    return None


def _ticket_ping_role(guild: discord.Guild):
    if not TICKET_PING_ROLE_ID:
        return None
    return guild.get_role(TICKET_PING_ROLE_ID)


def _ticket_target_role(guild: discord.Guild, spec: dict):
    env_name = {
        "admin": "ROLE_TARGET_ADMIN",
        "technik": "ROLE_TARGET_TECHNIK",
        "zarzad": "ROLE_TARGET_ZARZAD",
        "dozarzadu": "ROLE_TARGET_ZARZAD",
    }.get(spec.get("key"))
    if not env_name:
        return None
    role_id = _sid(env_name)
    return guild.get_role(role_id) if role_id else None


def _ticket_slug(name: str) -> str:
    table = str.maketrans("ąćęłńóśźżäöü", "acelnoszzaou")
    cleaned = name.lower().translate(table)
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return (cleaned or "gracz")[:18]


def _parse_ticket_topic(topic: str):
    if not topic or not topic.startswith("zenith-ticket|"):
        return None
    parts = topic.split("|")
    if len(parts) < 4:
        return None
    try:
        return {"owner": int(parts[1]), "key": parts[2], "claimer": int(parts[3] or 0)}
    except ValueError:
        return None


def _ticket_topic(owner_id: int, key: str, claimer_id: int = 0) -> str:
    return f"zenith-ticket|{owner_id}|{key}|{claimer_id}"


def _find_open_ticket(guild: discord.Guild, user_id: int):
    prefix = f"zenith-ticket|{user_id}|"
    for channel in guild.text_channels:
        if (channel.topic or "").startswith(prefix):
            return channel
    return None


def _ticket_staff(member: discord.Member) -> bool:
    if _staff_ok(member) or member.guild_permissions.manage_channels:
        return True
    role = _ticket_ping_role(member.guild)
    return bool(role and role in member.roles)


def _ticket_embed(guild: discord.Guild, owner: discord.abc.User, spec: dict, nick: str, problem: str, claimer_id: int = 0) -> discord.Embed:
    claimer = guild.get_member(claimer_id) if claimer_id else None
    embed = discord.Embed(
        description=(
            "Dziękujemy za zgłoszenie\n"
            "Administracja postara się odpowiedzieć jak najszybciej\n"
            "\n"
            "\u200b"
        ),
        color=0xE67E22,
        timestamp=datetime.datetime.now(),
    )
    embed.add_field(name="nick:", value=nick[:200] or owner.display_name, inline=False)
    embed.add_field(name="tryb:", value=spec["label"], inline=False)
    embed.add_field(name="opis problemu:", value=problem[:1024], inline=False)
    if claimer:
        embed.add_field(name="Status", value=f"Przejął {claimer.mention}", inline=False)
    embed.set_footer(text=f"{BOT_NAME} • Ticket")
    if getattr(owner, "display_avatar", None):
        embed.set_thumbnail(url=owner.display_avatar.url)
    return embed


def _ticket_panel_embed() -> discord.Embed:
    lines = [f"**{spec['label']}** - {spec['emoji_text']}" for spec in ticket_specs(public_only=True)]
    embed = discord.Embed(
        title="🎫 Tickety ZenithMC",
        description=(
            "Wybierz kategorię z menu poniżej i opisz problem.\n"
            "Bot utworzy prywatny kanał w odpowiadającej kategorii.\n\n"
            + "\n".join(lines)
        ),
        color=0xE67E22,
    )
    embed.set_footer(text=f"{BOT_NAME} • Wybierz kategorię")
    if LOGO_URL:
        embed.set_thumbnail(url=LOGO_URL)
    return embed


async def _reset_ticket_menu(message: discord.Message, manage: bool = False):
    try:
        await message.edit(view=TicketManageView() if manage else TicketOpenView())
    except Exception:
        pass


class TicketProblemModal(discord.ui.Modal):
    def __init__(self, cat_key: str, panel_message: discord.Message):
        spec = _ticket_spec(cat_key)
        super().__init__(title=(spec["label"] if spec else "Ticket")[:45])
        self.cat_key = cat_key
        self.panel_message = panel_message
        self.nick = discord.ui.TextInput(
            label="Nick",
            placeholder=spec["hint"] if spec else "Twój nick",
            required=True,
            min_length=2,
            max_length=64,
        )
        self.problem = discord.ui.TextInput(
            label="Opis problemu",
            style=discord.TextStyle.paragraph,
            placeholder="Opisz sprawę",
            required=True,
            min_length=8,
            max_length=1000,
        )
        self.add_item(self.nick)
        self.add_item(self.problem)

    async def on_submit(self, interaction: discord.Interaction):
        await _reset_ticket_menu(self.panel_message, manage=False)
        spec = _ticket_spec(self.cat_key)
        if not spec or not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Nie udało się otworzyć ticketa.", ephemeral=True)
            return
        existing = _find_open_ticket(interaction.guild, interaction.user.id)
        if existing:
            await interaction.response.send_message(
                f"Masz już otwarty ticket: {existing.mention}",
                ephemeral=True,
            )
            return
        category = _ticket_category(interaction.guild, spec)
        if not category:
            await interaction.response.send_message(
                f"Brak kategorii Discord dla **{spec['label']}**.\n"
                f"Ustaw `{spec['env']}` w `.env` albo nazwij kategorię tak jak powód.",
                ephemeral=True,
            )
            return
        problem = self.problem.value.strip()
        nick = self.nick.value.strip()
        role = _ticket_ping_role(interaction.guild)
        target_role = _ticket_target_role(interaction.guild, spec)
        me = interaction.guild.me
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True,
            ),
        }
        if me:
            overwrites[me] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_channels=True, manage_messages=True,
            )
        if role:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_messages=True, attach_files=True,
            )
        if target_role and target_role is not role:
            overwrites[target_role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_messages=True, attach_files=True,
            )
        channel_name = f"ticket-{spec['key']}-{_ticket_slug(interaction.user.display_name)}"
        try:
            channel = await interaction.guild.create_text_channel(
                name=channel_name[:100],
                category=category,
                topic=_ticket_topic(interaction.user.id, spec["key"], 0),
                overwrites=overwrites,
                reason=f"Ticket {spec['label']} — {interaction.user}",
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                "Bot nie może tworzyć kanałów. Daj mu **Zarządzanie kanałami** i rolę wyżej niż reszta.",
                ephemeral=True,
            )
            return
        except Exception as e:
            await interaction.response.send_message(f"Nie udało się utworzyć kanału: {e}", ephemeral=True)
            return

        embed = _ticket_embed(interaction.guild, interaction.user, spec, nick, problem, 0)
        ping = " ".join(r.mention for r in (role, target_role) if r)
        await channel.send(
            content=ping or None,
            embed=embed,
            view=TicketManageView(),
            allowed_mentions=discord.AllowedMentions(roles=True, users=False),
        )
        await interaction.response.send_message(f"Ticket utworzony: {channel.mention}", ephemeral=True)
        log = discord.Embed(
            title="Nowy ticket",
            description=f"{interaction.user.mention} • **{spec['label']}**\n{channel.mention}\n\n{problem[:500]}",
            color=0xE67E22,
            timestamp=datetime.datetime.now(),
        )
        log_id = TICKET_LOG_CHANNEL_ID or KANAL_EVENTY
        log_ch = interaction.guild.get_channel(log_id) if log_id else None
        if log_ch:
            try:
                await log_ch.send(embed=log)
            except Exception:
                pass


class TicketOpenSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=spec["label"],
                value=spec["key"],
                emoji=spec["emoji"],
                description=spec["hint"][:100],
            )
            for spec in ticket_specs(public_only=True)
        ]
        super().__init__(
            custom_id="zenith_ticket_open",
            placeholder="Wybierz kategorię ticketa",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(TicketProblemModal(self.values[0], interaction.message))


class TicketOpenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketOpenSelect())


class TicketCloseReasonModal(discord.ui.Modal, title="Zamknij z powodem"):
    def __init__(self, ticket_message: discord.Message):
        super().__init__()
        self.ticket_message = ticket_message
        self.reason = discord.ui.TextInput(
            label="Powód zamknięcia",
            style=discord.TextStyle.paragraph,
            required=True,
            min_length=3,
            max_length=400,
        )
        self.add_item(self.reason)

    async def on_submit(self, interaction: discord.Interaction):
        await _reset_ticket_menu(self.ticket_message, manage=True)
        await _close_ticket(interaction, self.reason.value.strip())


class TicketUserPick(discord.ui.View):
    def __init__(self, action: str):
        super().__init__(timeout=60)
        self.action = action

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="Wybierz użytkownika", min_values=1, max_values=1)
    async def pick(self, interaction: discord.Interaction, select: discord.ui.UserSelect):
        member = select.values[0]
        if not isinstance(member, discord.Member):
            member = interaction.guild.get_member(member.id) if interaction.guild else None
        if not member:
            await interaction.response.send_message("Nie ma tej osoby na serwerze.", ephemeral=True)
            return
        if member.bot:
            await interaction.response.send_message("Nie dodawaj bota.", ephemeral=True)
            return
        if self.action == "dodaj":
            await interaction.channel.set_permissions(
                member,
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
            )
            await interaction.response.send_message(f"Dodano {member.mention} do ticketa.", ephemeral=True)
            await interaction.channel.send(f"{member.mention} został dodany do ticketa.")
        else:
            await interaction.channel.set_permissions(member, overwrite=None)
            await interaction.response.send_message(f"Usunięto {member.mention} z ticketa.", ephemeral=True)
            await interaction.channel.send(f"{member.mention} został usunięty z ticketa.")


class MoveTicketSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=spec["label"], value=spec["key"], emoji=spec["emoji"])
            for spec in ticket_specs()
        ]
        super().__init__(placeholder="Nowa kategoria", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        spec = _ticket_spec(self.values[0])
        data = _parse_ticket_topic(interaction.channel.topic)
        if not spec or not data:
            await interaction.response.send_message("To nie jest ticket.", ephemeral=True)
            return
        category = _ticket_category(interaction.guild, spec)
        if not category:
            await interaction.response.send_message(
                f"Brak kategorii dla **{spec['label']}** (`{spec['env']}`).",
                ephemeral=True,
            )
            return
        await interaction.channel.edit(
            category=category,
            topic=_ticket_topic(data["owner"], spec["key"], data["claimer"]),
            reason=f"Przeniesienie ticketa → {spec['label']}",
        )
        await interaction.response.send_message(f"Ticket przeniesiony do **{spec['label']}**.", ephemeral=True)
        await interaction.channel.send(f"Kategoria zmieniona na {spec['emoji_text']} **{spec['label']}**.")


class MoveTicketView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(MoveTicketSelect())


class TicketManageSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Przejmij ticket", value="przejmij", emoji="✋"),
            discord.SelectOption(label="Odprzejmij ticket", value="odprzejmij", emoji="↩️"),
            discord.SelectOption(label="Spinguj autora", value="ping", emoji="📣"),
            discord.SelectOption(label="Zmień kategorie ticketa", value="przenies", emoji="📁"),
            discord.SelectOption(label="Zamknij bez powodu", value="zamknij", emoji="🔒"),
            discord.SelectOption(label="Zamknij z powodem", value="powod", emoji="📝"),
        ]
        super().__init__(
            custom_id="zenith_ticket_manage",
            placeholder="Zarządzaj ticketem",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Tylko na serwerze.", ephemeral=True)
            return
        data = _parse_ticket_topic(interaction.channel.topic if interaction.channel else "")
        if not data:
            await interaction.response.send_message("Ten kanał nie jest ticketem.", ephemeral=True)
            return
        action = self.values[0]
        if not _ticket_staff(interaction.user):
            await interaction.response.send_message("Tylko administracja może sterować tym ticketem.", ephemeral=True)
            await _reset_ticket_menu(interaction.message, manage=True)
            return
        if action == "powod":
            await interaction.response.send_modal(TicketCloseReasonModal(interaction.message))
            return
        if action == "przenies":
            await interaction.response.send_message("Wybierz nową kategorię.", view=MoveTicketView(), ephemeral=True)
            await _reset_ticket_menu(interaction.message, manage=True)
            return
        await interaction.response.defer(ephemeral=True)
        await _reset_ticket_menu(interaction.message, manage=True)
        if action == "zamknij":
            await _close_ticket(interaction, None)
        elif action == "ping":
            await interaction.channel.send(f"<@{data['owner']}>")
            await interaction.followup.send("Spingowano autora.", ephemeral=True)
        elif action == "przejmij":
            await interaction.channel.edit(topic=_ticket_topic(data["owner"], data["key"], interaction.user.id))
            await _refresh_ticket_embed(interaction.message, interaction.guild, data["owner"], data["key"], interaction.user.id)
            await interaction.followup.send("Przejąłeś ticket.", ephemeral=True)
            await interaction.channel.send(f"Ticket przejął {interaction.user.mention}.")
        elif action == "odprzejmij":
            await interaction.channel.edit(topic=_ticket_topic(data["owner"], data["key"], 0))
            await _refresh_ticket_embed(interaction.message, interaction.guild, data["owner"], data["key"], 0)
            await interaction.followup.send("Odprzejęto ticket.", ephemeral=True)
            await interaction.channel.send(f"{interaction.user.mention} odprzejął ticket.")


class TicketManageView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketManageSelect())


async def _refresh_ticket_embed(message: discord.Message, guild: discord.Guild, owner_id: int, key: str, claimer_id: int):
    spec = _ticket_spec(key)
    if not spec or not message.embeds:
        return
    old = message.embeds[0]
    nick = "—"
    problem = "Brak opisu"
    for field in old.fields:
        if field.name.lower().startswith("nick"):
            nick = field.value
        elif field.name.lower().startswith("opis"):
            problem = field.value
    owner = guild.get_member(owner_id)
    if owner is None:
        try:
            owner = await guild.fetch_member(owner_id)
        except Exception:
            owner = None
    if owner is None:
        return
    embed = _ticket_embed(guild, owner, spec, nick, problem, claimer_id)
    try:
        await message.edit(embed=embed, view=TicketManageView())
    except Exception:
        pass


async def _close_ticket(interaction: discord.Interaction, reason: Optional[str]):
    channel = interaction.channel
    data = _parse_ticket_topic(getattr(channel, "topic", "") or "")
    who = interaction.user.mention
    text = f"🔒 Ticket zamknięty przez {who}."
    if reason:
        text += f"\n**Powód:** {reason}"
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True)
    else:
        await interaction.response.send_message(text, ephemeral=True)
    try:
        await channel.send(text)
    except Exception:
        pass
    log = discord.Embed(
        title="Ticket zamknięty",
        description=text,
        color=0xE74C3C,
        timestamp=datetime.datetime.now(),
    )
    if data:
        log.add_field(name="Kategoria", value=data["key"], inline=True)
        log.add_field(name="Gracz", value=f"<@{data['owner']}>", inline=True)
    log_id = TICKET_LOG_CHANNEL_ID or KANAL_EVENTY
    log_ch = interaction.guild.get_channel(log_id) if interaction.guild and log_id else None
    if log_ch:
        try:
            await log_ch.send(embed=log)
        except Exception:
            pass
    await asyncio.sleep(5)
    try:
        await channel.delete(reason=f"Zamknięcie ticketa przez {interaction.user}")
    except Exception:
        pass


@bot.tree.command(name="ticket", description="Wysyła panel ticketów z menu kategorii (admin)")
async def ticket_panel(interaction: discord.Interaction):
    if not isinstance(interaction.user, discord.Member) or not _staff_ok(interaction.user):
        await interaction.response.send_message("Brak uprawnień.", ephemeral=True)
        return
    await interaction.channel.send(embed=_ticket_panel_embed(), view=TicketOpenView())
    await interaction.response.send_message("Panel ticketów wysłany.", ephemeral=True)


LICZENIE_FILE = Path("liczenie.json")


def _load_liczenie() -> dict:
    if not LICZENIE_FILE.exists():
        return {"n": 0}
    try:
        with open(LICZENIE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {"n": int(data.get("n", 0))}
    except Exception:
        return {"n": 0}


def _save_liczenie(n: int):
    try:
        with open(LICZENIE_FILE, "w", encoding="utf-8") as f:
            json.dump({"n": n}, f)
    except Exception as e:
        logger.error(f"Zapis liczenia: {e}")


async def _handle_liczenie(message: discord.Message):
    """Na kanale liczenia bot sam wpisuje kolejną liczbę. Reszta znika, bez pinga."""
    text = (message.content or "").strip()
    current = _load_liczenie()["n"]
    expected = current + 1
    ok = text.isdigit() and int(text) == expected
    try:
        await message.delete()
    except Exception:
        pass
    if not ok:
        return
    _save_liczenie(expected)
    try:
        await message.channel.send(
            str(expected),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except Exception as e:
        logger.error(f"Liczenie: {e}")


async def _send_wspolpraca(guild: discord.Guild, author: discord.Member, tresc: str, plik: discord.Attachment = None):
    embed = discord.Embed(
        title="Propozycja współpracy",
        description=tresc[:4000],
        color=0x9B59B6,
        timestamp=datetime.datetime.now(),
    )
    embed.add_field(name="Od", value=author.mention, inline=False)
    embed.set_footer(text=f"{BOT_NAME} • Współpraca")
    if plik and (plik.content_type or "").startswith("image"):
        embed.set_image(url=plik.url)
    elif plik:
        embed.add_field(name="Plik", value=plik.url, inline=False)
    channel_id = KANAL_WSPOLPRACA or KANAL_PROPONUJ
    channel = guild.get_channel(channel_id) if channel_id else None
    return embed, channel


@bot.tree.command(name="wspolpraca", description="Propozycja współpracy / reklama")
@app_commands.describe(tresc="Treść reklamy", plik="Opcjonalny plik graficzny")
async def wspolpraca_cmd(interaction: discord.Interaction, tresc: str, plik: discord.Attachment = None):
    if not interaction.guild or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message("Tylko na serwerze.", ephemeral=True)
        return
    embed, channel = await _send_wspolpraca(interaction.guild, interaction.user, tresc, plik)
    target = channel or interaction.channel
    await target.send(embed=embed)
    if channel and channel.id != interaction.channel.id:
        await interaction.response.send_message(f"Propozycja wysłana na {channel.mention}.", ephemeral=True)
    else:
        await interaction.response.send_message("Propozycja wysłana.", ephemeral=True)


@bot.command(name="wspolpraca", aliases=["współpraca"])
async def wspolpraca_prefix(ctx: commands.Context, *, tresc: str = None):
    if not tresc:
        await ctx.send("Użycie: `!wspolpraca <treść reklamy>` i opcjonalnie obrazek w załączniku.")
        return
    plik = ctx.message.attachments[0] if ctx.message.attachments else None
    embed, channel = await _send_wspolpraca(ctx.guild, ctx.author, tresc, plik)
    target = channel or ctx.channel
    await target.send(embed=embed)
    if channel and channel.id != ctx.channel.id:
        await ctx.send(f"Propozycja wysłana na {channel.mention}.", delete_after=8)


# ==========================================
#          PANEL WWW (kody na PW)
# ==========================================

import hashlib
import hmac
import secrets

try:
    from aiohttp import web as panel_web
except ImportError:
    panel_web = None

PANEL_API_SECRET = os.getenv("PANEL_API_SECRET", "").strip()
PANEL_API_HOST = os.getenv("PANEL_API_HOST", "0.0.0.0")
PANEL_API_PORT = int(os.getenv("PANEL_API_PORT", "8765") or "8765")
PANEL_DB_FILE = "panel_accounts.json"
PANEL_ALLOWED_ROLES = {"owner", "admin", "moderator", "helper", "administracja"}


def is_owner_id(user_id: int) -> bool:
    try:
        return int(user_id) in OWNER_IDS
    except Exception:
        return False


def _panel_load() -> dict:
    try:
        with open(PANEL_DB_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data.setdefault("accounts", {})
    data.setdefault("pending", {})
    data.setdefault("sessions", {})
    data.setdefault("login_codes", {})
    data.setdefault("register_codes", {})
    data.setdefault("wnioski_urlopy", [])
    data.setdefault("wnioski_odban", [])
    return data


def _panel_save(data: dict):
    with open(PANEL_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _hash_password(password: str, salt: str = None):
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
    return digest.hex(), salt


def _verify_password(password: str, hashed: str, salt: str) -> bool:
    check, _ = _hash_password(password, salt)
    return hmac.compare_digest(check, hashed)


def _panel_secret_ok(request) -> bool:
    if not PANEL_API_SECRET:
        return True
    return hmac.compare_digest(request.headers.get("X-Panel-Secret", ""), PANEL_API_SECRET)


def _panel_session(request):
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if not token:
        return None
    return _panel_load().get("sessions", {}).get(token)


async def _send_panel_code(discord_id: str, code: str, title: str):
    user = await bot.fetch_user(int(discord_id))
    await user.send(
        f"**{title}**\n\n"
        f"Twój kod: **{code}**\n"
        f"Ważny 5 minut.\n"
        f"Jeśli to nie Ty, zignoruj tę wiadomość."
    )


async def start_panel_api():
    if getattr(bot, "_panel_api_started", False):
        return
    if panel_web is None:
        logger.error("Panel WWW: brak aiohttp. Zainstaluj: pip install aiohttp")
        return
    bot._panel_api_started = True

    @panel_web.middleware
    async def cors_middleware(request, handler):
        if request.method == "OPTIONS":
            resp = panel_web.Response(status=204)
        else:
            resp = await handler(request)
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Panel-Secret"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return resp

    app = panel_web.Application(middlewares=[cors_middleware])

    async def health(request):
        return panel_web.json_response({"ok": True, "bot": str(bot.user), "guilds": len(bot.guilds)})

    async def register(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        body = await request.json()
        discord_name = (body.get("discord_name") or "").strip()
        discord_id = str(body.get("discord_id") or "").strip()
        mc_nick = (body.get("mc_nick") or "").strip()
        password = body.get("password") or ""
        if not discord_id.isdigit() or not (17 <= len(discord_id) <= 20):
            return panel_web.json_response({"error": "Nieprawidłowe ID Discord"}, status=400)
        if len(password) < 8:
            return panel_web.json_response({"error": "Hasło min. 8 znaków"}, status=400)
        if not discord_name or not mc_nick:
            return panel_web.json_response({"error": "Uzupełnij wszystkie pola"}, status=400)
        db = _panel_load()
        if discord_id in db["accounts"]:
            return panel_web.json_response({"error": "Konto już istnieje. Zaloguj się."}, status=409)
        if discord_id in db["pending"]:
            return panel_web.json_response({"error": "Wniosek już czeka na Ownera."}, status=409)
        hashed, salt = _hash_password(password)
        code = f"{secrets.randbelow(1000000):06d}"
        db["register_codes"][discord_id] = {
            "code": code,
            "expires": time.time() + 300,
            "discord_name": discord_name,
            "discord_id": discord_id,
            "mc_nick": mc_nick,
            "password_hash": hashed,
            "password_salt": salt,
        }
        _panel_save(db)
        try:
            await _send_panel_code(discord_id, code, "Kod rejestracji do panelu ZenithMC")
        except Exception as e:
            db = _panel_load()
            db["register_codes"].pop(discord_id, None)
            _panel_save(db)
            return panel_web.json_response({"error": f"Nie można wysłać kodu na PW. Odblokuj DM od bota. ({e})"}, status=500)
        return panel_web.json_response({
            "ok": True,
            "need_code": True,
            "discord_id": discord_id,
            "message": "Kod rejestracji wysłany na PW Discord.",
        })

    async def register_verify(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        body = await request.json()
        discord_id = str(body.get("discord_id") or "").strip()
        code = str(body.get("code") or "").strip()
        db = _panel_load()
        entry = db.get("register_codes", {}).get(discord_id)
        if not entry:
            return panel_web.json_response({"error": "Brak kodu. Zarejestruj się ponownie."}, status=400)
        if time.time() > entry["expires"]:
            db["register_codes"].pop(discord_id, None)
            _panel_save(db)
            return panel_web.json_response({"error": "Kod wygasł. Zarejestruj się ponownie."}, status=400)
        if not hmac.compare_digest(entry["code"], code):
            return panel_web.json_response({"error": "Zły kod"}, status=401)
        db["register_codes"].pop(discord_id, None)
        db["pending"][discord_id] = {
            "discord_name": entry["discord_name"],
            "discord_id": discord_id,
            "mc_nick": entry["mc_nick"],
            "password_hash": entry["password_hash"],
            "password_salt": entry["password_salt"],
            "created_at": time.time(),
            "status": "pending",
        }
        _panel_save(db)
        embed = discord.Embed(
            title="Nowy wniosek do panelu",
            description=(
                f"**Discord:** {entry['discord_name']}\n"
                f"**ID:** `{discord_id}`\n"
                f"**Nick MC:** {entry['mc_nick']}\n\n"
                f"Zaakceptuj ten wniosek na stronie panelu."
            ),
            color=0xF59E0B,
        )
        for oid in OWNER_IDS:
            try:
                user = await bot.fetch_user(oid)
                await user.send(embed=embed)
            except Exception:
                pass
        return panel_web.json_response({"ok": True, "message": "Kod przyjęty. Wniosek czeka na Ownera."})

    async def login_start(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        body = await request.json()
        login_id = str(body.get("login") or "").strip()
        password = body.get("password") or ""
        db = _panel_load()
        account = db["accounts"].get(login_id)
        if account is None:
            for acc in db["accounts"].values():
                if acc.get("discord_name", "").lower() == login_id.lower():
                    account = acc
                    break
        if not account:
            pending_hit = login_id in db["pending"] or any(
                a.get("discord_name", "").lower() == login_id.lower() for a in db["pending"].values()
            )
            if pending_hit:
                return panel_web.json_response({"error": "Konto czeka na zatwierdzenie przez Ownera"}, status=403)
            return panel_web.json_response({"error": "Nieprawidłowe dane logowania"}, status=401)
        if account.get("status") != "approved":
            return panel_web.json_response({"error": "Konto niezatwierdzone"}, status=403)
        role = (account.get("role") or "").lower()
        if role not in PANEL_ALLOWED_ROLES and not is_owner_id(int(account["discord_id"])):
            return panel_web.json_response({"error": "Brak roli administracji."}, status=403)
        if not _verify_password(password, account["password_hash"], account["password_salt"]):
            return panel_web.json_response({"error": "Nieprawidłowe dane logowania"}, status=401)
        code = f"{secrets.randbelow(1000000):06d}"
        db["login_codes"][account["discord_id"]] = {
            "code": code,
            "expires": time.time() + 300,
            "discord_id": account["discord_id"],
        }
        _panel_save(db)
        try:
            await _send_panel_code(account["discord_id"], code, "Kod logowania do panelu ZenithMC")
        except Exception as e:
            return panel_web.json_response({"error": f"Nie można wysłać kodu na PW. Odblokuj DM od bota. ({e})"}, status=500)
        return panel_web.json_response({
            "ok": True,
            "need_code": True,
            "discord_id": account["discord_id"],
            "message": "Kod został wysłany na Twoje PW Discord.",
        })

    async def login_verify(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        body = await request.json()
        discord_id = str(body.get("discord_id") or "").strip()
        code = str(body.get("code") or "").strip()
        db = _panel_load()
        entry = db.get("login_codes", {}).get(discord_id)
        if not entry:
            return panel_web.json_response({"error": "Brak aktywnego kodu. Zaloguj się ponownie."}, status=400)
        if time.time() > entry["expires"]:
            db["login_codes"].pop(discord_id, None)
            _panel_save(db)
            return panel_web.json_response({"error": "Kod wygasł. Zaloguj się ponownie."}, status=400)
        if not hmac.compare_digest(entry["code"], code):
            return panel_web.json_response({"error": "Zły kod"}, status=401)
        account = db["accounts"].get(discord_id)
        if not account or account.get("status") != "approved":
            return panel_web.json_response({"error": "Konto niedostępne"}, status=403)
        role = (account.get("role") or "helper").lower()
        if role not in PANEL_ALLOWED_ROLES and not is_owner_id(int(discord_id)):
            return panel_web.json_response({"error": "Brak roli administracji"}, status=403)
        db["login_codes"].pop(discord_id, None)
        token = secrets.token_hex(32)
        own = is_owner_id(int(discord_id))
        db["sessions"][token] = {
            "discord_id": discord_id,
            "discord_name": account.get("discord_name"),
            "mc_nick": account.get("mc_nick"),
            "role": "owner" if own else role,
            "is_owner": own,
            "created_at": time.time(),
        }
        _panel_save(db)
        return panel_web.json_response({
            "ok": True,
            "token": token,
            "user": db["sessions"][token],
        })

    async def me(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user:
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        return panel_web.json_response({"user": user})

    async def staff_list(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        if not _panel_session(request):
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        db = _panel_load()
        members = []
        for acc in db["accounts"].values():
            if acc.get("status") != "approved":
                continue
            did = int(acc["discord_id"])
            members.append({
                "discord_id": acc["discord_id"],
                "discord_name": acc.get("discord_name"),
                "mc_nick": acc.get("mc_nick"),
                "role": "owner" if is_owner_id(did) else acc.get("role", "helper"),
                "is_owner": is_owner_id(did),
                "untouchable": is_owner_id(did),
            })
        members.sort(key=lambda m: (0 if m["is_owner"] else 1, m.get("role", ""), m.get("discord_name") or ""))
        return panel_web.json_response({"members": members})

    async def pending_list(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user or not user.get("is_owner"):
            return panel_web.json_response({"error": "Tylko Owner"}, status=403)
        items = []
        for item in _panel_load()["pending"].values():
            items.append({k: v for k, v in item.items() if not str(k).startswith("password")})
        return panel_web.json_response({"pending": items})

    async def pending_approve(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user or not user.get("is_owner"):
            return panel_web.json_response({"error": "Tylko Owner"}, status=403)
        body = await request.json()
        discord_id = str(body.get("discord_id") or body.get("id") or "").strip()
        ranga = (body.get("role") or body.get("ranga") or "helper").lower()
        if ranga not in PANEL_ALLOWED_ROLES:
            ranga = "helper"
        db = _panel_load()
        pending = db["pending"].pop(discord_id, None)
        if not pending:
            return panel_web.json_response({"error": "Brak wniosku"}, status=404)
        pending["status"] = "approved"
        pending["role"] = ranga
        pending["approved_by"] = user["discord_id"]
        pending["approved_at"] = time.time()
        db["accounts"][discord_id] = pending
        _panel_save(db)
        try:
            target = await bot.fetch_user(int(discord_id))
            await target.send(f"Konto w panelu ZenithMC zatwierdzone.\nRanga: **{ranga}**\nMożesz się zalogować.")
        except Exception:
            pass
        return panel_web.json_response({"ok": True})

    async def pending_reject(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user or not user.get("is_owner"):
            return panel_web.json_response({"error": "Tylko Owner"}, status=403)
        body = await request.json()
        discord_id = str(body.get("discord_id") or "")
        db = _panel_load()
        pending = db["pending"].pop(discord_id, None)
        _panel_save(db)
        if not pending:
            return panel_web.json_response({"error": "Brak wniosku"}, status=404)
        return panel_web.json_response({"ok": True})

    async def submit_urlop(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user:
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        body = await request.json()
        item = {
            "id": secrets.token_hex(8),
            "user": user["discord_name"],
            "discord_id": user["discord_id"],
            "od": body.get("od"),
            "do": body.get("do"),
            "powod": body.get("powod") or "Brak",
            "status": "oczekuje",
            "created": time.time(),
        }
        db = _panel_load()
        db["wnioski_urlopy"].insert(0, item)
        _panel_save(db)
        return panel_web.json_response({"ok": True, "item": item})

    async def submit_odban(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        user = _panel_session(request)
        if not user:
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        body = await request.json()
        nick = (body.get("nick") or "").strip()
        if not nick:
            return panel_web.json_response({"error": "Podaj nick"}, status=400)
        item = {
            "id": secrets.token_hex(8),
            "autor": user["discord_name"],
            "autor_id": user["discord_id"],
            "nick": nick,
            "discordId": body.get("discordId"),
            "powodBana": body.get("powodBana") or "Nieznany",
            "uzasadnienie": body.get("uzasadnienie") or "",
            "status": "oczekuje",
            "created": time.time(),
        }
        db = _panel_load()
        db["wnioski_odban"].insert(0, item)
        _panel_save(db)
        return panel_web.json_response({"ok": True, "item": item})

    async def list_urlopy(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        if not _panel_session(request):
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        return panel_web.json_response({"items": _panel_load().get("wnioski_urlopy", [])})

    async def list_odban(request):
        if not _panel_secret_ok(request):
            return panel_web.json_response({"error": "unauthorized"}, status=401)
        if not _panel_session(request):
            return panel_web.json_response({"error": "Brak sesji"}, status=401)
        return panel_web.json_response({"items": _panel_load().get("wnioski_odban", [])})

    app.router.add_get("/api/health", health)
    app.router.add_post("/api/register", register)
    app.router.add_post("/api/register/verify", register_verify)
    app.router.add_post("/api/login", login_start)
    app.router.add_post("/api/login/verify", login_verify)
    app.router.add_get("/api/me", me)
    app.router.add_get("/api/staff", staff_list)
    app.router.add_get("/api/pending", pending_list)
    app.router.add_post("/api/pending/approve", pending_approve)
    app.router.add_post("/api/pending/reject", pending_reject)
    app.router.add_post("/api/akceptuj", pending_approve)
    app.router.add_post("/api/odrzuc", pending_reject)
    app.router.add_post("/api/wnioski/urlop", submit_urlop)
    app.router.add_post("/api/wnioski/odban", submit_odban)
    app.router.add_get("/api/wnioski/urlop", list_urlopy)
    app.router.add_get("/api/wnioski/odban", list_odban)

    runner = panel_web.AppRunner(app)
    await runner.setup()
    site = panel_web.TCPSite(runner, PANEL_API_HOST, PANEL_API_PORT)
    await site.start()
    logger.info(f"Panel API: http://{PANEL_API_HOST}:{PANEL_API_PORT}")


# ==========================================
#          URUCHOMIENIE
# ==========================================

if __name__ == "__main__":
    try:
        logger.info("="*60)
        logger.info(f"🤖 URUCHAMIANIE {BOT_NAME}...")
        logger.info("="*60)
        logger.info(f"📝 Logi zapisywane do pliku logs.log i na kanał Discord (KANAL_EVENTY)")
        logger.info("="*60 + "\n")
        bot.run(TOKEN)
    except discord.LoginFailure:
        logger.error("Discord odrzucił token (Improper token).")
        logger.error("Stary token już nie działa. Portal: aplikacja → Bot → Reset Token.")
        logger.error("W .env wklej NOWY token w jednej linii: TOKEN=nowy_token")
        logger.error("Bez cudzysłowów i bez słowa Bot. Potem restart.")
     