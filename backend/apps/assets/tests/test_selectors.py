import dataclasses
from datetime import timedelta
from decimal import Decimal
from functools import partial
from uuid import UUID

import pytest
from django.contrib.gis.geos import Point
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.assets.filters import Filters, parse_filters
from apps.assets.models import Asset
from apps.assets.selectors import (
    AccessLevel,
    AssetAccess,
    asset_access,
    contactable_asset,
    lock_asset_row,
    owned_asset_exists,
    visible_assets_in_zone,
)
from apps.assets.services import create_asset, update_asset
from apps.assets.tests.conftest import NOW
from apps.assets.zone import Zone
from apps.categories.models import Category
from apps.photos.models import Photo
from apps.users.models import User

LIMIT = 200
# Desplazamiento fijo de la exacta respecto a la pública en los bienes de este módulo
EXACT_LATITUDE_OFFSET = 0.004
EXACT_LONGITUDE_OFFSET = 0.003
COORDINATE_TOLERANCE = 1e-9
WHITELIST = {
    "public_id",
    "title",
    "category__slug",
    "category__name",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
    "latitude",
    "longitude",
    "photo_id",
}
# Posiciones asimétricas: latitud y longitud con valores y signos distintos
MADRID_PUBLIC = (40.4157, -3.7052)
VALENCIA_PUBLIC = (39.4699, -0.3763)
INSIDE = (39.45, -0.35)


def zone_of(south, west, north, east):
    return Zone(*(Decimal(value) for value in (south, west, north, east)))


VALENCIA_ZONE = zone_of("39.4", "-0.4", "39.5", "-0.3")
MADRID_ZONE = zone_of("40.3", "-3.8", "40.5", "-3.6")


@pytest.fixture
def visible_asset(make_asset):
    # Recibe la ubicación pública; la exacta queda desplazada para poder distinguirlas
    def build(latitude, longitude, **overrides):
        fields = {
            "public_location": Point(longitude, latitude, srid=4326),
            "exact_location": Point(
                longitude + EXACT_LONGITUDE_OFFSET,
                latitude + EXACT_LATITUDE_OFFSET,
                srid=4326,
            ),
            "status": "active",
            **overrides,
        }
        asset = make_asset(**fields)
        asset.save()
        return asset

    return build


def select(zone, limit=LIMIT):
    return visible_assets_in_zone(zone=zone, limit=limit)


def public_ids_of(zone, limit=LIMIT):
    rows, _ = select(zone, limit)
    return [row["public_id"] for row in rows]


def captured_queries(zone, limit=LIMIT):
    with CaptureQueriesContext(connection) as context:
        select(zone, limit)
    return [query["sql"] for query in context.captured_queries]


def captured_sql(zone, limit=LIMIT):
    queries = captured_queries(zone, limit)
    assert len(queries) == 1
    return queries[0]


def top_level_index(sql, keyword):
    # La subconsulta de la primera foto lleva sus propios FROM, WHERE y ORDER BY
    depth = 0
    for position, character in enumerate(sql):
        depth += (character == "(") - (character == ")")
        if depth == 0 and sql.startswith(keyword, position):
            return position
    raise ValueError(keyword)


def first_photo_subquery(sql):
    start = sql.index("(SELECT ")
    depth = 0
    for position in range(start, len(sql)):
        depth += (sql[position] == "(") - (sql[position] == ")")
        if depth == 0:
            return sql[start : position + 1]
    raise ValueError(sql)


def select_clause(sql):
    # Sin la subconsulta de la primera foto, que correlaciona por el id del bien
    clause = sql[: top_level_index(sql, " FROM ")]
    return clause.replace(first_photo_subquery(clause), "")


def where_clause(sql):
    return sql[top_level_index(sql, " WHERE ") : top_level_index(sql, " ORDER BY ")]


# --- Dentro y fuera de la zona -------------------------------------------------


def test_an_active_asset_inside_the_zone_is_returned_and_one_outside_is_not(
    visible_asset,
):
    inside = visible_asset(*INSIDE)
    visible_asset(41.0, -0.35)
    visible_asset(39.45, 2.0)

    rows, incomplete = select(VALENCIA_ZONE)

    assert [row["public_id"] for row in rows] == [inside.public_id]
    assert incomplete is False


def test_an_empty_database_returns_no_rows_and_is_not_incomplete(db):
    assert select(VALENCIA_ZONE) == ([], False)


EDGES_INSIDE = [
    pytest.param(39.4, -0.35, id="south_edge"),
    pytest.param(39.5, -0.35, id="north_edge"),
    pytest.param(39.45, -0.4, id="west_edge"),
    pytest.param(39.45, -0.3, id="east_edge"),
]
JUST_OUTSIDE_EDGES = [
    pytest.param(39.399999, -0.35, id="below_the_south_edge"),
    pytest.param(39.500001, -0.35, id="above_the_north_edge"),
    pytest.param(39.45, -0.400001, id="west_of_the_west_edge"),
    pytest.param(39.45, -0.299999, id="east_of_the_east_edge"),
]


@pytest.mark.parametrize(("latitude", "longitude"), EDGES_INSIDE)
def test_an_asset_exactly_on_an_edge_of_the_zone_is_returned(
    visible_asset, latitude, longitude
):
    asset = visible_asset(latitude, longitude)

    assert public_ids_of(VALENCIA_ZONE) == [asset.public_id]


@pytest.mark.parametrize(("latitude", "longitude"), JUST_OUTSIDE_EDGES)
def test_an_asset_one_millionth_of_a_degree_outside_an_edge_is_not_returned(
    visible_asset, latitude, longitude
):
    visible_asset(latitude, longitude)

    assert select(VALENCIA_ZONE) == ([], False)


def test_a_zone_with_zero_height_returns_the_assets_on_that_latitude(visible_asset):
    first = visible_asset(39.4, -0.38)
    second = visible_asset(39.4, -0.32)
    visible_asset(39.45, -0.35)
    flat = zone_of("39.4", "-0.4", "39.4", "-0.3")

    assert set(public_ids_of(flat)) == {first.public_id, second.public_id}


def test_a_zone_with_zero_width_returns_the_assets_on_that_longitude(visible_asset):
    first = visible_asset(39.42, -0.35)
    second = visible_asset(39.48, -0.35)
    visible_asset(39.45, -0.32)
    narrow = zone_of("39.4", "-0.35", "39.5", "-0.35")

    assert set(public_ids_of(narrow)) == {first.public_id, second.public_id}


def test_a_zone_of_a_single_point_returns_only_the_assets_at_that_point(visible_asset):
    at_the_point = visible_asset(39.4, -0.35)
    visible_asset(39.4, -0.34)
    visible_asset(39.41, -0.35)
    point = zone_of("39.4", "-0.35", "39.4", "-0.35")

    assert public_ids_of(point) == [at_the_point.public_id]


def test_limits_with_trailing_zeros_give_the_same_result(visible_asset):
    on_the_edge = visible_asset(39.4, -0.4)
    inside = visible_asset(*INSIDE)
    with_zeros = zone_of("39.40", "-0.40", "39.50", "-0.30")

    assert select(with_zeros) == select(VALENCIA_ZONE)
    assert set(public_ids_of(with_zeros)) == {on_the_edge.public_id, inside.public_id}


def test_the_selector_leaves_the_zone_unchanged(visible_asset):
    visible_asset(*INSIDE)
    zone = zone_of("39.40", "-0.40", "39.50", "-0.30")
    before = dataclasses.replace(zone)

    select(zone)

    assert zone == before
    assert [str(value) for value in dataclasses.astuple(zone)] == [
        "39.40",
        "-0.40",
        "39.50",
        "-0.30",
    ]


# --- Qué bienes son visibles ---------------------------------------------------


def test_a_paused_asset_is_not_returned_even_if_its_owner_is_active(visible_asset):
    visible_asset(*INSIDE, status="paused")

    assert select(VALENCIA_ZONE) == ([], False)


def test_an_active_asset_of_an_owner_with_a_deactivated_account_is_not_returned(
    visible_asset,
):
    gone = User.objects.create(email="gone@correo.es", is_active=False)
    visible_asset(*INSIDE, owner=gone)

    assert select(VALENCIA_ZONE) == ([], False)


def test_assets_of_several_owners_are_returned_together(visible_asset):
    other = User.objects.create(email="other@correo.es")
    mine = visible_asset(39.42, -0.35, created_at=NOW)
    theirs = visible_asset(39.48, -0.35, owner=other, created_at=NOW - timedelta(1))

    assert public_ids_of(VALENCIA_ZONE) == [mine.public_id, theirs.public_id]


def test_each_row_carries_the_slug_and_name_of_its_own_category(visible_asset):
    pool = Category.objects.get(slug="pool")
    kayak = Category.objects.get(slug="kayak")
    in_the_pool = visible_asset(39.42, -0.35, category=pool, created_at=NOW)
    in_the_kayak = visible_asset(
        39.48, -0.35, category=kayak, created_at=NOW - timedelta(1)
    )

    rows, _ = select(VALENCIA_ZONE)

    assert [
        (row["public_id"], row["category__slug"], row["category__name"]) for row in rows
    ] == [
        (in_the_pool.public_id, "pool", pool.name),
        (in_the_kayak.public_id, "kayak", kayak.name),
    ]


# --- Exacta y pública en lados opuestos de un borde ----------------------------


def test_an_asset_whose_public_location_is_inside_and_exact_outside_is_returned(
    visible_asset,
):
    asset = visible_asset(
        39.401,
        -0.35,
        exact_location=Point(-0.35, 39.399, srid=4326),
    )

    assert public_ids_of(VALENCIA_ZONE) == [asset.public_id]


def test_an_asset_whose_public_location_is_outside_and_exact_inside_is_not_returned(
    visible_asset,
):
    visible_asset(
        39.399,
        -0.35,
        exact_location=Point(-0.35, 39.401, srid=4326),
    )

    assert select(VALENCIA_ZONE) == ([], False)


# --- Privacidad de lo devuelto -------------------------------------------------


def test_a_row_has_exactly_the_whitelisted_keys(visible_asset):
    visible_asset(*MADRID_PUBLIC)

    rows, _ = select(MADRID_ZONE)

    assert len(rows) == 1
    assert set(rows[0]) == WHITELIST
    assert list(rows[0]).count("latitude") == 1


def test_a_row_has_the_values_and_types_of_the_asset(visible_asset, category):
    asset = visible_asset(*MADRID_PUBLIC)

    (row,), _ = select(MADRID_ZONE)

    assert isinstance(row["public_id"], UUID)
    assert isinstance(row["price"], Decimal)
    assert isinstance(row["latitude"], float)
    assert isinstance(row["longitude"], float)
    assert {
        key: row[key] for key in WHITELIST - {"latitude", "longitude", "photo_id"}
    } == {
        "public_id": asset.public_id,
        "title": "Taladro",
        "category__slug": category.slug,
        "category__name": category.name,
        "price": Decimal("12.34"),
        "currency": "EUR",
        "price_unit": "day",
        "privacy_radius": 1000,
    }


def test_the_coordinates_are_the_public_ones_and_not_the_exact_ones(visible_asset):
    asset = visible_asset(*MADRID_PUBLIC)

    (row,), _ = select(MADRID_ZONE)

    assert abs(row["latitude"] - asset.public_location.y) < COORDINATE_TOLERANCE
    assert abs(row["longitude"] - asset.public_location.x) < COORDINATE_TOLERANCE
    assert row["latitude"] == pytest.approx(MADRID_PUBLIC[0], abs=COORDINATE_TOLERANCE)
    assert row["longitude"] == pytest.approx(MADRID_PUBLIC[1], abs=COORDINATE_TOLERANCE)
    assert (
        abs(row["latitude"] - asset.exact_location.y)
        >= EXACT_LATITUDE_OFFSET - COORDINATE_TOLERANCE
    )
    assert (
        abs(row["longitude"] - asset.exact_location.x)
        >= EXACT_LONGITUDE_OFFSET - COORDINATE_TOLERANCE
    )


def test_each_row_carries_its_own_coordinates_without_crossing_the_axes(
    visible_asset,
):
    madrid = visible_asset(*MADRID_PUBLIC, created_at=NOW)
    valencia = visible_asset(*VALENCIA_PUBLIC, created_at=NOW - timedelta(1))
    spain = zone_of("39", "-4", "41", "0")

    rows, _ = select(spain)

    found = {row["public_id"]: (row["latitude"], row["longitude"]) for row in rows}
    assert set(found) == {madrid.public_id, valencia.public_id}
    assert found[madrid.public_id] == pytest.approx(
        MADRID_PUBLIC, abs=COORDINATE_TOLERANCE
    )
    assert found[valencia.public_id] == pytest.approx(
        VALENCIA_PUBLIC, abs=COORDINATE_TOLERANCE
    )


# --- Coherencia con el servicio ------------------------------------------------


@pytest.mark.parametrize("radius", [500, 1000, 2000])
def test_the_coordinates_of_the_selector_match_what_the_service_stored(
    creation_arguments, radius
):
    # Comprueba que servicio y selector hablan de la misma columna, no la privacidad
    created = create_asset(**creation_arguments, privacy_radius=radius)
    update_asset(now=NOW + timedelta(hours=1), asset_id=created.pk, status="active")
    stored = Asset.objects.get(pk=created.pk).public_location

    (row,), _ = select(MADRID_ZONE)

    assert row["public_id"] == created.public_id
    assert abs(row["latitude"] - stored.y) < COORDINATE_TOLERANCE
    assert abs(row["longitude"] - stored.x) < COORDINATE_TOLERANCE


# --- Orden y límite ------------------------------------------------------------


def test_the_assets_come_newest_first(visible_asset):
    middle = visible_asset(*MADRID_PUBLIC, created_at=NOW - timedelta(minutes=5))
    newest = visible_asset(*MADRID_PUBLIC, created_at=NOW)
    oldest = visible_asset(*MADRID_PUBLIC, created_at=NOW - timedelta(minutes=9))

    assert public_ids_of(MADRID_ZONE) == [
        newest.public_id,
        middle.public_id,
        oldest.public_id,
    ]


def test_with_the_same_creation_instant_the_higher_id_comes_first(visible_asset):
    first = visible_asset(*MADRID_PUBLIC, created_at=NOW)
    second = visible_asset(*MADRID_PUBLIC, created_at=NOW)
    third = visible_asset(*MADRID_PUBLIC, created_at=NOW)
    assert first.pk < second.pk < third.pk

    assert public_ids_of(MADRID_ZONE) == [
        third.public_id,
        second.public_id,
        first.public_id,
    ]


@pytest.mark.parametrize(
    ("created", "limit", "returned", "incomplete"),
    [
        pytest.param(5, 3, 3, True, id="more_than_the_limit"),
        pytest.param(3, 3, 3, False, id="exactly_the_limit"),
        pytest.param(2, 3, 2, False, id="fewer_than_the_limit"),
        pytest.param(1, 1, 1, False, id="one_with_a_limit_of_one"),
        pytest.param(2, 1, 1, True, id="two_with_a_limit_of_one"),
    ],
)
def test_the_limit_keeps_the_newest_assets_and_reports_whether_more_exist(
    visible_asset, created, limit, returned, incomplete
):
    assets = [
        visible_asset(*MADRID_PUBLIC, created_at=NOW - timedelta(minutes=minutes))
        for minutes in range(created)
    ]

    rows, reported = select(MADRID_ZONE, limit)

    assert [row["public_id"] for row in rows] == [
        asset.public_id for asset in assets[:returned]
    ]
    assert reported is incomplete


def test_a_limit_of_zero_returns_nothing_and_reports_that_assets_exist(
    visible_asset,
):
    visible_asset(*MADRID_PUBLIC)

    assert select(MADRID_ZONE, 0) == ([], True)


def test_a_limit_of_zero_without_assets_is_not_incomplete(db):
    assert select(MADRID_ZONE, 0) == ([], False)


def bulk_visible_assets(make_asset, count):
    # created_at distinto por bien: el más reciente es el primero de la lista
    assets = [
        make_asset(status="active", created_at=NOW - timedelta(minutes=minutes))
        for minutes in range(count)
    ]
    Asset.objects.bulk_create(assets)
    return assets


def test_two_hundred_and_one_visible_assets_give_two_hundred_rows_and_incomplete(
    make_asset,
):
    assets = bulk_visible_assets(make_asset, LIMIT + 1)

    rows, incomplete = select(MADRID_ZONE, LIMIT)

    assert [row["public_id"] for row in rows] == [
        asset.public_id for asset in assets[:LIMIT]
    ]
    assert incomplete is True


def test_two_hundred_visible_assets_give_two_hundred_rows_and_are_complete(
    make_asset,
):
    assets = bulk_visible_assets(make_asset, LIMIT)

    rows, incomplete = select(MADRID_ZONE, LIMIT)

    assert [row["public_id"] for row in rows] == [asset.public_id for asset in assets]
    assert incomplete is False


# --- SQL capturado -------------------------------------------------------------


@pytest.fixture
def one_visible_asset(visible_asset):
    return visible_asset(*MADRID_PUBLIC)


def test_the_selector_runs_exactly_one_query(one_visible_asset):
    assert len(captured_queries(MADRID_ZONE)) == 1


def test_the_query_is_a_select_with_a_limit_one_above_the_requested_one(
    one_visible_asset,
):
    sql = captured_sql(MADRID_ZONE, LIMIT)

    assert sql.lstrip().startswith("SELECT")
    assert sql.endswith("LIMIT 201")


def test_the_query_does_not_count(one_visible_asset):
    assert "COUNT(" not in captured_sql(MADRID_ZONE).upper()


def test_the_exact_location_appears_nowhere_in_the_query(one_visible_asset):
    assert "exact_location" not in captured_sql(MADRID_ZONE)


def test_the_select_clause_has_no_user_or_owner_columns(one_visible_asset):
    selected = select_clause(captured_sql(MADRID_ZONE))

    assert "users_user" not in selected
    assert "owner" not in selected


@pytest.mark.parametrize(
    "column",
    [
        pytest.param('"assets_asset"."id"', id="id"),
        pytest.param('"assets_asset"."description"', id="description"),
        pytest.param('"assets_asset"."status"', id="status"),
        pytest.param('"assets_asset"."created_at"', id="created_at"),
        pytest.param('"assets_asset"."updated_at"', id="updated_at"),
        pytest.param('"categories_category"."id"', id="category_id"),
    ],
)
def test_the_select_clause_has_no_columns_outside_the_whitelist(
    one_visible_asset, column
):
    assert column not in select_clause(captured_sql(MADRID_ZONE))


def test_the_where_clause_filters_by_the_public_location_in_both_axes(
    one_visible_asset,
):
    where = where_clause(captured_sql(MADRID_ZONE))

    assert "ST_X(" in where
    assert "ST_Y(" in where
    assert "public_location" in where
    assert where.count("BETWEEN") == 2
    assert "is_active" in where


# --- Filtros de categoría y de título ------------------------------------------

COMBINING_ACUTE = chr(0x301)
HOW_MANY_NEWER_ASSETS_DO_NOT_MATCH = 100
# Tablas y columnas que ninguna consulta con filtros debe pedir
COLUMNS_OUTSIDE_THE_WHITELIST_WITH_FILTERS = [
    ("assets_asset", "title_folded"),
    ("assets_asset", "id"),
    ("assets_asset", "description"),
    ("assets_asset", "status"),
    ("assets_asset", "created_at"),
    ("assets_asset", "updated_at"),
    ("categories_category", "id"),
]


def filters_of(*, category=None, text=None):
    # El texto pasa por el parseo real: la columna y el fragmento se pliegan juntos
    params = {}
    if category is not None:
        params["category"] = [category]
    if text is not None:
        params["q"] = [text]
    filters = parse_filters(params)
    assert isinstance(filters, Filters)
    return filters


SKI_AND_ESQUI = filters_of(category="ski", text="esqui")


def select_filtered(zone, filters, limit=LIMIT):
    return visible_assets_in_zone(zone=zone, limit=limit, filters=filters)


def public_ids_filtered(zone, filters):
    rows, _ = select_filtered(zone, filters)
    return [row["public_id"] for row in rows]


def titles_filtered(zone, filters):
    rows, _ = select_filtered(zone, filters)
    return {row["title"] for row in rows}


def captured_filtered_queries(zone, filters):
    with CaptureQueriesContext(connection) as context:
        select_filtered(zone, filters)
    return [query["sql"] for query in context.captured_queries]


def captured_filtered_sql(zone, filters):
    queries = captured_filtered_queries(zone, filters)
    assert len(queries) == 1
    return queries[0]


def bulk_titled_assets(make_asset, titles):
    # La lista de títulos va del bien más reciente al más antiguo
    assets = [
        make_asset(
            status="active", title=title, created_at=NOW - timedelta(minutes=minutes)
        )
        for minutes, title in enumerate(titles)
    ]
    Asset.objects.bulk_create(assets)
    return assets


def test_a_paused_asset_is_not_returned_with_a_matching_filter(
    visible_asset, ski_category
):
    shown = visible_asset(*MADRID_PUBLIC, title="Esqui de pista", category=ski_category)
    visible_asset(
        *MADRID_PUBLIC, title="Esqui de fondo", category=ski_category, status="paused"
    )

    assert public_ids_filtered(MADRID_ZONE, SKI_AND_ESQUI) == [shown.public_id]


def test_an_asset_of_a_deactivated_account_is_not_returned_with_a_matching_filter(
    visible_asset, ski_category
):
    gone = User.objects.create(email="gone@correo.es", is_active=False)
    shown = visible_asset(*MADRID_PUBLIC, title="Esqui de pista", category=ski_category)
    visible_asset(
        *MADRID_PUBLIC, title="Esqui de fondo", category=ski_category, owner=gone
    )

    assert public_ids_filtered(MADRID_ZONE, SKI_AND_ESQUI) == [shown.public_id]


def test_a_text_and_category_match_outside_the_zone_is_not_returned(
    visible_asset, ski_category
):
    inside = visible_asset(
        *MADRID_PUBLIC, title="Esqui de pista", category=ski_category
    )
    visible_asset(*VALENCIA_PUBLIC, title="Esqui lejano", category=ski_category)

    assert public_ids_filtered(MADRID_ZONE, SKI_AND_ESQUI) == [inside.public_id]


def test_the_category_filter_returns_only_that_category(visible_asset, ski_category):
    skis = visible_asset(*MADRID_PUBLIC, title="Esqui de pista", category=ski_category)
    visible_asset(*MADRID_PUBLIC, title="Taladro")

    assert public_ids_filtered(MADRID_ZONE, filters_of(category="ski")) == [
        skis.public_id
    ]


def test_category_and_text_return_only_the_assets_that_meet_both(
    visible_asset, ski_category
):
    both = visible_asset(*MADRID_PUBLIC, title="Esqui de pista", category=ski_category)
    visible_asset(*MADRID_PUBLIC, title="Casco rojo", category=ski_category)
    visible_asset(*MADRID_PUBLIC, title="Esqui acuatico")
    visible_asset(*MADRID_PUBLIC, title="Taladro")

    assert public_ids_filtered(MADRID_ZONE, SKI_AND_ESQUI) == [both.public_id]


def test_a_well_formed_unknown_category_returns_nothing_and_is_complete(
    visible_asset,
):
    visible_asset(*MADRID_PUBLIC, title="Taladro")

    unknown = filters_of(category="no-such-category")

    assert select_filtered(MADRID_ZONE, unknown) == ([], False)


@pytest.mark.parametrize(
    ("text", "literal_title", "decoy_title"),
    [
        pytest.param("%", "Oferta 50% descuento", "Oferta sin descuento", id="percent"),
        pytest.param("a_c", "Pieza a_c nueva", "Pieza abc nueva", id="underscore"),
        pytest.param("a\\b", "Ruta a\\b larga", "Ruta ab larga", id="backslash"),
        pytest.param(".*", "Cable .* largo", "Cable corto", id="dot-star"),
        pytest.param("d'agua", "Garrafa d'agua", "Garrafa de agua", id="quote"),
    ],
)
def test_the_wildcards_and_quotes_of_the_text_are_literal(
    visible_asset, text, literal_title, decoy_title
):
    literal = visible_asset(*MADRID_PUBLIC, title=literal_title)
    visible_asset(*MADRID_PUBLIC, title=decoy_title)

    assert public_ids_filtered(MADRID_ZONE, filters_of(text=text)) == [
        literal.public_id
    ]


@pytest.mark.parametrize(
    "texts",
    [
        pytest.param(("percusion",), id="description"),
        pytest.param(("vidal",), id="owner-email"),
        # La pública y la exacta, desplazada de ella en este módulo
        pytest.param(("40.4157", "40.4197"), id="coordinate"),
        pytest.param(("piscina",), id="category-name"),
    ],
)
def test_the_text_is_searched_only_in_the_title(visible_asset, texts):
    owner = User.objects.create(email="marta.vidal@correo.es")
    asset = visible_asset(
        *MADRID_PUBLIC,
        title="Taladro",
        owner=owner,
        description="Equipo de percusion con maletin",
    )
    assert public_ids_filtered(MADRID_ZONE, filters_of(text="taladro")) == [
        asset.public_id
    ]

    for text in texts:
        assert select_filtered(MADRID_ZONE, filters_of(text=text)) == ([], False)


def test_a_text_of_only_combining_characters_does_not_return_every_asset(
    visible_asset,
):
    visible_asset(*MADRID_PUBLIC, title="Esquí de pista")
    visible_asset(*MADRID_PUBLIC, title="Taladro")

    only_a_mark = filters_of(text=COMBINING_ACUTE)

    assert select_filtered(MADRID_ZONE, only_a_mark) == ([], False)


@pytest.mark.parametrize(
    ("titles", "text", "expected"),
    [
        pytest.param(
            ["Esquí de pista", "Taladro"],
            "esqui",
            {"Esquí de pista"},
            id="esqui-finds-accented-title",
        ),
        pytest.param(
            ["Esqui de fondo", "Taladro"],
            "ESQUÍ",
            {"Esqui de fondo"},
            id="upper-accented-text-finds-plain-title",
        ),
        pytest.param(
            ["bicicleta de paseo", "Taladro"],
            "BICI",
            {"bicicleta de paseo"},
            id="upper-bici-finds-lowercase-title",
        ),
        pytest.param(
            ["Casco rojo", "Un casco rojo", "Rojo casco", "Taladro"],
            "casco",
            {"Casco rojo", "Un casco rojo", "Rojo casco"},
            id="start-middle-and-end",
        ),
        pytest.param(
            ["Compra del año", "Compra del ano"],
            "ano",
            {"Compra del ano"},
            id="ano-does-not-find-enye",
        ),
        pytest.param(
            ["Compra del año", "Taladro"],
            "AÑO",
            {"Compra del año"},
            id="upper-enye-finds-enye",
        ),
    ],
)
def test_the_text_ignores_case_and_accents_but_not_the_enye(
    visible_asset, titles, text, expected
):
    for title in titles:
        visible_asset(*MADRID_PUBLIC, title=title)

    assert titles_filtered(MADRID_ZONE, filters_of(text=text)) == expected


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("more-than-the-limit-match", id="more-than-the-limit-match"),
        pytest.param("few-match-among-many", id="few-match-among-many"),
    ],
)
def test_the_limit_applies_after_the_filter(make_asset, case):
    # Los que no cumplen son más recientes: un tope previo al filtro los contaría
    if case == "more-than-the-limit-match":
        matching, newer = LIMIT + 1, HOW_MANY_NEWER_ASSETS_DO_NOT_MATCH
    else:
        matching, newer = 5, LIMIT + 50
    titles = [f"Taladro {n}" for n in range(newer)]
    titles += [f"Esqui {n}" for n in range(matching)]
    assets = bulk_titled_assets(make_asset, titles)

    rows, incomplete = select_filtered(MADRID_ZONE, filters_of(text="esqui"))

    expected = [asset.public_id for asset in assets[newer:]][:LIMIT]
    assert [row["public_id"] for row in rows] == expected
    assert incomplete is (matching > LIMIT)


@pytest.fixture
def one_filtered_asset(visible_asset, ski_category):
    return visible_asset(*MADRID_PUBLIC, title="Esqui de pista", category=ski_category)


def test_a_row_has_exactly_the_whitelisted_keys_with_filters(one_filtered_asset):
    rows, _ = select_filtered(MADRID_ZONE, SKI_AND_ESQUI)

    assert len(rows) == 1
    assert set(rows[0]) == WHITELIST


def test_the_selector_runs_exactly_one_query_with_filters(one_filtered_asset):
    assert len(captured_filtered_queries(MADRID_ZONE, SKI_AND_ESQUI)) == 1


def test_the_exact_location_appears_nowhere_in_the_query_with_filters(
    one_filtered_asset,
):
    assert "exact_location" not in captured_filtered_sql(MADRID_ZONE, SKI_AND_ESQUI)


def test_the_select_clause_has_no_user_or_owner_columns_with_filters(
    one_filtered_asset,
):
    selected = select_clause(captured_filtered_sql(MADRID_ZONE, SKI_AND_ESQUI))

    assert "users_user" not in selected
    assert "owner" not in selected


def test_the_select_clause_has_no_columns_outside_the_whitelist_with_filters(
    one_filtered_asset,
):
    selected = select_clause(captured_filtered_sql(MADRID_ZONE, SKI_AND_ESQUI))

    for table, column in COLUMNS_OUTSIDE_THE_WHITELIST_WITH_FILTERS:
        assert f'"{table}"."{column}"' not in selected


# Acceso de un usuario a un bien por su identificador público

NOT_VISIBLE = AssetAccess(AccessLevel.NOT_VISIBLE, None)
MISSING_PUBLIC_ID = UUID(int=1)


@pytest.fixture
def stranger(db):
    return User.objects.create(email="stranger@correo.es")


def saved_asset(make_asset, **overrides):
    asset = make_asset(**overrides)
    asset.save()
    return asset


def queries_of(call):
    with CaptureQueriesContext(connection) as captured:
        result = call()
    return result, [query["sql"] for query in captured.captured_queries]


@pytest.mark.parametrize("status", ["active", "paused"])
def test_the_owner_has_access_whatever_the_status(make_asset, owner, status):
    asset = saved_asset(make_asset, status=status)

    access = asset_access(public_id=asset.public_id, user_id=owner.pk)

    assert access == AssetAccess(AccessLevel.OWNER, asset.pk)


def test_another_user_sees_an_active_asset_without_owning_it(make_asset, stranger):
    asset = saved_asset(make_asset, status="active")

    access = asset_access(public_id=asset.public_id, user_id=stranger.pk)

    assert access == AssetAccess(AccessLevel.VISIBLE, None)


def test_a_foreign_paused_asset_is_not_visible(make_asset, stranger):
    asset = saved_asset(make_asset, status="paused")

    access = asset_access(public_id=asset.public_id, user_id=stranger.pk)

    assert access == NOT_VISIBLE


def test_a_missing_asset_is_not_visible(stranger):
    access = asset_access(public_id=MISSING_PUBLIC_ID, user_id=stranger.pk)

    assert access == NOT_VISIBLE


def test_a_missing_asset_and_a_foreign_paused_one_are_the_same_result(
    make_asset, stranger
):
    paused = saved_asset(make_asset, status="paused")

    missing = asset_access(public_id=MISSING_PUBLIC_ID, user_id=stranger.pk)
    foreign = asset_access(public_id=paused.public_id, user_id=stranger.pk)

    assert missing == foreign
    assert repr(missing) == repr(foreign)


def test_an_active_asset_of_a_deactivated_owner_is_not_visible_to_others(
    make_asset, owner, stranger
):
    asset = saved_asset(make_asset, status="active")
    User.objects.filter(pk=owner.pk).update(is_active=False)

    access = asset_access(public_id=asset.public_id, user_id=stranger.pk)

    assert access == NOT_VISIBLE


def test_every_outcome_takes_a_single_query(make_asset, owner, stranger):
    active = saved_asset(make_asset, status="active")
    paused = saved_asset(make_asset, status="paused")
    calls = {
        "owner": (active.public_id, owner.pk),
        "visible": (active.public_id, stranger.pk),
        "foreign_paused": (paused.public_id, stranger.pk),
        "missing": (MISSING_PUBLIC_ID, stranger.pk),
    }

    for name, (public_id, user_id) in calls.items():
        call = partial(asset_access, public_id=public_id, user_id=user_id)
        _, statements = queries_of(call)
        assert len(statements) == 1, name
        assert statements[0].startswith("SELECT"), name


def test_the_access_result_has_only_the_level_and_the_internal_id():
    assert [field.name for field in dataclasses.fields(AssetAccess)] == [
        "level",
        "asset_id",
    ]
    assert {level.value for level in AccessLevel} == {
        "not_visible",
        "visible",
        "owner",
    }
    with pytest.raises(dataclasses.FrozenInstanceError):
        NOT_VISIBLE.level = AccessLevel.OWNER


# Bloqueo de la fila del bien


def test_the_lock_is_a_select_for_update_on_the_asset_table(stored_asset):
    found, statements = queries_of(lambda: lock_asset_row(asset_id=stored_asset.pk))

    assert found is True
    assert len(statements) == 1
    assert statements[0].startswith("SELECT")
    assert '"assets_asset"' in statements[0]
    assert statements[0].endswith("FOR UPDATE")
    assert "JOIN" not in statements[0]


def test_locking_a_missing_asset_says_so(db):
    assert lock_asset_row(asset_id=2**62) is False


# --- Primera foto de cada bien -------------------------------------------------


def add_photo(asset, created_at=NOW):
    return Photo.objects.create(
        asset_id=asset.pk,
        storage_key=f"{Photo.objects.count():032x}",
        width=1600,
        height=1200,
        created_at=created_at,
    )


def test_a_row_carries_the_public_id_of_the_first_photo_in_upload_order(
    visible_asset,
):
    asset = visible_asset(*MADRID_PUBLIC)
    add_photo(asset, NOW + timedelta(seconds=9))
    first = add_photo(asset, NOW)
    add_photo(asset, NOW + timedelta(seconds=3))

    (row,), _ = select(MADRID_ZONE)

    assert row["photo_id"] == first.public_id


def test_an_asset_without_photos_has_no_photo_id(visible_asset):
    visible_asset(*MADRID_PUBLIC)

    (row,), _ = select(MADRID_ZONE)

    assert row["photo_id"] is None


def test_the_photo_of_one_asset_is_not_given_to_another(visible_asset):
    with_photo = visible_asset(*MADRID_PUBLIC, title="Con foto")
    visible_asset(*MADRID_PUBLIC, title="Sin foto")
    photo = add_photo(with_photo)

    rows, _ = select(MADRID_ZONE)

    assert {row["title"]: row["photo_id"] for row in rows} == {
        "Con foto": photo.public_id,
        "Sin foto": None,
    }


def count_list_queries():
    with CaptureQueriesContext(connection) as captured:
        select(MADRID_ZONE)
    return len(captured.captured_queries)


def test_the_first_photo_subquery_selects_only_the_photo_public_id(one_visible_asset):
    subquery = first_photo_subquery(captured_sql(MADRID_ZONE))
    selected = subquery[: subquery.index(" FROM ")]

    assert 'U0."public_id"' in selected
    for column in ("storage_key", "width", "height", "created_at"):
        assert f'U0."{column}"' not in selected


def test_the_list_costs_the_same_queries_with_and_without_photos(visible_asset):
    assets = [visible_asset(*MADRID_PUBLIC, title=f"Bien {n}") for n in range(12)]
    without_photos = count_list_queries()

    for asset in assets:
        add_photo(asset)
        add_photo(asset, NOW + timedelta(seconds=1))

    assert count_list_queries() == without_photos == 1


# Bien sobre el que otra persona puede abrir una conversación


def test_a_visible_asset_is_contactable_with_only_its_key_and_owner(make_asset, owner):
    asset = saved_asset(make_asset, status="active")

    row = contactable_asset(public_id=asset.public_id)

    assert row == {"pk": asset.pk, "owner_id": owner.pk}


def test_paused_deactivated_owner_and_missing_assets_are_not_contactable(
    make_asset, owner
):
    paused = saved_asset(make_asset, status="paused")
    active = saved_asset(make_asset, status="active")
    User.objects.filter(pk=owner.pk).update(is_active=False)

    assert contactable_asset(public_id=paused.public_id) is None
    assert contactable_asset(public_id=active.public_id) is None
    assert contactable_asset(public_id=MISSING_PUBLIC_ID) is None


@pytest.mark.parametrize("status", ["active", "paused"])
def test_the_owner_owns_the_asset_whatever_the_status(make_asset, owner, status):
    asset = saved_asset(make_asset, status=status)

    assert owned_asset_exists(public_id=asset.public_id, user_id=owner.pk)


def test_another_user_does_not_own_the_asset(make_asset, stranger):
    asset = saved_asset(make_asset, status="active")

    assert not owned_asset_exists(public_id=asset.public_id, user_id=stranger.pk)
    assert not owned_asset_exists(public_id=MISSING_PUBLIC_ID, user_id=stranger.pk)


def test_both_queries_take_a_single_statement(make_asset, owner):
    asset = saved_asset(make_asset, status="active")

    _, contactable = queries_of(partial(contactable_asset, public_id=asset.public_id))
    _, owned = queries_of(
        partial(owned_asset_exists, public_id=asset.public_id, user_id=owner.pk)
    )

    assert len(contactable) == 1
    assert len(owned) == 1
