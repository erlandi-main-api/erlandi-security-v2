import time
import platform
import subprocess
import socket

import psutil
from telethon import TelegramClient, events
from telethon.tl.functions.channels import GetParticipantRequest, EditBannedRequest
from telethon.tl.functions.messages import UpdatePinnedMessageRequest
from telethon.tl.types import (
    ChannelParticipantAdmin,
    ChannelParticipantCreator,
    ChatBannedRights
)

import config

START_TS = time.time()
SILENT_MODE = False

BANNED = ChatBannedRights(until_date=None, view_messages=True)
KICK_TEMP = ChatBannedRights(until_date=int(time.time()) + 60, view_messages=True)

client = TelegramClient(config.SESSION_NAME, config.API_ID, config.API_HASH)

# ================= BASIC CHECK =================

def is_owner(event):
    return event.sender_id == config.OWNER_ID

async def is_admin(chat_id, user_id):
    try:
        p = await client(GetParticipantRequest(chat_id, user_id))
        part = p.participant
        return isinstance(part, (ChannelParticipantAdmin, ChannelParticipantCreator))
    except:
        return False

async def get_reply_user(event):
    if not event.is_reply:
        return None
    msg = await event.get_reply_message()
    return getattr(msg, "sender_id", None)

# ================= AUTO DELETE ALL COMMANDS =================

@client.on(events.NewMessage(pattern=r"^\..+"))
async def auto_delete_command(event):
    if is_owner(event):
        try:
            await event.delete()
        except:
            pass

# ================= COMMANDS =================

@client.on(events.NewMessage(pattern=r"^\.(help)$"))
async def help_cmd(event):
    global SILENT_MODE
    if not is_owner(event):
        return

    if not SILENT_MODE:
        await event.reply(
            "Erlandi Security - Commands\n\n"
            ".help\n"
            ".ping\n"
            ".kick (reply)\n"
            ".ban (reply)\n"
            ".pin (reply)\n"
            ".stats\n"
            ".terminal <cmd>\n"
            ".purge <jumlah>\n"
            ".silent on/off\n\n"
            f"Silent Mode: {'ON' if SILENT_MODE else 'OFF'}"
        )

@client.on(events.NewMessage(pattern=r"^\.(ping)$"))
async def ping(event):
    if not is_owner(event):
        return

    start = time.time()
    msg = await event.reply("Pinging...")
    end = time.time()

    await msg.edit(f"Pong: {int((end - start) * 1000)} ms")

@client.on(events.NewMessage(pattern=r"^\.(silent)\s+(on|off)$"))
async def silent(event):
    global SILENT_MODE
    if not is_owner(event):
        return

    SILENT_MODE = event.pattern_match.group(2) == "on"
    await event.reply(f"Silent mode {'ON' if SILENT_MODE else 'OFF'}")

@client.on(events.NewMessage(pattern=r"^\.(ban)$"))
async def ban(event):
    if not is_owner(event) or not (event.is_group or event.is_channel):
        return

    if not await is_admin(event.chat_id, event.sender_id):
        return

    target = await get_reply_user(event)
    if not target:
        return

    await client(EditBannedRequest(event.chat_id, target, BANNED))

    if not SILENT_MODE:
        await event.reply("Ban success.")

@client.on(events.NewMessage(pattern=r"^\.(kick)$"))
async def kick(event):
    if not is_owner(event) or not (event.is_group or event.is_channel):
        return

    if not await is_admin(event.chat_id, event.sender_id):
        return

    target = await get_reply_user(event)
    if not target:
        return

    await client(EditBannedRequest(event.chat_id, target, KICK_TEMP))

    if not SILENT_MODE:
        await event.reply("Kick success.")

@client.on(events.NewMessage(pattern=r"^\.(pin)$"))
async def pin(event):
    if not is_owner(event):
        return

    if not event.is_reply:
        return

    if not event.is_private:
        if not await is_admin(event.chat_id, event.sender_id):
            return

    reply_msg = await event.get_reply_message()

    await client(UpdatePinnedMessageRequest(
        peer=event.chat_id,
        id=reply_msg.id,
        silent=True
    ))

    if not SILENT_MODE:
        await event.reply("Pinned.")

@client.on(events.NewMessage(pattern=r"^\.(stats)$"))
async def stats(event):
    if not is_owner(event):
        return

    uptime = int(time.time() - START_TS)
    up_h, rem = divmod(uptime, 3600)
    up_m, up_s = divmod(rem, 60)

    proc = psutil.Process()
    mem = proc.memory_info().rss / (1024 * 1024)
    cpu = psutil.cpu_percent(interval=0.2)
    disk = psutil.disk_usage("/")

    py = platform.python_version()
    os_name = f"{platform.system()} {platform.release()}"

    t0 = time.time()
    await client.get_me()
    ping_ms = int((time.time() - t0) * 1000)

    if not SILENT_MODE:
        await event.reply(
            "Erlandi Security - Stats\n\n"
            f"Python : {py}\n"
            f"OS     : {os_name}\n"
            f"Uptime : {up_h:02d}:{up_m:02d}:{up_s:02d}\n"
            f"Ping   : {ping_ms} ms\n\n"
            f"CPU    : {cpu:.1f}%\n"
            f"RAM    : {mem:.1f} MB\n"
            f"Disk   : {disk.used/1024/1024/1024:.2f} / {disk.total/1024/1024/1024:.2f} GB\n"
        )

@client.on(events.NewMessage(pattern=r"^\.(terminal)\s+([\s\S]+)$"))
async def terminal(event):
    if not is_owner(event):
        return

    cmd = event.pattern_match.group(2)

    try:
        result = subprocess.check_output(
            cmd,
            shell=True,
            stderr=subprocess.STDOUT,
            timeout=15
        ).decode("utf-8", errors="ignore")

        hostname = socket.gethostname()
        result = result.replace(hostname, "localhost")

        if len(result) > 3500:
            result = result[:3500] + "\n...output dipotong..."

        if not SILENT_MODE:
            await event.reply(f"```\n{result}\n```")

    except Exception as e:
        if not SILENT_MODE:
            await event.reply(f"Error:\n{e}")

@client.on(events.NewMessage(pattern=r"^\.(purge)\s+(\d+)$"))
async def purge(event):
    if not is_owner(event):
        return

    count = int(event.pattern_match.group(2))
    if count > 100:
        count = 100

    deleted = 0
    async for msg in client.iter_messages(event.chat_id, limit=count):
        try:
            await msg.delete()
            deleted += 1
        except:
            pass

    if not SILENT_MODE:
        await event.reply(f"{deleted} messages deleted.")

# ================= START =================

def main():
    print("Erlandi Security running...")
    client.start()
    client.run_until_disconnected()

if __name__ == "__main__":
    main()
