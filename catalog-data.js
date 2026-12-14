const catalogData = (() => {
  const categories = {
    bele: "Постельное бельё",
    mahra: "Махровые изделия",
    spalnye: "Подушки, одеяла и защитные чехлы",
    tapochki: "Одноразовые махровые тапочки"
  };

  const photos = {
    sheet: "catalog-sheet.jpg",
    duvet: "catalog-duvet.jpg",
    pillow: "catalog-pillow.jpg",
    towel: "catalog-towel.jpg",
    robe: "catalog-robe.jpg",
    mat: "catalog-mat.jpg",
    openSlipper: "catalog-open-slipper.jpg",
    closedSlipper: "catalog-closed-slipper.jpg",
    protector: "catalog-protector.jpg"
  };

  const linen = ["Белый сатин", "100% хлопок", "Плотность 125–140 г/м²"];
  const terry = ["Белый цвет", "100% хлопок"];
  const towel = [...terry, "Плотность 500 г/м²"];
  const mat = [...terry, "Плотность 700 г/м²"];
  const robe = [...terry, "Плотность 400 г/м²"];
  const filling = ["Наполнитель — полиэфирное волокно"];
  const protector = ["Резинки по углам"];
  const slippers = ["Белый цвет", "В индивидуальной упаковке"];

  // Категория, идентификатор, название, размер, цена с НДС, фотография и характеристики.
  const products = [
    ["bele", "pillowcase-50x70", "Наволочка с клапаном", "50 × 70 см", 246.50, "pillow", linen],
    ["bele", "pillowcase-70x70", "Наволочка с клапаном", "70 × 70 см", 297.50, "pillow", linen],
    ["bele", "sheet-160x240", "Простыня", "160 × 240 см", 756.50, "sheet", linen],
    ["bele", "sheet-220x240", "Простыня", "220 × 240 см", 1011.50, "sheet", linen],
    ["bele", "sheet-240x260", "Простыня", "240 × 260 см", 1181.50, "sheet", linen],
    ["bele", "duvet-cover-145x215", "Пододеяльник", "145 × 215 см", 1351.50, "duvet", linen],
    ["bele", "duvet-cover-175x215", "Пододеяльник", "175 × 215 см", 1606.50, "duvet", linen],
    ["bele", "duvet-cover-200x220", "Пододеяльник", "200 × 220 см", 1861.50, "duvet", linen],

    ["mahra", "hand-towel-30x50", "Полотенце для рук", "30 × 50 см", 161.50, "towel", towel],
    ["mahra", "face-towel-50x90", "Полотенце для лица", "50 × 90 см", 331.50, "towel", towel],
    ["mahra", "bath-towel-70x140", "Полотенце банное", "70 × 140 см", 671.50, "towel", towel],
    ["mahra", "783120506672", "Коврик для ног", "50 × 70 см", 416.50, "mat", mat],
    ["mahra", "terry-robe", "Халат махровый", "M–XXL", 2541.50, "robe", robe],

    ["spalnye", "pillow-50x70", "Подушка", "50 × 70 см", 671.50, "pillow", filling],
    ["spalnye", "pillow-70x70", "Подушка", "70 × 70 см", 841.50, "pillow", filling],
    ["spalnye", "blanket-140x205", "Одеяло всесезонное", "140 × 205 см", 1436.50, "duvet", filling],
    ["spalnye", "blanket-172x205", "Одеяло всесезонное", "172 × 205 см", 1691.50, "duvet", filling],
    ["spalnye", "blanket-200x220", "Одеяло всесезонное", "200 × 220 см", 2116.50, "duvet", filling],
    ["spalnye", "protector-90x200", "Наматрасник непромокаемый", "90 × 200 см", 841.50, "protector", protector],
    ["spalnye", "protector-160x200", "Наматрасник непромокаемый", "160 × 200 см", 1266.50, "protector", protector],
    ["spalnye", "protector-180x200", "Наматрасник непромокаемый", "180 × 200 см", 1436.50, "protector", protector],

    [
      "tapochki", "slippers-economy", "Тапочки махровые «Эконом»", "36–42", 59.50, "openSlipper",
      ["Открытый мыс", "Подошва ЭВА 3 мм", ...slippers]
    ],
    [
      "tapochki", "slippers-standard", "Тапочки махровые «Стандарт»", "36–42", 76.50, "closedSlipper",
      ["Закрытый мыс", "Подошва ЭВА 5 мм", ...slippers]
    ],
    [
      "tapochki", "slippers-comfort", "Тапочки махровые «Комфорт»", "42–46", 93.50, "closedSlipper",
      ["Закрытый мыс", "Подошва ЭВА 5 мм", ...slippers]
    ],
    [
      "tapochki", "slippers-premium", "Тапочки махровые «Премиум»", "36–46", 119.00, "closedSlipper",
      ["Закрытый мыс", "Подошва ЭВА 7 мм", ...slippers]
    ]
  ].map(([category, id, name, size, price, photo, specs]) => ({
    id,
    category,
    name,
    title: name + ", " + size,
    size,
    price,
    unit: category === "tapochki" ? "пару" : "1 шт.",
    specs,
    image: photos[photo]
  }));

  const formatRubles = new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  }).format;

  function formatPrice(price, unit) {
    const amount = formatRubles(price);
    return unit ? amount + " за " + unit + " с НДС" : amount;
  }

  function getProduct(id) {
    return products.find(product => product.id === id);
  }

  return { categories, products, formatPrice, getProduct };
})();
