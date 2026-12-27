<p align="center">
  <a href="README.md">🇬🇧 English</a> | <strong>🇹🇷 Türkçe</strong>
</p>

# 🎯 SignalDeal

[![CI](https://github.com/emirmertoglu/signaldeal/actions/workflows/ci.yml/badge.svg)](https://github.com/emirmertoglu/signaldeal/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](docker-compose.yml)

**Gürültüyü sustur. Sadece gerçekten ihtiyacın olan fırsatları yakala.**

Telegram'daki indirim kanallarından günde yüzlerce bildirim gelip dikkatini dağıtıyor, FOMO yüzünden gereksiz harcamalar yapıyorsan — ya da kanalları sessize alıp gerçekten ihtiyacın olan ürünün indirimini kaçırıyorsan **SignalDeal** tam sana göre.

SignalDeal, kendi bilgisayarında (veya sunucunda) çalışan açık kaynaklı bir Telegram botudur. Takip ettiğin indirim kanallarını sessizce izler, gelen mesajları seçtiğin yapay zeka modeliyle okur ve **sadece senin listendeki bir ürüne gerçekten uyan bir fırsat düştüğünde** sana bildirim atar.

---

## ✨ Özellikler

- **Akıllı Yapay Zeka Eşleştirmesi & Deterministik Hedef Fiyat:** Listene `Macbook Pro M5 Pro+` (her fırsatta bildir) veya `PS5 Pro < 35.000 TL` / `4K Monitör <= 600$` (yalnızca hedef fiyata ulaşınca bildir) ekleyebilirsin. AI ürün eşleştirme ve nihai ödeme fiyatını çıkarma işini yapar; hedef fiyat karşılaştırması (`fiyat <= hedef`) kod tarafında deterministik çalışır. Mesajda fiyat yoksa veya farklı para birimi varsa fırsat kaçmasın diye `⚠️` uyarı rozetiyle bildirilir. (Varsayılan para birimi `TL`, `.env` üzerinden `DEFAULT_CURRENCY` ile değiştirilebilir.)
- **Kendi Yapay Zekanı Kullan (BYO-AI):** Google Gemini (ücretsiz katman mevcut), OpenAI veya bilgisayarında çalışan tamamen ücretsiz **Ollama** modellerini destekler.
- **Tam Türkçe & İngilizce Desteği (`LANGUAGE=tr` / `en`):** `.env` dosyasındaki tek bir satırla botun tüm menüsü, cevapları ve AI notları Türkçe veya İngilizce olur.
- **Açık ve Gizli Kanal Desteği:** Hem `@kanaladi` hem de gizli kanalların `-100...` ID'si ile çalışır.
- **Akıllı Maliyet Koruması:** Aynı indirim 4 farklı kanalda paylaşılsa bile yapay zekaya sadece 1 kez sorar.
- **Link Çözme & Anlık Stok Doğrulama:** `amzn.to`, `onu.al`, `app.hb.biz` gibi kısa linkleri çözer; bildirim öncesi ürünün stok durumunu (`✅ Stokta` / `⚠️ Tükenmiş Olabilir`) kontrol eder.
- **Fiyat Geçmişi Hafızası:** Yakalanan ürünlerin fiyatlarını (hedef fiyat üstü olanlar dahil) kaydeder; ürün hedef fiyata indiğinde son 30/180 günün en düşük fiyatı veya düşüş yüzdesi bilgilerini bildirime ekler.
- **Acil Alarm (`!acil`) & Susturma Özeti:** `!acil` etiketli ürünlerde tekrarlı uyarı gönderir; `/sustur` sırasında yalnızca hedef filtresinden geçen fırsatları susturma bitiminde veya `/ozet` ile tek mesajda sunar.
- **Pratik Kullanım:** Listeden tek tıkla silme butonları, `/sustur 2s`, `/ozet`, `/gecmis` ve `/test` ile anında deneme.

---

## 🏗️ Nasıl Çalışır?

```mermaid
flowchart LR
    CH["Telegram İndirim Kanalları\n(@açık & gizli)"] --> L["Dinleyici (Telethon)\n(Tekrar & Susturma Kontrolü)"]
    L --> AI["Yapay Zeka Modelin\n(Gemini / OpenAI / Ollama)"]
    AI -->|Gerçek Eşleşme| BOT["Senin Telegram Botun"]
    BOT -->|Anında Bildirim + Buton| YOU((Sen))
```

---

## 🚀 Sıfırdan Adım Adım Kurulum Rehberi (Yazılım Bilmeye Gerek Yok!)

Hiç kodlama bilmesen bile aşağıdaki 6 adımı sırayla takip ederek 5 dakikada kendi botunu kurabilirsin:

### 1. Adım: Docker Kurulumu
Docker, Python veya başka programlar kurmakla uğraşmadan botu tek komutla çalıştırmanı sağlar.
- **Windows / Mac:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) uygulamasını indirip kur ve aç.
- **Ubuntu / Linux:** Terminali açıp şu iki komutu sırayla çalıştır:
  ```bash
  sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 && sudo usermod -aG docker $USER
  newgrp docker
  ```

### 2. Adım: Projeyi İndir
Terminalini (Windows'ta PowerShell veya Komut İstemi, Mac/Linux'ta Terminal) aç ve şu komutları yapıştır:
```bash
git clone https://github.com/emirmertoglu/signaldeal.git
cd signaldeal
cp .env.example .env
```

### 3. Adım: Ayar Dosyasını (`.env`) Doldur
`signaldeal` klasörünün içindeki `.env` dosyasını Not Defteri (veya herhangi bir metin düzenleyici) ile açıp şu bilgileri doldur:

1. **`BOT_TOKEN` (Bildirim Botun):**
   - Telegram'da **`@BotFather`** hesabını ara, `/newbot` yaz ve senden istediği bot adını/kullanıcı adını gir.
   - Sana verdiği uzun şifreyi (token) kopyalayıp `BOT_TOKEN=` karşısına yapıştır.
2. **`TG_API_ID` ve `TG_API_HASH` (Kanalları Okuma İzni):**
   - Tarayıcıda [https://my.telegram.org](https://my.telegram.org) adresine girip telefon numaranla giriş yap.
   - **API development tools** kısmına tıkla, herhangi bir isimle uygulama oluştur.
   - Çıkan `App api_id` ve `App api_hash` değerlerini `.env` dosyasına yapıştır.
3. **`ALLOWED_USER_ID` (Güvenlik — Botu Sadece Sen Yönet):**
   - Telegram'da **`@userinfobot`** hesabına `/start` yaz.
   - Sana gösterdiği `Id` numarasını `ALLOWED_USER_ID=` karşısına yapıştır.
4. **`LANGUAGE` (Dil Seçimi):**
   - Botun tamamen Türkçe olması için `LANGUAGE=tr` yap.
5. **`AI_MODEL` ve `AI_API_KEY` (Yapay Zeka Anahtarı):**
   - **Ücretsiz / Önerilen (Google Gemini):** [Google AI Studio](https://aistudio.google.com/apikey) sayfasından ücretsiz bir API anahtarı oluştur. `AI_MODEL=gemini/gemini-3.5-flash-lite` bırakıp anahtarını `AI_API_KEY=` kısmına yapıştır.
   - **OpenAI:** `AI_MODEL=openai/gpt-4o-mini` yazıp OpenAI anahtarını gir.
   - **Lokal Ollama (Tamamen Ücretsiz & İnternetsiz):** `AI_MODEL=ollama/llama3.2` yaz ve `AI_API_BASE=http://host.docker.internal:11434` satırının başındaki `#` işaretini kaldır.

### 4. Adım: İlk Telegram Girişi (Sadece 1 Kez Yapılır)
Kanalları okuyabilmesi için ilk seferde botu ön planda çalıştırıp Telegram hesabınla giriş yapman gerekir:
```bash
docker compose run --rm signaldeal
```
- Telefon numaranı `+905...` şeklinde yaz, ardından Telegram uygulamana gelen onay kodunu gir.
- Ekranda `Run polling for bot ...` yazısını görünce **`Ctrl + C`** tuşlarına basarak çık. Giriş bilgin `data/` klasörüne kalıcı olarak kaydedildi, bir daha sormayacak!

### 5. Adım: Arka Planda 7/24 Çalıştır
```bash
docker compose up -d
```

### 6. Adım: Botunu Kullanmaya Başla!
Artık Telegram'dan kendi oluşturduğun bota girip:
1. `/baslat` yazarak menüyü gör.
2. `/kanalekle @indirimkanali` ile takip etmek istediğin kanalları ekle (ve o kanalları Telegram'da sessize al!).
3. `/ekle Macbook Pro M5 Pro+` ile ihtiyacını ekle.
4. `/test Apple MacBook Pro M5 Max 36GB harika indirimde!` yazarak yapay zekanın nasıl çalıştığını anında gör!

---

## 📋 Bot Komutları

| Türkçe (`LANGUAGE=tr`) | İngilizce (`LANGUAGE=en`) | Açıklama |
| :--- | :--- | :--- |
| `/baslat` | `/start` | Yardım ve komut listesini göster |
| `/ekle <ürün>` | `/add <item>` | Ürün ekle (isteğe bağlı satır içi hedefle: `/ekle PS5 Pro < 35000 TL`) |
| `/liste` | `/list` | Aktif ihtiyaç listeni ve hedef fiyatlarını gör |
| `/duzenle <id> <metin>` | `/edit <id> <text>` | Mevcut ürünü güncelle (fiyat yazılmazsa mevcut hedef korunur) |
| `/hedef <id> <fiyat\|kaldir>` | `/target <id> <price\|clear>` | Mevcut bir ürünün hedef fiyatını ayarla, güncelle veya kaldır |
| `/sil <id>` | `/remove <id>` | Numarasına göre ürün sil |
| `/kanalekle <@kanal>` | `/addchannel <@ch>` | Açık (`@kanal`) veya gizli (`-100id`) kanal ekle |
| `/kanallar` | `/channels` | Takip edilen kanalları listele |
| `/kanalsil <@kanal>` | `/removechannel <@ch>` | Kanal takibini bırak |
| `/test <metin>` | `/test <text>` | Örnek bir indirim mesajını AI ve hedef fiyat filtresiyle anında test et |
| `/gecmis` | `/history` | Son yakalanan 10 fırsatı gör |
| `/ozet` | `/summary` | Susturma sırasında kaçırılan fırsatları özetle |
| `/sustur <2s>` | `/mute <2h>` | Bildirimleri geçici sustur (`30dk`, `2s`, `1g`) |
| `/duraklat` / `/devam` | `/pause` / `/resume` | Bildirimleri duraklat veya devam ettir |

> **Not:** `LANGUAGE=tr` seçiliyken bile İngilizce komutlar arka planda çalışmaya devam eder.

---

## 🛠️ Güncelleme & Log İzleme

```bash
# Canlı logları izle
docker compose logs -f

# Yeni güncelleme geldiğinde botu yenile
git pull && docker compose up -d --build
```

---

## 📄 Lisans
MIT Lisansı — detaylar için [LICENSE](LICENSE).
