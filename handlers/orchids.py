from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import date

from database.db import (
    get_user_orchids, get_orchid, add_orchid,
    update_orchid_care, update_orchid_notes, delete_orchid
)
from utils.keyboards import (
    orchids_list_keyboard, orchid_actions_keyboard,
    add_species_keyboard, confirm_delete_keyboard, main_menu_keyboard
)
from data.orchid_data import ORCHID_SPECIES

router = Router()


class AddOrchidStates(StatesGroup):
    waiting_for_name    = State()
    waiting_for_species = State()
    waiting_for_color   = State()


class NotesStates(StatesGroup):
    waiting_for_notes = State()


# ─── helpers ──────────────────────────────────────────────────────────────────

def _orchid_text(orchid) -> str:
    today = date.today()

    def days_info(last_date, interval):
        if not last_date:
            return "⚠️ Никогда"
        days_ago = (today - last_date).days
        days_left = interval - days_ago
        if days_left <= 0:
            return f"⚠️ Нужно сейчас! ({days_ago} дн. назад)"
        return f"✅ {last_date} (через {days_left} дн.)"

    species_info = ORCHID_SPECIES.get(orchid[3], {})
    emoji = species_info.get("emoji", "🌺")

    return (
        f"{emoji} <b>{orchid[2]}</b>\n"
        f"📌 Вид: {orchid[3]}\n"
        f"🎨 Цвет: {orchid[4] or 'не указан'}\n\n"
        f"<b>График ухода:</b>\n"
        f"💧 Полив: {days_info(orchid[5], orchid[8])}\n"
        f"🌿 Подкормка: {days_info(orchid[6], orchid[9])}\n"
        f"🪴 Пересадка: {days_info(orchid[7], orchid[10])}\n\n"
        f"📝 Заметки: {orchid[11] or 'нет'}"
    )


# ─── list ─────────────────────────────────────────────────────────────────────

@router.message(F.text == "🌸 Мои орхидеи")
@router.message(Command("myorchids"))
async def my_orchids(message: Message):
    orchids = await get_user_orchids(message.from_user.id)
    if not orchids:
        await message.answer(
            "🌱 У вас пока нет орхидей в коллекции.\n\n"
            "Нажмите <b>➕ Добавить орхидею</b>, чтобы добавить первую!",
            reply_markup=main_menu_keyboard(),
            parse_mode="HTML"
        )
        return
    await message.answer(
        f"🌺 <b>Ваша коллекция</b> ({len(orchids)} шт.):\n\nВыберите орхидею:",
        reply_markup=orchids_list_keyboard(orchids),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "my_orchids")
async def my_orchids_cb(callback: CallbackQuery):
    orchids = await get_user_orchids(callback.from_user.id)
    if not orchids:
        await callback.message.edit_text("🌱 У вас пока нет орхидей в коллекции.")
        return
    await callback.message.edit_text(
        f"🌺 <b>Ваша коллекция</b> ({len(orchids)} шт.):\n\nВыберите орхидею:",
        reply_markup=orchids_list_keyboard(orchids),
        parse_mode="HTML"
    )


# ─── view / detail ────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("orchid_view_"))
async def view_orchid(callback: CallbackQuery):
    orchid_id = int(callback.data.split("_")[-1])
    orchid = await get_orchid(orchid_id, callback.from_user.id)
    if not orchid:
        await callback.answer("Орхидея не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        _orchid_text(orchid),
        reply_markup=orchid_actions_keyboard(orchid_id),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("orchid_detail_"))
async def orchid_detail(callback: CallbackQuery):
    """Show full species info for the orchid's species."""
    orchid_id = int(callback.data.split("_")[-1])
    orchid = await get_orchid(orchid_id, callback.from_user.id)
    if not orchid:
        await callback.answer("Орхидея не найдена", show_alert=True)
        return
    species_key = orchid[3]
    info = ORCHID_SPECIES.get(species_key)
    if not info:
        await callback.answer("Нет данных по виду", show_alert=True)
        return

    tips_text = "\n".join([f"• {tip}" for tip in info.get("tips", [])])
    text = (
        f"{info['emoji']} <b>{info['name']}</b>\n\n"
        f"📖 {info['description']}\n\n"
        f"💧 <b>Полив:</b> {info['watering']}\n"
        f"☀️ <b>Освещение:</b> {info['light']}\n"
        f"🌡️ <b>Температура:</b> {info['temperature']}\n"
        f"💦 <b>Влажность:</b> {info['humidity']}\n"
        f"🌿 <b>Подкормка:</b> {info['fertilizing']}\n"
        f"🪴 <b>Пересадка:</b> {info['repotting']}\n\n"
        f"💡 <b>Советы:</b>\n{tips_text}"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ Назад", callback_data=f"orchid_view_{orchid_id}")
    await callback.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode="HTML")


# ─── care actions ─────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("care_"))
async def care_action(callback: CallbackQuery):
    parts = callback.data.split("_")
    care_type = parts[1]
    orchid_id = int(parts[2])

    orchid = await get_orchid(orchid_id, callback.from_user.id)
    if not orchid:
        await callback.answer("Орхидея не найдена", show_alert=True)
        return

    await update_orchid_care(orchid_id, care_type)

    care_names  = {"water": "полив", "fertilize": "подкормка", "repot": "пересадка"}
    care_emojis = {"water": "💧",    "fertilize": "🌿",         "repot": "🪴"}
    await callback.answer(
        f"{care_emojis[care_type]} {care_names[care_type].capitalize()} отмечена! ✅",
        show_alert=True
    )

    # Refresh view with updated dates
    orchid = await get_orchid(orchid_id, callback.from_user.id)
    await callback.message.edit_text(
        _orchid_text(orchid),
        reply_markup=orchid_actions_keyboard(orchid_id),
        parse_mode="HTML"
    )


# ─── notes ────────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("orchid_notes_"))
async def edit_notes_start(callback: CallbackQuery, state: FSMContext):
    orchid_id = int(callback.data.split("_")[-1])
    await state.update_data(orchid_id=orchid_id)
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отмена", callback_data=f"orchid_view_{orchid_id}")
    await callback.message.edit_text(
        "📝 <b>Заметки</b>\n\nВведите текст заметки (или «-» чтобы очистить):",
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
    await state.set_state(NotesStates.waiting_for_notes)


@router.message(NotesStates.waiting_for_notes)
async def save_notes(message: Message, state: FSMContext):
    data = await state.get_data()
    orchid_id = data["orchid_id"]
    notes = None if message.text.strip() == "-" else message.text.strip()
    await update_orchid_notes(orchid_id, message.from_user.id, notes)
    await state.clear()
    orchid = await get_orchid(orchid_id, message.from_user.id)
    await message.answer(
        "✅ Заметка сохранена!\n\n" + _orchid_text(orchid),
        reply_markup=orchid_actions_keyboard(orchid_id),
        parse_mode="HTML"
    )


# ─── add orchid ───────────────────────────────────────────────────────────────

@router.message(F.text == "➕ Добавить орхидею")
@router.message(Command("add"))
async def add_orchid_start(message: Message, state: FSMContext):
    await message.answer(
        "🌺 <b>Добавление новой орхидеи</b>\n\n"
        "Как вы хотите её назвать?\n"
        "<i>(Например: «Моя красавица», «Фиолетовая», «Подарок мамы»)</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddOrchidStates.waiting_for_name)


@router.callback_query(F.data == "add_orchid")
async def add_orchid_cb(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer(
        "🌺 <b>Добавление новой орхидеи</b>\n\n"
        "Как вы хотите её назвать?\n"
        "<i>(Например: «Моя красавица», «Фиолетовая», «Подарок мамы»)</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddOrchidStates.waiting_for_name)
    await callback.answer()


@router.message(AddOrchidStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await message.answer(
        f"✅ Орхидея будет называться <b>«{message.text.strip()}»</b>\n\n"
        "Выберите вид орхидеи:",
        reply_markup=add_species_keyboard(),
        parse_mode="HTML"
    )
    await state.set_state(AddOrchidStates.waiting_for_species)


@router.callback_query(F.data.startswith("add_species_"), AddOrchidStates.waiting_for_species)
async def process_species(callback: CallbackQuery, state: FSMContext):
    species = callback.data.replace("add_species_", "")
    await state.update_data(species=species)
    await callback.message.edit_text(
        f"✅ Вид: <b>{species}</b>\n\n"
        "Опишите цвет цветков (необязательно):\n"
        "<i>(Введите цвет или напишите «пропустить»)</i>",
        parse_mode="HTML"
    )
    await state.set_state(AddOrchidStates.waiting_for_color)


@router.callback_query(F.data == "cancel_add")
async def cancel_add(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Добавление отменено.")


@router.message(AddOrchidStates.waiting_for_color)
async def process_color(message: Message, state: FSMContext):
    color = message.text.strip()
    if color.lower() in ("пропустить", "skip", "-"):
        color = None

    data = await state.get_data()
    species = data["species"]
    name    = data["name"]

    species_data         = ORCHID_SPECIES.get(species, {})
    watering_interval    = species_data.get("watering_interval", 7)
    fertilizing_interval = species_data.get("fertilizing_interval", 14)

    await add_orchid(
        message.from_user.id, name, species, color,
        watering_interval, fertilizing_interval
    )
    await state.clear()

    emoji = species_data.get("emoji", "🌺")
    await message.answer(
        f"{emoji} <b>Орхидея добавлена!</b>\n\n"
        f"📌 Название: {name}\n"
        f"🌿 Вид: {species}\n"
        f"🎨 Цвет: {color or 'не указан'}\n\n"
        f"💧 Полив каждые {watering_interval} дней\n"
        f"🌿 Подкормка каждые {fertilizing_interval} дней\n\n"
        "Не забывайте отмечать уход, чтобы я присылал точные напоминания! 🌸",
        reply_markup=main_menu_keyboard(),
        parse_mode="HTML"
    )


# ─── delete ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("orchid_delete_"))
async def delete_orchid_confirm(callback: CallbackQuery):
    orchid_id = int(callback.data.split("_")[-1])
    orchid = await get_orchid(orchid_id, callback.from_user.id)
    if not orchid:
        await callback.answer("Орхидея не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        f"⚠️ Вы уверены, что хотите удалить <b>«{orchid[2]}»</b>?\n\n"
        "Это действие нельзя отменить.",
        reply_markup=confirm_delete_keyboard(orchid_id),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("confirm_delete_"))
async def delete_orchid_action(callback: CallbackQuery):
    orchid_id = int(callback.data.split("_")[-1])
    orchid = await get_orchid(orchid_id, callback.from_user.id)
    name = orchid[2] if orchid else "орхидея"
    await delete_orchid(orchid_id, callback.from_user.id)
    await callback.message.edit_text(
        f"🗑️ Орхидея <b>«{name}»</b> удалена из коллекции.",
        parse_mode="HTML"
    )
