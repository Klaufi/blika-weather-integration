# Blika Weather – Home Assistant (0.1.0-beta.2)

Óopinber Home Assistant custom integration fyrir veðurspár Bliku. Umsjónarmaður verkefnisins hefur fengið leyfi fyrir API-notkun. Þetta er sjálfstætt samfélagsverkefni, ekki opinber vara Bliku. Gagnagjafinn er Blika (https://www.blika.is/). Útgáfan er beta til prófunar. API-gagnasnið og aðgengi geta breyst.

## Uppsetning með HACS

1. Opnaðu **HACS → ⋮ → Custom repositories**.
2. Sláðu inn `https://github.com/Klaufi/blika-weather-integration` og veldu flokkinn **Integration**.
3. Veldu **Blika Weather → Download**, og veldu `main` ef engin útgáfa er tiltæk.
4. Endurræstu Home Assistant.
5. Farðu í **Settings → Devices & services → Add integration → Blika Weather**.
6. Leitaðu að staðarheiti, póstnúmeri eða stöðvarnúmeri og veldu réttan stað.

Þetta er sérsniðin HACS-geymsla, ekki enn hluti af sjálfgefnu HACS-úrvali. Gert er ráð fyrir Home Assistant 2025.12 eða nýrra; samhæfi þarf að staðfesta í beta-prófun.

## Handvirk uppsetning

1. Taktu afrit af Home Assistant áður en ný custom integration er sett upp.
2. Sæktu ZIP-skrá af geymslunni (Code → Download ZIP) og afþjappaðu henni. Afritaðu möppuna `custom_components/blika_weather/` í `/config/custom_components/blika_weather/`.
3. Gakktu úr skugga um að `/config/custom_components/blika_weather/manifest.json` sé til (engin tvöföld undirmappa).
4. Endurræstu Home Assistant.
5. Opnaðu **Settings → Devices & services → Add integration → Blika Weather**.
6. Leitaðu eftir staðarheiti, póstnúmeri eða spástöðvarnúmeri. Veldu rétta niðurstöðu. Allur stöðvalistinn er sóttur beint frá Bliku. Leitaðu beint inni í einum valreit, án sérstaks leitarskrefs eða 80 niðurstaðna takmörkunar. Nýju WN3-staðirnir birtast efst og líkan er merkt við hvern stað.
7. Skildu reitinn fyrir mælistöð auðan til að nota eingöngu spá. Ef þú hefur staðfest mælistöðvarnúmer geturðu slegið það inn og staðfest síðan heiti þess. Mæli- og spástöðvarnúmer eru **ekki** sama talnakerfið.
8. Í Developer tools → States skaltu finna `weather.blika_...` og athuga eigindirnar. Dæmi fyrir Akureyri: `weather.blika_akureyri`. Nákvæmt entity ID getur verið annað ef nafn árekstur er til staðar.

Bættu við annarri staðsetningu á sama hátt. Hver staðsetning fær eigin config entry og weather entity. Sama spástöðvarnúmer er ekki hægt að bæta við tvisvar.

### Breyta staðsetningu eftir uppsetningu

1. Opnaðu **Settings → Devices & services → Blika Weather**.
2. Veldu **Configure** við viðkomandi uppsetningu (eða **⋮ → Reconfigure**).
3. Smelltu á staðarvalið og skrifaðu heiti eða númer. Veldu nýjan stað.
4. Uppfærðu eða tæmdu valfrjálsa mælistöðvarreitinn. Staðfestu nýja mælistöð ef óskað er eftir því.
5. Vistaðu. Integrationið endurhleðst sjálfkrafa.

Sama config entry og skráða entity ID haldast óbreytt, en birtingarheiti veðurentity-sins fylgir nýja staðnum. Þú þarft ekki að eyða því eða laga öll dashboard-kort. Eldri beta.1 uppsetningar flytjast sjálfkrafa yfir í nýja stillingasniðið. Sæktu bara nýjustu útgáfu af `main` í HACS og endurræstu Home Assistant.

### Akureyri

- Spástöðvarnúmer: **26**, eða leitaðu að Akureyri.
- Valfrjálst mælistöðvarnúmer: **3471** (raunmælingar Akureyrar, aðskilin API-slóð). Staðfestu við uppsetningu að mælistöðin sé rétt.

### Íslenskir stafir

Bæði `nafn` og `nafnleit` eru leiðrétt áður en þau eru birt eða notuð í leit. UTF-8 er lesið beint, og texti sem hefur þegar skemmst við Latin-1 / Windows-1252 afkóðun er lagaður ef hann er endurheimtanlegur. T.d. verður HofsÃ³s að Hofsós, Ã“lafsfjÃ¶rÃ°ur að Ólafsfjörður. Leita má að Reykjavík eða Reykjavik, Þórshöfn eða Thorshofn. Stöðvarnúmer og póstnúmer hjálpa við samnefnda staði.

### Dashboard

`examples/bubble-card.yaml` er valfrjálst Bubble Card sýnidæmi. Krafist er Bubble Card og `weather_forecast` module. Settu YAML-kóðann í Manual card og breyttu öllum tilvikum af `weather.blika_akureyri` ef entity ID þitt er annað.

Einnig er hægt að prófa innbyggða kortið án HACS-viðbóta:

```yaml
type: weather-forecast
entity: weather.blika_akureyri
show_current: true
show_forecast: true
forecast_type: daily
```

## Hvernig gögnin virka

- Staðalisti: https://static.blika.is/stodvar.json — 9.327 einstök spástöðvarnúmer á þeim tíma sem listinn var skoðaður (23. desember 2026). Listinn er sóttur þegar uppsetningar- eða stillingagluggi er opnaður; ekki verið að sækja spár fyrir allar stöðvarnar.
- Líkan er valið sjálfkrafa:
  - **WN3 (2,5 km):** Reykjavík (4), Selfoss (13), Akureyri (26), Ísafjörður (37) og Egilsstaðir (52). Slóð: `GetWN3ForecastDag/{stodid}/{year}/{month}/{day}/`.
  - **Eldra líkan (3/9 km):** Aðrir staðir. Slóð: `GetBlikaForecast1klst/{stodid}/`. Staðfest með lifandi API-svari fyrir Hofsós.
  - Spá er sannreynd fyrir valinn stað áður en hann er vistaður; ekki er fullyrt að spá sé til fyrir alla staði listans.
- Uppfærsla: Einu sinni á klukkustund fyrir hverja uppsetta staðsetningu, núverandi dagur og fimm næstu dagar. Allt að sex beiðnir fyrir WN3, ein beiðni fyrir eldra líkanið og ein aukabeiðni ef mælistöð er valin. Engar auka beiðnir við smelli á kort eða beiðni um forecast.
- Klukkustundaspá: tiltækir spápunktar frá núverandi klukkustund. Spáin er ekki mæling.
- Dagaspá: reiknuð úr 24 klukkustundarpunktum hvers heils sólarhrings. Hæsti/lægsti hiti, algengasta veðurtákn 08–19 (jafntefli nálægt hádegi) og summa úrkomugilda ef öll eru tiltæk. Úrkomusvið `r` er túlkað sem mm á klukkustund í þessari beta; nákvæm skilgreining þarf staðfestingu hjá Bliku. Óheill dagur er ekki látinn líta út fyrir að vera heil dagaspá. Sé spá aðeins til frá 06:00 í dag birtast næstu heilu dagar í dagaspá. Tákn fyrir dagaspá getur því verið frábrugðið vef Bliku.
- Núverandi veður: gildi fyrir núverandi klukkustund úr spánni, nema valkvæð raunmælistöð veiti gilda mælingu sem er innan 90 mínútna. Ef eldra líkanið byrjar á næstu klukkustund er vistaður spápunktur fyrir núverandi klukkustund notaður ef hann er til, annars er næsta klukkustund merkt `forecast_next_hour`. Veðurtákn og skýjahula (ef heildarskýjahula er tiltæk) koma úr spánni; það á einnig við þótt hitastig og vindur séu mæld. Engin gömul mæling er sögð ný. Ef mælistöðin bilar eða verður of gömul er sjálfkrafa farið yfir í spá.
- Raunmæligögn: `https://api.blika.is/faAthuganir/{vistod}` (CSV). Sæki aðeins sérstaklega valda mælistöð. API skilar nokkurra daga mæligögnum, en aðeins nýjasta nothæfa gildið er geymt. Ef vantar gild mæligögn á nýjasta tímapunkti getur eldra gilt hitagildi verið valið, innan fyrrgreindra aldursmarka. 
- Engin persónugögn frá Home Assistant (húsnúmer, GPS heimilis eða fólk) eru send í leit; aðeins þegar spá er sótt er fyrirliggjandi opinbert stöðvarnúmer sent til Bliku.

### Eigindir til prófunar

| Eigind | Merking |
|---|---|
| `forecast_station_id` | Númer spástaðar |
| `forecast_station` | Heiti spástaðar |
| `forecast_model` | WN3 eða legacy |
| `forecast_resolution_km` | Upplausn reikninets í km, ef API gefur upp |
| `current_data_source` | observation, forecast, forecast_next_hour eða unavailable |
| `condition_data_source` | forecast, forecast_next_hour eða unavailable |
| `forecast_model_run` | Tími keyrslu veðurlíkans fyrir núverandi klukkustund |
| `forecast_valid_at` | Tímapunktur klukkustundaspár |
| `forecast_symbol` | Óbreytt Blika-tákn (gagnlegt við prófanir) |
| `observation_station_id` | Valfrjálst mælistöðvarnúmer |
| `observation_station` | Heiti raunmælistöðvar ef mæligögn eru tiltæk |
| `observation_time` | Síðasta nothæfa mæling |
| `observation_status` | not_configured, fresh, stale eða error |
| `last_fetch` | Síðasti árangursríki gagnasöfnunartími |
| `incomplete_forecast_dates` | Dagar án 24 gildra klukkustundarpunkta eða án aðgangs að spá |

Skoðaðu dagaspá og klukkustundaspá í **Developer tools → Actions**, t.d.:

```yaml
action: weather.get_forecasts
target:
  entity_id: weather.blika_akureyri
data:
  type: daily
```

Breyttu `type` í `hourly` til að prófa klukkustundaspána.

## Beta-prófun og næstu skref

33 sjálfstæð próf á gagnavinnslu, hermdu HTTP-viðmóti, líkanavali og hermdum stillingaglugga stóðust. Prófað er að breyta stöð án þess að tapa entity-auðkenni. Allar Python-skrár voru syntax-prófaðar. JSON þýðingar og YAML-prufukort voru lesin. Home Assistant Core er ekki uppsett í þróunarumhverfinu, þannig að samþættingin hefur ekki verið keyrð í raunverulegu HA tilviki. Veðurspár Akureyrar og Hofsóss, ásamt stöðvalistanum, voru skoðaðar með lifandi API-svörum; ekki er fullyrt að spá sé tiltæk fyrir alla 9.327 staðina. Við uppsetningu er valinn staður sannreyndur sérstaklega. Beta-kóðinn er tiltækur á `main` í þessari geymslu.

Prófaðu fyrst Akureyri með og án raunmælinga (notaðu Configure til að breyta eða fjarlægja mælistöð), síðan aðra staðsetningu, t.d. Reykjavík, og berðu saman við blika.is. Athugaðu sérstaklega dagaspá, núverandi hitastig, veðurtákn og íslensk heiti. Athugasemdir í Settings → System → Logs hjálpa ef uppsetning tekst ekki. HACS-notendur fjarlægja fyrst config entries og síðan integrationið í HACS, og endurræsa Home Assistant.

### Prófa gagnavinnsluna utan Home Assistant

Úr rót geymslunnar með Python 3.11+ og aiohttp:

```sh
python -m unittest discover -s tests -v
```

Prófanir innihalda sýnishorn af raunverulegu gagnasniði og sérsmíðuð jaðartilvik; þær þurfa ekki aðgang að netinu.
