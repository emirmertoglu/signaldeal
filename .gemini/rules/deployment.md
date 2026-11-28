# SignalDeal Deployment & Runtime Ortamı

- `SignalDeal` projesi **her zaman Oracle Cloud sunucusunda 7/24 kesintisiz** olarak çalışmaktadır.
- Yerel makinede (`~/projects/signaldeal`) yapılan kod değişiklikleri yalnızca geliştirme/test içindir; canlı ortama yansıması için değişikliklerin Git'e pushlanıp Oracle sunucusunda güncellenmesi (`git pull && docker compose up -d --build`) gerekir.
