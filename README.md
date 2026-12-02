# Улаанбаатарын орон сууцны үнийн таамаг / Ulaanbaatar apartment prices

[Монгол](#монгол) · [English](#english)

Хувийн судалгааны төсөл. Хөрөнгө оруулалтын зөвлөгөө биш.
A personal research project, not investment advice.

![Forecast](results/forecast_ub.png)

## Монгол

### Энэ юу вэ

ҮСХ (1212.mn) болон Монголбанкны нээлттэй өгөгдлөөр Улаанбаатарын орон сууцны үнийн өсөлтийг таамагласан
төсөл. Загвар бүрийг өнгөрсөн өгөгдөл дээр "тухайн үед мэдэгдэж байсан мэдээллээр л таамаглавал ямар алдаа гарах
байсан бэ" гэдгээр (rolling-origin backtest) шалгасан.

- Үндсэн үзүүлэлт: ҮСХ-ны орон сууцны үнийн индекс, сараар, 2022 оноос (2023-01 = 1.0). 1, 3, 6, 12 сарын таамаг.
- Нэмэлт: 6 төвийн дүүргийн 1 м²-ийн дундаж үнэ, улирлаар (2007 оноос, 2022 оны аргачлалын тасалдлыг холбосон).
- Шинэ болон хуучин байрны үнийн 12 сарын таамаг.
- unegui.mn-ийн зарын үнээр байршлын нөлөөг (төвөөс хэр хол) тооцсон загвар.

### Үр дүн

**Индекс (2026-10 хүртэлх өгөгдөл).** Үндсэн загвар нь сүүлийн 12 сарын өсөлт ба 2008–2021 оны урт хугацааны
дундаж өсөлтийн (жилд 6.1%) жигнэсэн дундаж. Жинг зөвхөн өнгөрсөн таамгийн алдаагаар сонгосон (одоо 0.6–0.7).
Интервал нь backtest-ийн бодит алдаанаас гаргасан.

| Хугацаа | Сар | Өсөлт | 80% интервал |
|---|---|---|---|
| 1 сар | 2026-11 | +0.5% | −0.9 … +2.0% |
| 3 сар | 2027-01 | +1.7% | −0.7 … +4.8% |
| 6 сар | 2027-04 | +3.4% | −0.8 … +8.0% |
| 12 сар | 2027-10 | +6.9% | −1.5 … +14.0% |

**Шинэ ба хуучин байр.** 2026-10-д 1 м²-ийн дундаж үнэ шинэ байранд 4.83 сая ₮, хуучин байранд 4.94 сая ₮.
ҮСХ-ны индексээр 12 сарын дараа шинэ байр +5.5% (80%: +1.7 … +10.9%), хуучин байр +6.5% (−1.0 … +15.4%) өсөх
төлөвтэй, өөрөөр хэлбэл 2027-10-д ойролцоогоор 5.1 ба 5.3 сая ₮/м². Ажиглалт цөөн (бие даасан 3–4 жил) тул
хоёрын ялгаа статистикийн хувьд найдвартай биш.

**Байршил.** 2026-12-02-нд unegui.mn-ээс 6 дүүргийн 2,960 зар цуглуулж, цэвэрлэсний дараа 2,836 үлдсэн.

| Сүхбаатарын талбайгаас | Бүх зар, медиан сая ₮/м² | Шинэ | Хуучин | Зарын тоо |
|---|---|---|---|---|
| 0–2 км | 5.15 | 4.93 | 5.30 | 995 |
| 2–4 км | 4.80 | 5.19 | 4.42 | 993 |
| 4–6 км | 3.92 | 4.29 | 3.65 | 296 |
| 6–10 км | 3.61 | 4.00 | 3.36 | 435 |
| 10+ км | 3.30 | 3.35 | 3.11 | 117 |

- Талбай, өрөө, давхрыг тогтмол барихад төвөөс 1 км холдох бүрт үнэ 5.3% буурдаг. Эхний 4 км-т 10.4%/км,
  4–10 км-т 4.5%/км, 10 км-ээс цааш бараг өөрчлөгдөхгүй.
- Ижил байршилд шинэ байр (сүүлийн 5 жилд ашиглалтад орсон эсвэл баригдаж буй) 7–12%-иар үнэтэй.
- Төвөөс 1 км дотор шинэ байрны медиан 8.5 сая ₮/м² (68 зарын 90% нь 7 саяас дээш).
- Байраар нь бүлэглэсэн 5-fold CV-д gradient boosting зарын үнийг дунджаар ~12%, OLS ~23%, энгийн медиан ~30%-ийн
  алдаатай таамагласан.

![Price vs distance](results/price_vs_distance.png)

**Бүтэлгүйтсэн оролдлого.** Бодлогын хүү, ипотекийн зээлийн өсөлт, ханш, инфляц зэрэг макро үзүүлэлтүүд таамгийг
сайжруулаагүй: тэдгээрийг ашигласан OLS, ridge, ARX загварууд энгийн суурь загвараас муу гарсан (4 улирлын
таамагт "өөрчлөлтгүй" таамгаас 26–93%-иар их алдаатай). Тиймээс бодлогын хүүний сценари оруулаагүй.

Бусад анхаарах зүйл:
- 2023–2026 оны индексийн backtest-д AR(1) болон 2022 оноос хойших дундаж өсөлт 3–12 сарын хугацаанд үндсэн
  загвараас бага алдаатай байсан. Тэд 2023–2025 оны жилийн ~11%-ийн өсөлтийг үргэлжлүүлдэг. Сүүлийн жилд өсөлт
  ~7% болж саарсан тул болгоомжтой загварыг үндсэн болгосон. Энэ бол миний сонголт, нотлогдсон зүйл биш.
- 2007–2021 оны цуваа сэжигтэй жигд: 2017–2021 онд бараг улирал бүр 0% өсөлттэй.
- 2022 онд ҮСХ аргачлал, нэгжээ сольсон. Холбосны дараа ч 2022Q1-д +13% үсрэлт үлдсэн.
- 2026 онд 1 м²-ийн дундаж үнэ буурч, индекс өссөн. Дундаж үнэ нь ямар байр зарагдсанаас хамаардаг.

### Ажиллуулах

Python 3.11+ хэрэгтэй.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts\run_all.py
```

`run_all.py` нь ҮСХ-оос өгөгдөл татаж (`fetch_data.py`), цэвэрлэж (`build_dataset.py`), backtest хийж
(`backtest.py`), таамаглана (`forecast.py`, `forecast_new_vs_existing.py`). `data/listings/`-д зарын өгөгдөл байвал
байршлын загварыг (`location_model.py`) мөн ажиллуулна. ҮСХ хүснэгтээ өөрчилбөл аль хүснэгт, аль алхам дээр
алдаа гарсныг хэлээд зогсоно. `--no-fetch` нь татсан өгөгдлөө дахин ашиглана.

**Зарын өгөгдөл.** Байршлын үр дүн нь 2026-12-02-ний өдрийн unegui.mn-ийн зарын үнээс тооцсон нэгтгэсэн
тоонууд (медиан, регрессийн коэффициент) юм. Сайтын үйлчилгээний нөхцөлийн 3.2-т агуулгыг зөвшөөрөлгүйгээр
хуулбарлах, түгээхийг хориглосон тул зарын түүхий өгөгдөл болон цуглуулсан скрипт энэ репод ороогүй.

### Өгөгдлийн эх сурвалж

- ҮСХ PXWeb API, data.1212.mn: орон сууцны үнийн индекс, 1 м²-ийн үнэ, ХҮИ, мөнгөний нийлүүлэлт, ханш, зээлийн
  хүү, ипотек, барилга. Хүснэгт бүрийн дугаар, нэгж, хугацааг [data/raw/SOURCES.md](data/raw/SOURCES.md)-д бичсэн.
- Монголбанк, mongolbank.mn: бодлогын хүү.
- unegui.mn: зарын үнэ (зөвхөн нэгтгэсэн үр дүн, түүхий өгөгдөл ороогүй).

2021Q4 → 2022Q1-ийн тасалдлыг хэрхэн холбосныг [data/processed/SPLICE_NOTES.md](data/processed/SPLICE_NOTES.md)-д тайлбарласан.

### Хязгаарлалт

- Индекс 2022 оноос л эхэлдэг. Интервалууд нэг л өсөлтийн үеийн (2023–2026) алдаанд суурилсан тул огцом уналт,
  ипотекийн хөтөлбөр, хүүгийн шок зэргийг бүрэн тусгахгүй.
- Өгөгдөл нийтлэгдэх хоцрогдлыг тооцоогүй.
- Байршлын загвар нь зарын үнэ (ихэвчлэн хэлцлийн үнээс өндөр), нэг өдрийн агшин зураг. 94 зарын байршил ойролцоо.
  Дүүрэг бүрээс ойролцоо тэнцүү тоогоор авсан тул хотын нийт зарын бүтцийг яг төлөөлөхгүй.
- 1 м²-ийн дундаж үнэ нь чанарын засваргүй энгийн дундаж.

### Лиценз

MIT. [LICENSE](LICENSE)-ийг үзнэ үү. Өгөгдөл нь эх сурвалжийнхаа нөхцөлөөр хамгаалагдана.

---

## English

### What this is

A forecast of Ulaanbaatar apartment price growth from public data published by the National Statistics Office
of Mongolia (NSO, 1212.mn) and the Bank of Mongolia. Every model is checked with a rolling-origin backtest: at each
past date it only sees the data that existed then, and its forecast is compared with what actually happened.

- Main target: the NSO housing price index, monthly from 2022 (2023-01 = 1.0), at 1, 3, 6 and 12 months.
- Also: average price per m² in the six central districts, quarterly since 2007, with the 2022 change of
  method spliced.
- 12-month forecasts for new and existing flats separately.
- A location model based on asking prices from unegui.mn listings.

### Findings

**Price index (data to 2026-10).** The main model is a weighted average of growth over the last 12 months and
the 2008–2021 long-run mean (6.1% a year). The weight is picked from past forecast errors only and is currently
0.6–0.7. Intervals come from the backtest errors, not from model assumptions.

| Horizon | Month | Growth | 80% interval |
|---|---|---|---|
| 1 month | 2026-11 | +0.5% | −0.9 … +2.0% |
| 3 months | 2027-01 | +1.7% | −0.7 … +4.8% |
| 6 months | 2027-04 | +3.4% | −0.8 … +8.0% |
| 12 months | 2027-10 | +6.9% | −1.5 … +14.0% |

**New vs existing flats.** In 2026-10 the average price was 4.83 million MNT/m² for new flats and 4.94 million
for existing ones. Using the NSO index, the 12-month forecast is +5.5% for new flats (80%: +1.7 … +10.9%) and
+6.5% for existing ones (−1.0 … +15.4%), or roughly 5.1 and 5.3 million MNT/m² in 2027-10. With only 3–4
independent years of history, the difference between the two is not meaningful.

**Location.** 2,960 listings from six districts were collected from unegui.mn on 2026-12-02; 2,836 remain after
cleaning.

| From Sukhbaatar Square | All, median mn MNT/m² | New | Older | Listings |
|---|---|---|---|---|
| 0–2 km | 5.15 | 4.93 | 5.30 | 995 |
| 2–4 km | 4.80 | 5.19 | 4.42 | 993 |
| 4–6 km | 3.92 | 4.29 | 3.65 | 296 |
| 6–10 km | 3.61 | 4.00 | 3.36 | 435 |
| 10+ km | 3.30 | 3.35 | 3.11 | 117 |

- Holding size, rooms and floor fixed, price per m² falls 5.3% for every km from the centre: about 10.4% per km
  in the first 4 km, 4.5% per km from 4 to 10 km, and roughly flat after that.
- New buildings (commissioned in the last 5 years or under construction) cost 7–12% more at the same location.
- New flats within 1 km of the centre have a median of 8.5 million MNT/m²; 90% of the 68 listings are above 7 million.
- In 5-fold CV with listings grouped by building, gradient boosting is off by about 12% on a typical listing,
  OLS by 23%, and the plain median by 30%.

**What did not work.** Macro variables (real policy rate, mortgage growth, exchange rate, inflation) did not
improve the forecasts. OLS, ridge and ARX models that use them were worse than the simple baselines, with 26–93%
higher error than a no-change forecast at four quarters. That is why there is no policy-rate scenario.

Other things to keep in mind:
- In the 2023–2026 index backtest, AR(1) and the post-2022 average growth beat the main model at 3–12 months,
  because they carry forward the ~11% a year of 2023–2025. Growth has slowed to about 7% in the last year, so I
  kept the more conservative model as the headline. That is a judgement call, not a tested result.
- The 2007–2021 series is suspiciously smooth: almost zero growth every quarter in 2017–2021.
- NSO changed its method and units in 2022. Even after the splice, 2022Q1 shows a +13% jump.
- In 2026 the average price per m² fell while the index rose. The average depends on which flats were sold.

### How to run

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts\run_all.py
```

`run_all.py` downloads the NSO data (`fetch_data.py`), builds the datasets (`build_dataset.py`), runs the
backtests (`backtest.py`) and the forecasts (`forecast.py`, `forecast_new_vs_existing.py`). If there are listings
in `data/listings/` it also runs `location_model.py`. If NSO changes a table, it stops and names the table and
step. Use `--no-fetch` to reuse the downloaded data. Settings are in `scripts/config.py`. Tests:
`pip install -r requirements-dev.txt`, then `pytest`.

**Listings.** The location results are aggregates (medians, regression coefficients) computed from asking
prices on unegui.mn on 2026-12-02. Clause 3.2 of the site's terms prohibits copying or redistributing its
content without permission, so the raw listings and the script that collected them are not published here.

### Data sources

- NSO PXWeb API, data.1212.mn: housing price index, price per m², CPI, money supply, exchange rates, loan rates,
  mortgages, construction. Table ids, units and date ranges are listed in [data/raw/SOURCES.md](data/raw/SOURCES.md).
- Bank of Mongolia, mongolbank.mn: policy rate.
- unegui.mn: asking prices (aggregate results only; the listings are not included).

The 2021Q4 to 2022Q1 splice is explained in [data/processed/SPLICE_NOTES.md](data/processed/SPLICE_NOTES.md).

### Limitations

- The index only starts in 2022, and the intervals come from a single period of rising prices (2023–2026). They
  will not fully cover a sharp fall or a shock to the mortgage programme or interest rates.
- Publication lags are ignored.
- The location model uses asking prices, usually above transaction prices, from one day. 94 listings have
  approximate map pins. Districts were sampled in roughly equal numbers, so the sample does not match the
  city-wide mix of listings.
- The price per m² averages are not adjusted for quality.

### License

MIT, see [LICENSE](LICENSE). The data remain under the terms of their sources.
