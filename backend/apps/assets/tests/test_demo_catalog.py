import math
import re
import unicodedata
from collections import Counter

import pytest

from apps.assets.demo import DEMO_ASSETS
from apps.assets.demo_catalog import CITY_CENTRES, DEMO_CATALOG, DEMO_OWNER_EMAIL

EARTH_RADIUS = 6371008.8
EXACT_LIMIT = 2000
CATEGORY_SLUGS = {
    "ebike",
    "caravan",
    "motorhome",
    "van",
    "pool",
    "barbecue",
    "sports-area",
    "boat",
    "kayak",
    "canoe",
    "ski",
    "other",
}
COASTAL = {"Barcelona", "València", "Málaga", "Palma", "Las Palmas de Gran Canaria"}
COASTAL = COASTAL | {"Alicante"}
# Dónde tiene sentido cada categoría; las que no figuran valen en cualquier ciudad
PLACES_FOR = {
    "boat": COASTAL,
    "kayak": COASTAL,
    "canoe": COASTAL | {"Zaragoza", "Sevilla"},
    "ski": {"Madrid", "Zaragoza"},
}
# Cada ciudad con todas las formas en que se podría nombrar
NAMES = {
    "Madrid": ("madrid",),
    "Barcelona": ("barcelona",),
    "València": ("valencia", "valència"),
    "Zaragoza": ("zaragoza",),
    "Sevilla": ("sevilla",),
    "Málaga": ("malaga",),
    "Murcia": ("murcia",),
    "Palma": ("palma", "mallorca"),
    "Las Palmas de Gran Canaria": ("las palmas", "gran canaria"),
    "Alicante": ("alicante", "alacant"),
}


def plain(text):
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def metres_between(first, second):
    (lat1, lon1), (lat2, lon2) = (
        (math.radians(a), math.radians(b)) for a, b in (first, second)
    )
    haversine = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS * math.asin(math.sqrt(haversine))


def test_the_catalog_has_thirty_listings_three_per_city_in_ten_cities():
    assert len(DEMO_CATALOG) == 30
    assert set(CITY_CENTRES) == set(NAMES)
    assert Counter(entry.city for entry in DEMO_CATALOG) == dict.fromkeys(NAMES, 3)


def test_the_ten_cities_are_the_largest_by_population():
    # Cifras oficiales a 1-1-2025: Alicante es la décima y Bilbao, la undécima
    assert "Alicante" in CITY_CENTRES
    assert "Bilbao" not in CITY_CENTRES


def test_titles_are_unique():
    titles = [entry.title for entry in DEMO_CATALOG]
    assert len(set(titles)) == len(titles)


@pytest.mark.parametrize("entry", DEMO_CATALOG, ids=lambda e: e.title)
def test_the_exact_location_is_fictional_and_within_two_km_of_the_centre(entry):
    distance = metres_between(
        CITY_CENTRES[entry.city], (entry.latitude, entry.longitude)
    )

    assert distance < EXACT_LIMIT


@pytest.mark.parametrize("entry", DEMO_CATALOG, ids=lambda e: e.title)
def test_no_text_names_any_city(entry):
    text = plain(f"{entry.title} {entry.description}")
    for city, names in NAMES.items():
        for name in names:
            assert re.search(rf"\b{name}\b", text) is None, (city, entry.title)


@pytest.mark.parametrize("entry", DEMO_CATALOG, ids=lambda e: e.title)
def test_the_category_fits_the_city(entry):
    assert entry.category_slug in CATEGORY_SLUGS
    allowed = PLACES_FOR.get(entry.category_slug)
    assert allowed is None or entry.city in allowed


def test_the_values_are_the_ones_the_service_accepts():
    for entry in DEMO_CATALOG:
        assert entry.privacy_radius in {500, 1000, 2000}
        assert re.fullmatch(r"\d+\.\d{2}", entry.price)
        assert entry.price_unit in {"hour", "day", "week", "month"}
        assert entry.description.strip() and entry.title.strip()


def test_the_existing_listings_are_kept_but_for_the_barbecue_that_is_renamed():
    existing = {demo.title: demo for demo in DEMO_ASSETS}
    catalog = {entry.title: entry for entry in DEMO_CATALOG}

    kept = set(existing) & set(catalog)

    assert len(kept) == 24
    assert set(existing) - kept == {"Barbacoa de obra con mesa"}
    for title in kept:
        assert catalog[title].category_slug == existing[title].category_slug
        assert catalog[title].price == existing[title].price
    # Cambia el texto del que estaba pausado, que ahora se muestra, y el de la piscina
    changed = {t for t in kept if catalog[t].description != existing[t].description}
    assert changed == {"Piscina infantil con toldo", "Piscina con zona de césped"}
    assert "paus" not in catalog["Piscina infantil con toldo"].description


def test_twenty_two_of_the_existing_listings_leave_valencia():
    existing = {demo.title for demo in DEMO_ASSETS}
    elsewhere = [
        e for e in DEMO_CATALOG if e.title in existing and e.city != "València"
    ]

    assert len(elsewhere) == 22
    # Las cinco nuevas y la barbacoa, que cambió de título
    assert sum(1 for e in DEMO_CATALOG if e.title not in existing) == 6


def test_the_owner_is_the_demo_account_of_the_platform_domain():
    assert DEMO_OWNER_EMAIL == "demo@rentradar.es"


def test_every_listing_but_four_has_one_photo_of_its_own():
    named = [name for entry in DEMO_CATALOG for name in entry.photos]

    assert len(named) == len(set(named)) == 26
    assert all(re.fullmatch(r"[a-z0-9-]+\.jpg", name) for name in named)
    assert all(len(entry.photos) <= 1 for entry in DEMO_CATALOG)
    assert {entry.title for entry in DEMO_CATALOG if not entry.photos} == {
        "Bicicleta eléctrica de montaña",
        "Furgoneta de nueve plazas para grupos",
        "Carpa de eventos de tres por seis",
        "Piscina infantil con toldo",
    }
