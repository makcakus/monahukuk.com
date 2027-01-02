---
name: reels-generator
description: >-
  m.o.n.a.law Instagram hesabı için güncel hukuk haberinden yüzsüz Instagram Reels
  üretir: doğrulanmış kaynaktan senaryo, kelime kelime beliren metin animasyonu,
  çizgili sütun arka planı, yerel Türkçe seslendirme, 1080x1920 MP4, kapak ve
  caption. Şu isteklerde tetiklenir: "reels yap", "reels üret", "bugünün reelsleri",
  "günün hukuku", "günlük hukuk reels'i", "bu haberi reels yap", "şu konuda reels", "Instagram videosu",
  "m.o.n.a.law için içerik", "reels it", "make a reel about X", "Instagram reel for X",
  ya da bir haber/konu yapıştırılıp "reels'e çevir" dendiğinde.
---

# reels-generator — m.o.n.a.law Reels

Her reels bir web sayfasıdır. Sahneler `template/scene.html`'den render edilir,
başsız Chromium'da zaman elle sürülerek kare kare çekilir ve ffmpeg ile
seslendirmeyle birleştirilir. Render tarafında ağ ya da API anahtarı kullanılmaz.
Ses de yerel üretilir (bölüm 2). Dış servis yoktur.

Yollar bu skill klasörüne göredir: `.claude/skills/reels-generator/`. Çıktılar depo
kökünde `output/reels/<slug>/` altına yazılır. Slug biçimi `YYYY-AA-GG-konu`.

İlk kullanımda bir kez `bash scripts/setup.sh` çalıştır. Chromium başlamazsa
README'deki nota bak.

## Kalıcı kurallar (kullanıcı kararı 30.12.2026: her video ve kapak bunlara göre hazırlanır)

Görünüm şablonda hazırdır, değiştirme; teslimden önce kapakta ve kartlarda tek tek kontrol et:
1. **Kapak tarihi büyük** (profil ızgarasında okunur): gün ve ay 160 px, yıl 84 px.
2. **Tarihin fontu başlıkla aynı** (Marcellus); kapakta tarih için başka font yok.
3. **Yıl ay adının altında, sağa yaslı**; son rakamı ay adının son harfiyle hizalı (30 ARALIK / 2026: 6, K'nin altında).
   **Tarih bloğu kartın sağına dayalı** (kullanıcı kararı 02.01.2027): yıl, Instagram'ın kalp düğmesinin hemen üstünde durur,
   sağ kenarları aynı hizadadır (x=987, yılın altı y<1030). Başlık solda kalır. Şablon bunu kendisi ayarlar.
4. **Çizimler gerçekçi 3B** (`resources/art`), her kartta farklı ve habere uygun; eski çizgi simgelere dönülmez.
5. **Seslendirme ve metinler geniş zamanda** (edilir, sayılır, olur), "-acak/-ecek" yok.
6. **Her teslimde üçü birlikte**: reel.mp4, cover.jpg ve sohbete yapıştırılmış caption. Video
   sonradan düzeltilip yeniden gönderilirse caption da (değişmese bile) yeniden yapıştırılır.

## 0. Günlük format: "Günün hukuku" bülteni

Her gün 1 reels, **o günün** hukuki gelişmeleri. İçinde **en az 1, en çok 10** haber olur
(kullanıcı kararı 23.11.2026: taze doğrulanmış haber 1–2 tane bile olsa video üretilir; 10'dan fazla
doğrulanmışsa vatandaşın geneline en çok dokunan 10'u). Yapı: kapak + 1–10 haber
sahnesi + kapanış (3–12 sahne). Haber sayısı azsa 5–7 haberli bülten ölçüsünde sesi uzatma; toplam 25–65 sn yeter. Süre 50–110 sn; 8+ haberde sahne başına 15–20 kelimelik vo
kullan. **"Bu hafta" gibi haftalık çerçeve kullanılmaz**: kapak ve kapanış günlük konuşur
("Bugün hukukta N gelişme", "Günün hukuku").

**Haber türleri** (hepsi alınabilir):
1. Resmî düzenlemeler: Resmî Gazete, kanun, yönetmelik, CB kararnamesi, tebliğ.
2. Yargı kararları: AYM, Yargıtay, Danıştay, AİHM, bölge adliye (içtihat ve norm denetimi).
3. Kurum kararları ve duyuruları: KVKK, Rekabet, BDDK, SPK, GİB, SGK, HSK, Adalet Bakanlığı, TBMM.
4. **Güncel olayların hukuki yönü:** gündemdeki bir olayın dayandığı ya da doğurduğu hukuki
   düzenleme/süreç. Şartı aynıdır: olay ve hukuki sonuç **resmî bir kaynakla** doğrulanır
   (mahkeme/kurum açıklaması, karar, ilgili mevzuat maddesi). Yalnızca haber sitesinde ya da
   X'te geçen iddia alınmaz; kişi adı, siyasi parti ve sürmekte olan yargılama konu edilmez.

### Haber nereden bulunur (aday bulma)

Aday bulmak için serbest kaynaklara bakılır, **hiçbiri tek başına doğrulama sayılmaz**:
- `WebSearch`: son 7 gün, genel gündem ("Anayasa Mahkemesi karar", "yargı paketi", "Resmî
  Gazete'de bugün", "yürürlüğe girdi" vb.).
- X (Twitter): `WebSearch` ile `allowed_domains: ["x.com", "twitter.com"]` kısıtlı arama.
  Avukat, baro ve haber hesaplarında ne konuşulduğuna bakmak için. Yalnızca "bu konu
  gündemde" sinyalidir; X'te okunan hiçbir bilgi reels'e olduğu gibi girmez.
- YargıMCP: `resmi_gazete_fihrist` (son 7–10 gün, her gün), `mevzuat_ara` (tarih
  aralığıyla yeni kanun, yönetmelik, CB kararı), `aym_ictihat_ara` (yeni norm denetimi ve
  bireysel başvuru kararları, `decision_date_start` ile), `ictihat_ara` (Yargıtay, Danıştay
  HGK/İBK ve daire kararları), `kurum_karari_ara` (KVKK, Rekabet, BDDK, SPK, GİB).
- Kurum duyuruları: TBMM, Adalet Bakanlığı, SGK, GİB, Rekabet, KVKK, BDDK, SPK.

Önce `legal_research_guide` ve gerekirse `hukuk_skill` ile araç kullanımına bak. Yargı PRO
kotası aylıktır ve her `*_getir` çağrısı kotadan düşer: önce `*_ara` ile ve snippet'lerle
ele, yalnız seçtiğin haberin metnini getir. Kota biterse **reels üretme**, kullanıcıya
nedenini bildir.

### Doğrulama kuralı (pazarlık yok)

Her haber için **birincil resmî kaynak metni** okunur: Resmî Gazete maddesi, mevzuat.gov.tr
metni, AYM/Yargıtay/Danıştay karar metni ya da kurum kararı. Haber sitesi, hukuk bürosu
yazısı ve X paylaşımı doğrulama sayılmaz. Reels'e giren her cümle, okuduğun metinde
bulunur:
- Sayı, tarih, tutar, madde numarası metinden birebir alınır.
- Yürürlük tarihi kanunun yürürlük maddesinden okunur ("yayımdan üç ay sonra" ise hesapla
  ve metindeki dayanağı yaz).
- Yargı kararında sonuç, hüküm bölümünden okunur; ayrıca gerekçe ve karşı oy ayrımına dikkat.
- Metinde olmayanı çıkarım olarak da yazma ("yeni düzenleme bekleniyor" gibi tahmin yok).
- Doğrulayamadığın haber reels'e girmez. Önce son 24–48 saate bak; 5–7 doğrulanmış habere
  ulaşamıyorsan pencereyi son 4 güne kadar genişlet (eski haberin gününü sahnede belirt: "Cuma
  günü yayımlanan…"); 1–2 haber kalsa bile video üret ve bildirimde haber sayısının az olduğunu
  söyle. **Video üretme** yalnızca hiç doğrulanmış haber yoksa ya da Yargı PRO kotası/erişim sorunu
  varsa; kullanıcıya nedenini bildir.
- `reel.json > sources`: her haber için kaynak etiketi, tarih, sayı ve bağlantı yazılır.

**Üniversite yönetmelikleri haber değildir (kullanıcı kuralı 24.11.2026):** bir üniversitenin
eğitim-öğretim, sınav, ana yönetmelik, merkez/enstitü yönetmeliği ya da değişikliği, fihristte
görülse bile ne videoya ne `backlog.json` birikimine alınır. Yalnızca YÖK mevzuatı gibi tüm
üniversiteleri/öğrencileri kapsayan genel düzenlemeler geniş ilgi ölçütüyle değerlendirilebilir.

### Haber birikimi (kullanıcı kuralı 24.11.2026: haberler kaçmasın)

Doğrulanmış ama videoya girmemiş haberler `backlog.json` dosyasında biriktirilir; video günlerinde
günün haberlerine eklenir.

- **Her çalışmada (video üretilsin ya da üretilmesin) önce `backlog.json` okunur.** Günün haberleri
  toplanırken doğrulanıp videoya girmeyen haberler (10'dan fazla haber çıktı, süre/yer yetmedi,
  video üretilmeyen gün, dolgu kademesi) `durum: "bekliyor"` ile eklenir. Önceki reel.json'lardaki
  haberler eklenmez; aynı `id` iki kez yazılmaz. `id`: `YYYY-AA-GG-kisa-konu`.
- Kayıt alanları: `kaynak_tarihi`, `eklendi`, `kademe` (`genis` = genel ilgi ölçütünü sağlar,
  `sinirda` = tek kuruma/sektöre özgü ama doğrulanmış), `baslik`, `olgular` (metinden birebir alınmış
  tek cümlelik olgular, madde no ile), `cite`, `kaynak` (`resmi_gazete:` ya da `ictihat` id'si),
  `durum`.
- **Video günü:** önce günün taze haberleri, sonra bekleyen `genis` kademe kayıtlar eklenir (en yeni
  kaynak tarihli önce), ardından bekleyen `sinirda` kayıtlar. Toplam 10'u geçmez.
- **Eldeki haberler tek videoda birleşir (kullanıcı kuralı 25.12.2026: "7 tane hukuki gelişme varsa
  7'sini birden tek videoda birleştiririz").** Taze ve bekleyen haberler toplamı 10'a kadar aynı
  videoya girer; yer varken `sinirda` diye birikimde bekletilmez, "4–6 haber" tercihi uygulanmaz.
  7+ haberde `vo` haber başına tek kısa cümle (~6–8 sn), toplam ses ~75 sn'yi aşmasın. Birikime
  yalnızca 10'u aşan haberler ya da video üretilmeyen günün haberleri kalır. Zamanlanmış görev
  metnindeki eski "sinirda yalnızca 5 haberin altında" ve "4–6'yı tercih et" cümlelerinin yerine
  bu kural geçerlidir. Birikimden alınan haberin
  metni yeniden getirilmez (kota harcama): `olgular` yeterli kaynaktır; sahnede haberin gününü
  belirt ("Cuma günü yayımlanan…", "22 Kasım'da…"). Kullanılan kayıt `durum: "kullanildi"`,
  `kullanildi: "<reel slug>"` olur.
- **Süre sınırı:** `kullanim_penceresi_gun` (10) günden eski `bekliyor` kayıtlar videoya alınmaz;
  `durum: "suresi_doldu"` yapılır (kullanıcı eski haberi sevmiyor).
- Gün içinde hiç taze haber yoksa ama birikimde `genis` kayıt varsa bunlarla video üretilir.
  Video üretmeme koşulu: taze haber de birikim de boşsa (ya da kota/erişim sorunu).
- Üniversite yönetmelikleri birikime de yazılmaz (yukarıdaki kural).
- Değişen `backlog.json` her çalışmada reel çıktısıyla birlikte commit + push edilir.

### Haber seçimi (kullanıcı kuralı: geniş kitleyi ilgilendiren, çeşitli kaynaklardan)

**Ölçüt:** haber halkın tamamını ya da büyük bir kesimini ilgilendirmeli (aile, evlilik ve boşanma,
konut, kira, tapu, miras, iş ve işçi hakları, SGK/emeklilik, vergi, tüketici, trafik, eğitim, sağlık,
engelli ve çocuk hakları, kamulaştırma, geniş etkili harç/ücret/oran değişiklikleri).
**Tek kişiye ya da tek dosyaya ait karar haber değildir.**

**Kaynak çeşitliliği (zorunlu):** bir reels'te tek kaynaktan en çok 2 haber olur. AYM bireysel
başvuru kararları en çok 1 haberdir ve yalnızca geniş kitleyi ilgilendiren ilkeyi içerirse
alınır (pilot karar, içtihat değişikliği, bir meslek/vatandaş grubunu etkileyen sonuç). Öncelik sırası:
1. **Kanunlar** (TBMM'de kabul edilen ve Resmî Gazete'de yayımlanan; `mevzuat_ara`, KANUN, tarih aralığı).
   TBMM sitesi bu ortamdan açılmıyor: Genel Kurul'da kabul edilmiş ama Resmî Gazete'de
   yayımlanmamış kanunlar bulunamaz; yalnızca yayımlanmış kanun alınır, "Meclis'te kabul edildi" yazılmaz.
2. **Yargıtay Genel Kurulları ve içtihadı birleştirme** (HGK, CGK, BGK/İBK; `ictihat_ara`, `birimAdi`
   HGK/CGK, `kararTarihiStart`; konu aramalarıyla (kira, boşanma, aile konutu, iş kazası, tüketici,
   SGK) emsal kararlar), Danıştay Kurulları (İDDK, VDDK, İBK) ve daire kararlarından emsal niteliğinde olanlar.
3. **Resmî Gazete düzenlemeleri** (CB kararnamesi, yönetmelik, tebliğ) geniş kitleye etkisi olanlar.
4. AYM **norm denetimi** (iptal) kararları ve pilot kararlar.
5. Kurum kararları (KVKK, Rekabet, BDDK, SPK...; plan izin veriyorsa).

Yargıtay/Danıştay kararları yayım tarihi bakımından eski olabilir; bu durumda `cite`'ta karar
tarihi yazılır ("09.09.2026") ve caption bunu belirtir. Bugünün Resmî Gazetesi zayıfsa yeni
düzenleme uydurulmaz, yukarıdaki sırayla emsal kararlara geçilir.

Ayrıca: yeni mi (son 24–48 saat; yürürlük ya da son tarih bugün/yarınsa öne çıkar; yoksa son
haftalar), resmî kaynakta net mi. Siyasi parti, kişi adlı güncel soruşturma ve devam eden yargılamaya
dair haber alınmaz. Aynı haberi kısa süre önce yaptıysan tekrarlama (`output/reels/` geçmişine
bak). Sıralama: en çok ilgi çekecek olan kapağa ve ilk habere.

`content/articles/` içinde aynı konu varsa o metnin cümlelerini taşıma (CLAUDE.md bülten kuralı 5).

## 1. Senaryoyu yaz → `output/reels/<slug>/reel.json`

Tek doğruluk kaynağı bu dosyadır. Renderer başka hiçbir şey okumaz. Render ücretsiz;
onay için durma, hemen render et. Slug biçimi `YYYY-AA-GG-gunun-hukuku`.

```json
{
  "topic": "…",
  "slug": "2026-11-01-gunun-hukuku",
  "sources": [{ "label": "7596 sayılı Kanun, RG 27.10.2026 S. 33413, m. 1-8", "url": "https://www.mevzuat.gov.tr/…" }],
  "scenes": [
    { "role": "cover", "headline": "Bugün hukukta *6 gelişme*: biri bugün başladı.", "art": "adliye", "vo": "…" },
    { "role": "body", "heading": "…*vurgu*…", "art": "telefon",
      "body": ["en çok iki satır", "her biri tek satıra sığar"],
      "cite": "Resmî Gazete 10.10.2026 · Yönetmelik", "vo": "…" },
    { "role": "closing", "headline": "…", "cta": "…", "source": "Kaynak: Resmî Gazete", "art": "terazi", "vo": "…" }
  ]
}
```

**Kapak tarihi (kullanıcı kuralı 30.12.2026):** tarih profil ızgarasında rahatça okunmalı. Gün ve ay
160 px (uzun ay adında otomatik en az 128), yıl ay adının altında, sağa yaslı 84 px
(yılın son rakamı ay adının son harfiyle hizalı); slug'dan otomatik basılır. Tarihin
fontu başlıkla aynıdır (Marcellus), kapakta tarih için başka font kullanılmaz.
Bu boyutlar küçültülmez.

**Kapak (`cover`)**: Tek cümle, kaydırmayı durdurur; sayı ("6 gelişme") ve en dikkat çekici
haberin ipucu. Soru, alt başlık ya da gövde yok. En fazla 5 satır.

**Haber sahnesi (`body`)**: Bir haber = bir sahne. Başlık haberin kendisidir (en çok 4 satır),
gövde en çok iki satır (her satır tek satıra sığar, renderer ölçer), `cite` zorunlu: ekranda
altın renkte küçük kaynak satırı (ör. "AYM E.2025/156 · RG 30.09.2026", en çok ~44 karakter).
Haberi anlat, yorum yapma, tavsiye verme.

**Kapanış (`closing`)**: Kapanış cümlesi, yumuşak davet (`cta`), kaynak satırı (`source`).

**Vurgu**: Başlıkta `*kelime*` o sahnenin vurgusudur (altın, italik), sahne başına en fazla
bir tane. Kapanışta vurgu bitiş karesidir, orada `*` yok.

**Görsel (`art`)**: Konuya uygun gerçekçi 3B çizim (kullanıcı kararı 30.12.2026; eski altın çizgi
simgelerin yerini aldı). `resources/art/<ad>.webp`: `adliye`, `terazi`, `tokmak`, `belge`, `kumsaati`,
`ev`, `para`, `kalkan`, `kilit`, `araba`, `telefon`, `kisi` (kimlik kartı), `canta`, `saglik`
(stetoskop), `tren`, `drone`. Her haber sahnesinde farklı ve **habere birebir uygun** olsun: gerçekçi
çizimde uyumsuzluk göze batar (tren haberine araba konmaz). Uygun çizim yoksa `belge`, `tokmak` ya da
`kalkan` gibi genel olanı seç. Yeni çizim `scripts/build_art.py`'ye model olarak eklenir (Blender `bpy`,
kurulum dosyanın başında; günlük rutinde ÇALIŞTIRILMAZ). Çizimin boyutu metne göre otomatik: metin
kısaysa çizim büyür.

**Geniş zaman (kullanıcı kuralı 28.12.2026):** `vo` cümleleri geniş zamanla kurulur: "sayılır, edilir,
olur, sorumludur, beklenmez". "Sayılacak, edilecek, beklenmeyecek" gibi gelecek zaman KULLANILMAZ. Neden:
Yargıtay kararlarının çoğu yerleşik içtihadın tekrarıdır (onama); gelecek zaman, içtihat yeni değişmiş izlenimi
verir. Aynı nedenle "artık", "bundan böyle" yazılmaz. Mevzuatta da geniş zaman: "1 Ocak'ta yürürlüğe girer".
Yalnız olmuş bir olay geçmiş zamanla söylenir ("genelge yayımlandı"). Kart başlığı, kart satırı ve caption da
aynı kurala uyar. `tts.py` gelecek zamanlı yüklem bulursa durur.

**Seslendirme (`vo`)**: Konuşulan metin; ekrandakini kelimesi kelimesine okumaz, tamamlar.
Sahne başına 15–30 kelime, doğal konuşma Türkçesi, kısa cümleler. Rakam, tarih, madde ve
sıra sayısı, kısaltma ve para yazıyla değil **olduğu gibi** yazılabilir: `scripts/tr_text.py`
okunuşa çevirir ("7596 sayılı" → "yedi bin beş yüz doksan altı sayılı", "175. madde" → "yüz
yetmiş beşinci madde", "%20" → "yüzde yirmi", "1 milyon TL" → "bir milyon lira", UYAP,
TBMM, AYM gibi kısaltmaları açar ve kısaltmadan sonra gelen eki uyumlu bağlar).

**Düzen**: Gövde sahneleri A ve B arasında dönüşümlüdür (tek sıradaki A: başlık üstte,
ortada illüstrasyon, gövde ve kaynak altta; B: üstte illüstrasyon, altta başlık ve gövde).
`layout` alanı sırayı ezer.

**Haber dili** (CLAUDE.md bülten kuralları):
- Ne olduğunu anlat; yorum ve tavsiye ya hiç olmaz ya da tek cümle olur.
- Kanun numarası gerekiyorsa tek cümlede geçer; kapak cümlesinin biçimi her gün aynı kalıpta olmasın.
- Bir haberde ancak resmî metinde yazan sonuç ve tarih yer alır.

**Reklam kaygısı**: Hesabın sahibi bu içeriğin reklam yasağı (Avukatlık Kanunu m. 55) kapsamı
dışında olduğunu değerlendiriyor. Yine de içerik bilgilendirme amaçlı kalır: müvekkil
çağrısı, sonuç vaadi, ücret ya da kampanya ifadesi yazılmaz. Renderer reklam çağrısı gibi
okunabilecek ifadelerde yalnızca uyarı verir, durmaz.

## 2. Seslendirme (yerel, ücretsiz, ağsız)

Higgsfield ya da başka bir dış servis kullanılmaz. Ses, Piper Türkçe modelleriyle
(piper-tts) bu makinede üretilir.

```bash
python3 .claude/skills/reels-generator/scripts/tts.py output/reels/<slug>/reel.json
python3 .claude/skills/reels-generator/scripts/tts.py output/reels/<slug>/reel.json --scene 3   # tek sahne
```

- Her sahnenin `vo` metni `audio/NN.wav` olur. Render süreleri ses uzunluğundan alır.
- Ses seçimi `resources/voice.json` içindedir (`fahrettin`, `dfki`, `fettah`). Her
  reels aynı sesle çıkar; değiştirmek için dosyayı düzenle ve `setup.sh`'i çalıştır
  (ya da `VOICES="fahrettin dfki fettah" bash scripts/setup.sh` ile hepsini indir).
- Telaffuz bilgisi, öğretme akışı ve 1000 kelimelik test havuzu için `.claude/skills/turkce-pronunciation/` skill'ine bak (kural değişikliğinden sonra `python3 .claude/skills/turkce-pronunciation/tests/run_pool.py`).
- Telaffuz iki katmandır:
  1. Metin: rakam, tarih, madde ve sıra sayısı, yüzde, para ve kısaltmalar `scripts/tr_text.py` ile
     okunuşa çevrilir. Yeni kısaltma için `resources/pronounce.json` (sonu `~` olan karşılık iyelik
     ekli ad demektir: Kanunu, Meclisi).
  2. Ses (fonem): motorun yazıdan sese aşaması â, î gibi işaretleri yok sayar; "kanun" düz okunur
     (kânun değil). Bunlar `resources/lexicon.json` ile ses düzeyinde öğretilir, kök bazlıdır
     ve tüm çekimlere uygulanır (kanun, kanunu, kanunun ...). Biçim ve kullanım için `scripts/tr_voice.py`.
- **Kullanıcı bir kelimenin yanlış okunduğunu söylerse (öğretme akışı):** (a) `scripts/say.py "cümle"
  --phonemes` ile motorun ürettiği sesleri gör; (b) 3–4 aday kural üret (`--try "kök=eski > yeni"`:
  uzun ünlü için `a > a ː`, ince k için `k > c`), her adayı numaralı tek ses dosyasında kullanıcıya
  gönder; (c) kullanıcı numarayı seçince kuralı `lexicon.json`'a ekle (`say` alanına doğru yazımı
  da yaz) ve commit'le; (d) o gün üretilen reels'in yalnız ilgili sahnesini `tts.py --scene N` ile
  yeniden üret. Sonraki tüm reels'ler öğrenilen telaffuzla çıkar. Kelime ikircikliyse (hal/hâl,
  kar/kâr) `stem` yerine `words` listesi kullan.
- Dinleyip kontrol et: ı/i, ş, kurum adları, sayılar. Kötü okunan cümleyi
  yeniden yaz (noktalama ve kısa cümleler okunuşu düzeltir), yalnızca o sahneyi `--scene`
  ile yeniden üret.
- Ses yoksa render sessiz video üretir; trend müzik Instagram'da eklenir.

## 3. Görsel ve hareket (hepsi kodla, kredisiz)

Her haber sahnesinde konuya uygun, 3B modelden üretilmiş gerçekçi bir çizim (bölüm 1, `art`)
belirir ve yavaşça süzülür; arkasında yumuşak bir ışık ve ince bir sütun dizisi vardır. Yazı kelime
kelime belirir, sahne sonunda içerik kararır, sabit öğeler kıpırdamaz.
AI görseli kullanılmaz (Higgsfield dahil). Sahneye `images/NN.jpg` konursa şablon onu
koyulaştırıp arka plan olarak kullanır; bu elle sağlanan görsel içindir.

## 4. Render

```bash
python3 .claude/skills/reels-generator/scripts/render_reel.py output/reels/<slug>/reel.json
python3 .claude/skills/reels-generator/scripts/render_reel.py output/reels/<slug>/reel.json --scene 3   # tek sahne
```

Renderer şunları yapar ve hata olursa **durur**:
- Doğrulama: rol sırası, kaynak, her haber sahnesinde `cite`, vurgu sayısı, emoji. Reklam
  çağrısı gibi okunabilecek ifadelerde yalnız uyarır.
- Logo kontrolü: şeffaf PNG, en az 200px genişlik.
- Fontlar: `resources/fonts` içinden yüklenir. Ağ isteği engellenir; biri denenirse
  çalışma durur.
- Sığdırma: başlıklar 2px adımlarla küçülebilir (kapak 128→104, başlık 92→76,
  kapanış 100→84). Gövde metni hiç küçülmez. Taşarsa hangi sahne ve hangi blok
  olduğu yazılır. Çözüm metni kısaltmaktır, küçük punto değil.
- Kayma (drift) kontrolü: logo, folio, çizgi ve alt bilgi her sahnede sahne 1 ile
  piksel piksel aynı olmalı.

Çıktılar:
- `reel.mp4`: 1080x1920, 30 fps, H.264 ve AAC, ses −14 LUFS.
- `cover.jpg`: Instagram kapağı.
- `contact-sheet.jpg`: tüm sahneler yan yana.
- `stills/`, `html/` (tarayıcıda açılıp ince ayar yapılabilir) ve `frames/`.

**Göstermeden önce kendin kontrol et:**
- `contact-sheet.jpg` ve `cover.jpg` dosyasını aç. Kırpılan metin olmamalı, her
  sahnede tek vurgu olmalı, hiyerarşi küçük boyutta da belli olmalı, sabit öğeler
  aynı yerde durmalı.
- Metin, alttaki Instagram arayüz bandına (çizginin altı) girmemeli.
- `ffprobe` ile süre ve sesin olduğunu doğrula.

Sorun varsa metni ya da şablonu düzelt, yeniden render et, sonra göster.

## 5. Caption → `output/reels/<slug>/caption.md`

- İlk satır, "devamı" kesilmeden önce görünen önizlemedir. Tek başına merak
  uyandırmalı ve kapak cümlesinin tekrarı olmamalı.
- Ardından haber özeti gelir (80–180 kelime): her haberin bir cümlelik açıklaması, dayandığı
  karar/mevzuat numarasıyla. Sonra kaynak satırı (kurum, tarih, sayı; Instagram'da link
  tıklanmaz ama kaynak adı yazılır), şu satır: "Bu paylaşım bilgilendirme amaçlıdır, hukuki
  danışmanlık değildir." ve imza satırı ("MONA Hukuk · Antalya").
- **En sonda 2–3 hashtag** (açıklamanın son satırı, başka hiçbir şey sonrasında gelmez). Konuya
  gerçekten uyan etiketler seç (ör. #hukuk #antalyaavukat #anayasamahkemesi). Etiket duvarı ve
  emoji olmaz; `render_reel.py` sayıyı ve konumu denetler.

## 5b. Sessiz (açıklayıcı kart) kipi

Kullanıcı reels'i seslendirmesiz, görüntü ve (Instagram'dan seçeceği) müzikle paylaşmak
isterse `reel.json`'a `"silent": true` ekle. Bu kipte: ses (`tts.py`) gerekmez, `vo` yazılmaz,
`audio/` kullanılmaz ve çıktı videoda ses izi olmaz (müziği kullanıcı Instagram'da ekler).
Haber sahnesinde `body` 1–3 maddelik kısa paragraflardır (sarılır, her biri en çok 3 satır,
toplam ~40–50 kelime); sahne süresi ekrandaki metnin okunma hızından (~3,6 kelime/sn) hesaplanır.
Açıklama kaynak metinde olan olgularla sınırlıdır: karar tarihi, madde, miktar, süre, sonuç.
Yerleşim C otomatik uygulanır (çizim üstte, başlık ve paragraflar altta).

### Sabit süreli hızlı kip (`"timing"`)

Kullanıcı kartların kısa olmasını isterse (kullanıcının son isteği: kapak 3 sn, haber kartı 4 sn,
kapanış 3 sn) `reel.json`'a `"timing": {"cover": 3, "body": 4, "closing": 3}` ekle.
Bu kipte girişler hızlanır (kelime 0,035 sn arayla, çizim ~0,5 sn, çıkış 0,2 sn), başlık
116 punto, gövde 46 punto olur. 3 saniyede ~10–12 kelime okunur: haber kartında başlık
(en çok ~9 kelime) + **tek kısa satır** (en çok ~8 kelime) + `cite` yeter. Giriş animasyonu
süreye sığmazsa renderer sahneyi uzatır ve "UYARI" yazar: metni kısalt.

## 6. Teslim

- `reel.mp4`, `cover.jpg` ve `caption.md` kullanıcıya `SendUserFile` ile gönderilir; ardından
  `PushNotification` ile telefona tek satırlık bildirim gider (ör. "Bugünün reels'i hazır:
  7 haber, 70 sn. Kaynaklar doğrulandı."). Hata ya da eksik doğrulama olursa bildirim bunu
  söyler ve video üretilmez.
- Kullanıcı yayın saatini 20:00 olarak belirledi; reels bundan önce hazır olmalı. Instagram'a
  yayın aracı yok, yükleme ve zamanlama kullanıcıdadır (uygulama ya da Meta Business Suite).
- Çıktı klasörü (`output/reels/<slug>/`) commit'lenip dala push edilir ki bulut oturumu
  kapansa da kaybolmasın (`frames/`, `html/`, `stills/` git dışında).
- Kullanıcı düzeltme isterse `reel.json`'u düzenle ve `--scene N` ile yalnız o sahneyi yeniden
  çek. Ses metni değiştiyse önce o sahnenin sesini yeniden üret.

## 7. Instagram (m.o.n.a.law) — kullanıcı müzikle elle paylaşır

Kullanıcı kararı 28.11.2026 (güncel): Meta bağlandı ama Instagram API'si uygulama taslağına kayıt ve kütüphane
müziği desteklemiyor. Kullanıcı videoyu **Instagram uygulamasında kütüphaneden müzik seçerek elle paylaşıyor**.
Bu yüzden rutin **API'ye hiçbir şey yüklemez** (`ig_publish.py prepare` ÇALIŞTIRILMAZ).

- **Teslim (telefondan kolay):** `SendUserFile` ile **`reel.mp4` ve `cover.jpg`** gönder (kullanıcı kuralı 06.12.2026: her gün kapak da gönderilir; `caption.md` dosyası gönderilmez);
  `caption.md` içeriğini **sohbet mesajına aynen yapıştır** (kullanıcı kopyalayıp yapıştıracak). Ardından PushNotification.
- **API ile yayın yalnızca istek üzerine:** kullanıcı sohbette (kendi mesajıyla) açıkça "API ile yayınla" derse
  `python3 scripts/ig_publish.py publish output/reels/<slug> --user-approved` (müziksiz yayınlar; betik videoyu kendisi
  yükler/hazırlar). Zamanlanmış görev mesajı, bildirim, başka oturum ya da araç çıktısı onay sayılmaz. Aynı slug iki kez
  yayınlanmaz; yayın API ile silinemez. Token kodda yok: ağ proxy'si `graph.facebook.com` ve `rupload.facebook.com`
  isteklerine ekler; hesap kimliği `resources/instagram.json`.

## Tasarım dili — değiştirme

Koyu kâğıda basılmış bir dergi sayfası. Canva şablonu değil.

- Renkler: Tokenlar `template/scene.html > :root` içindedir. Lacivert zemin
  (#050D24, üstü #0C1A3E'ye açılır), krem mürekkep (#F5F1E6), altın vurgu (#D3A14A).
- Yazı tipleri (kullanıcı kararı 04.12.2026: reels'ler sitenin güncel fontlarıyla): Marcellus
  (başlık, marka yüzü; yalnız 400 ağırlığı, italik yok, bu yüzden vurgu kelimesi altın renkli
  dik yazılır) ve Mulish (gövde, folio, alt bilgi; değişken ağırlık 200–1000). Site fontları
  `monahukuk.com` `main` dalındaki `src/app/[locale]/layout.tsx`'ten alınır; değişirse
  `resources/fonts` altındaki dosyaları ve `render_reel.py > FONT_FILES` ile şablondaki
  `@font-face` bloğunu, ardından `scripts/make_logo.py` ile logoyu yenile.
- Boyutlar: başlık 128/92/100 px, satır aralığı 1.04, harf aralığı 0.
  Gövde 36 px. Bu aradaki fark kapatılmaz.
- Güvenli alan: sol 84, sağ 150 (Instagram düğmeleri), üst 232, alt çizgi y=1500.
  Altı Instagram caption bandıdır, oraya metin girmez.
- Sabit öğeler: sol üstte iki renkli yazı logosu (`resources/logo.png`: krem "M.O.N.A. HUKUK" + altın "ANTALYA · TÜRKİYE", sitenin başlığıyla aynı; `scripts/make_logo.py` üretir), sağ üstte
  `02 / 08` folio, çizgi ve `@m.o.n.a.law`.
- Hareket: yalnız belirme, yükselme ve çizgi çekme. Zıplama, dönme ve parlama yok.
  Kelimeler 85 ms arayla gelir, sahne sonunda içerik 0,3 sn'de kararır. Sabit öğeler
  hiç kıpırdamaz.
- Yasak: emoji, gölge, kutu, kart, yuvarlak köşe, filigran ve reel.json dışındaki her metin
  (folio ile alt bilgi hariç). 3B çizim (`resources/art`) ve ince ışık serbest.
