"""Admin panel — Manage drip content."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from shared.database import add_content, count_content, delete_content, get_content
from shared.states import AdminContentFSM
from shared.utils import utcnow_str


async def send_content_menu(cb: CallbackQuery, clone_id: int) -> None:
    items = await get_content(clone_id)
    kb = InlineKeyboardBuilder()
    for i, item in enumerate(items):
        inh = "🔗" if item.get("inherited") else "✏️"
        label = f"#{i+1} {inh} {item['file_type']} — {(item.get('caption') or 'no caption')[:25]}"
        kb.row(
            InlineKeyboardButton(text=label, callback_data="noop"),
            InlineKeyboardButton(text="👁 Preview", callback_data=f"cm:preview:{clone_id}:{item['id']}"),
            InlineKeyboardButton(text="🗑", callback_data=f"cm:del:{clone_id}:{item['id']}"),
        )
    kb.row(InlineKeyboardButton(text="➕ Add Content", callback_data=f"cm:add:{clone_id}"))
    kb.row(InlineKeyboardButton(text="⬅️ Dashboard", callback_data=f"clone:dash:{clone_id}"))
    try:
        await cb.message.edit_text(  # type: ignore[union-attr]
            f"<b>📹 Content Library</b>  ({len(items)} items)\n\n🔗 Inherited  ✏️ Custom",
            reply_markup=kb.as_markup(),
        )
    except Exception:
        await cb.message.answer("<b>📹 Content Library</b>", reply_markup=kb.as_markup())  # type: ignore[union-attr]
    await cb.answer()


def register_content_handlers(router: Router, clone_id: int) -> None:

    @router.callback_query(F.data.startswith(f"cm:del:{clone_id}:"))
    async def cb_cm_del(cb: CallbackQuery) -> None:
        cid = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        await delete_content(clone_id, cid)
        await cb.answer("Deleted")
        await send_content_menu(cb, clone_id)

    @router.callback_query(F.data.startswith(f"cm:preview:{clone_id}:"))
    async def cb_cm_preview(cb: CallbackQuery) -> None:
        cid = int(cb.data.split(":")[3])  # type: ignore[union-attr]
        items = await get_content(clone_id)
        item = next((i for i in items if i["id"] == cid), None)
        if not item:
            return await cb.answer("Not found.", show_alert=True)
        ft = item["file_type"]
        caption = item.get("caption") or ""
        try:
            if ft == "photo":
                await cb.message.answer_photo(item["file_id"], caption=caption)  # type: ignore[union-attr]
            elif ft == "video":
                await cb.message.answer_video(item["file_id"], caption=caption)  # type: ignore[union-attr]
            elif ft == "document":
                await cb.message.answer_document(item["file_id"], caption=caption)  # type: ignore[union-attr]
        except Exception:
            await cb.answer("Could not send preview.", show_alert=True)
            return
        await cb.answer()

    @router.callback_query(F.data == f"cm:add:{clone_id}")
    async def cb_cm_add(cb: CallbackQuery, state: FSMContext) -> None:
        await state.set_state(AdminContentFSM.add_item)
        await state.update_data(_cm_clone_id=clone_id)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⬅️ Cancel", callback_data=f"rd:content:{clone_id}"))
        await cb.message.edit_text("📹 Send a photo, video, or document:", reply_markup=kb.as_markup())  # type: ignore[union-attr]
        await cb.answer()

    @router.message(StateFilter(AdminContentFSM.add_item))
    async def fsm_cm_item(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cm_clone_id") != clone_id:
            return
        file_id, file_type = None, None
        if msg.photo:
            file_id, file_type = msg.photo[-1].file_id, "photo"
        elif msg.video:
            file_id, file_type = msg.video.file_id, "video"
        elif msg.document:
            file_id, file_type = msg.document.file_id, "document"
        if not file_id:
            await msg.answer("❌ Send a photo, video, or document.")
            return
        await state.update_data(cm_file_id=file_id, cm_file_type=file_type)
        await state.set_state(AdminContentFSM.add_caption)
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="⏭ Skip caption", callback_data=f"cm:skip_caption:{clone_id}"))
        await msg.answer("📝 Add a caption (or skip):", reply_markup=kb.as_markup())

    @router.message(StateFilter(AdminContentFSM.add_caption))
    async def fsm_cm_caption(msg: Message, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cm_clone_id") != clone_id:
            return
        count = await count_content(clone_id)
        await add_content(clone_id, d["cm_file_id"], d["cm_file_type"], msg.text or "", count, utcnow_str(), inherited=0)
        await state.clear()
        await msg.answer("✅ Content added.")

    @router.callback_query(F.data == f"cm:skip_caption:{clone_id}", StateFilter(AdminContentFSM.add_caption))
    async def cb_cm_skip_cap(cb: CallbackQuery, state: FSMContext) -> None:
        d = await state.get_data()
        if d.get("_cm_clone_id") != clone_id:
            return await cb.answer()
        count = await count_content(clone_id)
        await add_content(clone_id, d["cm_file_id"], d["cm_file_type"], "", count, utcnow_str(), inherited=0)
        await state.clear()
        await cb.answer("✅ Content added")
        await send_content_menu(cb, clone_id)
