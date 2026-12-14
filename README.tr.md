# SyslogPulse

[English](README.md) | **Türkçe**

Üreticiden bağımsız Linux syslog dosyası güncellik ve büyüme analiz aracı. Log içeriğini okumaz, servisleri veya kaynak dosyaları değiştirmez.

## Mimari

```mermaid
flowchart LR
 A["Keşif"] --> B["Servis / Soket kontrolü"] --> C["Metadata örnekleme"] --> D["Durum analizi"] --> E["Terminal / Rapor"]
 classDef input fill:#1e3a5f,stroke:#60a5fa,color:#fff;
 classDef engine fill:#134e4a,stroke:#2dd4bf,color:#fff;
 classDef output fill:#433878,stroke:#a78bfa,color:#fff;
 class A,B input;
 class C,D engine;
 class E output;
```

## Kurulum ve kullanım

Linux ve Python 3 gerekir. Harici Python paketi gerekmez. df, ss ve systemctl isteğe bağlıdır.

```bash
git clone https://github.com/atilladuran/syslogpulse.git
cd syslogpulse
python3 syslogpulse.py /var/log/remote --minutes 5
python3 syslogpulse.py /var/log/remote --sample 10
python3 syslogpulse.py /var/log/remote --watch 60 --sample 5
python3 syslogpulse.py /var/log/remote --output-dir /tmp
python3 syslogpulse.py --help
```

Her doğrudan alt dizin bir kaynak kabul edilir. Varsayılan dosya deseni *.log, güncellik eşiği 5 dakikadır. Büyüme ölçümü iki örnek arasındaki pozitif boyut farkıdır; kesin log alım hacmi değildir. Rotasyon, silme ve eş zamanlı yazma sonuçları etkileyebilir.

| Durum | Anlamı |
|---|---|
| FRESH | Yakın zamanda değişmiş |
| STALE | Güncellik eşiğini aşmış |
| NO LOGS | Eşleşen dosya görülmemiş |
| PARTIAL | Eksik tarama veya metadata hatası |
| CLOCK SKEW | Gelecekte görünen değişiklik zamanı |

Varsayılan 514 portu TCP/UDP dinleme kontrolü yapılır. Soket varlığı uçtan uca log akışını kanıtlamaz. Yapılandırma kontrolü yalnızca standart yolların varlığını inceler. Paket yakalama yapılmaz.

## Güvenli çalışma

- Her snapshot için 60 saniye, 20.000 girdi ve saniyede 200 girdi sınırı.
- --max-duration, --max-entries ve --max-rate ile ayarlanabilir.
- Örnekleme iki snapshot gerçekleştirir. Örnekleme beklemesi en fazla 300 saniye, watch beklemesi en az 60 saniyedir.
- Nice değeri 19 artırılır, sanal adres alanı 256 MiB ile sınırlanır. Kullanıcı bazlı çalışma kilidi vardır.
- Sembolik bağlantılar ve farklı aygıt kimlikleri atlanır. Aynı aygıttaki bind mount noktaları tespit edilmez.
- Kalıcı log oluşturulmaz. Watch modunda rapor dışa aktarımı kapalıdır.
- Tek seferlik raporlar hedef ve kullanıcı başına 10 girdiyle sınırlıdır. Eski raporları manuel taşıyın; otomatik silme yoktur.
- Kısmi taramada büyüme tahmini gösterilmez. Tek seferlik çalışmada çıkış kodu 2 kullanılır.
- NFS gibi bloklanan dosya sistemi çağrıları süre sınırını aşabilir. Harici komut çıktısı bellek sınırına tabi olarak RAM'de tutulur.

Düşük I/O önceliği destekleniyorsa:

```bash
ionice -c3 python3 syslogpulse.py /var/log/remote --max-rate 100
```

## Testler

```bash
python3 -m py_compile syslogpulse.py
python3 -m unittest discover -s tests -v
```

## Durum

Sürüm 1.1.0. Canlı ortam doğrulaması bekleniyor. Lisans seçilmedi. Raporlar hassas dosya yolları içerebilir.

![Sentetik terminal ön izlemesi](docs/terminal-preview.svg)

Görsel gerçek çalıştırma kaydı değildir.
