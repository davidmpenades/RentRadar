from typing import NamedTuple

DEMO_OWNER_EMAIL = "demo@rentradar.es"


class CatalogEntry(NamedTuple):
    city: str
    title: str
    description: str
    category_slug: str
    price: str
    price_unit: str
    privacy_radius: int
    latitude: float
    longitude: float
    photos: tuple[str, ...]


# Centro de cada ciudad (latitud, longitud): las diez mayores por población a 1-1-2025
CITY_CENTRES = {
    "Madrid": (40.4168, -3.7038),
    "Barcelona": (41.3874, 2.1686),
    "València": (39.4699, -0.3763),
    "Zaragoza": (41.6488, -0.8891),
    "Sevilla": (37.3891, -5.9845),
    "Málaga": (36.7213, -4.4214),
    "Murcia": (37.9922, -1.1307),
    "Palma": (39.5696, 2.6502),
    "Las Palmas de Gran Canaria": (28.1235, -15.4363),
    "Alicante": (38.3452, -0.481),
}

# Ubicaciones exactas ficticias a menos de 2 km del centro de su ciudad; tres anuncios
# por ciudad. Los que ya existían en la demostración de desarrollo conservan su texto,
# salvo la piscina y la barbacoa, que describen la única foto que lleva cada una
DEMO_CATALOG = (
    CatalogEntry(
        "València",
        "Piscina con zona de césped",
        "Piscina rectangular con borde de piedra y tarima de madera, rodeada de "
        "césped y de árboles.",
        "pool",
        "25.00",
        "hour",
        1000,
        39.4655,
        -0.3659,
        ("piscina-1.jpg",),
    ),
    CatalogEntry(
        "València",
        "Barbacoa de bola con ruedas",
        "Barbacoa de carbón de bola, con tapa y ruedas, para usar en un patio o "
        "jardín.",
        "barbecue",
        "20.00",
        "hour",
        2000,
        39.4809,
        -0.3903,
        ("barbacoa-2.jpg",),
    ),
    CatalogEntry(
        "València",
        "Velero de recreo de nueve metros",
        "Velero con tres camarotes y equipo de seguridad, se alquila con patrón para "
        "salidas de un día.",
        "boat",
        "260.00",
        "day",
        1000,
        39.461,
        -0.3702,
        ("valencia-velero-recreo.jpg",),
    ),
    CatalogEntry(
        "Madrid",
        "Equipo de esquí de pista completo",
        "Esquís con fijaciones, botas y bastones en varias tallas de adulto, "
        "revisados y listos para la temporada.",
        "ski",
        "49.90",
        "day",
        1000,
        40.4074,
        -3.7035,
        ("madrid-equipo-esqui.jpg",),
    ),
    # Sin foto de catálogo: ya tiene fotos propias, subidas desde la web
    CatalogEntry(
        "Madrid",
        "Bicicleta eléctrica de montaña",
        "Bicicleta eléctrica de montaña con suspensión completa y dos baterías, para "
        "rutas exigentes en la sierra.",
        "ebike",
        "28.00",
        "day",
        500,
        40.4129,
        -3.7105,
        (),
    ),
    CatalogEntry(
        "Madrid",
        "Furgoneta de nueve plazas para grupos",
        "Furgoneta de nueve plazas con aire acondicionado, ideal para excursiones y "
        "desplazamientos de grupos.",
        "van",
        "70.00",
        "day",
        1000,
        40.4258,
        -3.7006,
        (),
    ),
    CatalogEntry(
        "Barcelona",
        "Bicicleta eléctrica urbana",
        "Bicicleta eléctrica con cesta y batería de 60 km de autonomía, ideal para "
        "recorrer la ciudad.",
        "ebike",
        "8.00",
        "day",
        1000,
        41.3754,
        2.1646,
        ("barcelona-bici-electrica-urbana.jpg",),
    ),
    CatalogEntry(
        "Barcelona",
        "Pista de pádel cubierta",
        "Pista de pádel con iluminación y vestuarios, disponible por horas entre "
        "semana y fines de semana.",
        "sports-area",
        "18.00",
        "hour",
        500,
        41.3863,
        2.1547,
        ("barcelona-padel-cubierta.jpg",),
    ),
    CatalogEntry(
        "Barcelona",
        "Kayak individual de mar",
        "Kayak individual ligero con timón y chaleco incluido, recomendado para "
        "quienes ya han remado antes.",
        "kayak",
        "9.00",
        "hour",
        500,
        41.382,
        2.1709,
        ("barcelona-kayak-individual.jpg",),
    ),
    CatalogEntry(
        "Zaragoza",
        "Canoa canadiense de fibra",
        "Canoa de fibra de dos plazas con asientos acolchados, perfecta para rutas "
        "tranquilas por el río.",
        "canoe",
        "110.00",
        "month",
        1000,
        41.6465,
        -0.9048,
        ("zaragoza-canoa-canadiense.jpg",),
    ),
    CatalogEntry(
        "Zaragoza",
        "Campo de fútbol siete de césped artificial",
        "Campo de fútbol siete con césped artificial, porterías y focos, para "
        "partidos entre amigos o equipos.",
        "sports-area",
        "60.00",
        "hour",
        1000,
        41.6552,
        -0.903,
        ("zaragoza-futbol-siete.jpg",),
    ),
    CatalogEntry(
        "Zaragoza",
        "Caravana pequeña para dos personas",
        "Caravana ligera con cama doble y cocina, se puede remolcar con un coche de "
        "tamaño medio.",
        "caravan",
        "180.00",
        "week",
        2000,
        41.6358,
        -0.8991,
        ("zaragoza-caravana-dos-personas.jpg",),
    ),
    CatalogEntry(
        "Sevilla",
        "Bicicleta eléctrica plegable",
        "Bicicleta eléctrica plegable de ocho kilos, cabe en el maletero y es muy "
        "cómoda para trayectos mixtos.",
        "ebike",
        "6.50",
        "day",
        1000,
        37.3773,
        -5.9883,
        ("sevilla-bici-plegable.jpg",),
    ),
    CatalogEntry(
        "Sevilla",
        "Carpa de eventos de tres por seis",
        "Carpa plegable de eventos con paredes laterales, resistente al viento y "
        "fácil de montar entre dos personas.",
        "other",
        "75.00",
        "day",
        500,
        37.3942,
        -5.9755,
        (),
    ),
    CatalogEntry(
        "Sevilla",
        "Equipo de sonido para fiestas",
        "Equipo de sonido con dos altavoces, mesa de mezclas y micrófono inalámbrico "
        "para celebraciones.",
        "other",
        "45.00",
        "day",
        1000,
        37.3937,
        -5.9931,
        ("sevilla-equipo-sonido.jpg",),
    ),
    CatalogEntry(
        "Málaga",
        "Lancha neumática con motor",
        "Lancha neumática de cinco metros con motor de 40 caballos, no requiere "
        "titulación para uso costero.",
        "boat",
        "95.00",
        "day",
        2000,
        36.7098,
        -4.4174,
        ("malaga-lancha-neumatica.jpg",),
    ),
    CatalogEntry(
        "Málaga",
        "Kayak doble de travesía",
        "Kayak doble con chalecos, remos y bolsa estanca para recorrer la costa en "
        "una mañana.",
        "kayak",
        "22.00",
        "day",
        2000,
        36.7338,
        -4.4104,
        ("malaga-kayak-doble.jpg",),
    ),
    CatalogEntry(
        "Málaga",
        "Autocaravana perfilada de siete metros",
        "Autocaravana con baño completo, calefacción y toldo, apta para viajes largos"
        " con toda la familia.",
        "motorhome",
        "120.00",
        "day",
        2000,
        36.7116,
        -4.4362,
        ("malaga-autocaravana-perfilada.jpg",),
    ),
    CatalogEntry(
        "Murcia",
        "Piscina climatizada por horas",
        "Piscina cubierta y climatizada con dos calles, disponible para clases y "
        "entrenamientos por horas.",
        "pool",
        "40.00",
        "hour",
        2000,
        37.9932,
        -1.1307,
        ("murcia-piscina-climatizada.jpg",),
    ),
    CatalogEntry(
        "Murcia",
        "Furgoneta para mudanzas pequeñas",
        "Furgoneta de carga con rampa y correas de sujeción, perfecta para trasladar "
        "muebles o cajas.",
        "van",
        "35.00",
        "day",
        500,
        37.9999,
        -1.1364,
        ("murcia-furgoneta-mudanzas.jpg",),
    ),
    CatalogEntry(
        "Murcia",
        "Parrilla de gas portátil",
        "Parrilla de gas con tres fuegos y carro de transporte, se entrega con "
        "bombona y utensilios básicos.",
        "barbecue",
        "12.00",
        "day",
        500,
        37.9895,
        -1.1239,
        ("murcia-parrilla-gas.jpg",),
    ),
    CatalogEntry(
        "Palma",
        "Autocaravana compacta con placa solar",
        "Autocaravana de seis metros con placa solar y ducha exterior, pensada para "
        "escapadas de varios días.",
        "motorhome",
        "650.00",
        "week",
        500,
        39.5715,
        2.6633,
        ("palma-autocaravana-placa-solar.jpg",),
    ),
    CatalogEntry(
        "Palma",
        "Canoa para tres personas",
        "Canoa estable de tres plazas con remos y chalecos, adecuada para "
        "principiantes y para familias.",
        "canoe",
        "15.00",
        "hour",
        500,
        39.5588,
        2.656,
        ("palma-canoa-tres-personas.jpg",),
    ),
    CatalogEntry(
        "Palma",
        "Catamarán de recreo para seis personas",
        "Catamarán con red de proa, cocina y dos camarotes, se alquila con patrón "
        "para salidas de un día.",
        "boat",
        "480.00",
        "day",
        1000,
        39.5717,
        2.64,
        ("palma-catamaran.jpg",),
    ),
    CatalogEntry(
        "Las Palmas de Gran Canaria",
        "Piscina infantil con toldo",
        "Piscina poco profunda con toldo y zona de juegos, con vallado de seguridad "
        "en todo el jardín.",
        "pool",
        "10.00",
        "hour",
        500,
        28.1271,
        -15.4325,
        ("las-palmas-piscina-infantil.jpg",),
    ),
    CatalogEntry(
        "Las Palmas de Gran Canaria",
        "Caravana familiar para cuatro personas",
        "Caravana con cama doble, literas, cocina y nevera, lista para salir de "
        "escapada el fin de semana.",
        "caravan",
        "55.00",
        "day",
        500,
        28.1277,
        -15.4288,
        ("las-palmas-caravana-familiar.jpg",),
    ),
    CatalogEntry(
        "Las Palmas de Gran Canaria",
        "Tabla hinchable de paddle surf",
        "Tabla hinchable de paddle surf con remo, bomba y mochila de transporte, apta"
        " para principiantes.",
        "other",
        "18.00",
        "day",
        500,
        28.1152,
        -15.4246,
        ("las-palmas-paddle-surf.jpg",),
    ),
    CatalogEntry(
        "Alicante",
        "Barbacoa de carbón para terraza",
        "Barbacoa de carbón con tapa y parrilla regulable, se entrega con carbón y "
        "encendedor.",
        "barbecue",
        "15.00",
        "day",
        500,
        38.3513,
        -0.4884,
        ("alicante-barbacoa-carbon.jpg",),
    ),
    CatalogEntry(
        "Alicante",
        "Velero de iniciación de seis metros",
        "Velero ligero de seis metros con aparejo sencillo, ideal para aprender a "
        "navegar con instructor.",
        "boat",
        "140.00",
        "day",
        1000,
        38.3358,
        -0.4767,
        ("alicante-velero-iniciacion.jpg",),
    ),
    CatalogEntry(
        "Alicante",
        "Pista de pádel exterior con focos",
        "Pista de pádel descubierta con focos y vestuarios, disponible por horas "
        "todos los días.",
        "sports-area",
        "14.00",
        "hour",
        500,
        38.3564,
        -0.4742,
        ("alicante-padel-exterior.jpg",),
    ),
)
