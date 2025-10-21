# Python Online Editor

Bu proje, tarayıcı tabanlı, tam özellikli bir Python online editörüdür. Kullanıcıların dosya oluşturmasına, düzenlemesine, kaydetmesine ve hem konsol (CLI) hem de grafik arayüz (GUI - Pygame, Tkinter) uygulamalarını doğrudan tarayıcıda çalıştırmasına olanak tanır.

## Özellikler

- **Dosya Yönetimi:** Dosya oluşturma, silme, düzenleme ve kaydetme.
- **Çoklu Dosya Desteği:** Projenizde birden fazla Python dosyası ve diğer metin dosyalarını yönetin.
- **Gerçek Zamanlı Terminal:** Kodunuzun çıktısını anlık olarak tarayıcıdaki terminalde görün.
- **GUI Desteği:** `Pygame`, `Tkinter`, `turtle` gibi kütüphanelerle yazılmış grafik arayüzlü uygulamaları VNC üzerinden tarayıcınızda çalıştırın.
---

## Hızlı Başlangıç: Lokal Geliştirme Ortamı

Bu proje, geliştirme ortamını hızla ayağa kaldırmak için `docker-compose` kullanır.

### Gereksinimler

- [Docker](https://www.docker.com/products/docker-desktop/)
- [Docker Compose](https://docs.docker.com/compose/install/)

### Kurulum

1.  **Projeyi Klonlayın:**
    ```bash
    git clone https://github.com/your-username/python-online-editor.git
    cd python-online-editor
    ```

2.  **Uygulamayı Başlatın:**
    Aşağıdaki komut, Caddy (reverse proxy), PostgreSQL (veritabanı), MinIO (dosya depolama) ve `backend` servislerini başlatacaktır.
    ```bash
    docker compose up --build -d
    ```
    *Caddy, ilk çalıştırmada `localhost` için güvenilir bir SSL sertifikası oluşturmak adına yönetici (sudo) şifrenizi isteyebilir.*

3.  **Uygulamayı Açın:**
    Tarayıcınızda **`https://localhost`** adresine gidin. `http` değil, `https` kullandığınızdan emin olun.

Artık lokal geliştirme ortamınız hazır!

---

## Production Dağıtımı (Deployment)

Uygulamayı AWS, Coolify veya benzeri bir bulut platformuna dağıtmak için detaylı talimatlar ve yapılandırma bilgileri `docs/DEPLOY_AWS.md` dosyasında bulunmaktadır.

---

## Ortam Değişkenleri (`.env`)

Uygulamayı yapılandırmak için projenin ana dizininde `.env` adında bir dosya oluşturun. Aşağıdaki `.env.example` içeriğini bu dosyaya kopyalayıp kendi ayarlarınıza göre düzenleyebilirsiniz.

```env
# --- Lokal Geliştirme için Örnek .env Dosyası ---

# Veritabanı Bağlantısı (docker-compose'daki servis adını kullanır)
DATABASE_URL=postgresql://user:password@postgres/python_editor_db

# Dosya Depolama (Lokal MinIO)
S3_ENDPOINT_URL=http://minio:9000
S3_BUCKET_NAME=user-files
S3_ACCESS_KEY_ID=minioadmin
S3_SECRET_ACCESS_KEY=minioadmin
S3_REGION_NAME=

# VNC WebSocket Proxy (Lokal Caddy için)
VNC_PUBLIC_URL=https://localhost/vnc
VNC_PROXY_PORT=6100

# --- Production için Örnek Ayarlar ---
# DATABASE_URL=postgresql://USER:PASSWORD@RDS_HOST:PORT/DB_NAME
# S3_ENDPOINT_URL=
# S3_BUCKET_NAME=your-production-bucket
# S3_REGION_NAME=your-aws-region
# VNC_PUBLIC_URL=https://your-domain.com/vnc
```
