# AWS Dağıtım Kılavuzu

Bu kılavuz ile uygulamayı AWS üzerinde güvenli (HTTPS/WSS) ve ölçeklenebilir şekilde çalıştırabilirsiniz. Aşağıdaki adımlar ECS Fargate + ALB + RDS + S3 mimarisi içindir. Coolify kullananlar için notlar ayrıca verilmiştir.

## Mimari Özeti
- ALB (Application Load Balancer) 443 portundan HTTPS/WSS trafiğini kabul eder
- ECS Fargate servisindeki container:
  - Flask-SocketIO: 5000
  - paylaşımlı websockify: 6100 (WSS tünelleme)
- ALB yönlendirmeleri:
  - `/` -> Target group (port 5000)
  - `/vnc` -> Target group (port 6100)
- Kalıcı dosyalar S3 üzerinde, metadata RDS PostgreSQL üzerinde tutulur

## 1) Container Image
- Projeyi build edip ECR'ye push edin:
  - `docker build -t <account>.dkr.ecr.<region>.amazonaws.com/python-gui-editor:latest .`
  - `aws ecr get-login-password ... | docker login ...`
  - `docker push <ecr-repo>:latest`

## 2) RDS (PostgreSQL)
- RDS PostgreSQL oluşturun
- Güvenlik grubu: ECS servisinden inbound 5432 izinli
- `DATABASE_URL` formatı: `postgresql://<user>:<password>@<host>:5432/<db>`
- Uygulama, `backend/database.py` içinde `DATABASE_URL` ortam değişkenini otomatik okur

## 3) S3
- Bir bucket oluşturun (ör: `user-files`)
- ECS Task Role'a `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` yetkilerini verin
- Ortam değişkenleri:
  - `S3_BUCKET_NAME=user-files`
  - AWS S3 kullanırken `S3_ENDPOINT_URL` boş bırakılabilir (boto3 varsayılanı kullanır)
  - Bölge gerekiyorsa: `S3_REGION_NAME=eu-central-1`
  - Keys kullanacaksanız: `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`

## 4) ECS Fargate Servisi
- Task tanımı:
  - Container portları: `5000` ve `6100` `EXPOSE` edilmiş olmalı.
  - Ortam değişkenleri (`.env.example` dosyasına bakın):
    - `DATABASE_URL`: RDS'ten alınan bağlantı bilgisi.
    - `S3_BUCKET_NAME`: Oluşturduğunuz S3 bucket adı.
    - `S3_REGION_NAME`: S3 bucket'ınızın bulunduğu AWS bölgesi (örn: `eu-central-1`).
    - `VNC_PUBLIC_URL`: `https://<alan-adınız>/vnc`
- Service -> ALB target group'larına bağlayın.

## 5) ALB (Application Load Balancer) Kuralları
- **Target Groups:**
  - `tg-backend-5000`: Port `5000`, Protocol `HTTP`. Health check: Path `/`, Protocol `HTTP`.
  - `tg-backend-6100`: Port `6100`, Protocol `TCP`. Health check: Protocol `TCP` (Bu önemlidir, çünkü `/vnc` yolu standart bir HTTP 200 yanıtı vermez).
- **Listener (Port 443, HTTPS):**
  - ACM ile oluşturduğunuz SSL sertifikasını seçin.
  - **Kurallar:**
    1.  **IF** Path is `/vnc*` -> **THEN** Forward to `tg-backend-6100`.
    2.  **Default Action** -> Forward to `tg-backend-5000`.

## 6) DNS ve Sertifika
- Alan adınız için ACM üzerinden bir SSL sertifikası oluşturun ve doğrulayın.
- Route53 veya DNS sağlayıcınızda, alan adınız için ALB'yi işaret eden bir `A` kaydı (Alias) oluşturun.



## Lokal Geliştirme
- Projeyi başlatmak için `docker compose up --build` komutunu çalıştırın.
- Caddy reverse proxy, `https://localhost` üzerinden otomatik olarak güvenli (HTTPS/WSS) erişim sağlar.
- `Caddyfile` dosyası, `handle_path /vnc*` kuralı ile `/vnc` yolunu `websockify` için doğru şekilde yönlendirir.

---

## Gerekli Ortam Değişkenleri
Tüm olası ortam değişkenleri için projenin kök dizinindeki `.env.example` dosyasına bakın.
- `VNC_PUBLIC_URL` (ör: `https://your-domain/vnc`)

## Sorun Giderme
- **WSS Bağlanmıyor:** ALB veya Coolify'deki `/vnc` kuralını ve "prefix stripping" ayarını kontrol edin.
- **RDS Bağlanmıyor:** `DATABASE_URL`'in doğru formatta olduğundan ve ECS Task'in güvenlik grubunun RDS'e erişim izni olduğundan emin olun.
- **S3 Erişimi Yok:** ECS Task Role'una atanan IAM politikasının doğru bucket için `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` izinlerini içerdiğini doğrulayın.
