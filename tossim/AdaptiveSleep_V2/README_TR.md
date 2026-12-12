#  TOSSIM V2

V1 kaynakları ve sonuçları değiştirilmemiştir. Bu klasör ayrı bir deney sürümüdür.

## Değişiklikler
- Sadece QDA V2'de başarılı enqueue sonrasında, radyo kapalı ve uyku zamanlayıcısı kurulu ise, en eski paketin kalan deadline bütçesine göre uyanma öne çekilir. Zamanlayıcı asla ertelenmez. Acil durumda sıfır yerine 1 TMilli tick kullanılır.
- Ana V2 karşılaştırmasındaki bütün politikalar aynı servis sınırına sahiptir: bir servis turunda en fazla 3 başarılı yerel sendDone; arada 1 tick; başarısız gönderimde tur sonlandırılır ve paket korunur. Always-on radyo kapatmadan yeni tur için ACTIVE_TICKS bekler. Servis limiti ACK ile doğrulanan teslim sayısı değildir.
- Fixed sleep parametresi adaptif politikanın 2 s maksimum uykusundan ayrı tutulur.
- Varışlar, radyo topolojisi, güç katsayıları, 1 s deadline, 4 paketlik FIFO, 20 sensör ve seed'ler korunmuştur.
- Queue-aware'ın uyku sırasında kuyruk doluluğuyla erken uyanması eklenmemiştir; bu V1 karşılaştırma kuralını korur. Python ile birebir algoritmik eşdeğerlik iddia edilmemelidir.

## Docker terminali (Python 2.7, TinyOS)

```bash
cd /workspace/ce605/AdaptiveSleep_V2
python test_v2_analysis.py
python run_v2.py 2 15 results_v2_smoke
wc -l results_v2_smoke/experiments_v2.csv
```

Beklenen: 5 sentetik analiz testi, 24 smoke simülasyonu, 25 CSV satırı. Mekanizmaların loglarda gerçekten kullanılması, yapılandırma, paket sayıları ve trafik eşleşmesi kontrol edilir. İyileşme sonucu şart koşulmaz. Derleme başarısız olursa `results_v2_smoke/builds/` içindeki ilgili log incelenmelidir. Var olan çıktı klasörü üzerine yazılmaz.

Ana çalışma (240 yeni deney):

```bash
python run_v2.py 20 60 results_v2_core
wc -l results_v2_core/experiments_v2.csv
```

Ek çalışma (isteğe bağlı, 360 yeni deney; 4 kısa sabit uyku süresi + 2 ablation):

```bash
python run_v2.py 20 60 results_v2_extra --mode extra --core-dir results_v2_core
wc -l results_v2_extra/experiments_v2.csv
```

Ek analiz ana V2 Always-on loglarından enerji referansı alır; 60 s koşuları V1 Always-on trafik loglarıyla da eşleştirilir. V1 Proposed (batch=1, arrival=0) ile QDA arrival only (1,1), QDA batch only (3,0), QDA V2 (3,1) eşleştirilebilir. Önceki V1 fixed sleep sonuçları V2 ile aynı servis kapasitesine sahip değildir; V2 için kısa fixed sleep karşılaştırması gerekiyorsa extra çalıştırılmalıdır.

## Bilimsel notlar
- 976583 ns tolerans, V1'de kullanılan bir TMilli tick yuvarlama sınırı + 20 ns toleransı olup V2 başlamadan önce sabitlenmiştir. Aşılırsa hata verilir; otomatik genişletilmez.
- DMR: simülasyon bitmeden deadline'ı dolan paketler arasındaki zamanında teslim edilmeyenlerin yüzdesidir. RX olayları ilk sink alımı üzerinden hesaplanır. Enerji model tahminidir. Paket üretim zamanları deterministiktir; güven aralıkları tüm gerçek ağ koşullarını temsil etmez.
- Uygulama ACK istemez/doğrulamaz ve sink teslimi başarısız olduğunda uçtan uca retransmission yapmaz. Yerel gönderim hatasında kuyruğun başındaki paket korunur.
- Kullanıcı Docker ortamında 5 analiz testi ve 24 smoke koşusu başarıyla tamamlandı. 240 core ve 360 extra deney CSV dosyası doğrulandı. Tam sonuçlar ../v2_analysis/data/ altında; ham radyo logları yerel Docker ortamında korunmalıdır.
