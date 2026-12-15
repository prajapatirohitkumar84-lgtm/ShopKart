"""Seed the store with demo categories and products.

    python manage.py seed_data

Safe to re-run: products are matched by name and updated in place.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from store.models import Category, Product

CATEGORIES = [
    ("Mobiles", "📱", "Smartphones from every budget"),
    ("Electronics", "💻", "Laptops, audio and accessories"),
    ("Fashion", "👕", "Clothing, footwear and bags"),
    ("Home & Kitchen", "🍳", "Cookware, storage and decor"),
    ("Books", "📚", "Fiction, non-fiction and exam prep"),
    ("Beauty", "💄", "Skincare, haircare and grooming"),
    ("Sports & Fitness", "🏏", "Gym, cricket and outdoor gear"),
    ("Toys & Baby", "🧸", "Toys, games and baby care"),
]

CATEGORY_KEYWORDS = {
    "Mobiles": "mobile phone smartphone cell 5g 4g android",
    "Electronics": "laptop computer headphone earphone earbuds tablet watch charger power bank electronics",
    "Fashion": "clothing shirt kurta shoes belt bag hoodie fashion wear",
    "Home & Kitchen": "kitchen home cookware bottle bedsheet mixer lamp container",
    "Books": "book novel paperback story exam preparation reading",
    "Beauty": "beauty skincare serum sunscreen shampoo trimmer lipstick grooming",
    "Sports & Fitness": "sports fitness gym yoga dumbbell cricket socks running",
    "Toys & Baby": "toys baby kids children blocks puzzle diapers car game",
}

# (category, name, brand, price, mrp, stock, rating, rating_count, featured, image seed, highlights)
PRODUCTS = [
    ("Mobiles", "Nexus X5 5G (8GB RAM, 128GB, Midnight Blue)", "Nexus", 18999, 22999, 25, 4.3, 1842, True,
     "phone-1", "6.6 inch 120Hz AMOLED display\n50MP triple camera\n5000mAh battery, 33W fast charging\n2 year warranty"),
    ("Mobiles", "Nexus Lite 4G (6GB RAM, 64GB, Ocean Green)", "Nexus", 10499, 12999, 40, 4.1, 967, False,
     "phone-2", "6.5 inch HD+ display\nDual camera setup\n6000mAh battery\nSide fingerprint sensor"),
    ("Mobiles", "Volt Pro Max 5G (12GB RAM, 256GB, Titanium)", "Volt", 42999, 49999, 12, 4.5, 512, True,
     "phone-3", "Snapdragon class chipset\n108MP OIS camera\n67W fast charging\nIP68 water resistance"),
    ("Mobiles", "Volt Neo 3 (4GB RAM, 64GB, Charcoal)", "Volt", 7499, 8999, 60, 3.9, 2310, False,
     "phone-4", "6.1 inch display\nFace unlock\nDual SIM\n5000mAh battery"),
    ("Electronics", "Aurex Air 14 Thin Laptop (i5, 16GB, 512GB SSD)", "Aurex", 58990, 72990, 8, 4.4, 331, True,
     "laptop-1", "14 inch 2K IPS display\nIntel Core i5 13th gen\n16GB RAM, 512GB NVMe SSD\n1.35 kg, backlit keyboard"),
    ("Electronics", "Aurex Gaming Laptop 15 (Ryzen 7, RTX class, 16GB)", "Aurex", 84990, 99990, 5, 4.2, 188, False,
     "laptop-2", "15.6 inch 144Hz display\nRyzen 7 processor\n16GB RAM, 1TB SSD\nRGB keyboard"),
    ("Electronics", "SonicBuds Pro TWS Earbuds with ANC", "SonicBuds", 2499, 4999, 120, 4.0, 5421, True,
     "earbuds-1", "Active noise cancellation\n40 hour total playback\nUSB-C fast charging\nIPX5 sweat resistant"),
    ("Electronics", "SonicBuds Studio Over-Ear Headphones", "SonicBuds", 6999, 9999, 34, 4.3, 812, False,
     "headphones-1", "40mm drivers\n50 hour battery\nFoldable design\nBuilt-in mic for calls"),
    ("Electronics", "Blaze Smartwatch 2.1 inch AMOLED", "Blaze", 3499, 5999, 75, 3.8, 3105, False,
     "watch-1", "AMOLED always-on display\nSpO2 and heart rate\n120 sports modes\n7 day battery"),
    ("Electronics", "PowerCell 20000mAh Fast Power Bank", "PowerCell", 1799, 2799, 90, 4.1, 2210, False,
     "powerbank-1", "20000mAh capacity\n22.5W fast charge\nDual output\nDigital display"),
    ("Electronics", "TabView 11 Tablet (6GB, 128GB, WiFi)", "TabView", 15999, 19999, 18, 4.0, 402, False,
     "tablet-1", "11 inch 2K display\nOcta-core processor\nQuad speakers\n7000mAh battery"),
    ("Fashion", "Men's Cotton Casual Shirt (Slim Fit)", "UrbanThread", 899, 1799, 150, 4.0, 1876, False,
     "shirt-1", "100% cotton\nSlim fit\nFull sleeve\nMachine washable"),
    ("Fashion", "Women's Printed Kurta Set with Dupatta", "Rangreza", 1499, 2999, 80, 4.2, 934, True,
     "kurta-1", "Soft rayon fabric\nPrinted straight kurta\nMatching palazzo and dupatta\nHand wash"),
    ("Fashion", "Running Shoes Ultra Comfort", "StrideOne", 2199, 3999, 65, 4.1, 1520, False,
     "shoes-1", "Breathable mesh upper\nMemory foam insole\nNon-slip rubber sole\nLightweight 260g"),
    ("Fashion", "Men's Formal Leather Belt", "Leatherly", 699, 1299, 110, 3.9, 640, False,
     "belt-1", "Genuine leather\nSteel buckle\nAdjustable\n5 year warranty"),
    ("Fashion", "Women's Handbag with Detachable Sling", "CarryMore", 1299, 2499, 45, 4.3, 388, False,
     "handbag-1", "PU leather\nMultiple compartments\nDetachable sling\nWater resistant"),
    ("Fashion", "Unisex Cotton Hoodie (Oversized)", "UrbanThread", 1199, 1999, 95, 4.4, 1204, False,
     "hoodie-1", "320 GSM cotton fleece\nKangaroo pocket\nOversized fit\nUnisex"),
    ("Home & Kitchen", "Non-Stick Cookware Set (5 Pieces)", "ChefPro", 2299, 4999, 30, 4.2, 1105, True,
     "cookware-1", "5 piece set\n2 layer non-stick coating\nInduction and gas compatible\nCool touch handles"),
    ("Home & Kitchen", "Stainless Steel Water Bottle 1L", "HydroLife", 599, 999, 200, 4.0, 2830, False,
     "bottle-1", "Food grade steel\n24 hour cold retention\nLeak proof cap\nBPA free"),
    ("Home & Kitchen", "Cotton Bedsheet Double Bed with 2 Pillow Covers", "HomeNest", 899, 1999, 70, 4.1, 1490, False,
     "bedsheet-1", "300 thread count cotton\nDouble bed size\n2 pillow covers included\nFast colour"),
    ("Home & Kitchen", "Mixer Grinder 750W with 3 Jars", "ChefPro", 2899, 4499, 22, 4.3, 760, False,
     "mixer-1", "750W copper motor\n3 stainless steel jars\nOverload protection\n2 year warranty"),
    ("Home & Kitchen", "LED Table Lamp with Touch Dimmer", "Lumiere", 749, 1499, 60, 3.8, 415, False,
     "lamp-1", "Touch dimmer\n3 colour modes\nUSB charging port\nEnergy efficient LED"),
    ("Home & Kitchen", "Air Tight Kitchen Storage Containers (Set of 6)", "HomeNest", 649, 1299, 130, 4.0, 620, False,
     "containers-1", "Set of 6\nBPA free plastic\nAir tight lids\nStackable design"),
    ("Books", "The Silent Patient — Paperback", "Fiction House", 349, 599, 88, 4.6, 4210, True,
     "book-1", "Bestselling psychological thriller\nPaperback, 336 pages\nEnglish edition"),
    ("Books", "Atomic Habits — Paperback", "Fiction House", 449, 799, 140, 4.7, 8930, True,
     "book-2", "Build good habits and break bad ones\nPaperback, 320 pages\nEnglish edition"),
    ("Books", "Indian Polity for Civil Services (Latest Edition)", "ExamPrep", 749, 1099, 40, 4.4, 1290, False,
     "book-3", "Complete syllabus coverage\nLatest edition\nPractice questions"),
    ("Books", "Wings of Fire — Autobiography", "Fiction House", 299, 499, 55, 4.5, 2100, False,
     "book-4", "Autobiography of Dr A P J Abdul Kalam\nPaperback, 180 pages"),
    ("Books", "Children's Story Book Bundle (Set of 5)", "LittleReads", 499, 999, 65, 4.2, 310, False,
     "book-5", "5 illustrated story books\nAges 4-8\nColourful pictures"),
    ("Beauty", "Vitamin C Face Serum 30ml", "GlowLab", 499, 999, 120, 4.1, 3140, True,
     "serum-1", "10% vitamin C\nHyaluronic acid\nFor all skin types\nDermatologically tested"),
    ("Beauty", "Sunscreen SPF 50 PA+++ Gel 50g", "GlowLab", 399, 599, 150, 4.3, 2610, False,
     "sunscreen-1", "SPF 50 PA+++\nMatte gel finish\nNo white cast\nWater resistant"),
    ("Beauty", "Herbal Anti-Dandruff Shampoo 340ml", "HerbalCare", 349, 499, 90, 3.9, 1180, False,
     "shampoo-1", "Neem and tea tree\nReduces dandruff\nSulphate free\nFor all hair types"),
    ("Beauty", "Beard Trimmer with 40 Length Settings", "GroomMax", 1299, 2199, 55, 4.2, 1740, False,
     "trimmer-1", "40 length settings\n90 minute runtime\nUSB charging\nStainless steel blades"),
    ("Beauty", "Matte Liquid Lipstick Set (Pack of 3)", "Rouge", 599, 1199, 75, 4.0, 880, False,
     "lipstick-1", "3 shades\n8 hour stay\nTransfer proof\nCruelty free"),
    ("Sports & Fitness", "Yoga Mat 6mm Anti-Slip", "FitLine", 699, 1299, 85, 4.2, 1420, False,
     "yogamat-1", "6mm cushioning\nAnti-slip texture\nCarry strap included\nEasy to clean"),
    ("Sports & Fitness", "Adjustable Dumbbell Set 20kg", "FitLine", 2999, 4999, 20, 4.1, 340, True,
     "dumbbell-1", "20kg total weight\nAdjustable plates\nAnti-slip grip\nHome gym ready"),
    ("Sports & Fitness", "Cricket Bat Kashmir Willow Full Size", "SixSix", 1899, 3499, 30, 4.0, 610, False,
     "cricketbat-1", "Kashmir willow\nFull size SH\nPre-oiled\nLeather grip"),
    ("Sports & Fitness", "Sports Running Socks (Pack of 3)", "StrideOne", 399, 699, 160, 3.8, 520, False,
     "socks-1", "Pack of 3\nCushioned sole\nSweat absorbent\nFree size"),
    ("Toys & Baby", "Building Blocks Set 250 Pieces", "PlaySmart", 899, 1599, 50, 4.4, 760, True,
     "blocks-1", "250 pieces\nAges 4+\nNon-toxic plastic\nStorage box included"),
    ("Toys & Baby", "Remote Control Car Rechargeable", "PlaySmart", 1299, 2299, 35, 4.1, 980, False,
     "rccar-1", "Rechargeable battery\n2.4GHz remote\nAll terrain tyres\nAges 6+"),
    ("Toys & Baby", "Baby Diapers Pants Medium (Pack of 76)", "TinyCare", 749, 1199, 100, 4.3, 3410, False,
     "diapers-1", "76 pants\nUp to 12 hour protection\nSoft breathable fabric\nWetness indicator"),
    ("Toys & Baby", "Wooden Puzzle Board Set for Toddlers", "LittleReads", 549, 999, 60, 4.2, 290, False,
     "puzzle-1", "Wooden pieces\nAges 2+\nNon-toxic paint\nImproves motor skills"),
]


class Command(BaseCommand):
    help = "Create demo categories and products (safe to run again)."

    @transaction.atomic
    def handle(self, *args, **options):
        created_cats = 0
        cat_map = {}
        for name, icon, description in CATEGORIES:
            cat, created = Category.objects.update_or_create(
                name=name, defaults={"icon": icon, "description": description}
            )
            cat_map[name] = cat
            created_cats += int(created)

        created_products = 0
        for (cat_name, name, brand, price, mrp, stock, rating, rating_count,
             featured, seed, highlights) in PRODUCTS:
            _, created = Product.objects.update_or_create(
                name=name,
                defaults={
                    "category": cat_map[cat_name],
                    "brand": brand,
                    "description": (
                        f"{name} from {brand}. Sold by ShopKart with easy 7 day returns, "
                        f"cash on delivery in most PIN codes and free shipping over "
                        f"₹499. This is demo catalogue data — replace it from the admin panel."
                    ),
                    "highlights": highlights,
                    "keywords": CATEGORY_KEYWORDS.get(cat_name, ""),
                    "price": Decimal(str(price)),
                    "mrp": Decimal(str(mrp)),
                    "stock": stock,
                    "rating": Decimal(str(rating)),
                    "rating_count": rating_count,
                    "is_featured": featured,
                    "image_url": f"https://picsum.photos/seed/{seed}/600/600",
                },
            )
            created_products += int(created)

        self.stdout.write(self.style.SUCCESS(
            f"Categories: {created_cats} new / {Category.objects.count()} total. "
            f"Products: {created_products} new / {Product.objects.count()} total."
        ))
