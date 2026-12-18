import difflib
import re

R, L, B, J = "Regular", "Large", "Bottle", "Jumbo"
M, P, D = "Medium", "Panas", "Dingin"


def _rlj(r, l, j):
    """Harga Kopi Kenangan dalam ribuan (R/L/J) -> rupiah penuh."""
    return {R: r * 1000, L: l * 1000, J: j * 1000}


def _k(cat, rows):
    """Daftar (nama, harga dalam ribuan) -> item menu dengan harga rupiah penuh."""
    return [(cat, name, price * 1000) for name, price in rows]


def _ml(cat, rows):
    """Daftar (nama, harga Medium, harga Large) dalam ribuan -> item menu."""
    return [(cat, name, {M: m * 1000, L: l * 1000}) for name, m, l in rows]


def _pb(price):
    """Harga di menu belum termasuk pajak PBJT 10% -> harga akhir (dibulatkan ke ribuan)."""
    return int(round(price * 1.1 / 1000.0)) * 1000


def _tx(cat, rows):
    """Daftar (nama, harga di menu dalam rupiah, belum pajak) -> item dengan pajak ditambahkan."""
    return [(cat, name, _pb(price)) for name, price in rows]


def _txs(cat, rows):
    """Daftar (nama, harga Regular, harga Large) belum pajak -> item dengan pajak ditambahkan."""
    return [(cat, name, {R: _pb(a), L: _pb(b)}) for name, a, b in rows]


def _hi(cat, rows):
    """(nama, harga hot, harga ice) dalam ribuan; None = tidak tersedia."""
    return [(cat, n, {k: v * 1000 for k, v in (("Hot", h), ("Ice", i)) if v})
            for n, h, i in rows]


def _hrl(cat, rows):
    """(nama, hot, regular, large) dalam ribuan; None = tidak tersedia."""
    return [(cat, n, {k: v * 1000 for k, v in (("Hot", h), (R, r), (L, l)) if v})
            for n, h, r, l in rows]


def _dt(cat, rows):
    """(nama, dine in, take away) dalam rupiah penuh; take away kosong/sama -> satu harga."""
    out = []
    for name, dine, take in rows:
        if take is None or take == dine:
            out.append((cat, name, dine))
        else:
            out.append((cat, name, {"Dine In": dine, "Take Away": take}))
    return out


def _rlb(r, l, b=None):
    """Harga Elsana dalam ribuan (Regular/Large/Bottle); b=None -> tanpa Bottle."""
    d = {R: r * 1000, L: l * 1000}
    if b:
        d[B] = b * 1000
    return d


MENU = {
    # ------------------------------------------------------------------
    # Elsana Coffee (dari foto papan menu; kolom Regular / Large / Bottle, ribuan)
    # ------------------------------------------------------------------
    "Elsana Coffee": (
        [
            ("Flavored Coffee", "Kopi Susu Elsana", _rlb(24, 30, 110)),
            ("Flavored Coffee", "Kopi Susu Salted Caramel", _rlb(25, 31, 110)),
            ("Flavored Coffee", "Kopi Susu Aren", _rlb(24, 30, 110)),
            ("Flavored Coffee", "Kopi Susu Basic", _rlb(20, 26, 90)),
            ("Flavored Coffee", "Kopi Melonice", _rlb(23, 29, 110)),
            ("Flavored Coffee", "Butterscotch", _rlb(25, 31, 110), "Hot/iced"),
            ("Flavored Coffee", "Kopi Susu Vanilla", _rlb(25, 31)),
        ]
        + _k("Espresso Blend", [
            ("Espresso", 13), ("Spanish Latte", 30), ("Con Hielo", 23),
            ("Hot Coffee Classic", 20),
        ])
        + [("Espresso Blend", "Caffe Latte", 24000, "Hot/iced")]
        + _k("Manual Brew", [("Japanese", 28), ("V60", 28), ("Vietnam Drip", 16)])
        + _k("New Signature Series", [
            ("Black Forest Coffee", 28), ("Gemini Tropical Coffee", 28),
            ("Salted Cappuccino", 28), ("Signature Butterscotch", 28),
            ("Tiramisu Twist Coffee", 28),
        ])
        + _k("Smoothies & Frape", [("Strawberry Loops", 28), ("Frape Salted Caramel", 25)])
        + _k("Flavored Tea", [
            ("Lychee Tea", 18), ("Lychee Coconut", 22), ("Lemon Grass", 15),
            ("Jasmine Tea", 18),
        ])
        + [("Flavored Tea", "Lemon Tea", 15000, "Hot/iced")]
        + [("Americano Series", "Americano", 23000, "Hot/iced")]
        + _k("Americano Series", [("Peachcano", 25), ("Berrycano", 25), ("Yuzu Storm", 25)])
        + [
            ("Milk Based", "Matcha", 25000, "Hot/iced"),
            ("Milk Based", "Chocolate", 25000, "Hot/iced"),
            ("Milk Based", "Red Velvet", 25000, "Hot/iced"),
            ("Milk Based", "MatchaBerry", 25000),
        ]
        + _k("Kiss Series", [
            ("Strawberry Kiss", 25), ("Kiwi Kiss", 25), ("Mango Kiss", 25),
            ("Peach Kiss", 25),
        ])
    ),

    # ------------------------------------------------------------------
    # Kopi Kenangan (R = Regular, L = Large, J = Jumbo; dari foto menu)
    # ------------------------------------------------------------------
    "Kopi Kenangan": [
        # Coffee
        ("Coffee", "Kopi Kenangan Mantan", _rlj(19, 25, 35), "Ada ukuran 1 Liter"),
        ("Coffee", "Americano", _rlj(15, 20, 27), "Ada ukuran 1 Liter"),
        ("Coffee", "Avocado Coffee", _rlj(28, 38, 47)),
        ("Coffee", "Caramel Macchiato", _rlj(28, 38, 47), "Baperista's Choice"),
        ("Coffee", "Cappuccino", _rlj(22, 29, 38)),
        ("Coffee", "Dua Shot Iced Shaken", _rlj(28, 38, 47)),
        ("Coffee", "Kopi Dolce", _rlj(22, 29, 38)),
        ("Coffee", "Kopi Kenangan Mantan Boba", _rlj(25, 31, 41)),
        ("Coffee", "Kopi Susu Black Aren", _rlj(21, 30, 39)),
        ("Coffee", "Latte", _rlj(22, 29, 38), "Baperista's Choice, ada 1 Liter"),
        ("Coffee", "Matcha Espresso", _rlj(26, 34, 44), "Ada ukuran 1 Liter"),
        ("Coffee", "Mocha Latte", _rlj(28, 38, 47), "Baperista's Choice"),
        ("Coffee", "Vanilla/Hazelnut/Caramel Latte", _rlj(26, 34, 43), "Baperista's Choice"),

        # Tea Blend
        ("Tea Blend", "Earl Grey Tea", _rlj(15, 19, 26)),
        ("Tea Blend", "Lemon Black Tea", _rlj(15, 22, 29)),
        ("Tea Blend", "Raspberry Hibiscus", _rlj(18, 25, 32)),

        # Milk Tea
        ("Milk Tea", "Earl Grey Milk Tea", _rlj(19, 25, 32)),
        ("Milk Tea", "Earl Grey Milk Tea Boba", _rlj(23, 29, 38)),
        ("Milk Tea", "Hazelnut Choco Milk Tea", _rlj(22, 29, 36)),
        ("Milk Tea", "Hazelnut Choco Milk Tea Boba", _rlj(26, 34, 43)),
        ("Milk Tea", "Kenangan Milk Tea", _rlj(19, 25, 32)),
        ("Milk Tea", "Milk Tea Boba", _rlj(23, 29, 38)),
        ("Milk Tea", "Thai Green Tea", {L: 22000, J: 31000}),
        ("Milk Tea", "Thai Tea", {L: 22000, J: 29000}, "Ada ukuran 1 Liter"),

        # Chocolate & Sweets
        ("Chocolate & Sweets", "Avocado Milk", _rlj(24, 34, 43)),
        ("Chocolate & Sweets", "Avocado Caramel", _rlj(28, 38, 47)),
        ("Chocolate & Sweets", "Caramel Dutch Choco", _rlj(28, 38, 47)),
        ("Chocolate & Sweets", "Dutch Chocolate", _rlj(26, 36, 45), "Baperista's Choice"),
        ("Chocolate & Sweets", "Hazelnut Dutch Choco", _rlj(28, 38, 47)),
        ("Chocolate & Sweets", "Matcha Latte", _rlj(22, 29, 39), "Baperista's Choice, ada 1 Liter"),
        ("Chocolate & Sweets", "Milo Dinosaurus", _rlj(22, 29, 38)),
        ("Chocolate & Sweets", "Oreo Shake", _rlj(26, 34, 44), "Baperista's Choice"),
        ("Chocolate & Sweets", "Susu Boba Gula Aren", _rlj(24, 32, 41), "Baperista's Choice"),
        ("Chocolate & Sweets", "Susu Grass Jelly", _rlj(24, 32, 41), "Baperista's Choice"),

        # Oatside Series
        ("Oatside Series", "Oatside Kopi Kenangan Mantan", _rlj(22, 28, 38)),
        ("Oatside Series", "Oatside Boba Gula Aren", _rlj(27, 35, 44)),
        ("Oatside Series", "Oatside Latte", _rlj(25, 32, 41), "Ada ukuran 1 Liter"),
        ("Oatside Series", "Oatside Matcha Latte", _rlj(25, 32, 42), "Ada ukuran 1 Liter"),

        # Upgrade & tambahan
        ("Upgrade", "Upgrade Juwara Beans", 2000, "Tambahan harga"),
        ("Upgrade", "Upgrade Oatside", 3000, "Tambahan harga"),
        ("Additional (+6rb)", "Sauce Salted Caramel", 6000),
        ("Additional (+6rb)", "Syrup Caramel", 6000),
        ("Additional (+6rb)", "Syrup Hazelnut", 6000),
        ("Additional (+6rb)", "Syrup Vanilla", 6000),
        ("Additional (+6rb)", "Golden Boba", 6000),
        ("Additional (+6rb)", "Grass Jelly", 6000),
        ("Additional (+6rb)", "Oreo", 6000),
        ("Additional (+6rb)", "Gula Aren", 6000),
        ("Additional (+6rb)", "Kenangan Blend Shot", 6000),
        ("Additional (+6rb)", "Juwara Beans Shot", 6000),
    ],

    # ------------------------------------------------------------------
    # Nordu Coffee & Eatery (dari foto menu; resolusi foto kecil, harga
    # banyak yang dibaca perkiraan -> cek ulang bila ada foto lebih jelas)
    # ------------------------------------------------------------------
    "Nordu Coffee": [
        # Oat Milk
        ("Oat Milk", "Kyoto Latte", 29000),
        ("Oat Milk", "Mr. Angelo", 29000),
        ("Oat Milk", "Premium Matcha Latte", 35000),

        # Signature Series
        ("Signature Series", "Senja Latte", 25000),
        ("Signature Series", "Rindu Latte", 25000),
        ("Signature Series", "Kado Latte", 25000),
        ("Signature Series", "UDR Latte", 25000),
        ("Signature Series", "Turkish Salt Latte", 25000),
        ("Signature Series", "Coconut Latte", 25000),
        ("Signature Series", "Creme Brulee", 25000),
        ("Signature Series", "Cheese Cake Latte", 25000),
        ("Signature Series", "Tore Violette", 25000),
        ("Signature Series", "Sweet Red Velvet", 25000),

        # Coffee Series
        ("Coffee Series", "Es Kopi Susu Nordu", 18000, "Hot/iced"),
        ("Coffee Series", "Black Coffee", 15000, "Hot/iced"),
        ("Coffee Series", "Espresso", 12000, "Hot/iced"),
        ("Coffee Series", "Flavored Americano", 22000, "Hot/iced"),
        ("Coffee Series", "Coffee Latte", 25000, "Hot/iced"),
        ("Coffee Series", "Cappuccino", 25000, "Hot/iced"),

        # Non Coffee
        ("Non Coffee", "Blackcurrant", 25000),
        ("Non Coffee", "Strawberry Bomb", 25000),
        ("Non Coffee", "Lychee/Orange Yakult", 25000),
        ("Non Coffee", "Orange Yellow Boil", 25000),
        ("Non Coffee", "Lemon Plum Squash", 25000),
        ("Non Coffee", "Cream Tea Nordu", 25000),
        ("Non Coffee", "Brown Sugar Boba Milk Tea", 25000),
        ("Non Coffee", "Lemon Tea / Orange Tea / Mango Tea", 25000),
        ("Non Coffee", "Lychee Punch", 25000),
        ("Non Coffee", "Tropical Nanong", 25000),
        ("Non Coffee", "Lemon Tea", 20000),
        ("Non Coffee", "Strawberry Latte", 25000),
        ("Non Coffee", "Dutch Chocolate", 25000, "Hot/iced"),
        ("Non Coffee", "Hazelnut Chocolate", 25000, "Hot/iced"),
        ("Non Coffee", "Matcha Latte", 25000, "Hot/iced"),
        ("Non Coffee", "Grass Jelly Latte", 25000),
        ("Non Coffee", "Milk Latte Dino", 25000),
        ("Non Coffee", "Brown Sugar Boba Latte", 25000),
        ("Non Coffee", "Affogato", 25000),

        # Toast
        ("Toast", "Black Burger", 25000),
        ("Toast", "Toast Rajadang", 25000),

        # Snack
        ("Snack", "Sweet Potato", 20000),
        ("Snack", "Fluffy Goreng Classic", 20000),
        ("Snack", "Otak-Otak BBQ", 20000),
        ("Snack", "Dragon Ball", 20000),
        ("Snack", "BBQ Chicken Wing", 25000),
        ("Snack", "Banana Crispy Original", 20000),
        ("Snack", "Banana Crispy Chocolate", 22000),
        ("Snack", "Banana Crispy Special", 25000),
        ("Snack", "Cilung Kuah Chili Oil", 20000),
        ("Snack", "Cilung Goreng-Goreng", 20000),
        ("Snack", "Ayam Pop-Pop", 25000),
        ("Snack", "French Fries", 20000),
        ("Snack", "Singkong Classic", 20000),

        # Food
        ("Food", "Sup Iga Bapi", 37000),
        ("Food", "Spaghetti Aglio Olio", 30000),
        ("Food", "Nasi Goreng Ayam", 27000),
        ("Food", "Nasi Goreng Smoke Beef", 30000),
        ("Food", "Nasi Goreng Nordu", 27000),
        ("Food", "Nasi Goreng Kampung", 25000),
        ("Food", "Nasi Gila", 27000),
        ("Food", "Paket Ayam Sambal Matah", 30000),
        ("Food", "Paket Ayam Goreng Jombro", 30000),
        ("Food", "Paket Ayam Geprek", 27000),

        # Semangkok
        ("Semangkok", "Yoshinku Beef Bowl", 27000),
        ("Semangkok", "Teriyaki Beef Bowl", 27000),
        ("Semangkok", "Teriyaki Chicken Bowl", 25000),
        ("Semangkok", "Honey Garlic Chicken", 25000),
        ("Semangkok", "Chicken Nugget Bowl", 22000),

        # Dimsum (semua varian 25K)
        ("Dimsum", "Bao Ungu", 25000),
        ("Dimsum", "Bao Pandan", 25000),
        ("Dimsum", "Bao Gula Aren", 25000),
        ("Dimsum", "Udang Keju", 25000),
        ("Dimsum", "Shanghai Crystal", 25000),
        ("Dimsum", "Siew Mai", 25000),
        ("Dimsum", "Cakar Ayam", 25000),
        ("Dimsum", "Chicken Roll", 25000),
        ("Dimsum", "Siew Lumpia", 25000),
        ("Dimsum", "Hakau", 25000),
        ("Dimsum", "Japan Crab", 25000),
        ("Dimsum", "Xiao Long Bao", 25000),
    ],

    # ------------------------------------------------------------------
    # Aming Coffee (dari foto menu). Di menu aslinya harga BELUM termasuk
    # pajak (angka seperti 25.454); di sini sudah ditambah pajak 10% dan
    # dibulatkan ke ribuan. Foto agak buram -> cek ulang bila ada yang jelas.
    # ------------------------------------------------------------------
    "Aming Coffee": [
        # Kopi
        ("Kopi", "Kopisah Hitam", {P: 28000, D: 32000}),
        ("Kopi", "Kopi Susu Gula Aren", {P: 30000, D: 32000}),
        ("Kopi", "Kopi Hitam Gula Aren", {P: 31000, D: 33000}),
        ("Kopi", "Kopi Hitam", {P: 26000, D: 28000}),

        # Non Kopi
        ("Non Kopi", "Teh Susu", {P: 28000, D: 30000}),

        # Rekomendasi
        ("Rekomendasi", "Kopi Pokat", 35000),

        # Makanan
        ("Makanan", "Bakmi Spesial", 50000),
        ("Makanan", "Kwetiau Aming", 50000),
        ("Makanan", "Indomie Goreng Telur", 28000),
        ("Makanan", "Indomie Rebus Telur", 28000),
        ("Makanan", "Nasi Goreng Telur", 45000),
        ("Makanan", "Nasi Telur Ceplok", 35000),
        ("Makanan", "Omlet Indomie", 32000),
        ("Makanan", "Mie Ayam", 40000),

        # Cemilan
        ("Cemilan", "Pisang Goreng Srikaya Keju", 26000),
        ("Cemilan", "Pisang Goreng Srikaya", 22000),
        ("Cemilan", "Pisang Goreng Coklat Susu", 26000),
        ("Cemilan", "Pisang Goreng Keju Susu", 26000),
        ("Cemilan", "Roti Panggang Coklat Keju", 26000),
        ("Cemilan", "Roti Panggang Srikaya", 27000),
        ("Cemilan", "Roti Panggang Keju Susu", 30000),
        ("Cemilan", "Roti Panggang Coklat Susu", 30000),
        ("Cemilan", "Roti Kaya", 22000),
        ("Cemilan", "Somay Ayam", 23000),
        ("Cemilan", "Pangsit Rebus", 39000),
        ("Cemilan", "Kentang Goreng", 26000),

        # Hidangan Penutup
        ("Hidangan Penutup", "Es Krim Boba", 31000),
        ("Hidangan Penutup", "Kopi Es Krim", 31000),
        ("Hidangan Penutup", "Roti Es Krim", 25000),

        # Kopi Bubuk
        ("Kopi Bubuk", "Kopi Bubuk 200 gr", 70000),
        ("Kopi Bubuk", "Kopi Bubuk 500 gr", 130000),
    ],

    # ------------------------------------------------------------------
    # Cattu Coffee (dari foto menu)
    # ------------------------------------------------------------------
    "Cattu Coffee": [
        # Signature & Coffee
        ("Coffee", "Cattu Signature", 38000),
        ("Coffee", "Kopi Susu Meow", 23000),
        ("Coffee", "Kopi Susu Aren Meow", 28000),
        ("Coffee", "Snowcat", 30000),

        # Non Coffee
        ("Non Coffee", "Choco Latte", 35000),
        ("Non Coffee", "Milo Latte", 28000),
        ("Non Coffee", "Lychee Tea", 32000),
        ("Non Coffee", "Lemon Tea", 28000),
        ("Non Coffee", "Royal Milk Tea", 35000),

        # Makanan
        ("Makanan", "Nasi Jinggo", 18000),
        ("Makanan", "Fish & Chips", 30000),
        ("Makanan", "Mie Goreng Ayam", 28000),
        ("Makanan", "Mie Goreng Seafood", 35000),
        ("Makanan", "Cattu Fried Rice", 35000),
        ("Makanan", "Nasi Goreng Teri Cabe Hijau", 30000),
    ],

    # ------------------------------------------------------------------
    # Weng Coffee (dari foto menu; M = Medium, L = Large, harga dalam ribuan)
    # ------------------------------------------------------------------
    "Weng Coffee": (
        _ml("Kopi Series", [
            ("Es Kopi Susu", 16, 20), ("Es Kopi Susu Mint", 20, 24),
            ("Cappuccino Coffee Jelly", 18, 22), ("Es Kopi Yogurt", 20, 24),
            ("Es Kopi Regal", 20, 24), ("Es Kopi Coklat", 20, 24),
            ("Es Kopi Jelly Uncle Weng", 20, 24), ("Es Kopi Matcha", 20, 24),
            ("Es Kopi Milo", 18, 22), ("Es Kopi Keju", 20, 24),
            ("Es Kopi Macchiato", 20, 24), ("Es Kopi Vanilla Float", 22, 26),
            ("Es Kopi Avocado", 24, 28), ("Banana Coffee Float", 22, 26),
            ("Klepon Coffee Float", 22, 26),
        ])
        + _ml("Milk Series", [
            ("Japanese Matcha", 20, 24), ("Vanilla Milk", 20, 24),
            ("Mango Sticky Rice", 24, 28), ("Taro Milk", 20, 24),
            ("Choco Milk", 22, 26), ("Hojicha Milk", 20, 24),
            ("Bubble Gum Milk", 20, 24), ("Thai Tea Milk", 22, 26),
            ("Hojicha Mint", 22, 26), ("Klepon Milk", 22, 26),
            ("Banana Milk", 20, 24), ("Avocado Milk", 22, 26),
            ("Hojicha Macchiato", 22, 26), ("Mango Milk Cheese", 22, 26),
            ("Strawberry Milk Cheese", 22, 26), ("Kiwi Milk Cheese", 22, 26),
            ("Strawberry Float Milky Way", 24, 28),
            ("Strawberry Pinky Macchiato", 22, 26),
            ("Strawberry Pinky Mint", 22, 26), ("Klepon Macchiato", 22, 26),
            ("Banana Macchiato", 22, 26),
        ])
        + _k("Soft Cream - Choco", [
            ("Opera Sweet Choco", 10), ("Emilia Choco Browny", 18),
            ("Colosseum Choco Almond", 18), ("Hokkaido Crunchy Choco", 18),
            ("Belgium Choco Berries", 18), ("Aquila Choco Mangoes", 18),
        ])
        + _k("Soft Cream - Vanilla", [
            ("Liberty Vanilla", 10), ("Pisa Vanilla Choco", 18),
            ("Eiffel Vanilla Berries", 18), ("Sky Tree Vanilla Mangoes", 18),
            ("Merlion Vanilla Almond", 18), ("Khalifa Vanilla Browny", 18),
        ])
        + _k("Soft Cream - Coffee", [
            ("Alaska Coffee and Cream", 10), ("Dallas Coffee Choco", 18),
            ("Harbin Coffee Almond", 18), ("Cappadocia Coffee Berries", 18),
            ("Cartado Coffee Mangoes", 18), ("Americano Coffee Browny", 18),
        ])
        + _k("Soft Cream - Yogurt", [
            ("Skyro Yogurt", 12), ("Bulgarian Yogurt Berries", 20),
            ("Victoria Yogurt Browny", 20), ("Salsa Yogurt Choco", 20),
            ("Dutch Lady Mangoes", 20), ("Victoria Yogurt Almond", 20),
        ])
        + _k("Snacks", [
            ("Kentang", 15), ("Kentang Balado", 18), ("Sosis", 15),
            ("Tela-tela", 15), ("Nugget Goreng", 15), ("Onion Ring", 15),
            ("Chicken Pop", 18), ("Buncis Goreng Crispy", 15),
            ("Bakso Goreng Ayam", 15), ("Bakso Goreng Sapi", 15),
            ("Tahu Goreng Crispy", 15), ("Tahu Cabe Garam", 18),
            ("Jamur Goreng Crispy", 18), ("Chicken Wings", 22),
            ("Bakwan Goreng (5 pcs)", 15), ("Snack Platter", 20),
            ("Mini Pangsit", 15), ("Tela Madu", 15), ("Ayam Balado", 15),
        ])
        + _k("Pisang Goreng", [
            ("Pisang Goreng Keju", 15), ("Pisang Goreng Coklat", 15),
            ("Pisang Goreng Srikaya", 15),
            ("Pisang Goreng Pop Original", 18), ("Pisang Goreng Pop Keju", 18),
            ("Pisang Goreng Pop Srikaya", 18), ("Pisang Goreng Pop Coklat", 18),
            ("Pisang Goreng XXL Original", 18), ("Pisang Goreng XXL Keju", 18),
            ("Pisang Goreng XXL Srikaya", 18), ("Pisang Goreng XXL Coklat", 18),
        ])
        + _k("Dimsum", [
            ("Pengkang", 15), ("Siomay", 15), ("Lumpia Basah", 15),
            ("Tahu Telur", 15), ("Chai Kue Bengkuang", 15),
            ("Chai Kue Keladi", 15), ("Chai Kue Kentang", 15),
        ])
    ),

    # ------------------------------------------------------------------
    # Warkop SGN (dari foto menu; harga dalam ribuan)
    # ------------------------------------------------------------------
    "Warkop SGN": (
        _k("Makanan", [
            ("Indomie Goreng/Rebus (semua varian)", 8),
            ("Indomie + Telur/Kornet", 12),
            ("Indomie + Telur & Kornet", 16),
            ("Mie Goreng Spesial SGN", 20),
            ("Nasi Goreng / Mie Goreng Telur", 20),
            ("Nasi Ayam Spesial SGN", 20),
            ("Nasi Goreng Teri Medan", 20),
            ("Nasi Goreng Kecombrang", 20),
            ("Nasi Goreng Teri Medan + Telur", 20),
            ("Nasi Goreng Spesial SGN", 20),
            ("Nasi Goreng Kornet", 20),
            ("Sate Taichan", 15),
            ("Nasi Soto Ayam", 22),
            ("Nasi Chicken Katsu", 25),
        ])
        + _k("Camilan", [
            ("Tahu Tempe Campur", 8), ("Bubur Kacang Hijau", 8),
            ("Roti Bakar 1 Topping", 12), ("Roti Bakar 2 Topping", 15),
            ("Kentang Goreng", 12), ("Pisang Goreng Gula Aren", 15),
            ("Cireng", 15), ("Platter Spesial SGN", 20),
            ("Singkong Keju", 20),
        ])
        + _k("Minuman", [
            ("Minuman Sachet (semua varian)", 6), ("Kopi Hitam", 6),
            ("Kopi Susu", 8), ("Kopi Spesial SGN", 10), ("Teh Manis", 5),
            ("Teh Susu", 6), ("Teh Telur", 10), ("Teh Spesial SGN", 10),
            ("Susu Milo", 8), ("Soda Susu", 10), ("Soda Gembira", 12),
            ("Matcha", 10), ("Thai Tea", 10), ("Chocolate Spesial SGN", 12),
            ("Es Segar Spesial SGN (Timun)", 10), ("Air Mineral", 5),
        ])
        + _k("Tambahan", [
            ("Kerupuk", 3), ("Nasi Putih", 5), ("Telur Dadar/Ceplok", 5),
            ("Telur Kampung", 5), ("Omelet", 15),
        ])
    ),

    # ------------------------------------------------------------------
    # Tropic Coffee (dari foto menu; harga di menu belum termasuk PBJT 10%,
    # di sini sudah ditambah pajak dan dibulatkan ke ribuan). Buka 24 jam.
    # ------------------------------------------------------------------
    "Tropic Coffee": (
        _tx("Signature", [
            ("Aren", 20000), ("Honey Dew", 20000), ("Creamy", 20000),
            ("Pandan", 22727), ("Aren Milk Tea", 20000),
        ])
        + _tx("Best Coffee", [
            ("Butterscotch", 28182), ("Buttercream", 28182),
            ("Salted Caramel", 28182), ("Avocado Creamy", 28182),
            ("Mocchachino", 28182), ("Pistachio", 28182), ("Hazelnut", 24545),
        ])
        + _tx("Coffee", [
            ("Americano", 20000), ("Cappuccino", 20000),
            ("Coffee Latte", 20000), ("Espresso", 13636),
        ])
        + _tx("Non Coffee", [
            ("Chocomalt", 25455), ("Red Velvet", 25455), ("Taro", 25455),
            ("Cotton Milky (ice only)", 25455), ("Apple Milky (ice only)", 25455),
        ])
        + _tx("Matcha Tropic", [
            ("Matcha Creamy", 24545), ("Matcha Berry", 24545), ("Matcha Aren", 24545),
        ])
        + _tx("Tea", [
            ("Lychee Tea", 20000), ("Lemon Tea", 20000), ("Tropical Tea", 20000),
        ])
        + _tx("Mocktail", [
            ("Cotton Peach", 25455), ("Salsa Picano", 25455),
            ("Strawberry Mojito", 25455),
        ])
        + _tx("Maincourse", [
            ("Nasi Goreng Beef", 31818), ("Nasi Goreng Ayam Crispy", 28182),
            ("Nasi Goreng Teriyaki", 28182), ("Nasi Goreng Oriental", 28182),
            ("Nasi Goreng Tropic", 20000), ("Mie Goreng Tropic", 20000),
        ])
        + _tx("Ricebowl", [
            ("Mentai Beef", 31818), ("Teriyaki Blackpepper Beef", 31818),
            ("Ayam Crispy Asam Manis", 26364), ("Ayam Cabe Kemangi", 26364),
            ("Ayam Crispy Sambal Bawang", 25455),
            ("Kulit Ayam Crispy Cabe Garam", 20000),
        ])
        + _tx("Pasta", [
            ("Carbonara Chicken", 28182), ("Aglio Chicken", 28182),
            ("Spaghetti Blackpepper", 20000),
        ])
        + _tx("Crispy Chicken Steak", [
            ("Mushroom Sauce", 30000), ("Blackpepper Sauce", 28182),
            ("BBQ Sauce", 28182),
        ])
        + _tx("Snacks", [
            ("Loaded Fries", 30000), ("Chicken Wings (pedas manis)", 25455),
            ("Chicken Popcorn", 25455), ("Onion Ring", 20000),
            ("Pisang Goreng Keju", 18182), ("Ubi Goreng", 18182),
            ("French Fries", 18182), ("Long Potato", 18182),
            ("Tahu Cabe Garam", 18182),
        ])
        + _tx("Add Ons", [
            ("Nasi Putih", 7272), ("Telur", 7272), ("Air Mineral", 10000),
            ("Ice Cube", 3636), ("Double Shot (coffee)", 5455),
        ])
    ),

    # ------------------------------------------------------------------
    # Tanabar Coffee (dari layar pemesanan; harga seperti tertera di layar)
    # ------------------------------------------------------------------
    "Tanabar Coffee": [
        ("Coffee Flavour", "Butterscotch Latte", 28000),
        ("Coffee Flavour", "Con Heilo", 27000),
        ("Coffee Flavour", "Ribery", 30000),
        ("Coffee Flavour", "Sea Salt Caramel", 28000),
        ("Coffee Flavour", "Tanabar Classic", 25000),
        ("Coffee Flavour", "Tanabar Coffee", 25000),
        ("Non Coffee", "Chocolatte", 26000),
        ("Non Coffee", "Creamy Lotus", 28000),
        ("Non Coffee", "Matcha", 26000),
        ("Snack", "Chicken Strip & Fries", 25000),
        ("Snack", "French Fries", 18000),
        ("Snack", "Pop Corn Chicken", 22000),
        ("Snack", "Skena", 35000),
        ("Snack", "Tahu Cabe Garam", 20000),
    ],

    # ------------------------------------------------------------------
    # Mero (dari foto menu minuman; harga dalam ribuan). Buka 09.00-00.00.
    # ------------------------------------------------------------------
    "Mero Coffee": (
        _k("Coffee", [
            ("Mero Coffee", 30), ("Signature", 25), ("Coffee Coconut Milk", 25),
            ("Chezzy Latte", 29), ("Mocha Supreme", 25), ("Butterscotch", 35),
            ("Dirty Salted Caramel", 35), ("Latte", 29), ("Cappuccino", 29),
            ("Conhielo", 22), ("Kopiko", 23), ("Classic Coffee", 25),
            ("Americano", 22), ("Collagen Americano", 29), ("Tropic Noir", 29),
            ("Peach Amber", 29),
        ])
        + _k("Comfort Sips", [
            ("Matcha", 35), ("Klepon Matcha", 38), ("Dirty Matcha", 35),
            ("Collagen Matcha", 39), ("Chocolate", 35), ("Creamy Oreo Cascade", 29),
            ("Strawberry Korean Milk", 31), ("Strawberry Yogurt", 29),
        ])
        + _k("Smoothies", [
            ("Blur Elixir", 32), ("Dragon Boost", 32), ("Morning Glow", 32),
            ("Pink Energy", 32), ("Green Revive", 32),
        ])
        + _k("Refreshers", [
            ("Kiwi Yakult", 30), ("Butterfly Era", 30), ("Mango Tango", 37),
            ("Lecy Punch", 30), ("Lavender", 30), ("Raspberry", 30),
        ])
        + _k("Alternatives", [
            ("Mineral", 12), ("Tea", 12), ("Lychee Tea", 25), ("Lemon Tea", 25),
            ("Peach Tea", 25), ("Tropical Blush", 27), ("Tea Blossom", 27),
        ])
    ),

    # ------------------------------------------------------------------
    # Lokale Coffee (dari foto menu; harga di menu belum termasuk PBJT 10%,
    # di sini sudah ditambah pajak. Dua kolom harga dibaca Regular & Large).
    # ------------------------------------------------------------------
    "Lokale Coffee": (
        _txs("Coffee", [
            ("Kopi Susu Lokale", 15455, 20000), ("Kopi Susu Raya", 21818, 26364),
            ("Americano", 18182, 22727), ("Aren Latte", 20000, 25455),
            ("Salty Foam Caffe Latte", 20000, 25455),
            ("Salted Caramel Latte", 20000, 25455),
            ("Lokale Signature Macchiato", 20000, 25455),
            ("Flower Latte", 20000, 25455), ("Caffe Latte", 20000, 25455),
            ("Hazelnut Latte", 25455, 30000), ("Butterscotch Latte", 25455, 30000),
            ("Butterscotch Sea Salt Latte", 28182, 32727),
            ("Oat Latte", 28182, 32727),
        ])
        + _txs("Fusion Coffee", [
            ("Mocha Milo Latte", 18182, 22727), ("Matcha Caffe Latte", 18182, 22727),
            ("Creamy Biscuit Latte", 20000, 25455),
            ("Lychee Shot Americano", 20000, 25455),
            ("Lemon Punch Americano", 20000, 25455),
            ("Berry Splash Americano", 20000, 25455),
        ])
        + _txs("Macchiato", [
            ("Choco Macchiato", 20000, 25455), ("Ovaltine Macchiato", 20000, 25455),
            ("Matcha Macchiato", 20000, 25455), ("Mango Macchiato", 20000, 25455),
        ])
        + _txs("Milk Tea Series", [
            ("Lokale Milk Tea", 18182, 22727), ("Choco Milk Tea", 18182, 22727),
            ("Brown Sugar Milk Tea", 18182, 22727),
        ])
        + _txs("Milk Series", [
            ("Honey Yuzu Milk", 18182, 22727), ("Korean Strawberry Milk", 20000, 25455),
            ("Red Velvet", 20000, 25455), ("Klepon Creamy Latte", 20000, 25455),
            ("Klepon Bubble Latte", 20000, 25455),
            ("Belgian Choco Milk", 23636, 29091),
            ("Japanese Green Tea Milk", 23636, 29091),
        ])
        + _txs("Tea", [
            ("Jasmine Tea", 15455, 20000), ("Mango Tea", 16364, 20909),
            ("Strawberry Tea", 16364, 20909), ("Lychee Tea", 16364, 20909),
            ("Sunny Lemon Tea", 18182, 22727),
        ])
        + _tx("Lokale-IN 225 ml", [
            ("Kopi Susu Lokale", 20000), ("Kopi Susu Raya", 26364),
            ("Lokale Milk Tea", 21818), ("Flower Latte", 21818),
            ("Aren Latte", 23636), ("Salted Caramel Latte", 23636),
        ])
        + _tx("Lokale-IN 1 Liter", [
            ("Kopi Susu Lokale", 80000), ("Kopi Susu Raya", 90000),
            ("Kopi Milo", 80000), ("Brown Sugar Milk Tea", 80000),
            ("Lokale Milk Tea", 80000), ("Choco Milk Tea", 80000),
        ])
        + _tx("Topping & Add On", [
            ("Bubble", 3636), ("Coffee Jelly", 6364), ("Popping Boba", 6364),
            ("Double Shot Espresso", 11818), ("Oat Milk", 11818),
            ("Single Shot Espresso", 6364), ("Salted Caramel", 5455),
            ("Hazelnut", 5455),
        ])
        + _tx("Main Dish", [
            ("Teriyaki Beef", 31818), ("Yakiniku Beef", 31818),
            ("Blackpepper Beef", 31818), ("Smoked Beef Carbonara", 31818),
            ("Teriyaki Chicken", 28182), ("Mentai Chicken", 28182),
            ("Crispy Chicken Cabe Hijau", 28182), ("Salt & Chilli Chicken", 28182),
            ("Salted Egg Chicken", 31818), ("Nasi Ayam Sambal Matah", 31818),
        ])
        + _tx("Local Favorites", [
            ("Nasi Goreng Chilli Oil", 23636), ("Nasi Goreng Nusantara", 23636),
            ("Nasi Goreng Teri Medan", 23636), ("Mie Gole", 23636),
            ("Soto Ayam", 23636), ("Soto Betawi", 40000),
            ("Burning (bubur kuah kuning, 08.00-10.00 WIB)", 18182),
            ("Telur Mata Sapi", 3636), ("Nasi Putih", 6364),
        ])
        + _tx("Side Dish", [
            ("Tela-Tela", 15455), ("French Fries", 18182),
            ("Salt & Chilli Tofu", 20000), ("Fried Banana Original", 20000),
            ("Fried Banana Keju", 22727), ("Fried Banana Srikaya", 22727),
            ("Chicken Wings", 25455), ("Chicken Fries", 25455),
            ("Chicken Wings Garlic", 30000), ("Loaded Fries", 30000),
        ])
    ),

    # ------------------------------------------------------------------
    # Lao Kopitiam (dari foto menu; harga dalam ribuan)
    # ------------------------------------------------------------------
    "Lao Kopitiam": (
        _k("Kembali ke Tradisi", [
            ("Kopi Tubruk", 8), ("Kopi Hitam Saring", 9), ("Kopi Susu Panas", 11),
            ("Sanger Aceh Panas", 11), ("Kopi Susu Jahe", 11),
            ("Es Kopi Susu Authentic", 16),
        ])
        + _k("Beranjak Modern", [
            ("Es Kopi Susu Vanilla", 18), ("Es Kopi Susu Salted Caramel", 18),
            ("Es Kopi Susu Butterscotch", 20),
        ])
        + _k("Minuman Dingin", [
            ("Teh Es Lemon Selasih", 15), ("Es Milo Malaya", 18),
            ("Teh Susu Thailand", 18), ("Es Coklat Panjang Umur", 18),
        ])
        + _k("Minuman Hangat", [
            ("Jahe Hangat", 8), ("Jahe Hangat Susu", 10),
            ("Teh Hangat Ala Thailand", 13), ("Milo Hangat Malaysia", 13),
            ("Teh Susu Hangat Thailand", 13), ("Coklat Panas", 13),
        ])
        + _k("Makanan Ringan", [
            ("Gabin Fla", 10), ("Jemput-Jemput", 10), ("Bakwan Gunting", 12),
            ("Pisang Goreng Srikaya", 12), ("Roti Gembong Bakar Coklat", 13),
            ("Roti Gembong Bakar Keju", 13), ("Roti Gembong Bakar Srikaya", 13),
            ("Roti Gembong Bakar Kacang", 13), ("Mantao Goreng", 15),
            ("Ubi Goreng Berbawang", 15),
        ])
    ),

    # ------------------------------------------------------------------
    # MENU BELUM ADA NAMA KAFENYA (foto bergambar bunga, harga dalam ribuan).
    # Ganti "NAMA KAFE BELUM DIISI" dengan nama kafe persis seperti di database.
    # ------------------------------------------------------------------
    "NAMA KAFE BELUM DIISI": (
        _k("Nasi", [
            ("Nasi Ayam Goreng Laos", 25), ("Nasi Ayam Bakar", 25),
            ("Nasi Goreng Telur", 18), ("Nasi Goreng Spesial", 23),
        ])
        + _k("Nasi Bakar", [
            ("Nasi Bakar Ayam Kemangi", 22), ("Nasi Bakar Cumi Asin", 25),
        ])
        + _k("Ricebowl", [
            ("Ricebowl Beef (teriyaki/blackpepper)", 25),
            ("Ricebowl Chicken (teriyaki/blackpepper)", 22),
            ("Ricebowl Chicken Popcorn (mayo/spicy mayo)", 22),
        ])
        + _k("Ramen (pilih level pedas 0-3)", [
            ("Chicken Tori Ramen", 22), ("Beef Tori Ramen", 25),
        ])
        + _k("Mie", [("Mie Tek Tek Rebus", 18), ("Mie Tek Tek Goreng", 18)])
        + _k("Snack", [
            ("Mix Platter Savory (french fries, sosis, nugget)", 20),
            ("Dimsum Mentai", 16), ("French Fries", 15), ("Cireng Sambel Rujak", 15),
            ("Risol Mayo", 15), ("Croffle Ice Cream", 15), ("Sosis Bakar", 12),
            ("Pisang Karamel", 10), ("Keju Aroma", 10),
        ])
        + _k("Coffee", [
            ("Kopi Hitam Ndeso", 12), ("Americano", 12), ("Vanilla Latte", 16),
            ("Pandan Leaf Coffee", 16), ("Fajar (kopi susu)", 16),
            ("Senja (kopi gula aren)", 17), ("Salted Caramel Latte", 18),
            ("Butterscotch Sea Salt Latte", 18),
        ])
        + _k("Non Coffee", [
            ("Matcha Latte", 15), ("Matcha Berry", 18),
            ("Milkshake (chocolate/strawberry/vanilla)", 15),
            ("Signature Chocolate", 15), ("Strawberry Milk", 15),
            ("Blue Lemonade", 15), ("Jeruk Peras (hot/ice)", 10),
            ("Lemon Tea", 8), ("Lychee Tea", 8), ("Peach Tea", 8),
            ("Jasmine Tea (hot/ice)", 8), ("Mineral Water", 5),
        ])
    ),

    # ------------------------------------------------------------------
    # Haruna (dari foto menu; harga dalam ribuan)
    # ------------------------------------------------------------------
    "Haruna": (
        _k("Signature", [
            ("Kopi Susu Haruna", 23), ("Kopi Susu Aren", 23),
            ("Strawberry Milk", 25), ("Blackpink", 28), ("Orangepresso", 25),
            ("Agni", 25), ("Edelweiss", 25), ("Love Potion", 28),
            ("SaltNic", 23), ("Sweet Crunch", 25),
        ])
        + _hi("Coffee", [
            ("Espresso", 15, None), ("Americano", 18, 20),
            ("Cappuccino", 23, 26), ("Latte", 23, 26),
            ("Affogato", None, 25), ("Cafe Con Hielo", None, 23),
            ("Sea Salt Latte", None, 28), ("Kopi Susu Cokelat", None, 25),
            ("Spanish Latte", None, 20),
        ])
        + _hi("Non Coffee", [
            ("Taro Latte", 27, 24), ("Redvelved", 27, 24), ("Matcha", 27, 24),
            ("Cotton Candy Blue", None, 24), ("Kelepon Latte", None, 27),
            ("Chocolate", 27, 24),
        ])
        + _k("Tea", [("Peach Tea", 19), ("Lychee Tea", 18)])
        + [("Tea", "Specialty Tea (Hot)", 25000,
            "Black tea, Earl Grey, green tea, chamomile, lavender, jasmine, dll.")]
        + _k("Mocktail", [
            ("Lalita", 23), ("Krisna", 23), ("Sunset", 25),
            ("Strawberry Squash", 25), ("Rosalina", 25), ("Keshwari", 25),
        ])
        + _k("Main Course", [
            ("Nasi Goreng Hongkong", 26), ("Nasi Goreng Kampoeng", 30),
            ("Chicken Karaage Bowl", 26), ("Chicken Karaage Curry", 30),
            ("Chicken Katsu Bowl", 26), ("Chicken Katsu Curry", 30),
            ("Chicken Teriyaki Bowl", 28), ("Beef Teriyaki Bowl", 30),
            ("Beef Curry Bowl", 32), ("Aglio Olio", 24), ("Carbonara", 28),
            ("Bolognaise", 25), ("Mie Nyemek", 18), ("Indomie Dower", 18),
            ("Nasi Gila", 20),
        ])
        + _k("Snack", [
            ("French Fries", 18), ("Onion Ring", 20), ("Strawberry Toast", 24),
            ("Vanilla Toast", 24), ("Pisang Goreng Keju", 16),
            ("Chicken Wing", 22), ("Spicy Chicken Wing", 25),
            ("Ice Cream Bowl", 15), ("Tahu Cabe Garam", 18),
            ("Cassava Balado", 18), ("Sandwich", 20), ("Sate Taichan", 20),
        ])
        + _k("Extra", [
            ("Ice Cream", 5), ("Caramel Syrup", 2), ("Vanilla", 2),
            ("Hazelnut", 2), ("Milk Substitution", 5),
            ("Telur Mata Sapi", 5), ("Nasi Putih", 5),
        ])
    ),

    # ------------------------------------------------------------------
    # Goffee Doughnuts & Coffee (dari foto menu; harga dalam ribuan).
    # Kolom minuman dibaca Hot / Regular / Large.
    # ------------------------------------------------------------------
    "Goffee": (
        _k("Doughnuts", [
            ("Doughnut Pistachio Kunafa", 20), ("Doughnut Srikaya", 14),
            ("Doughnut Lotus Biscoff", 14), ("Doughnut Nutella", 14),
            ("Doughnut Nutella Cheese", 14), ("Doughnut Martabak", 14),
            ("Doughnut Plain / Gula Salju", 12), ("Doughnut Tiramisu Nougat", 14),
            ("Doughnut Cheese Nougat", 14), ("Doughnut Chocolate Nougat", 14),
            ("Doughnut Chocolate Oreo", 14), ("Doughnut Chocolate", 14),
            ("Doughnut Chocolate Cheese", 14), ("Doughnut Peanut Butter", 14),
            ("Doughnut Tiramisu Oreo", 14), ("Doughnut Tiramisu Biscoff", 14),
            ("Doughnut Tiramisu", 14), ("Doughnut Cheese", 14),
            ("Box of 6 Mix Flavour", 70),
            ("Box of 6 Signature Pistachio Kunafa", 100),
        ])
        + _k("Dessert", [
            ("Vanilla Basque Cheesecake", 39), ("Brownies", 25),
            ("Ice Cream Brownies", 35), ("Sea Salt Brownies", 35),
            ("Friday Ice Cream (vanilla, caramel topping)", 27),
            ("Saturday Ice Cream (vanilla, biscoff crumbs)", 27),
            ("Sunday Ice Cream (vanilla, oreo crumbs)", 27),
            ("Affogato", 32),
        ])
        + _k("Savory", [
            ("Singkong", 36), ("Cireng", 36), ("French Fries", 36),
            ("Fried Chicken Tofu", 39), ("Barbeque Fries", 39),
            ("Kaarage & Chips", 47), ("Sausage & Chips", 47),
            ("Bakso Goreng", 47), ("Mix Platter", 56),
        ])
        + _k("V60 Manual Brew", [
            ("Indonesia Beans", 35), ("International Beans", 45),
            ("Limited Series", 75),
        ])
        + _hrl("Specialty Coffee", [
            ("Espresso", 22, None, None), ("Long Black (Robusta)", 24, 24, 32),
            ("Americano (Arabica)", 25, 25, None), ("Magic", 30, None, None),
            ("Dark Cappuccino", None, 30, 38), ("Latte", 30, 30, None),
            ("24H Goffee Latte", 25, 25, 32), ("Dirty Coffee", None, 31, None),
            ("Mocha", 33, 33, 41),
        ])
        + _k("Signature Creme Series", [
            ("Sea Salt Creme Brown", 31), ("Sea Salt Creme Caramel", 31),
            ("Sea Salt Creme Dirty Matcha", 35),
            ("Sea Salt Creme Black Sesame", 35), ("Sea Salt Creme Black", 31),
            ("Sea Salt Creme Strawberry Oat", 33),
            ("Sea Salt Creme Earl Grey", 31), ("Sea Salt Creme Matcha", 31),
            ("Sea Salt Creme Chocolate", 31),
        ])
        + _hrl("Smoothies", [
            ("Cookies & Cream", None, 30, 38), ("Lotus Biscoff Milk", None, 30, 38),
            ("Peanut Butter Milk", None, 30, 38),
        ])
        + _hrl("Refreshment", [
            ("Lemongrass Tea", 26, 26, 34), ("Earl Grey Milk Tea", 30, 30, 38),
            ("Earl Grey Tea", 26, 26, 34),
            ("Sparkling Markisa Lemonade", None, 30, 38),
            ("Orange Matcha", None, 31, None), ("Orange Chocomalt", None, 31, None),
            ("Strawberry Chocomalt", None, 31, None),
            ("Strawberry Matcha", None, 31, None),
            ("Summer in Tokyo", None, 30, None), ("Mango Matcha", None, 31, None),
        ])
        + _k("Add-On", [
            ("Syrup (pandan, vanilla, salted caramel)", 3), ("Oat Milk", 6),
            ("Sea Salt Creme", 6), ("Extra Shot", 6), ("Orange Honey", 6),
            ("Strawberry Pure", 6), ("Mango Pure", 6), ("Ice Cream", 6),
        ])
    ),

    # ------------------------------------------------------------------
    # Asiang (dari foto menu; harga rupiah penuh, Dine In vs Take Away)
    # ------------------------------------------------------------------
    "Asiang Coffee": (
        _dt("Minuman Panas", [
            ("Kopi Saring", 7000, 7000), ("Kopi Tubruk", 7000, 7000),
            ("Kopi Susu", 10000, 11000), ("Kopi Susu Tubruk", 10000, 11000),
            ("Teh", 5000, 6000), ("Teh Susu", 10000, 11000),
            ("3 in 1 Kopi Yinyang", 10000, 11000), ("Milo", 12000, 13000),
            ("Mocha", 13000, 13000), ("Susu", 10000, 11000),
            ("Oat Milo", 14000, None), ("Jahe", 6000, None),
            ("Jahe Susu", 11000, None),
        ])
        + _dt("Minuman Dingin", [
            ("Kopi Es", 9000, 9000), ("Kopi Susu Es", 12000, 12000),
            ("Teh Es", 5000, 6000), ("Teh Susu Es", 12000, 12000),
            ("Es 3 in 1 Kopi Yinyang", 12000, 12000), ("Milo Es", 14000, 14000),
            ("Mocha Es", 15000, 15000), ("Susu Es", 12000, 12000),
            ("Mineral", 5000, None), ("Extrajoss", 6000, None),
            ("Extrajoss Susu", 11000, None), ("Es Batu", 1000, None),
        ])
    ),

    # ------------------------------------------------------------------
    # Nineteeneighteen (1918) Coffee & Space (dari foto menu; ribuan)
    # ------------------------------------------------------------------
    "Nineteeneighteen Coffee & Space": (
        _k("Coffee", [
            ("Caramel Macchiato", 30), ("1918 Signature", 18),
            ("Praline Macchiato", 25), ("Macadamia", 25), ("Dolce Latte", 23),
            ("Cappuccino", 20), ("Brown Sugar Latte", 23),
            ("Butterscotch Latte", 28), ("Americano", 18), ("Latte", 18),
        ])
        + _k("Signature", [
            ("Redvelvet Choco", 25), ("Nutella Choco", 28),
            ("Brown Sugar Choco", 25), ("Peanuts Choco", 28),
            ("Banana Choco", 25), ("Smoothies", 25), ("Matcha Choco", 25),
            ("Taro Choco", 25), ("Puding Choco", 25),
            ("Strawberry Choco Mousse", 25), ("Oreo Choco Mousse", 25),
        ])
        + _k("Food", [
            ("Special Beef - Beef Blackpepper", 30),
            ("Special Beef - Beef Teriyaki", 30),
            ("Special Chicken - Chicken Blackpepper", 30),
            ("Special Chicken - Chicken Teriyaki", 30),
            ("Nasi Goreng", 25),
        ])
    ),

    # ------------------------------------------------------------------
    # MENU DIMSUM BELUM ADA NAMA KAFENYA (harga rupiah penuh).
    # Ganti "DIMSUM - NAMA KAFE BELUM DIISI" dengan nama kafe di database.
    # ------------------------------------------------------------------
    "DIMSUM - NAMA KAFE BELUM DIISI": _dt("Dimsum", [
        ("Kwotie", 13000, None), ("Siomay", 16000, None),
        ("Bakpao Telor Asin", 14000, None), ("Bakpao Pandan", 14000, None),
        ("Mantao Steam", 14000, None), ("Lumpia Steam", 16000, None),
        ("Ceker Steam", 16000, None), ("Mantao Goreng", 14000, None),
        ("Lumpia Goreng", 13000, None), ("Ikado", 13000, None),
        ("Crispy Wonton", 13000, None), ("Luti Gendang", 14000, None),
    ]),

    # ------------------------------------------------------------------
    # 5cm Coffee & Eatery (dari foto menu; harga dalam ribuan)
    # ------------------------------------------------------------------
    "5cm Coffee & Eatery": (
        _k("Coffee", [
            ("5cm Signature", 15), ("Con Hielo", 17), ("Vanilla Sweet Coffee", 22),
            ("Caramello", 22), ("Affogato", 22), ("Matcha Coffee", 22),
            ("Ceremix Butterscotch", 24), ("Salted Caramel", 25),
            ("Caramel Macchiato", 24), ("Pop Cheese Delight", 27),
            ("Pistachio Coffee", 29),
        ])
        + _k("Espresso Based", [
            ("Single Espresso", 8), ("Double Espresso", 16), ("Americano", 17),
            ("Cappuccino", 22), ("Latte", 25),
        ])
        + _k("Manual", [("V60", 25), ("Vietnam Drip", 15), ("Japanese", 25), ("Tubruk", 16)])
        + _k("Non Coffee", [
            ("Chocolatte", 22), ("Matcha", 22), ("Red Velvet", 22),
            ("Vanilla Sweet Milk", 22), ("Black Charcoal", 23),
            ("Pistachio Cheese Deluxe", 27), ("Lotus", 25), ("Matchaberry", 25),
            ("Berry In Love", 23), ("Avocamilk", 27), ("5 Berries", 27),
        ])
        + _k("Tea & Mocktail", [
            ("Lemon Tea", 17), ("Lychee Tea", 18), ("Mango Tea", 18),
            ("Lemonico", 20), ("Pinekiw Punch", 20), ("Summer Breeze", 25),
        ])
        + _k("Additional Topping", [("Vanilla Sweet Cream", 6), ("Umami Cheese Cream", 8)])
    ),

    # ------------------------------------------------------------------
    # CW Coffee (CW@Coffee, Jl. Tani Makmur No. 2; dari foto menu; ribuan)
    # ------------------------------------------------------------------
    "CW Coffee": (
        _k("Coffee", [
            ("Americano Arabica", 16), ("Arabica Coffee Milk", 23),
            ("Arenga Coffee", 29), ("Black Sesame Coffee", 25),
            ("Caffe Latte", 25), ("Cappuccino", 29), ("Cappuccino Cincau", 32),
            ("Choco Coffee", 29), ("Classic Caffe Latte", 20),
            ("Coconut Coffee Milk", 25), ("Espresso Romano", 25),
            ("Long Black Robusta", 11), ("Robusta Coffee Milk", 20),
        ])
        + _k("Ice Coffee", [
            ("Avocado Coffee", 40), ("Caramel Coffee", 36), ("Hazelnut Coffee", 36),
            ("Oreo Coffee", 32), ("Vanilla Coffee", 36),
            ("Vanilla/Choco Protein Coffee", 30),
        ])
        + _k("Creamy Coffee Series", [
            ("Creamy Coffee Original", 15),
            ("Creamy Coffee Caramel/Hazelnut/Vanilla", 18),
            ("Creamy Coffee Upsize", 19),
        ])
        + _k("Non Coffee", [
            ("Avocado Latte", 36), ("Black Sesame Latte", 22),
            ("Brown Sugar Boba Milk", 29), ("Choco Boba Latte", 32),
            ("Choco Nut", 36), ("Chocolate Special", 20), ("Cookies N Cream", 29),
            ("Grass Jelly Milk", 19), ("Green Tea Latte", 24), ("Hot Cocoa", 22),
            ("Hot Red Velvet Latte", 22), ("Hot Taro Latte", 22), ("Java Tea", 10),
            ("Java Tea Latte", 20), ("Lemon Java Tea", 17), ("Lemon Squash", 20),
            ("Lychee/Orange/Mango Tea", 23), ("Lycheenade", 26),
            ("Mango Berry Yogurt", 28), ("Mango Smoothie", 29),
            ("Mango/Lychee/Orange Jelly Milk", 28), ("Mangoren Squash", 25),
            ("Matcha Boba Latte", 32), ("Matcha Milk Yogurt", 25),
            ("Milo Choco Chips", 29), ("Milo Latte", 17), ("Milo Yogurt", 25),
            ("Nano Fruity", 27), ("Red Velvet Boba Latte", 27),
            ("Red Velvet Choco Latte", 27), ("Sparkling Mango Berry", 30),
            ("Strawberry Red Velvet", 32), ("Strawbreezy", 28),
            ("Taro Boba Latte", 27), ("Taro Choco Latte", 27),
            ("Varian Milk Tea", 20),
        ])
        + _k("Burger & Toast", [
            ("Chicken Burger", 34), ("Chicken Sandwich", 32),
            ("Ropang Srikaya/Chocolate/Keju", 22),
        ])
        + _k("Main Course", [
            ("Chicken Karaage Rice", 36), ("Chicken Katsu Curry", 36),
            ("Chicken Steak", 34), ("Ebi Yakimeshi", 22), ("Nasi Goreng Beef", 39),
            ("Nasi Goreng Seafood", 39), ("Nasi Telur Kecap", 15),
            ("Scrambled Egg", 26), ("Spaghetti Bolognese", 29),
            ("Spicy Cheesy Chicken", 31), ("Tahu Telur Surabaya", 23),
        ])
        + _k("Noodle Series", [
            ("Chicken Katsu Noodle", 30), ("Cyber Fried Noodle", 20),
            ("Cyber Noodle Soup", 18),
        ])
        + _k("Rice Bowl", [
            ("Ayam Saus Telur Asin", 38), ("Beef Blackpepper", 42),
            ("Beef Bulgogi", 40), ("Chicken Blackpepper", 32),
            ("Chicken Katsu Teriyaki", 32),
        ])
        + _k("Snack", [
            ("Banana Chocolate & Cheese", 28),
            ("Crispy Banana Coklat/Keju/Srikaya", 25),
            ("Crispy Banana Original", 22), ("CW Mix Snack", 30),
            ("Cyber French Fries", 21), ("Cyber Fried Chicken", 21),
            ("Fried Fishball", 28), ("Stik Talas", 20), ("Tahu Cabe Garam", 17),
            ("Tela-tela", 17),
        ])
        + _k("Dim Sum", [
            ("Chai Kue", 13), ("Bapao Pandan", 19), ("Bapao Telur Asin", 19),
            ("Hakau", 19), ("Lumpia Goreng", 19), ("Lumpia Kukus", 19),
            ("Siomay", 19), ("Kwotie", 19),
        ])
    ),

    # ------------------------------------------------------------------
    # Cano Workspace Coffee & Eatery (dari foto menu; harga SUDAH termasuk
    # PB1 10%; buka 07.00-23.00, last order dapur 22.00 / bar 22.30)
    # ------------------------------------------------------------------
    "Cano Coffee": (
        _k("Signature Kopi Susu", [("Aren", 22), ("Melon", 22), ("Creamy", 22)])
        + _k("Basic Coffee", [
            ("Espresso", 20), ("Americano", 23), ("Latte", 25), ("Cappuccino", 25),
        ])
        + _k("Flavoured Americano (Arabica)", [
            ("Ameripeach", 28), ("Ameriapple", 28), ("Amerilemon", 28),
            ("Amerimango", 28), ("Americola", 28),
        ])
        + _k("Best Coffee", [
            ("Salted Butterscotch", 30), ("Salted Hazelnut", 30), ("Salted Caramel", 30),
        ])
        + _k("Tea Series", [("Peach Tea", 20), ("Lychee Tea", 20), ("Lemon Tea", 20)])
        + _k("Non Coffee", [
            ("Matcha Creamy", 28), ("Red Velvet", 28), ("Taro", 28), ("Choco Creamy", 28),
        ])
        + _k("Main Course", [
            ("Nasi Capchay", 28), ("Nasgor Teriyaki", 28), ("Nasgor Cabe Hijau", 28),
            ("Mie Goreng", 28),
        ])
        + _k("Ricebowl Ayam Crispy", [
            ("Sambal Hijau", 28), ("Sambal Bawang", 28), ("Sambal Matah", 28),
        ])
        + _k("Snack", [
            ("Long Potato", 20), ("French Fries", 20), ("Pisang Goreng Keju Susu", 23),
            ("Ubi Goreng", 20), ("Tahu Cabe Garam", 20), ("Ayam Popcorn", 30),
        ])
        + _k("Add-Ons", [
            ("Telur", 8), ("Nasi Putih", 8), ("Mineral", 11), ("Ice Cube", 4),
            ("Arabica Shot", 6),
        ])
    ),

    # ------------------------------------------------------------------
    # MENU BELUM ADA NAMA KAFENYA #2 (foto "Kitchen Selection" + "Black/White";
    # harga dalam ribuan). Ganti nama kunci dengan nama kafe persis di database.
    # Catatan: di foto ada satu baris harga "27" tanpa nama (di bawah Sakurata)
    # -> dilewati. Belum diketahui apakah harga sudah termasuk pajak.
    # ------------------------------------------------------------------
    "KITCHEN SELECTION - NAMA KAFE BELUM DIISI": (
        _k("Main Course", [
            ("Gyudon", 45), ("Shrimp Salted Egg", 45), ("Ayam Goreng Saus Gulai", 40),
            ("Beef Rice Blackpepper", 45), ("Chicken Grill Bali Sauce", 42),
            ("Rosemary Sirloin Buttered Mushroom", 85),
        ])
        + _k("Roasted Chicken", [
            ("Roasted Chicken Whole", 90), ("Roasted Chicken Half", 60),
            ("Roasted Chicken Quarter", 36), ("Roasted Chicken Quarter Package", 45),
        ])
        + _k("Small Bites", [
            ("Two Sides Chicken Wings", 37), ("Potato Wedges", 35),
            ("Tahu Cabe Garam", 35), ("BBQ Loaded Fries", 39),
            ("Chicken Prawn Seaweed Rolls", 39),
        ])
        + _k("Toast", [("Peanut Butter Berry", 38), ("Moz-Art", 36), ("Banana Bliss", 36)])
        + _k("Salad", [("Thai Shrimp Salad", 39), ("Roasted Chicken Salad", 43)])
        + _k("Pasta", [("Spicy Aglio e Olio (udang opsional)", 40), ("Creamy Mushroom", 43)])
        + _k("Black", [
            ("Espresso", 21), ("Long Black", 27), ("Filter Coffee", 29),
            ("Japanese Drip", 29), ("Kurasi", 33), ("RasaKarsa", 33), ("Sakurata", 28),
        ])
        + _k("White", [
            ("Magic", 27), ("Latte", 29), ("Mochacino", 29), ("Piccolo", 26),
            ("Caramel Macchiato", 29), ("Milky Conhielo", 26), ("Cortado", 26),
            ("Frappucino", 28), ("Kopijo", 30), ("Kopi Susu Madu", 30),
            ("Kopi Susu Aren", 30), ("Morning Dew", 30), ("Affogato", 28),
        ])
    ),
}

# Nama lain untuk Nordu (di Instagram: @kopinomordua)
MENU["Kopi Nordu"] = MENU["Nordu Coffee"]

# Nama lain untuk kafe baru (jaga-jaga nama di database berbeda)
MENU["Aming"] = MENU["Aming Coffee"]
MENU["Kopi Aming"] = MENU["Aming Coffee"]
MENU["Cattu"] = MENU["Cattu Coffee"]
MENU["Weng"] = MENU["Weng Coffee"]
MENU["SGN Warkop"] = MENU["Warkop SGN"]
MENU["Warkop Sgn"] = MENU["Warkop SGN"]
MENU["Mero"] = MENU["Mero Coffee"]
MENU["Lokale"] = MENU["Lokale Coffee"]
MENU["Lao Kopi Tiam"] = MENU["Lao Kopitiam"]
MENU["Asiang"] = MENU["Asiang Coffee"]
MENU["Kopi Asiang"] = MENU["Asiang Coffee"]
MENU["Warkop Asiang"] = MENU["Asiang Coffee"]
MENU["1918 Coffee & Space"] = MENU["Nineteeneighteen Coffee & Space"]
MENU["1918 Coffee Space"] = MENU["Nineteeneighteen Coffee & Space"]
MENU["198 Coffee & Space"] = MENU["Nineteeneighteen Coffee & Space"]
MENU["Nineteen Eighteen Coffee & Space"] = MENU["Nineteeneighteen Coffee & Space"]
MENU["5cm"] = MENU["5cm Coffee & Eatery"]
MENU["5cm Coffee"] = MENU["5cm Coffee & Eatery"]
MENU["5 cm Coffee & Eatery"] = MENU["5cm Coffee & Eatery"]
MENU["CW@Coffee"] = MENU["CW Coffee"]
MENU["CW Coffee & Eatery"] = MENU["CW Coffee"]
MENU["Cano"] = MENU["Cano Coffee"]
MENU["Cano Workspace"] = MENU["Cano Coffee"]
MENU["Cano Workspace Coffee & Eatery"] = MENU["Cano Coffee"]

# Kafe yang dianggap warkop (menu lebih sederhana, tanpa ukuran).
# Kafe yang sudah punya menu sendiri di MENU tidak memakai ini.
_WARKOP = ("warkop", "kopi tiam", "weng")
_T_WARKOP = [("Minuman", "Kopi hitam", 0.0), ("Minuman", "Kopi susu", 0.1), ("Minuman", "Teh tarik", 0.1),
             ("Minuman", "Es teh manis", 0.0), ("Minuman", "Es jeruk", 0.1), ("Makanan", "Pisang goreng", 0.3),
             ("Makanan", "Roti bakar", 0.4), ("Makanan", "Mi instan telur", 0.55)]

# Menu kafe: (kategori, nama, posisi harga 0=harga_min..1=harga_max, ukuran, info)
# ukuran: "RLB" = Regular/Large/Bottle, "RL" = Regular/Large, "" = satu harga
_T_CAFE = [
    ("Flavored Coffee", "Kopi Susu Basic", 0.0, "RLB", None),
    ("Flavored Coffee", "Kopi Susu Aren", 0.2, "RLB", None),
    ("Flavored Coffee", "Kopi Susu Salted Caramel", 0.25, "RLB", None),
    ("Flavored Coffee", "Kopi Susu Butterscotch", 0.25, "RLB", "Hot/iced"),
    ("Flavored Coffee", "Kopi Susu Vanilla", 0.25, "RL", None),
    ("Classic Coffee", "Americano", 0.05, "RL", "Hot/iced"),
    ("Classic Coffee", "Cafe Latte", 0.3, "RL", "Hot/iced"),
    ("Classic Coffee", "Cappuccino", 0.3, "RL", "Hot/iced"),
    ("Non Coffee", "Es Teh Lemon", 0.05, "RL", None),
    ("Non Coffee", "Matcha Latte", 0.4, "RL", "Hot/iced"),
    ("Non Coffee", "Chocolate", 0.35, "RL", "Hot/iced"),
    ("Makanan", "Kentang Goreng", 0.55, "", None),
    ("Makanan", "Roti Bakar", 0.5, "", None),
    ("Makanan", "Nasi Goreng", 1.0, "", None),
]


def _norm(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def _round_k(value):
    """Bulatkan ke ribuan terdekat."""
    return int(round(value / 1000.0)) * 1000


def _find(name):
    keys = {_norm(k): k for k in MENU}
    k = _norm(name)
    if not k:
        return None
    if k in keys:
        return keys[k]
    # nama di database sering lebih panjang/pendek (mis. "Elsana Coffee Untan")
    for nk, orig in keys.items():
        if len(nk) >= 6 and (k.startswith(nk) or nk.startswith(k)):
            return orig
    close = difflib.get_close_matches(k, keys, n=1, cutoff=0.85)
    return keys[close[0]] if close else None


def _generic(name, lo, hi):
    if any(w in (name or "").lower() for w in _WARKOP):
        return [(c, n, _round_k(lo + f * (hi - lo))) for c, n, f in _T_WARKOP]
    items = []
    for cat, item, f, sizes, info in _T_CAFE:
        base = _round_k(lo + f * (hi - lo))
        if sizes == "RLB":
            prices = {R: base, L: _round_k(base * 1.22), B: _round_k(base * 4.4)}
        elif sizes == "RL":
            prices = {R: base, L: _round_k(base * 1.22)}
        else:
            prices = base
        items.append((cat, item, prices, info))
    return items


def menu_for(name, price_min=None, price_max=None):
    """Kembalikan {kategori: [{'name','price','prices','info'}]} untuk satu kafe.

    prices = dict ukuran->harga (atau None bila hanya satu harga),
    price  = harga terendah, dipakai bila prices kosong.
    """
    hit = _find(name)
    items = MENU.get(hit) if hit else None
    if not items:
        lo, hi = int(price_min or 15000), int(price_max or 40000)
        items = _generic(name, lo, hi)
    out = {}
    for row in items:
        cat, item, price = row[0], row[1], row[2]
        info = row[3] if len(row) > 3 else None
        prices = price if isinstance(price, dict) else None
        single = min(prices.values()) if prices else price
        out.setdefault(cat, []).append(
            {"name": item, "price": single, "prices": prices, "info": info})
    return out
