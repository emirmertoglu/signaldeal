from aiogram.types import BotCommand
from . import config
from .target_price import TargetDecision, TargetDecisionStatus, format_price

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "welcome": (
            "🎯 <b>SignalDeal</b> — Mute the noise, catch only what you need.\n\n"
            "<b>Wishlist Commands:</b>\n"
            "• <code>/add &lt;item&gt;</code> — Add a product (e.g. <code>/add Macbook Pro M5 Pro+</code>)\n"
            "• <code>/list</code> — Show your active wishlist\n"
            "• <code>/edit &lt;id&gt; &lt;new text&gt;</code> — Update an existing item\n"
            "• <code>/target &lt;id&gt; &lt;price|clear&gt;</code> — Set or clear a target price\n"
            "• <code>/remove &lt;id&gt;</code> — Remove an item by ID\n\n"
            "<b>Channel Commands:</b>\n"
            "• <code>/addchannel &lt;@channel or -100id&gt;</code> — Monitor a deal channel\n"
            "• <code>/channels</code> — List monitored channels\n"
            "• <code>/removechannel &lt;@channel or -100id&gt;</code> — Stop monitoring a channel\n\n"
            "<b>Smart Tools &amp; Control:</b>\n"
            "• <code>/test &lt;sample deal text&gt;</code> — Test AI matching against your wishlist\n"
            "• <code>/history</code> — Show recent matched deals\n"
            "• <code>/summary</code> — Summarize deals missed while muted\n"
            "• <code>/mute &lt;duration&gt;</code> — Temporarily mute (e.g. <code>30m</code>, <code>2h</code>, <code>1d</code>)\n"
            "• <code>/pause</code> / <code>/resume</code> — Pause or resume notifications"
        ),
        "usage_add": "Usage: <code>/add Macbook Pro M5 Pro+</code> or <code>/add PS5 Pro &lt; 35000 TL</code>",
        "added_wish": "✅ Added <b>#{wish_id}</b>: {query}",
        "added_wish_with_target": "✅ Added <b>#{wish_id}</b>: {query} (🎯 ≤ {target})",
        "empty_wishlist": "📭 Your wishlist is empty. Use <code>/add &lt;item&gt;</code> to add one.",
        "wishlist_header": "📋 <b>Your Active Wishlist:</b>\n",
        "btn_remove_item": "🗑️ Remove #{wish_id}",
        "usage_edit": "Usage: <code>/edit &lt;id&gt; &lt;new text&gt;</code>",
        "updated_wish": "✏️ Updated <b>#{wish_id}</b>: {query}",
        "updated_wish_with_target": "✏️ Updated <b>#{wish_id}</b>: {query} (🎯 ≤ {target})",
        "usage_target": (
            "Usage: <code>/target &lt;id&gt; &lt;price [currency]&gt;</code> "
            "(e.g. <code>/target 1 35000 TL</code>, <code>/target 1 600$</code>, or <code>/target 1 clear</code>)"
        ),
        "target_updated": "🎯 Target price for <b>#{wish_id}</b> set to <b>≤ {target}</b>.",
        "target_cleared": "🔔 Target price cleared for <b>#{wish_id}</b> (will notify on every match).",
        "invalid_inline_target_hint": (
            "⚠️ Invalid inline target price. Use a positive number (e.g. <code>&lt; 35000 TL</code>), "
            "or run <code>/target {wish_id} clear</code> to remove the target."
        ),
        "prompt_edit_wish": (
            "✏️ Send the new text for <b>#{wish_id}</b> (current: <i>{query}</i>).\n"
            "Send <code>/cancel</code> to abort."
        ),
        "edit_cancelled": "❎ Edit cancelled.",
        "usage_remove": "Usage: <code>/remove &lt;id&gt;</code>",
        "removed_wish": "🗑️ Removed <b>#{wish_id}</b> from wishlist.",
        "wish_not_found": "⚠️ Item <b>#{wish_id}</b> not found.",
        "usage_addchannel": "Usage: <code>/addchannel @channelname</code> or <code>/addchannel -1001234567890</code>",
        "added_channel": "📡 Now monitoring <b>{channel}</b>",
        "channel_exists": "ℹ️ Channel is already in your list.",
        "empty_channels": "📭 No channels monitored. Use <code>/addchannel @channel</code>.",
        "channels_header": "📡 <b>Monitored Channels:</b>\n",
        "usage_removechannel": "Usage: <code>/removechannel @channelname</code> or <code>/removechannel -1001234567890</code>",
        "removed_channel": "🔇 Stopped monitoring <b>{channel}</b>",
        "channel_not_found": "⚠️ Channel not found in your list.",
        "paused": "⏸️ Notifications paused. Use <code>/resume</code> when ready.",
        "resumed": "▶️ Notifications resumed!",
        "usage_mute": "Usage: <code>/mute 30m</code>, <code>/mute 2h</code>, or <code>/mute 1d</code>",
        "muted": "🔕 Muted for <b>{duration}</b> (until {until} UTC). Use <code>/resume</code> to unmute early.",
        "empty_history": "📭 No matched deals recorded yet.",
        "history_header": "🕘 <b>Recent Matched Deals:</b>\n",
        "usage_test": "Usage: <code>/test Apple MacBook Pro M5 Max 36GB on sale!</code>",
        "test_no_wishes": "📭 Add at least one item with <code>/add</code> before running <code>/test</code>.",
        "test_checking": "🤖 Evaluating sample message against your wishlist...",
        "test_matched": (
            "✅ <b>MATCH!</b>\n"
            "📌 <b>Matched Need:</b> #{wish_id} — {query}\n"
            "💡 <b>AI Note:</b> {reason}"
        ),
        "test_filtered_by_target": (
            "🚫 <b>FILTERED BY TARGET PRICE</b>\n"
            "📌 <b>Matched Need:</b> #{wish_id} — {query}\n"
            "💰 <b>Price:</b> {price} &gt; <b>Target:</b> {target}\n"
            "💡 <b>AI Note:</b> {reason}"
        ),
        "test_not_matched": "❌ <b>NO MATCH.</b> Your AI filtered this message out.",
        "deal_notification": (
            "🎯 <b>Deal Match Found!</b>\n"
            "📌 <b>Need:</b> {query}\n"
            "📡 <b>Channel:</b> {channel}\n"
            "💡 <b>AI Note:</b> {reason}\n\n"
            "{snippet}\n\n"
            "🔗 <a href='{link}'>Open Message</a>"
        ),
        "deal_notification_no_link": (
            "🎯 <b>Deal Match Found!</b>\n"
            "📌 <b>Need:</b> {query}\n"
            "📡 <b>Channel:</b> {channel}\n"
            "💡 <b>AI Note:</b> {reason}\n\n"
            "{snippet}"
        ),
        "btn_bought_remove": "✅ Bought / Remove from wishlist",
        "cb_removed": "Removed #{wish_id} from wishlist.",
        "cb_already_removed": "Item #{wish_id} was already removed.",
        "stock_in": "✅ In Stock",
        "stock_out": "⚠️ Possibly Out of Stock",
        "price_30d_low": "📉 Lowest in 30 days!",
        "price_180d_low": "🔥 Lowest in 6 months!",
        "price_drop_pct": "⬇️ {pct}% cheaper than last seen",
        "target_hit_badge": "🎯 Target Hit: {price} ≤ {target}",
        "target_price_missing_badge": "⚠️ Price not detected (Target: ≤ {target})",
        "target_currency_mismatch_badge": "⚠️ Currency mismatch: {price} (Target: ≤ {target})",
        "urgent_prefix": "🚨 <b>URGENT DEAL</b>\n",
        "summary_header": "📋 <b>Missed Deals Summary ({count})</b>\n\n",
        "summary_empty": "No missed deals while muted.",
        "summary_item": "• <b>{query}</b> ({channel}) — {reason}",
        "ai_note_language": "English",
    },
    "tr": {
        "welcome": (
            "🎯 <b>SignalDeal</b> — Gürültüyü sustur, sadece ihtiyacını yakala.\n\n"
            "<b>İhtiyaç Listesi Komutları:</b>\n"
            "• <code>/ekle &lt;ürün&gt;</code> — Ürün ekle (ör. <code>/ekle Macbook Pro M5 Pro+</code>)\n"
            "• <code>/liste</code> — Aktif ihtiyaç listeni gör\n"
            "• <code>/duzenle &lt;id&gt; &lt;yeni metin&gt;</code> — Mevcut ürünü güncelle\n"
            "• <code>/hedef &lt;id&gt; &lt;fiyat|kaldir&gt;</code> — Hedef fiyat ayarla veya kaldır\n"
            "• <code>/sil &lt;id&gt;</code> — ID ile ürün sil\n\n"
            "<b>Kanal Komutları:</b>\n"
            "• <code>/kanalekle &lt;@kanal veya -100id&gt;</code> — İndirim kanalı takibe al\n"
            "• <code>/kanallar</code> — Takip edilen kanalları listele\n"
            "• <code>/kanalsil &lt;@kanal veya -100id&gt;</code> — Kanal takibini bırak\n\n"
            "<b>Akıllı Araçlar &amp; Kontrol:</b>\n"
            "• <code>/test &lt;örnek indirim mesajı&gt;</code> — AI eşleştirmesini anında test et\n"
            "• <code>/gecmis</code> — Son yakalanan fırsatları gör\n"
            "• <code>/ozet</code> — Susturma sırasında kaçırılan fırsatları özetle\n"
            "• <code>/sustur &lt;süre&gt;</code> — Geçici sustur (ör. <code>30dk</code>, <code>2s</code>, <code>1g</code>)\n"
            "• <code>/duraklat</code> / <code>/devam</code> — Bildirimleri durdur veya devam ettir"
        ),
        "usage_add": "Kullanım: <code>/ekle Macbook Pro M5 Pro+</code> veya <code>/ekle PS5 Pro &lt; 35000 TL</code>",
        "added_wish": "✅ <b>#{wish_id}</b> eklendi: {query}",
        "added_wish_with_target": "✅ <b>#{wish_id}</b> eklendi: {query} (🎯 ≤ {target})",
        "empty_wishlist": "📭 İhtiyaç listen boş. <code>/ekle &lt;ürün&gt;</code> ile yeni ürün ekleyebilirsin.",
        "wishlist_header": "📋 <b>Aktif İhtiyaç Listen:</b>\n",
        "btn_remove_item": "🗑️ #{wish_id} Sil",
        "usage_edit": "Kullanım: <code>/duzenle &lt;id&gt; &lt;yeni metin&gt;</code>",
        "updated_wish": "✏️ <b>#{wish_id}</b> güncellendi: {query}",
        "updated_wish_with_target": "✏️ <b>#{wish_id}</b> güncellendi: {query} (🎯 ≤ {target})",
        "usage_target": (
            "Kullanım: <code>/hedef &lt;id&gt; &lt;fiyat [para birimi]&gt;</code> "
            "(ör. <code>/hedef 1 35000 TL</code>, <code>/hedef 1 600$</code> veya <code>/hedef 1 kaldir</code>)"
        ),
        "target_updated": "🎯 <b>#{wish_id}</b> için hedef fiyat <b>≤ {target}</b> olarak ayarlandı.",
        "target_cleared": "🔔 <b>#{wish_id}</b> için hedef fiyat kaldırıldı (her eşleşmede bildirim gider).",
        "invalid_inline_target_hint": (
            "⚠️ Geçersiz satır içi hedef fiyat. Pozitif bir sayı yaz (ör. <code>&lt; 35000 TL</code>) "
            "veya hedefi kaldırmak için <code>/hedef {wish_id} kaldir</code> kullan."
        ),
        "prompt_edit_wish": (
            "✏️ <b>#{wish_id}</b> için yeni metni yaz (mevcut: <i>{query}</i>).\n"
            "Vazgeçmek için <code>/iptal</code> yazabilirsin."
        ),
        "edit_cancelled": "❎ Düzenleme iptal edildi.",
        "usage_remove": "Kullanım: <code>/sil &lt;id&gt;</code>",
        "removed_wish": "🗑️ <b>#{wish_id}</b> ihtiyaç listenden silindi.",
        "wish_not_found": "⚠️ <b>#{wish_id}</b> numaralı ürün bulunamadı.",
        "usage_addchannel": "Kullanım: <code>/kanalekle @kanaladi</code> veya <code>/kanalekle -1001234567890</code>",
        "added_channel": "📡 <b>{channel}</b> artık takip ediliyor.",
        "channel_exists": "ℹ️ Bu kanal zaten takip listende.",
        "empty_channels": "📭 Takip edilen kanal yok. <code>/kanalekle @kanal</code> ile ekleyebilirsin.",
        "channels_header": "📡 <b>Takip Edilen Kanallar:</b>\n",
        "usage_removechannel": "Kullanım: <code>/kanalsil @kanaladi</code> veya <code>/kanalsil -1001234567890</code>",
        "removed_channel": "🔇 <b>{channel}</b> takipten çıkarıldı.",
        "channel_not_found": "⚠️ Bu kanal listende bulunamadı.",
        "paused": "⏸️ Bildirimler duraklatıldı. Hazır olduğunda <code>/devam</code> yazabilirsin.",
        "resumed": "▶️ Bildirimler yeniden aktif!",
        "usage_mute": "Kullanım: <code>/sustur 30dk</code>, <code>/sustur 2s</code> veya <code>/sustur 1g</code>",
        "muted": "🔕 <b>{duration}</b> boyunca susturuldu ({until} UTC'ye kadar). Erken açmak için <code>/devam</code> yaz.",
        "empty_history": "📭 Henüz yakalanmış bir fırsat kaydı yok.",
        "history_header": "🕘 <b>Son Yakalanan Fırsatlar:</b>\n",
        "usage_test": "Kullanım: <code>/test Apple MacBook Pro M5 Max 36GB harika indirimde!</code>",
        "test_no_wishes": "📭 <code>/test</code> çalıştırmadan önce <code>/ekle</code> ile en az bir ürün eklemelisin.",
        "test_checking": "🤖 Örnek mesaj ihtiyaç listene göre değerlendiriliyor...",
        "test_matched": (
            "✅ <b>EŞLEŞME BULUNDU!</b>\n"
            "📌 <b>Eşleşen İhtiyaç:</b> #{wish_id} — {query}\n"
            "💡 <b>AI Notu:</b> {reason}"
        ),
        "test_filtered_by_target": (
            "🚫 <b>HEDEF FİYAT ÜSTÜNDE (ELENDİ)</b>\n"
            "📌 <b>Eşleşen İhtiyaç:</b> #{wish_id} — {query}\n"
            "💰 <b>Fiyat:</b> {price} &gt; <b>Hedef:</b> {target}\n"
            "💡 <b>AI Notu:</b> {reason}"
        ),
        "test_not_matched": "❌ <b>EŞLEŞME YOK.</b> AI bu mesajı gürültü olarak eledi.",
        "deal_notification": (
            "🎯 <b>Fırsat Yakalandı!</b>\n"
            "📌 <b>İhtiyaç:</b> {query}\n"
            "📡 <b>Kanal:</b> {channel}\n"
            "💡 <b>AI Notu:</b> {reason}\n\n"
            "{snippet}\n\n"
            "🔗 <a href='{link}'>Mesaja Git</a>"
        ),
        "deal_notification_no_link": (
            "🎯 <b>Fırsat Yakalandı!</b>\n"
            "📌 <b>İhtiyaç:</b> {query}\n"
            "📡 <b>Kanal:</b> {channel}\n"
            "💡 <b>AI Notu:</b> {reason}\n\n"
            "{snippet}"
        ),
        "btn_bought_remove": "✅ Aldım / Listeden Kaldır",
        "cb_removed": "#{wish_id} listeden kaldırıldı.",
        "cb_already_removed": "#{wish_id} zaten silinmiş.",
        "stock_in": "✅ Stokta",
        "stock_out": "⚠️ Tükenmiş Olabilir",
        "price_30d_low": "📉 Son 30 günün en düşüğü!",
        "price_180d_low": "🔥 Son 6 ayın en düşüğü!",
        "price_drop_pct": "⬇️ Öncekinden %{pct} daha ucuz",
        "target_hit_badge": "🎯 Hedef Tuttu: {price} ≤ {target}",
        "target_price_missing_badge": "⚠️ Fiyat tespit edilemedi (Hedef: ≤ {target})",
        "target_currency_mismatch_badge": "⚠️ Farklı para birimi: {price} (Hedef: ≤ {target})",
        "urgent_prefix": "🚨 <b>ACİL FIRSAT</b>\n",
        "summary_header": "📋 <b>Susturma Sırasında Kaçırılan Fırsatlar ({count})</b>\n\n",
        "summary_empty": "Susturma sırasında kaçırılan fırsat yok.",
        "summary_item": "• <b>{query}</b> ({channel}) — {reason}",
        "ai_note_language": "Turkish",
    },
}


def current_language(lang: str | None = None) -> str:
    if lang in TRANSLATIONS:
        return lang
    if config.settings is not None and config.settings.language in TRANSLATIONS:
        return config.settings.language
    return "en"


def t(key: str, lang: str | None = None, **kwargs: object) -> str:
    selected = current_language(lang)
    template = TRANSLATIONS[selected].get(key) or TRANSLATIONS["en"][key]
    return template.format(**kwargs) if kwargs else template


def format_target_badge(decision: TargetDecision, lang: str | None = None) -> str | None:
    """Return a plain localized target-price status/warning badge for notifying decisions."""
    if decision.target_price is None or decision.target_currency is None:
        return None
    selected = current_language(lang)
    target_str = format_price(decision.target_price, decision.target_currency, lang=selected)
    if (
        decision.status is TargetDecisionStatus.TARGET_MET
        and decision.deal_price is not None
        and decision.deal_currency is not None
    ):
        price_str = format_price(decision.deal_price, decision.deal_currency, lang=selected)
        return t("target_hit_badge", lang=selected, price=price_str, target=target_str)
    if decision.status is TargetDecisionStatus.PRICE_MISSING:
        return t("target_price_missing_badge", lang=selected, target=target_str)
    if (
        decision.status is TargetDecisionStatus.CURRENCY_MISMATCH
        and decision.deal_price is not None
        and decision.deal_currency is not None
    ):
        price_str = format_price(decision.deal_price, decision.deal_currency, lang=selected)
        return t(
            "target_currency_mismatch_badge",
            lang=selected,
            price=price_str,
            target=target_str,
        )
    return None


def get_bot_commands(lang: str | None = None) -> list[BotCommand]:
    selected = current_language(lang)
    if selected == "tr":
        return [
            BotCommand(command="baslat", description="Yardım ve komut listesini göster"),
            BotCommand(command="ekle", description="İhtiyaç listene ürün ekle"),
            BotCommand(command="liste", description="Aktif ihtiyaç listeni gör"),
            BotCommand(command="duzenle", description="Mevcut bir ürünü güncelle"),
            BotCommand(command="hedef", description="Ürün için hedef fiyat ayarla veya kaldır"),
            BotCommand(command="sil", description="ID ile ürün sil"),
            BotCommand(command="kanalekle", description="İndirim kanalını takibe al"),
            BotCommand(command="kanallar", description="Takip edilen kanalları listele"),
            BotCommand(command="kanalsil", description="Kanal takibini bırak"),
            BotCommand(command="test", description="Örnek mesajı AI ile test et"),
            BotCommand(command="gecmis", description="Son yakalanan fırsatları gör"),
            BotCommand(command="ozet", description="Susturma sırasında kaçırılan fırsatları özetle"),
            BotCommand(command="sustur", description="Bildirimleri süreli sustur (ör. 2s)"),
            BotCommand(command="duraklat", description="Bildirimleri duraklat"),
            BotCommand(command="devam", description="Bildirimlere devam et"),
        ]
    return [
        BotCommand(command="start", description="Show help and command list"),
        BotCommand(command="add", description="Add a product to your wishlist"),
        BotCommand(command="list", description="Show your active wishlist"),
        BotCommand(command="edit", description="Update an existing wishlist item"),
        BotCommand(command="target", description="Set or clear a target price"),
        BotCommand(command="remove", description="Remove an item by ID"),
        BotCommand(command="addchannel", description="Monitor a deal channel"),
        BotCommand(command="channels", description="List monitored channels"),
        BotCommand(command="removechannel", description="Stop monitoring a channel"),
        BotCommand(command="test", description="Test AI matching on sample text"),
        BotCommand(command="history", description="Show recent matched deals"),
        BotCommand(command="summary", description="Summarize deals missed while muted"),
        BotCommand(command="mute", description="Temporarily mute notifications (e.g. 2h)"),
        BotCommand(command="pause", description="Pause deal notifications"),
        BotCommand(command="resume", description="Resume deal notifications"),
    ]
