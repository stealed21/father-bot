from aiogram.fsm.state import State, StatesGroup


# ── Father Bot FSM ────────────────────────────────────────────────────────────

class CreateClone(StatesGroup):
    bot_token = State()
    admin_label = State()
    channel_ids = State()


class FatherSettings(StatesGroup):
    choosing = State()
    welcome_message = State()
    shop_banner = State()
    demo_link = State()
    proof_channel_link = State()
    add_payment_method_name = State()
    add_payment_method_details = State()
    add_payment_method_qr = State()
    add_content = State()
    add_package_name = State()
    add_package_description = State()
    add_package_price = State()
    add_package_discount = State()
    add_package_duration = State()
    add_package_delivery = State()
    edit_package_field = State()


class AddChannel(StatesGroup):
    channel_id = State()
    conflict_resolution = State()


class BroadcastFSM(StatesGroup):
    compose = State()
    filter_choice = State()
    confirm = State()


class OrderReject(StatesGroup):
    reason = State()


class OrderApproveEdit(StatesGroup):
    message = State()


# ── Clone Bot FSM ─────────────────────────────────────────────────────────────

class Storefront(StatesGroup):
    browsing = State()
    package_detail = State()
    coupon = State()
    payment_method = State()
    awaiting_screenshot = State()
    awaiting_utr = State()


class AdminPricingFSM(StatesGroup):
    add_name = State()
    add_description = State()
    add_price = State()
    add_discount = State()
    add_duration = State()
    add_delivery = State()
    edit_field = State()
    edit_value = State()


class AdminPaymentFSM(StatesGroup):
    add_name = State()
    add_details = State()
    add_qr = State()
    edit_field = State()
    edit_value = State()


class AdminContentFSM(StatesGroup):
    add_item = State()
    add_caption = State()
    schedule_change = State()


class AdminSettingsFSM(StatesGroup):
    choosing = State()
    welcome_message = State()
    shop_banner = State()
    demo_link = State()
    proof_link = State()
    support_contact = State()
    auto_kick_days = State()


class AdminBroadcastFSM(StatesGroup):
    compose = State()
    filter_choice = State()
    confirm = State()


class AdminCouponFSM(StatesGroup):
    add_code = State()
    add_type = State()
    add_value = State()
    add_limit = State()
    add_expiry = State()


class AdminReferralFSM(StatesGroup):
    set_reward_type = State()
    set_reward_value = State()


class LanguageFSM(StatesGroup):
    choosing = State()


class FeedbackFSM(StatesGroup):
    rating = State()
