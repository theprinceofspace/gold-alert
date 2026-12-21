import re

PURE_SELLER_FEE_PCT = 0.75

GENERIC_PURE_URL = (
    "https://www.collectpure.com/marketplace/product/"
    "random-brand-1-oz-gold-bar-9999-fine-in-card000087"
)

PURE_PRODUCTS = {
    "1814001": "https://www.collectpure.com/marketplace/product/2024-1-oz-pamp-american-buffalo-silver-round0045",
    "1871333": "https://www.collectpure.com/marketplace/product/2024-1-oz-platinum-canadian-maple-leaf-9995-fine-50-coin000376",
    "1942925": "https://www.collectpure.com/marketplace/product/12-oz-gold-bar-pamp-suisse-lady-fortuna-veriscan-carded-assay0134",
    "1976563": "https://www.collectpure.com/marketplace/product/20-gram-pamp-rosa-gold-bar-9999-fine-sealed-in-carded-assay000346",
    "1804545": "https://www.collectpure.com/marketplace/product/american-gold-eagle-1-oz-2024000206",
    "1844408": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-suisse-lunar-legends-white-snake0079",
    "1930004": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-liberty-bell0114",
    "1814004": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-america-the-free-statue-of-liberty-new-in-assay0002",
    "1814005": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-america-the-free-american-buffalo-new-in-assay0013",
    "1982277": "https://www.collectpure.com/marketplace/product/100-gram-royal-canadian-mint-gold-bar-new-in-assay0135",
    "1886700": "https://www.collectpure.com/marketplace/product/10-gram-gold-argor-heraeus-goldseed-10-x-1g-snappable-pack-sealed-with-assay-9999-fine000533",
    "1799474": "https://www.collectpure.com/marketplace/product/american-gold-buffalo-1-oz-2024000214",
    "1957979": "https://www.collectpure.com/marketplace/product/100-gram-rand-refinery-gold-bar-9999-fine-sealed-with-carded-assay000667",
    "1943085": "https://www.collectpure.com/marketplace/product/1-oz-rand-refinery-gold-bar-9999-fine-sealed-in-assay-card000108",
    "8888808": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-suisse-good-luck-yellow-dragon-new-in-assay0124",
    "1968751": "https://www.collectpure.com/marketplace/product/1-oz-britannia-gold-bar-9999-fine-sealed-in-assay-card000110",
    "1943308": "https://www.collectpure.com/marketplace/product/1-oz-pamp-fortuna-gold-bar-9999-fine-in-assay000023",
    "1913480": "https://www.collectpure.com/marketplace/product/2025-american-gold-eagle-1-oz-50-coin0111",
    "1801206": "https://www.collectpure.com/marketplace/product/100-gram-pamp-gold-bar-9999-fine-sealed-in-assay000118",
    "1844409": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pampnewmont-lady-of-liberty-new-in-assay0087",
    "1943074": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pampnewmont-lady-of-liberty-new-in-assay0087",
    "1768080": "https://www.collectpure.com/marketplace/product/1-oz-rand-refinery-gold-bar-9999-fine-sealed-in-assay-card000108",
    "1796444": "https://www.collectpure.com/marketplace/product/100-gram-rand-refinery-gold-bar-9999-fine-sealed-with-carded-assay000667",
    "1886707": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-argor-heraeus-kinebar-9999-fine-sealed-in-carded-assay000551",
    "1844407": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-suisse-good-luck-koi-fish0080",
    "1748080": "https://www.collectpure.com/marketplace/product/1-oz-pamp-fortuna-gold-bar-9999-fine-in-assay000023",
    "1887700": "https://www.collectpure.com/marketplace/product/2025-canadian-gold-maple-leaf-1-oz-50-coin-9999-fine0094",
    "1913483": "https://www.collectpure.com/marketplace/product/2025-american-gold-buffalo-1-oz-50-9999-fine-24k-gold-coin0110",
    "1929992": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-bald-eagle0113",
    "1814006": "https://www.collectpure.com/marketplace/product/canadian-gold-maple-leaf-1-oz-2024000208",
    "1782174": "https://www.collectpure.com/marketplace/product/50-gram-pamp-fortuna-gold-bar-9999-fine-sealed-in-assay000119",
    "1811661": "https://www.collectpure.com/marketplace/product/25-x-1g-gold-bar-pamp-multigram-gold-bar-carded-sealed000166",
    "1887702": "https://www.collectpure.com/marketplace/product/5-oz-gold-pamp-veriscan-bar-9999-fine-sealed-with-plastic-assay-card000201",
    "1887701": "https://www.collectpure.com/marketplace/product/10-oz-gold-pamp-veriscan-bar-9999-fine-sealed-with-plastic-assay-card000202",
    "1844406": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-suisse-diwali-lakshmi0056",
    "1943072": "https://www.collectpure.com/marketplace/product/1-oz-gold-bar-pamp-suisse-diwali-lakshmi0056",
}

_ONE_OZ_GOLD_BAR_RE = re.compile(r'1\s*oz', re.IGNORECASE)


def _is_one_oz_gold_bar(name: str) -> bool:
    lower = name.lower()
    return (
        bool(_ONE_OZ_GOLD_BAR_RE.search(lower))
        and "gold" in lower
        and "bar" in lower
        and "coin" not in lower
        and "-count" not in lower
        and "multigram" not in lower
        and "combibar" not in lower
    )


def get_pure_url(part_number: str, product_name: str = "") -> str | None:
    mapped = PURE_PRODUCTS.get(str(part_number))
    if mapped:
        return mapped
    if _is_one_oz_gold_bar(product_name):
        return GENERIC_PURE_URL
    return None
