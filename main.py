# main.py
import os
import json
import random
import asyncio
from typing import Optional
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message

# ----- Орнатылатын орта айнымалылары -----
TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    print("ERROR: BOT_TOKEN орнатылмаған. Render-та құпия айнымалыға BOT_TOKEN енгізіңіз.")
    raise SystemExit("BOT_TOKEN жоқ")

ADMINS_ENV = os.getenv("ADMINS", "")  # мысал: "6680966228,1234567890"
ADMINS = [7186196783, 7335365453]
for p in ADMINS_ENV.split(","):
    p = p.strip()
    if p.isdigit():
        ADMINS.append(int(p))

bot = Bot(token=TOKEN)
dp = Dispatcher()

USERS_FILE = "users_data.json"
CLANS_FILE = "clans.json"

# ----- Файлдардан деректер жүктеу / сақтау -----
def load_json(filename, default):
    try:
        with open(filename, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except Exception:
        return default

def save_json(filename, data):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

users_data = load_json(USERS_FILE, {})
clans = load_json(CLANS_FILE, {})

def save_all():
    save_json(USERS_FILE, users_data)
    save_json(CLANS_FILE, clans)

# ----- Пайдаланушы тіркеу -----
def register_user_obj(user: types.User):
    uid = str(user.id)
    if uid not in users_data:
        users_data[uid] = {
            "nick": user.username if user.username else user.full_name,
            "balance": 500_000,
            "wins": 0,
            "losses": 0,
            "sent": 0,
            "received": 0,
            "clan": "None",
            "level": 1,
            "xp": 0,
            "pending_invite": ""  # шақыру болса осында клан аты болады
        }
        save_all()

def find_user_by_nick(nick: str) -> Optional[str]:
    for uid, u in users_data.items():
        if u.get("nick", "").lower() == nick.lower() or ("@" + u.get("nick","").lower()) == nick.lower():
            return uid
    return None

def add_xp(uid_str: str, xp_amount: int):
    u = users_data[uid_str]
    u["xp"] += xp_amount
    # simple leveling: 1200 xp per level
    while u["xp"] >= 1200:
        u["xp"] -= 1200
        u["level"] += 1

# ----- /start -----
@dp.message(Command("start"))
async def cmd_start(message: Message):
    register_user_obj(message.from_user)
    text = (
        "Сәлем, біздің “Addiction” Қош келдің💸\n\n"
        "Ойындарды мәтін арқылы орындаңыз: 'Баскетбол 100000'\n\n"
        "Ойындар (мысал):\n"
        "Баскетбол 100000\n"
        "Футбол 50000\n"
        "Боулинг 10000\n"
        "Дартс 25000\n"
        "Казино 50000\n\n"
        "Пайдаланушы командалары:\n"
        "Профиль - профильді көрсету\n"
        "Баланс - балансыңызды көру\n"
        "/givemoney (сома) - ақша жіберу\n"
        "/c <клан аты> - клан ашу\n"
        "/invite <user> - Кланға шақыру \n"
        "/r <клан аты> - Кланға қосылу\n"
        "/remove <ник> - кланнан шығару (лидер ғана)\n\n"
        "Админ командалары:\n"
        "/delmoney - Ойыншы ақшасын толық өшіру \n"
        "/gmoney <сома> - Ойыншыларға ақша беру\n\n"
        "🤖 Ботты жасаған админ: @lliakaiMY"
    )
    await message.answer(text)

# ----- Тізім, профиль, баланс -----
@dp.message(Command("list"))
async def cmd_list(message: Message):
    register_user_obj(message.from_user)
    if not users_data:
        await message.answer("Пайдаланушылар табылмады.")
        return
    rich = sorted(users_data.items(), key=lambda x: x[1].get("balance", 0), reverse=True)
    txt = "Ең бай адамдардың тізімі💸:\n\n"
    for i, (uid, u) in enumerate(rich[:10], start=1):
        txt += f"{i}. {u.get('nick','User')} — {u.get('balance',0)}₸\n"
    await message.answer(txt)

# ----- /profile (слэш) -----
@dp.message(Command("profile"))
async def cmd_profile_slash(message: Message):
    # slash handler (қолданушы /profile деп жазса)
    register_user_obj(message.from_user)
    uid = str(message.from_user.id)
    u = users_data[uid]
    text = (
        f"👤 Профиль:\n⚙️ID: {message.from_user.id}\n"
        f"├ Ақша💰: {u['balance']}₸\n"
        f"├ Ұтқандары✅: {u['wins']}\n"
        f"├ Жеңілгендері🛑: {u['losses']}\n"
        f"├ Жіберілген суммасы💸: {u['sent']}\n"
        f"├ Алынған суммасы💵: {u['received']}\n"
        f"├ Клан⚔️: {u['clan']}\n"
        f"├ Дәреже📈: {u['level']} lvl (XP: {u['xp']}/1200)"
    )
    await message.answer(text)

# ----- /balance (слэш) -----
@dp.message(Command("balance"))
async def cmd_balance_slash(message: Message):
    register_user_obj(message.from_user)
    uid = str(message.from_user.id)
    await message.answer(f"💳 Сіздің баланс: {users_data[uid]['balance']}₸")

# ----- Ойын іске қосатын мәтін хэндлері (профиль/баланс сөздері және "Ойын N") -----
@dp.message()
async def handle_text(message: Message):
    # Командаларға түсіп қалмау үшін:
    if not message.text:
        return
    if message.text.startswith("/"):
        return  # slash командалары басқа handler-ларда тұрады

    register_user_obj(message.from_user)
    uid = str(message.from_user.id)
    text = message.text.strip().lower()

    # Профиль/Баланс жай мәтін арқылы
    if text in ("профиль", "profile"):
        u = users_data[uid]
        text_out = (
            f"👤 Профиль:\n⚙️ID: {message.from_user.id}\n"
            f"├ Ақша💰: {u['balance']}₸\n"
            f"├ Ұтқандары✅: {u['wins']}\n"
            f"├ Жеңілгендері🛑: {u['losses']}\n"
            f"├ Жіберілген суммасы💸: {u['sent']}\n"
            f"├ Алынған суммасы💵: {u['received']}\n"
            f"├ Клан⚔️: {u['clan']}\n"
            f"├ Дәреже📈: {u['level']} lvl (XP: {u['xp']}/1200)"
        )
        await message.answer(text_out)
        return

    if text in ("баланс", "balance"):
        await message.answer(f"💳 Сіздің баланс: {users_data[uid]['balance']}₸")
        return

    # Егер "Ойын amount" форматы болса (мысалы: "баскетбол 100000")
    parts = text.split()
    if len(parts) == 2:
        game_word = parts[0]
        amount_str = parts[1].replace(",", "").replace(" ", "")
        if not amount_str.lstrip("-").isdigit():
            return  # сан болмаса ештеңе айтпаймыз
        amount = int(amount_str)
        if amount <= 0:
            await message.answer("Сома 0-ден үлкен болуы қажет.")
            return

        # Ойындар сөздері: қазақша атаулармен сәйкес келуі
        game_map = {
            "баскетбол": ("Баскетбол", 0.50, 2.5),
            "футбол": ("Футбол", 0.50, 2.0),
            "боулинг": ("Боулинг", 0.45, 2.0),
            "дартс": ("Дартс", 0.35, 3.0),
            "казино": ("Казино", 0.40, 3.0),
            "слот": ("Слот", None, None),  # слот бөлек өңделеді
        }

        if game_word not in game_map:
            return  # таныс емес ойын

        # Слотты бөлек өңдеу
        if game_word == "слот":
            # слот логикасы: 10% -> 10x, 30% -> 3x, басқалар -> ұтыссыз
            if users_data[uid]["balance"] < amount:
                await message.answer("💸 Ақша жеткіліксіз!")
                return
            r = random.random()
            if r <= 0.10:
                win_amount = amount * 10
                users_data[uid]["balance"] += win_amount
                users_data[uid]["wins"] += 1
                add_xp(uid, 80)
                save_all()
                await message.answer(f"🎰 Джекпот! Сіз {win_amount}₸ ұттыңыз! (10x)")
            elif r <= 0.40:
                win_amount = amount * 3
                users_data[uid]["balance"] += win_amount
                users_data[uid]["wins"] += 1
                add_xp(uid, 40)
                save_all()
                await message.answer(f"🎰 Сіз {win_amount}₸ ұттыңыз! (3x)")
            else:
                users_data[uid]["balance"] -= amount
                users_data[uid]["losses"] += 1
                add_xp(uid, 15)
                save_all()
                await message.answer(f"🎰 Сіз ұтылдыңыз! -{amount}₸")
            return

        # Жалпы ойын логикасы
        game_name, win_chance, multiplier = game_map[game_word]
        if users_data[uid]["balance"] < amount:
            await message.answer("💸 Ақша жеткіліксіз!")
            return

        roll = random.random()
        if roll <= win_chance:
            win_amount = int(amount * multiplier)
            users_data[uid]["balance"] += win_amount
            users_data[uid]["wins"] += 1
            add_xp(uid, 50)
            save_all()
            await message.answer(f"🎉 {game_name}: Сіз ұттыңыз! +{win_amount}₸")
        else:
            users_data[uid]["balance"] -= amount
            users_data[uid]["losses"] += 1
            add_xp(uid, 20)
            save_all()
            await message.answer(f"❌ {game_name}: Сіз ұтылдыңыз! -{amount}₸")
        return

    # Егер басқа мәтін жазылса — ештеңе жасамаймыз
    return

# ----- Клан командалары: /c, /invite, /r, /remove -----
@dp.message(Command("c"))
async def cmd_create_clan(message: Message):
    register_user_obj(message.from_user)
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Қолдану: /c <клан аты>")
        return
    clan_name = parts[1].strip()
    uid = str(message.from_user.id)
    if users_data[uid]["clan"] != "None" and users_data[uid]["clan"] != "":
        await message.answer("Сізде уже клан бар!")
        return
    if clan_name in clans:
        await message.answer("Бұл клан аты қолданылып жатыр!")
        return
    clans[clan_name] = {"leader": uid, "members": [uid]}
    users_data[uid]["clan"] = clan_name
    save_all()
    await message.answer(f"✅ Клан '{clan_name}' құрылды. Сіз жетекшісіз!")

@dp.message(Command("invite"))
async def cmd_invite(message: Message):
    register_user_obj(message.from_user)
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 and not message.reply_to_message:
        await message.answer("Қолдану: /invite <ник> немесе реплай арқылы /invite")
        return
    uid = str(message.from_user.id)
    user_clan = users_data[uid].get("clan", "None")
    if user_clan in (None, "", "None"):
        await message.answer("Сіз клан лидері емессіз немесе клан жоқ!")
        return
    # тек лидер шақыра алады
    if clans.get(user_clan, {}).get("leader") != uid:
        await message.answer("Тек клан лидері шақыра алады!")
        return

    # мақсатты табу: реплай немесе ник арқылы
    if message.reply_to_message:
        target = message.reply_to_message.from_user
        target_id = str(target.id)
    else:
        nick = parts[1].strip()
        found = find_user_by_nick(nick)
        if not found:
            await message.answer("Пайдаланушы табылмады!")
            return
        target_id = found

    users_data[target_id]["pending_invite"] = user_clan
    save_all()
    await message.answer(f"✅ Шақыру жіберілді {users_data[target_id]['nick']} — олар /r {user_clan} арқылы қосыла алады.")

@dp.message(Command("r"))
async def cmd_accept_invite(message: Message):
    register_user_obj(message.from_user)
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Қолдану: /r <клан аты>")
        return
    clan_name = parts[1].strip()
    uid = str(message.from_user.id)
    if users_data[uid].get("pending_invite") != clan_name:
        await message.answer("Сізге шақыру жоқ немесе басқа кланға шақырылғансыз.")
        return
    # қосу
    users_data[uid]["clan"] = clan_name
    users_data[uid]["pending_invite"] = ""
    if clan_name not in clans:
        # егер клан база жоқ болса, мұнда оны құру мүмкін (немесе қате хабар)
        clans[clan_name] = {"leader": None, "members": [uid]}
    else:
        if uid not in clans[clan_name]["members"]:
            clans[clan_name]["members"].append(uid)
    save_all()
    await message.answer(f"✅ Сіз '{clan_name}' кланға қосылдыңыз!")

@dp.message(Command("remove"))
async def cmd_remove(message: Message):
    register_user_obj(message.from_user)
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 and not message.reply_to_message:
        await message.answer("Қолдану: /remove <ник> немесе реплай арқылы /remove")
        return
    uid = str(message.from_user.id)
    user_clan = users_data[uid].get("clan", "None")
    if user_clan in (None, "", "None"):
        await message.answer("Сіз кланға тиесілі емессіз!")
        return
    # тек лидер ғана шығарады
    if clans.get(user_clan, {}).get("leader") != uid:
        await message.answer("Тек клан лидері шығара алады!")
        return

    if message.reply_to_message:
        target = message.reply_to_message.from_user
        target_id = str(target.id)
    else:
        nick = parts[1].strip()
        found = find_user_by_nick(nick)
        if not found:
            await message.answer("Пайдаланушы табылмады!")
            return
        target_id = found

    if target_id not in clans[user_clan]["members"]:
        await message.answer("Бұл адам сіздің кланда емес!")
        return
    clans[user_clan]["members"].remove(target_id)
    users_data[target_id]["clan"] = "None"
    save_all()
    await message.answer(f"✅ {users_data[target_id]['nick']} кланнан шығарылды!")

# ----- /givemoney (реплай немесе @ник арқылы) -----
@dp.message(Command("givemoney"))
async def cmd_givemoney(message: Message):
    register_user_obj(message.from_user)
    args = message.text.split()
    # Қолдану 1: реплай арқылы: reply -> /givemoney 10000
    if message.reply_to_message and len(args) == 2:
        try:
            amount = int(args[1])
        except:
            await message.answer("Соманы тура енгізіңіз (бүтін сан).")
            return
        sender_id = str(message.from_user.id)
        target_id = str(message.reply_to_message.from_user.id)
    # Қолдану 2: /givemoney @nick 10000
    elif len(args) == 3:
        nick = args[1].lstrip("@")
        found = find_user_by_nick(nick)
        if not found:
            await message.answer("Пайдаланушы табылмады!")
            return
        try:
            amount = int(args[2])
        except:
            await message.answer("Соманы тура енгізіңіз (бүтін сан).")
            return
        sender_id = str(message.from_user.id)
        target_id = found
    else:
        await message.answer("Қолдану: жауаппен /givemoney <сома> немесе /givemoney @ник <сома>")
        return

    if users_data[sender_id]["balance"] < amount:
        await message.answer("💸 Сіздің ақшаңыз жеткіліксіз.")
        return
    users_data[sender_id]["balance"] -= amount
    users_data[sender_id]["sent"] += amount
    users_data[target_id]["balance"] += amount
    users_data[target_id]["received"] += amount
    add_xp(sender_id, 5)
    save_all()
    await message.answer(f"✅ {amount}₸ жіберілді {users_data[target_id]['nick']} ({users_data[target_id]['balance']}₸ енді).")

# ----- Админ командалары: /delmoney (реплай) /gmoney (реплай немесе /gmoney @nick amount) -----
@dp.message(Command("delmoney"))
async def cmd_delmoney(message: Message):
    if message.from_user.id not in ADMINS:
        await message.answer("Сіз админ емессіз!")
        return
    if not message.reply_to_message:
        await message.answer("Реплай арқылы қолданңыз (реплай -> /delmoney).")
        return
    tid = str(message.reply_to_message.from_user.id)
    users_data[tid]["balance"] = 0
    save_all()
    await message.answer(f"✅ {users_data[tid]['nick']} ақшасы 0 қылды.")

@dp.message(Command("gmoney"))
async def cmd_gmoney(message: Message):
    if message.from_user.id not in ADMINS:
        await message.answer("Сіз админ емессіз!")
        return
    args = message.text.split()
    if message.reply_to_message and len(args) == 2:
        try:
            amount = int(args[1])
        except:
            await message.answer("Соманы дұрыс енгізіңіз.")
            return
        tid = str(message.reply_to_message.from_user.id)
    elif len(args) == 3:
        nick = args[1].lstrip("@")
        found = find_user_by_nick(nick)
        if not found:
            await message.answer("Пайдаланушы табылмады!")
            return
        try:
            amount = int(args[2])
        except:
            await message.answer("Соманы дұрыс енгізіңіз.")
            return
        tid = found
    else:
        await message.answer("Қолдану: реплайпен /gmoney <сома> немесе /gmoney @ник <сома>")
        return

    users_data[tid]["balance"] += amount
    save_all()
    await message.answer(f"✅ {users_data[tid]['nick']} +{amount}₸ алды (жаңа баланс: {users_data[tid]['balance']}₸).")

# ----- Жұмысқа қосу -----
async def main():
    print("Бот іске қосылды ✅")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот тоқтатылды.")
