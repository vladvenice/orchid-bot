from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot
from database.db import get_all_users, get_orchids_needing_care
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


async def send_daily_reminders(bot: Bot):
    """Called every minute; sends reminder only to users whose notify_time matches now."""
    now_hhmm = datetime.now().strftime("%H:%M")
    users = await get_all_users()
    for user in users:
        # user: (id, telegram_id, username, notify_time, created_at)
        telegram_id = user[1]
        notify_time = user[3] or "09:00"
        if notify_time != now_hhmm:
            continue
        needing_care = await get_orchids_needing_care(telegram_id)
        if not needing_care:
            continue
        lines = ["🌸 <b>Привет! Ваши орхидеи ждут ухода:</b>\n"]
        for orchid, needs in needing_care:
            lines.append(f"🌺 <b>{orchid[2]}</b> ({orchid[3]}):")
            for need in needs:
                lines.append(f"  • {need}")
            lines.append("")
        lines.append("Откройте бота, чтобы отметить уход ✅")
        try:
            await bot.send_message(telegram_id, "\n".join(lines), parse_mode="HTML")
            logger.info(f"Reminder sent to {telegram_id}")
        except Exception as e:
            logger.warning(f"Failed to send reminder to {telegram_id}: {e}")


async def setup_scheduler(scheduler: AsyncIOScheduler, bot: Bot):
    scheduler.add_job(
        send_daily_reminders,
        trigger="cron",
        minute="*",       # every minute — checks notify_time match
        args=[bot],
        id="daily_reminders",
        replace_existing=True,
    )
