# Yazı Evreni → Instagram otomatik paylaşım

Her gün bir kez çalışır:

1. **bilgi.kitapeditoru.com.tr** site haritasını okur.
2. Henüz paylaşılmamış bir yazı seçer. Önce rehberler, sonra en son güncellenenler gelir.
3. Yazının başlığı ve açıklamasıyla 1080×1350 bir kart görseli üretir (Yazı Evreni yeşili ve altın renkleri).
4. Kartı açıklama metni ve etiketlerle Instagram'da yayınlar.
5. Paylaşılan yazıyı `paylasilanlar.json` dosyasına yazar, böylece aynı yazı ikinci kez paylaşılmaz.

Sitede şu an yaklaşık 130 yazı var. Günde bir paylaşımla mevcut yazılar yaklaşık 4 ayda biter. Siteye yeni yazı eklendikçe o da sıraya girer.

---

## Kurulum

### 1. Instagram ve Meta tarafı

1. Yazı Evreni Instagram hesabını **İşletme** veya **İçerik Üreticisi** hesabına çevirin.
2. **developers.facebook.com** adresinde geliştirici hesabı açın.
3. **Create App** ile bir uygulama oluşturun ve Instagram kullanım senaryosunu seçin.
4. **API setup with Instagram login** bölümünde şu izinleri ekleyin:
   - `instagram_business_basic`
   - `instagram_business_content_publish`
5. **App roles → Roles** bölümünden Instagram hesabınızı **Instagram Tester** olarak ekleyin. Daveti Instagram'dan kabul edin: Ayarlar → Uygulamalar ve web siteleri → Test kullanıcısı davetleri.
6. Aynı ekrandaki **Generate token** ile hesabınız için erişim jetonu üretin.
   - Panel genelde doğrudan 60 günlük uzun ömürlü jeton verir.
   - Panelde hesabın **sayısal kimliği** de görünür. Bu değer `IG_USER_ID` olacak.

Uygulamayı yalnızca kendi hesabınız için kullandığınız sürece Meta'nın App Review incelemesine gerek yoktur.

### 2. GitHub deposu

1. GitHub'da yeni bir **herkese açık (public)** depo açın, ör. `yazi-evreni-instagram`, ve bu klasördeki dosyaları yükleyin.
   - Depo public olmalı, çünkü Instagram kart görselini depodaki herkese açık adresten indiriyor.
   - Depoda jeton veya şifre bulunmaz; onlar gizli ayarlarda (secrets) durur.
2. **Settings → Secrets and variables → Actions → New repository secret** bölümünden şunları ekleyin:

   | Ad | Değer |
   |---|---|
   | `IG_TOKEN` | Meta panelinden aldığınız erişim jetonu |
   | `IG_USER_ID` | Instagram hesabının sayısal kimliği |
   | `GH_PAT` | *(isteğe bağlı)* Jetonun her ay kendiliğinden yenilenmesi için. GitHub → Settings → Developer settings → Fine-grained token. Yalnızca bu depo seçilir ve **Secrets: Read and write** izni verilir. |

3. **Actions** sekmesinde iş akışlarını etkinleştirin.

### 3. İlk deneme

**Actions → Instagram paylaşımı → Run workflow** ile elle çalıştırın. Birkaç dakika içinde ilk gönderi Instagram'da görünür.

Sonra her gün **10:07'de** (Türkiye saati) kendiliğinden çalışır.

---

## Ayarlar

- **Paylaşım saati:** `.github/workflows/paylas.yml` içindeki `cron` satırı. Saat UTC'dir; Türkiye saati = UTC + 3.
- **Günde iki paylaşım:** `cron` satırının altına ikinci bir `- cron: "7 15 * * *"` satırı ekleyin.
- **Etiketler (hashtag):** `paylas.py` içindeki `HASHTAGLER` ve `GENEL_HASHTAG`.
- **Renkler ve yazılar:** `paylas.py` içindeki `YESIL`, `ALTIN`, `KREM` ve `kart_uret` fonksiyonu.
- **Bir yazıyı hiç paylaşmamak:** `paylasilanlar.json` içine o adresi elle ekleyin.

## Kendi bilgisayarında deneme (hiçbir şey göndermez)

```bash
pip install pillow
```

```bash
python paylas.py dene
```

```bash
python paylas.py dene https://bilgi.kitapeditoru.com.tr/okut/hafiza-unutma/
```

Kart `gorseller/` klasörüne yazılır, açıklama metni ekrana basılır.

## Jeton süresi

Erişim jetonu 60 gün geçerlidir.

- `GH_PAT` eklediyseniz **Instagram jetonunu yenile** iş akışı her ayın 1'inde jetonu kendiliğinden yeniler.
- Eklemediyseniz 50 günde bir Meta panelinden yeni jeton üretip `IG_TOKEN` gizli ayarını güncelleyin.

## Yazı tipleri

Noto Serif ve Noto Sans, SIL Open Font License ile dağıtılır (`fonts/OFL.txt`).
