from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from doctorvash.persona import (
    DEFAULT_GOODBYE_MESSAGE,
    DEFAULT_LEVELUP_MESSAGE,
    DEFAULT_WELCOME_DM_MESSAGE,
    DEFAULT_WELCOME_MESSAGE,
    NOIR_BORDER,
    NOIR_IVORY,
    NOIR_PLATINUM,
)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class GuildConfig(Base):
    __tablename__ = "guild_configs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    icon_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    prefix: Mapped[str] = mapped_column(String(8), default="!")

    # Premium / Royal Suite
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False)
    premium_tier: Mapped[str] = mapped_column(String(32), default="STANDARD")
    premium_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Welcome, Goodbye & Custom Card Styling
    welcome_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    welcome_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    welcome_message: Mapped[str] = mapped_column(Text, default=DEFAULT_WELCOME_MESSAGE)
    welcome_use_embed: Mapped[bool] = mapped_column(Boolean, default=True)
    welcome_use_card: Mapped[bool] = mapped_column(Boolean, default=True)
    welcome_bg_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    welcome_card_title: Mapped[str] = mapped_column(String(128), default="SELAMAT DATANG")
    welcome_card_subtitle: Mapped[str] = mapped_column(
        String(256), default="Tamu kehormatan telah tiba di {server}"
    )
    welcome_font_family: Mapped[str] = mapped_column(String(32), default="serif")
    welcome_text_color: Mapped[str] = mapped_column(String(16), default=NOIR_IVORY)
    welcome_frame_color: Mapped[str] = mapped_column(String(16), default=NOIR_PLATINUM)
    embed_accent_color: Mapped[str] = mapped_column(String(16), default=NOIR_BORDER)
    message_accent_color: Mapped[str] = mapped_column(String(16), default=NOIR_PLATINUM)

    goodbye_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    goodbye_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    goodbye_message: Mapped[str] = mapped_column(Text, default=DEFAULT_GOODBYE_MESSAGE)
    goodbye_use_embed: Mapped[bool] = mapped_column(Boolean, default=True)
    goodbye_use_card: Mapped[bool] = mapped_column(Boolean, default=False)
    goodbye_bg_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Role Management
    auto_role_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_role_human_ids: Mapped[str] = mapped_column(Text, default="[]")
    auto_role_bot_ids: Mapped[str] = mapped_column(Text, default="[]")
    auto_role_delay_sec: Mapped[int] = mapped_column(Integer, default=0)
    sticky_roles_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    self_assignable_role_ids: Mapped[str] = mapped_column(Text, default="[]")

    # DM Concierge
    welcome_dm_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    welcome_dm_title: Mapped[str] = mapped_column(String(128), default="Surat Penyambutan Resmi")
    welcome_dm_content: Mapped[str] = mapped_column(Text, default=DEFAULT_WELCOME_DM_MESSAGE)
    welcome_dm_use_embed: Mapped[bool] = mapped_column(Boolean, default=False)
    mod_dm_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    reward_dm_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # Moderation & Auto-Mod
    automod_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    anti_spam: Mapped[bool] = mapped_column(Boolean, default=False)
    spam_threshold: Mapped[int] = mapped_column(Integer, default=5)
    anti_link: Mapped[bool] = mapped_column(Boolean, default=False)
    anti_invite: Mapped[bool] = mapped_column(Boolean, default=False)
    anti_caps: Mapped[bool] = mapped_column(Boolean, default=False)
    caps_threshold: Mapped[int] = mapped_column(Integer, default=75)
    anti_mass_mention: Mapped[bool] = mapped_column(Boolean, default=False)
    mention_limit: Mapped[int] = mapped_column(Integer, default=5)
    bad_words_json: Mapped[str] = mapped_column(Text, default="[]")
    automod_regex_json: Mapped[str] = mapped_column(Text, default="[]")
    anti_raid_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    anti_raid_join_limit: Mapped[int] = mapped_column(Integer, default=8)
    anti_raid_window_sec: Mapped[int] = mapped_column(Integer, default=15)
    automod_ignored_channels_json: Mapped[str] = mapped_column(Text, default="[]")
    automod_ignored_roles_json: Mapped[str] = mapped_column(Text, default="[]")
    warn_threshold: Mapped[int] = mapped_column(Integer, default=3)
    warn_action: Mapped[str] = mapped_column(String(16), default="TIMEOUT")
    warn_timeout_minutes: Mapped[int] = mapped_column(Integer, default=30)

    # Audit Logging
    logging_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    msg_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    member_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    mod_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    role_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    channel_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    voice_log_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Leveling & Rank Card
    leveling_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    voice_xp_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    levelup_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    levelup_message: Mapped[str] = mapped_column(Text, default=DEFAULT_LEVELUP_MESSAGE)
    xp_min: Mapped[int] = mapped_column(Integer, default=15)
    xp_max: Mapped[int] = mapped_column(Integer, default=25)
    xp_cooldown_sec: Mapped[int] = mapped_column(Integer, default=45)
    xp_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    rank_bg_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    rank_font_family: Mapped[str] = mapped_column(String(32), default="serif")
    rank_accent_color: Mapped[str] = mapped_column(String(16), default=NOIR_PLATINUM)
    xp_ignored_channels_json: Mapped[str] = mapped_column(Text, default="[]")
    xp_ignored_roles_json: Mapped[str] = mapped_column(Text, default="[]")

    # Economy & Utility
    economy_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    economy_mode: Mapped[str] = mapped_column(String(16), default="GUILD")
    currency_name: Mapped[str] = mapped_column(String(64), default="Koin Vash")
    currency_emoji: Mapped[str] = mapped_column(String(16), default="⚜️")
    daily_amount: Mapped[int] = mapped_column(Integer, default=150)
    starboard_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    starboard_channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    starboard_threshold: Mapped[int] = mapped_column(Integer, default=3)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    role_panels: Mapped[list[RolePanel]] = relationship(
        back_populates="guild", cascade="all, delete-orphan"
    )
    role_rewards: Mapped[list[RoleReward]] = relationship(
        back_populates="guild", cascade="all, delete-orphan"
    )
    custom_commands: Mapped[list[CustomCommand]] = relationship(
        back_populates="guild", cascade="all, delete-orphan"
    )
    social_feeds: Mapped[list[SocialSubscription]] = relationship(
        back_populates="guild", cascade="all, delete-orphan"
    )


class RolePanel(Base):
    __tablename__ = "role_panels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    channel_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    message_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(128))
    description: Mapped[str] = mapped_column(
        Text, default="Pilih lencana kehormatan yang hendak Anda sematkan di kerah jubah Anda."
    )
    ui_type: Mapped[str] = mapped_column(String(16), default="BUTTON")  # EMOJI | BUTTON | DROPDOWN
    mode: Mapped[str] = mapped_column(String(16), default="NORMAL")  # NORMAL | UNIQUE | VERIFY | DROP
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    guild: Mapped[GuildConfig] = relationship(back_populates="role_panels")
    items: Mapped[list[RolePanelItem]] = relationship(
        back_populates="panel", cascade="all, delete-orphan"
    )


class RolePanelItem(Base):
    __tablename__ = "role_panel_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    panel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("role_panels.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[str] = mapped_column(String(32))
    role_name: Mapped[str] = mapped_column(String(128), default="Lencana")
    label: Mapped[str] = mapped_column(String(80))
    emoji: Mapped[str | None] = mapped_column(String(64), nullable=True)
    button_style: Mapped[str] = mapped_column(String(16), default="secondary")
    description: Mapped[str | None] = mapped_column(String(100), nullable=True)

    panel: Mapped[RolePanel] = relationship(back_populates="items")


class MemberStickyRole(Base):
    __tablename__ = "member_sticky_roles"
    __table_args__ = (UniqueConstraint("guild_id", "user_id", name="uq_sticky_guild_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    role_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DMTemplate(Base):
    __tablename__ = "dm_templates"
    __table_args__ = (UniqueConstraint("guild_id", "name", name="uq_dm_template_guild_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(128))
    body: Mapped[str] = mapped_column(Text)
    use_embed: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DMOptOut(Base):
    __tablename__ = "dm_optouts"
    __table_args__ = (UniqueConstraint("user_id", "guild_id", name="uq_dm_optout_user_guild"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    guild_id: Mapped[str] = mapped_column(String(32), default="*")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DMAuditLog(Base):
    __tablename__ = "dm_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    sender_id: Mapped[str] = mapped_column(String(32))
    sender_tag: Mapped[str] = mapped_column(String(128), default="Concierge")
    recipient_id: Mapped[str] = mapped_column(String(32), index=True)
    recipient_tag: Mapped[str] = mapped_column(String(128), default="Tamu")
    content: Mapped[str] = mapped_column(Text)
    use_embed: Mapped[bool] = mapped_column(Boolean, default=True)
    source: Mapped[str] = mapped_column(String(24), default="DISCORD_CMD")  # DISCORD_CMD | WEB_PANEL | SYSTEM
    status: Mapped[str] = mapped_column(String(24), default="SENT")  # SENT | BLOCKED_OPTOUT | RATE_LIMITED | FAILED
    error_detail: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Warning(Base):
    __tablename__ = "warnings"
    __table_args__ = (Index("ix_warning_guild_user", "guild_id", "user_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE")
    )
    user_id: Mapped[str] = mapped_column(String(32))
    moderator_id: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MemberLevel(Base):
    __tablename__ = "member_levels"
    __table_args__ = (
        UniqueConstraint("guild_id", "user_id", name="uq_level_guild_user"),
        Index("ix_level_leaderboard", "guild_id", "total_xp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE")
    )
    user_id: Mapped[str] = mapped_column(String(32))
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    level: Mapped[int] = mapped_column(Integer, default=0)
    total_xp: Mapped[int] = mapped_column(Integer, default=0)
    messages_count: Mapped[int] = mapped_column(Integer, default=0)
    voice_minutes: Mapped[int] = mapped_column(Integer, default=0)
    last_xp_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RoleReward(Base):
    __tablename__ = "role_rewards"
    __table_args__ = (UniqueConstraint("guild_id", "level", name="uq_reward_guild_level"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    level: Mapped[int] = mapped_column(Integer)
    role_id: Mapped[str] = mapped_column(String(32))
    role_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    guild: Mapped[GuildConfig] = relationship(back_populates="role_rewards")


class EconomyAccount(Base):
    __tablename__ = "economy_accounts"
    __table_args__ = (UniqueConstraint("scope_key", "user_id", name="uq_economy_scope_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope_key: Mapped[str] = mapped_column(String(32), index=True)  # guild_id or "GLOBAL"
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    balance: Mapped[int] = mapped_column(Integer, default=100)
    daily_streak: Mapped[int] = mapped_column(Integer, default=0)
    last_daily_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ShopItem(Base):
    __tablename__ = "shop_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text, default="Bingkisan eksklusif dari lemari besi hotel.")
    price: Mapped[int] = mapped_column(Integer, default=250)
    role_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    stock: Mapped[int] = mapped_column(Integer, default=-1)  # -1 = unlimited
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserInventory(Base):
    __tablename__ = "user_inventory"
    __table_args__ = (UniqueConstraint("guild_id", "user_id", "item_id", name="uq_inv_guild_user_item"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(String(32), index=True)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    item_id: Mapped[int] = mapped_column(Integer, ForeignKey("shop_items.id", ondelete="CASCADE"))
    item_name: Mapped[str] = mapped_column(String(80))
    quantity: Mapped[int] = mapped_column(Integer, default=1)


class SocialProfile(Base):
    __tablename__ = "social_profiles"

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    bio: Mapped[str] = mapped_column(
        String(256), default="Tamu kehormatan yang mengapresiasi ketenangan ruang jamuan."
    )
    reputation: Mapped[int] = mapped_column(Integer, default=0)
    last_rep_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    spouse_user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    married_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    afk_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    afk_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomCommand(Base):
    __tablename__ = "custom_commands"
    __table_args__ = (UniqueConstraint("guild_id", "trigger", name="uq_custom_cmd_guild_trigger"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    trigger: Mapped[str] = mapped_column(String(64))
    response: Mapped[str] = mapped_column(Text)
    use_embed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    guild: Mapped[GuildConfig] = relationship(back_populates="custom_commands")


class Reminder(Base):
    __tablename__ = "reminders"
    __table_args__ = (Index("ix_reminder_due", "delivered", "remind_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(32), index=True)
    guild_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    channel_id: Mapped[str] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(Text)
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StarboardEntry(Base):
    __tablename__ = "starboard_entries"
    __table_args__ = (UniqueConstraint("guild_id", "source_message_id", name="uq_star_guild_msg"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    source_message_id: Mapped[str] = mapped_column(String(32))
    starboard_message_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    channel_id: Mapped[str] = mapped_column(String(32))
    author_id: Mapped[str] = mapped_column(String(32))
    star_count: Mapped[int] = mapped_column(Integer, default=0)


class SocialSubscription(Base):
    __tablename__ = "social_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    guild_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("guild_configs.id", ondelete="CASCADE"), index=True
    )
    platform: Mapped[str] = mapped_column(String(16))  # YOUTUBE | TWITCH | REDDIT
    target_handle: Mapped[str] = mapped_column(String(128))
    discord_channel_id: Mapped[str] = mapped_column(String(32))
    custom_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_item_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    guild: Mapped[GuildConfig] = relationship(back_populates="social_feeds")


class RedeemCode(Base):
    __tablename__ = "redeem_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    code_hint: Mapped[str] = mapped_column(String(32))
    duration_days: Mapped[int] = mapped_column(Integer, default=30)  # 0 = Lifetime
    package_label: Mapped[str] = mapped_column(String(64), default="Royal Suite (1 Bulan)")
    status: Mapped[str] = mapped_column(String(16), default="unused", index=True)  # unused | used | revoked
    created_by_user_id: Mapped[str] = mapped_column(String(32))
    redeemed_by_user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    redeemed_guild_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
