import pytest
from src.url_resolver import ResolvedLink, extract_asin, extract_urls, resolve_first_product_link


def test_fiyatz_amazon_and_whatsapp_filtering() -> None:
    msg = (
        "Colgate Üçlü Etki Diş Macunu 150 ml\n"
        "🔗FIRSATA GİT! (https://www.amazon.com.tr/dp/B086DT8JQX?tag=firsatztg-21&smid=A1UNQM1SR2CHM&th=1&psc=1)\n"
        "📲 [WhatsApp Kanalımıza Davetlisiniz](https://whatsapp.com/channel/0029VaKo1cbKbYMOf36ruA0v)"
    )
    urls = extract_urls(msg)
    assert len(urls) == 2
    assert extract_asin(urls[0]) == "B086DT8JQX"
    link = ResolvedLink(original_url=urls[0], resolved_url=urls[0], asin="B086DT8JQX")
    assert link.clean_url == "https://www.amazon.com.tr/dp/B086DT8JQX"


def test_fiyatz_amazon_depo_preserves_smid() -> None:
    url = "https://www.amazon.com.tr/dp/B0H2FGPVK1?smid=A215JX4S9CANSO&th=1&psc=1&tag=firsatztg-21"
    asin = extract_asin(url)
    assert asin == "B0H2FGPVK1"
    link = ResolvedLink(original_url=url, resolved_url=url, asin=asin)
    assert link.clean_url == "https://www.amazon.com.tr/dp/B0H2FGPVK1?smid=A215JX4S9CANSO"


@pytest.mark.asyncio
async def test_amazonozel_skips_google_search() -> None:
    msg = (
        "👉 FIRSATA GİT  (https://www.amazon.com.tr/dp/B084CTRZ8H?tag=ozelfirsat-38063-21&smid=A1UNQM1SR2CHM&th=1&psc=1)\n"
        "🛍️Amazon tanıtım @ozelfirsat GOOGLE 🔍 (https://www.google.com/search?q=Glade)"
    )
    resolved = await resolve_first_product_link(msg)
    assert resolved is not None
    assert resolved.asin == "B084CTRZ8H"
    assert resolved.clean_url == "https://www.amazon.com.tr/dp/B084CTRZ8H"


@pytest.mark.asyncio
async def test_hidden_entity_url_extraction() -> None:
    msg = "Fırsat ürünü kaçırmayın!"
    resolved = await resolve_first_product_link(
        msg,
        extra_urls=[
            "https://whatsapp.com/channel/123",
            "https://www.amazon.com.tr/dp/B08NW5N5P4?tag=test-21",
        ],
    )
    assert resolved is not None
    assert resolved.asin == "B08NW5N5P4"
    assert resolved.clean_url == "https://www.amazon.com.tr/dp/B08NW5N5P4"
